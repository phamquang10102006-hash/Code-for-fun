"""Phase 7 Tests: HintManager, Deduplicated Hint Penalty, Solution Trace Non-Mutation & UI/AbortController."""

from __future__ import annotations

import ast
from pathlib import Path

from fastapi.testclient import TestClient

from app.engine import HintManager, HintType
from app.main import app


def test_hint_manager_all_five_types_and_no_ground_truth():
    # AST check: hint_manager.py never touches BoardModel/MinesweeperEngine/mines
    src = (
        Path(__file__).resolve().parents[1] / "app" / "engine" / "hint_manager.py"
    ).read_text(encoding="utf-8")
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            assert node.module not in ("board_model", "game_engine", "creator_manager")
        if isinstance(node, ast.Name):
            assert node.id not in ("BoardModel", "MinesweeperEngine", "minePositions")
        if isinstance(node, ast.Attribute):
            assert node.attr not in ("_board", "mines", "adjacent_counts", "minePositions")

    # 1. SAFE_CELL hint (with known safe deduction via Subset/Overlapping on 3x2)
    h_safe = HintManager.generate_hint(
        width=3,
        height=2,
        mine_count=2,
        adjacent_mine_counts=[[None, None, None], [1, None, 2]],
        revealed_cells=[[1, 0], [1, 2]],
    )
    assert h_safe["hintType"] == HintType.SAFE_CELL.value
    assert h_safe["suggestedCell"] == [0, 0]
    assert h_safe["isDeduction"] is True
    assert h_safe["isProbability"] is False
    assert h_safe["chargesPenalty"] is True

    # 2. MINE_CELL hint (4x4 with corner (0,0)=3 -> forced mines only, no safe deduction)
    h_mine = HintManager.generate_hint(
        width=4,
        height=4,
        mine_count=4,
        adjacent_mine_counts=[
            [3, None, None, None],
            [None, None, None, None],
            [None, None, None, None],
            [None, None, None, None],
        ],
        revealed_cells=[[0, 0]],
    )
    assert h_mine["hintType"] == HintType.MINE_CELL.value
    assert h_mine["suggestedCell"] in [[0, 1], [1, 0], [1, 1]]
    assert h_mine["isDeduction"] is True
    assert h_mine["isProbability"] is False
    assert h_mine["chargesPenalty"] is True

    # 3. LOGIC_EXPLANATION hint
    h_exp = HintManager.generate_hint(
        width=3,
        height=2,
        mine_count=2,
        adjacent_mine_counts=[[None, None, None], [1, None, 2]],
        revealed_cells=[[1, 0], [1, 2]],
        preferred_type=HintType.LOGIC_EXPLANATION,
    )
    assert h_exp["hintType"] == HintType.LOGIC_EXPLANATION.value
    assert h_exp["isDeduction"] is True
    assert h_exp["explanation"]
    assert h_exp["chargesPenalty"] is True

    # 4. PROBABILITY_HINT when logic stuck and allow_probability=True
    h_prob = HintManager.generate_hint(
        width=2,
        height=2,
        mine_count=1,
        adjacent_mine_counts=[[1, None], [None, None]],
        revealed_cells=[[0, 0]],
        allow_probability=True,
    )
    assert h_prob["hintType"] == HintType.PROBABILITY_HINT.value
    assert h_prob["isDeduction"] is False
    assert h_prob["isProbability"] is True
    assert h_prob["isExact"] is True
    assert "KHÔNG phải" in h_prob["explanation"]
    assert h_prob["chargesPenalty"] is True

    # 5. NO_LOGIC_MOVE when logic stuck and allow_probability=False (no penalty!)
    h_none = HintManager.generate_hint(
        width=2,
        height=2,
        mine_count=1,
        adjacent_mine_counts=[[1, None], [None, None]],
        revealed_cells=[[0, 0]],
        allow_probability=False,
    )
    assert h_none["hintType"] == HintType.NO_LOGIC_MOVE.value
    assert h_none["isDeduction"] is False
    assert h_none["isProbability"] is False
    assert h_none["chargesPenalty"] is False


