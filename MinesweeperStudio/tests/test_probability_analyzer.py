"""Phase 6 Tests: Combinatorial Probability Analyzer, Brute-Force Cross-Checks, Limits & API."""

from __future__ import annotations

import ast
import itertools
import time
from pathlib import Path

from fastapi.testclient import TestClient

from app.engine import (
    FirstClickMode,
    MinesweeperEngine,
    ProbabilityAnalyzer,
    ProbabilityConfig,
    ProbabilityStatus,
    SolverStatus,
)
from app.main import app


def _bruteforce_probabilities(
    width: int,
    height: int,
    mine_count: int,
    revealed_values: dict[tuple[int, int], int],
) -> tuple[int, dict[tuple[int, int], float]]:
    """Independent full-board combinatorial enumerator for exact probability verification."""
    unknown = sorted(
        (r, c) for r in range(height) for c in range(width) if (r, c) not in revealed_values
    )
    total = 0
    hits: dict[tuple[int, int], int] = {pos: 0 for pos in unknown}
    for combo in itertools.combinations(unknown, mine_count):
        mset = frozenset(combo)
        ok = True
        for (r, c), num in revealed_values.items():
            adj = sum(
                1
                for dr in (-1, 0, 1)
                for dc in (-1, 0, 1)
                if (dr != 0 or dc != 0) and (r + dr, c + dc) in mset
            )
            if adj != num:
                ok = False
                break
        if ok:
            total += 1
            for cell in combo:
                hits[cell] += 1

    probs = {pos: (hits[pos] / total if total > 0 else 0.0) for pos in unknown}
    return total, probs


def test_exact_probabilities_match_bruteforce_across_topologies():
    # Topology 1: Single component + non-frontier (3x4, 3 mines)
    rev1 = {(0, 0): 1, (0, 1): 2, (1, 0): 1}
    # Topology 2: Multiple disconnected components + global mine count + non-frontier (1x8, 3 mines)
    rev2 = {(0, 1): 1, (0, 5): 1}
    # Topology 3: Asymmetric multi-component coupling (2x5, 3 mines, where C1={0..1} and C2={3..4})
    rev3 = {(0, 0): 1, (0, 4): 2}
    # Topology 4: 0 revealed cells (pure non-frontier combinatorics, 3x3, 2 mines)
    rev4: dict[tuple[int, int], int] = {}
    # Topology 5: Tight coupled components forcing 0% and 100% + non-trivial 1/3, 2/3 cells
    rev5 = {(0, 0): 0, (1, 0): 1, (0, 1): 1, (1, 1): 2}

    cases = [
        (4, 3, 3, rev1),
        (8, 1, 3, rev2),
        (5, 2, 3, rev3),
        (3, 3, 2, rev4),
        (3, 3, 2, rev5),
    ]

    for w, h, m, rev in cases:
        bf_total, bf_probs = _bruteforce_probabilities(w, h, m, rev)
        res = ProbabilityAnalyzer.analyze(
            width=w,
            height=h,
            mine_count=m,
            revealed_values=rev,
        )
        assert res["probabilityStatus"] == ProbabilityStatus.EXACT.value
        assert res["totalSolutions"] == bf_total
        assert res["estimatedProbabilities"] == {}
        assert set(res["cellProbabilities"].keys()) == set(res["exactProbabilities"].keys())

        for (r, c), expected_p in bf_probs.items():
            entry = res["cellProbabilities"][f"{r},{c}"]
            assert entry["isExact"] is True
            assert abs(entry["mineProbability"] - expected_p) < 1e-5
            assert abs(entry["safeProbability"] - (1.0 - expected_p)) < 1e-5
            if 0.0 < expected_p < 1.0:
                assert entry["isDeduction"] is False

        # Verify all non-frontier cells share identical symmetrical probability
        nf_entries = [
            e for e in res["cellProbabilities"].values() if e["classification"] == "UNCERTAIN_NON_FRONTIER"
        ]
        if nf_entries:
            first_nf_p = nf_entries[0]["mineProbability"]
            assert all(e["mineProbability"] == first_nf_p for e in nf_entries)


def test_multi_component_global_budget_coupling_and_zero_and_hundred_percent():
    # Two disconnected components with different sizes coupled ONLY by global mineCount=2 on 1x7:
    # (0,1)=1 -> {(0,0),(0,2)} (exactly 1 mine); (0,5)=1 -> {(0,4),(0,6)} (exactly 1 mine).
    # Non-frontier (0,3) gets 0.0 exact; frontier cells each get exact 0.5!
    res = ProbabilityAnalyzer.analyze(
        width=7,
        height=1,
        mine_count=2,
        revealed_values={(0, 1): 1, (0, 5): 1},
    )
    assert res["probabilityStatus"] == ProbabilityStatus.EXACT.value
    assert res["totalSolutions"] == 4
    assert len(res["componentStatistics"]) == 2
    assert res["cellProbabilities"]["0,3"]["mineProbability"] == 0.0
    assert res["cellProbabilities"]["0,3"]["isDeduction"] is True
    for col in (0, 2, 4, 6):
        cell_e = res["cellProbabilities"][f"0,{col}"]
        assert cell_e["mineProbability"] == 0.5
        assert cell_e["isDeduction"] is False

    # Case where component configs contradict global mine count -> 0 solutions & UNAVAILABLE
    res_zero = ProbabilityAnalyzer.analyze(
        width=7,
        height=1,
        mine_count=1,  # Impossible: two disjoint clues each need 1 mine (>= 2 total)
        revealed_values={(0, 1): 1, (0, 5): 1},
    )
    assert res_zero["status"] == SolverStatus.CONTRADICTION.value
    assert res_zero["probabilityStatus"] == ProbabilityStatus.UNAVAILABLE.value
    assert res_zero["totalSolutions"] == 0


def test_low_probability_is_never_marked_certain_safe():
    # 4x4 with 1 mine, only (0,0)=0? Wait if (0,0)=0 -> 9 revealed; with (0,0)=0 and 1 mine far away:
    # Build 1x10 with 1 mine, revealed at (0,0)=0 -> (0,1)=0? Use (0,0)=1: wait 8 non-frontier cells + 1 mine:
    # 1 mine on 4x4 with 0 revealed cells -> each cell has p = 1/16 = 0.0625 (< 10%), MUST NOT be treated as safe deduction!
    res = ProbabilityAnalyzer.analyze(width=4, height=4, mine_count=1, revealed_values={})
    assert res["probabilityStatus"] == ProbabilityStatus.EXACT.value
    assert res["safeCells"] == []
    assert res["nonFrontierProbability"]["mineProbability"] == 0.0625
    for entry in res["cellProbabilities"].values():
        assert entry["mineProbability"] == 0.0625
        assert entry["isDeduction"] is False
        assert entry["classification"] == "UNCERTAIN_NON_FRONTIER"


def test_resource_limits_max_states_timeout_and_max_component_vars():
    # Ambiguous multi-variable frontier where Tier 1/2 cannot solve directly
    frontier_grid = [
        [1, None, None, 1, None, None, 1, None],
        [None, None, None, None, None, None, None, None],
        [None, None, None, None, None, None, None, None],
    ]

    # 1. Exceed max_states -> UNAVAILABLE (never EXACT!)
    r_states = ProbabilityAnalyzer.analyze(
        width=8,
        height=3,
        mine_count=4,
        adjacent_mine_counts=frontier_grid,
        config=ProbabilityConfig(max_states=2, timeout_seconds=1.5),
    )
    assert r_states["probabilityStatus"] == ProbabilityStatus.UNAVAILABLE.value
    assert r_states["totalSolutions"] is None
    assert r_states["searchLimitReached"] is True
    assert r_states["status"] == SolverStatus.SEARCH_LIMIT_REACHED.value

    # 2. Exceed timeout_seconds on a connected 20-variable frontier -> UNAVAILABLE (never EXACT!)
    # Row 1 has revealed 2s surrounded by unknown cells on row 0 and row 2 (single connected frontier).
    large_grid = [[None for _ in range(12)] for _ in range(3)]
    for col in range(1, 11, 2):
        large_grid[1][col] = 2
    r_timeout = ProbabilityAnalyzer.analyze(
        width=12,
        height=3,
        mine_count=6,
        adjacent_mine_counts=large_grid,
        config=ProbabilityConfig(
            max_states=200_000,
            timeout_seconds=0.0001,
            allow_estimation=False,
        ),
    )
    assert r_timeout["probabilityStatus"] == ProbabilityStatus.UNAVAILABLE.value
    assert r_timeout["totalSolutions"] is None
    assert r_timeout["searchLimitReached"] is True

    # 3a. Exceed max_component_vars with allow_estimation=False -> UNAVAILABLE
    r_vars_unavail = ProbabilityAnalyzer.analyze(
        width=8,
        height=3,
        mine_count=4,
        adjacent_mine_counts=frontier_grid,
        config=ProbabilityConfig(max_component_vars=2, allow_estimation=False),
    )
    assert r_vars_unavail["probabilityStatus"] == ProbabilityStatus.UNAVAILABLE.value
    assert r_vars_unavail["totalSolutions"] is None

    # 3b. Exceed max_component_vars with allow_estimation=True -> ESTIMATED (`isExact=False`, never EXACT!)
    r_vars_est = ProbabilityAnalyzer.analyze(
        width=8,
        height=3,
        mine_count=4,
        adjacent_mine_counts=frontier_grid,
        config=ProbabilityConfig(
            max_component_vars=2,
            allow_estimation=True,
            max_states=10_000,
            estimation_samples=40,
            estimation_seed=7,
        ),
    )
    assert r_vars_est["probabilityStatus"] == ProbabilityStatus.ESTIMATED.value
    assert r_vars_est["totalSolutions"] is None
    assert len(r_vars_est["estimatedProbabilities"]) > 0
    assert all(e["isExact"] is False for e in r_vars_est["estimatedProbabilities"].values())
    assert any("ƯỚC LƯỢNG" in w for w in r_vars_est["warnings"])