def test_api_hint_penalty_deduplication_no_auto_apply_and_solver_trace_non_mutating():
    client = TestClient(app)

    # Launch a deterministic custom board (4x4, 1 mine at (3,3))
    r_new = client.post(
        "/api/play/new",
        json={
            "difficulty": "custom",
            "width": 4,
            "height": 4,
            "mineCount": 2,
            "playMode": "fixed",
            "minePositions": [[0, 3], [3, 3]],
            "startCell": [0, 0],
            "firstClickMode": "SAFE_ZERO_REGION",
        },
    )
    assert r_new.status_code == 200
    sid = r_new.json()["sessionId"]

    # Reveal (0, 2) -> only (0, 2) opens, let's reveal (0, 0) instead to get flood fill + frontier
    r_open = client.post(f"/api/play/{sid}/reveal", json={"row": 0, "col": 0})
    st_before = r_open.json()["state"]
    revealed_before = list(st_before["revealedCells"])
    flagged_before = list(st_before["flaggedCells"])

    # Viewing Solver & Step Trace 3 times NEVER increments hintsUsed or mutates board state!
    for _ in range(3):
        r_solve = client.post("/api/solver/analyze", json={"sessionId": sid})
        assert r_solve.status_code == 200
        assert "steps" in r_solve.json()
    st_after_solver = client.get(f"/api/play/{sid}").json()["state"]
    assert st_after_solver["hintsUsed"] == 0
    assert st_after_solver["hintPenalty"] == 0
    assert st_after_solver["revealedCells"] == revealed_before
    assert st_after_solver["flaggedCells"] == flagged_before

    # Request Hint #1 -> charges 1 hint (-5), does NOT auto-open or auto-flag any cell!
    r_h1 = client.post(f"/api/play/{sid}/hint", json={"allowProbability": True})
    assert r_h1.status_code == 200
    d1 = r_h1.json()
    assert d1["hint"]["penaltyApplied"] is True
    assert d1["hint"]["penaltyAmount"] == 5
    assert d1["state"]["hintsUsed"] == 1
    assert d1["state"]["hintPenalty"] == 5
    assert d1["state"]["revealedCells"] == revealed_before
    assert d1["state"]["flaggedCells"] == flagged_before
    assert d1["state"]["autoAppliedActions"] == []

    # Re-requesting exact same Hint on unchanged board -> NO duplicate charge!
    r_h1_dup = client.post(f"/api/play/{sid}/hint", json={"allowProbability": True})
    assert r_h1_dup.status_code == 200
    d_dup = r_h1_dup.json()
    assert d_dup["hint"]["duplicateHint"] is True
    assert d_dup["hint"]["penaltyApplied"] is False
    assert d_dup["state"]["hintsUsed"] == 1
    assert d_dup["state"]["hintPenalty"] == 5

    # Reject unknown fields on /hint (e.g. minePositions -> 422)
    r_bad = client.post(
        f"/api/play/{sid}/hint",
        json={"minePositions": [[0, 3], [3, 3]]},
    )
    assert r_bad.status_code == 422


def test_phase7_frontend_solver_probability_hint_replay_and_abort_controls():
    client = TestClient(app)
    html = client.get("/").text
    css = client.get("/static/styles.css").text
    js = client.get("/static/app.js").text

    # Solver tab enabled & Phase 7 UI containers present
    assert '<button class="nav-btn" data-view="solver">' in html
    for marker in (
        'id="view-solver"',
        'id="btn-request-hint"',
        'id="play-hint-card"',
        'id="hud-hints"',
        'id="btn-solver-analyze"',
        'id="solver-trust-flags"',
        'id="solver-trust-warning"',
        'id="solver-estimated-banner"',
        'id="solver-unavailable-banner"',
        'id="solver-board-grid"',
        'id="solution-player-panel"',
        'id="btn-replay-restart"',
        'id="btn-replay-prev"',
        'id="btn-replay-play"',
        'id="btn-replay-next"',
        'id="replay-speed"',
        'id="replay-step-counter"',
    ):
        assert marker in html

    for style_cls in (".hint-safe", ".hint-mine", ".hint-prob", ".prob-low", ".prob-mid", ".prob-high", ".replay-affected"):
        assert style_cls in css

    for js_tok in (
        "new AbortController()",
        "AbortError",
        "solverRequestSeq",
        "boardEpoch",
        "/api/solver/analyze",
        "/hint",
        "stepReplayNext",
    ):
        assert js_tok in js