def test_probability_ground_truth_isolation_and_api_contract():
    # AST check: probability_analyzer.py never imports BoardModel/MinesweeperEngine or reads mines
    src = (
        Path(__file__).resolve().parents[1] / "app" / "engine" / "probability_analyzer.py"
    ).read_text(encoding="utf-8")
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            assert node.module not in ("board_model", "game_engine", "creator_manager")
        if isinstance(node, ast.Name):
            assert node.id not in ("BoardModel", "MinesweeperEngine", "minePositions")
        if isinstance(node, ast.Attribute):
            assert node.attr not in ("_board", "mines", "adjacent_counts", "minePositions")

    client = TestClient(app)

    # API rejects minePositions
    r_rej = client.post(
        "/api/solver/analyze",
        json={
            "width": 2,
            "height": 2,
            "mineCount": 1,
            "adjacentMineCounts": [[1, None], [None, None]],
            "minePositions": [[1, 1]],
        },
    )
    assert r_rej.status_code == 422

    # API returns full Phase 6 Probability fields on valid request
    r_ok = client.post(
        "/api/solver/analyze",
        json={
            "width": 2,
            "height": 2,
            "mineCount": 1,
            "adjacentMineCounts": [[1, None], [None, None]],
        },
    )
    assert r_ok.status_code == 200
    body = r_ok.json()
    for field in (
        "probabilityStatus",
        "cellProbabilities",
        "exactProbabilities",
        "estimatedProbabilities",
        "nonFrontierProbability",
        "totalSolutions",
        "componentStatistics",
        "statesExplored",
        "elapsedMs",
        "warnings",
    ):
        assert field in body
    assert body["probabilityStatus"] == "EXACT"
    assert body["totalSolutions"] == 3
    assert abs(body["cellProbabilities"]["0,1"]["mineProbability"] - 1 / 3) < 1e-4

    # Integration with live sessionId
    r_new = client.post("/api/play/new", json={"difficulty": "beginner", "seed": 21})
    sid = r_new.json()["sessionId"]
    client.post(f"/api/play/{sid}/reveal", json={"row": 4, "col": 4})
    r_sess = client.post("/api/solver/analyze", json={"sessionId": sid})
    assert r_sess.status_code == 200
    assert r_sess.json()["probabilityStatus"] in ("EXACT", "ESTIMATED", "UNAVAILABLE")


def test_probability_benchmark_beginner_intermediate_and_expert():
    for label, diff, width, height, mines, click in [
        ("Beginner", "beginner", 9, 9, 10, (4, 4)),
        ("Intermediate", "intermediate", 16, 16, 40, (8, 8)),
        ("Expert", "expert", 30, 16, 99, (8, 15)),
    ]:
        eng = MinesweeperEngine(
            difficulty=diff,
            first_click_mode=FirstClickMode.SAFE_ZERO_REGION,
            seed=42,
        )
        st = eng.reveal_cell(*click)
        t0 = time.monotonic()
        res = ProbabilityAnalyzer.analyze(
            width=width,
            height=height,
            mine_count=mines,
            adjacent_mine_counts=st["adjacentMineCounts"],
            revealed_cells=st["revealedCells"],
            config=ProbabilityConfig(max_states=25_000, timeout_seconds=1.5),
        )
        elapsed_ms = int((time.monotonic() - t0) * 1000)
        assert res["probabilityStatus"] in ("EXACT", "ESTIMATED", "UNAVAILABLE")
        assert elapsed_ms < 1500, f"{label} took too long: {elapsed_ms}ms"
