"""Phase 5 Comprehensive Unit, Brute-Force Cross-Check, API, Ground-Truth Isolation & Performance Tests for Solver."""

from __future__ import annotations

import itertools
import time
from pathlib import Path

from fastapi.testclient import TestClient

from app.engine import (
    BoardGenerator,
    FirstClickMode,
    GenerationMode,
    GeneratorConfig,
    MinesweeperEngine,
    MinesweeperSolver,
    SolverConfig,
    SolverStatus,
)
from app.main import app


def _bruteforce_forced_cells(
    width: int,
    height: int,
    mine_count: int,
    revealed_values: dict[tuple[int, int], int],
) -> tuple[set[tuple[int, int]], set[tuple[int, int]]]:
    """Independent brute-force enumerator on tiny boards to verify Solver soundness/completeness."""
    unknown = sorted(
        (r, c) for r in range(height) for c in range(width) if (r, c) not in revealed_values
    )
    valid_configs: list[frozenset[tuple[int, int]]] = []
    for mines_combo in itertools.combinations(unknown, mine_count):
        mset = frozenset(mines_combo)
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
            valid_configs.append(mset)

    assert len(valid_configs) > 0
    forced_mines = {cell for cell in unknown if all(cell in cfg for cfg in valid_configs)}
    forced_safe = {cell for cell in unknown if all(cell not in cfg for cfg in valid_configs)}
    return forced_safe, forced_mines


def test_solver_basic_rules_and_step_trace_schema():
    # 4x4 with 4 mines; only corner (0, 0)=3 revealed -> all 3 neighbors are forced mines (`MINES_FOUND`),
    # while 1 remaining mine across 12 untouched cells leaves safeCells empty.
    grid = [
        [3, None, None, None],
        [None, None, None, None],
        [None, None, None, None],
        [None, None, None, None],
    ]
    res = MinesweeperSolver.analyze(width=4, height=4, mine_count=4, adjacent_mine_counts=grid)
    assert res["status"] == SolverStatus.MINES_FOUND.value
    assert res["mineCells"] == [[0, 1], [1, 0], [1, 1]]
    assert res["safeCells"] == []
    assert "BASIC_ALL_MINES" in res["techniquesUsed"]

    # Validate Step Trace contract
    assert len(res["steps"]) >= 1
    for i, step in enumerate(res["steps"], start=1):
        assert step["stepNumber"] == i
        for key in (
            "technique",
            "affectedCells",
            "safeCells",
            "mineCells",
            "explanation",
            "constraintReferences",
            "isDeduction",
            "isProbability",
            "isGuess",
            "isContradiction",
            "boardStateAfterStep",
        ):
            assert key in step
        assert step["isDeduction"] is True
        assert step["isProbability"] is False
        assert step["isGuess"] is False
        assert step["isContradiction"] is False
        assert step["explanation"]

    # Basic ALL_SAFE when mineCount == 1 and (2, 2) is already known_mines (or 3x3 corner mine already forced)
    grid_safe = [
        [1, 1, 0],
        [None, None, 0],
        [None, None, None],
    ]
    # Note: (0,0)=1 touches (1,0),(1,1); (0,1)=1 touches (1,0),(1,1),(1,2)->subset!
    # For pure BASIC_ALL_SAFE: (0, 2)=0? Let's put (0, 0)=1 with only (1, 0) mine known via (0,1)?
    # Better: 2x3 with 1 mine at (0, 2): (0,0)=0, (1,0)=0, (0,1)=1, (1,1)=1 -> (0,1) has 2 unknowns, (1,1) has 2 unknowns (0,2)&(1,2).
    # Wait: if known_mines=[(0, 2)] then (1, 1)=1 implies (1, 2) safe via BASIC_ALL_SAFE!
    res_safe = MinesweeperSolver.analyze(
        width=3,
        height=2,
        mine_count=1,
        adjacent_mine_counts=[[0, 1, None], [0, 1, None]],
        known_mines=[(0, 2)],
    )
    assert res_safe["status"] == SolverStatus.SAFE_CELLS_FOUND.value
    assert res_safe["safeCells"] == [[1, 2]]
    assert "BASIC_ALL_SAFE" in res_safe["techniquesUsed"]


def test_solver_subset_overlapping_and_constraint_propagation_cross_checked_bruteforce():
    # 1. General Overlapping (skewed 1-2 pattern on 3x4): mines at (0, 3) and (1, 1) -> (1, 0) safe!
    # Let's build 1-2-1 horizontal strip on row 1 (revealed), row 0 unknown, mines at (0, 0) & (0, 2):
    # row 1 clues: (1, 0)=1? touches {(0,0), (0,1)} -> 1. (1,1)=2 touches {(0,0),(0,1),(0,2)} -> 2. (1,2)=1 touches {(0,1),(0,2),(0,3)}...
    # Wait: exact 1-2-1 on 2x4 where mines are (0,0) and (0,2):
    # Make (1,0)=1, (1,1)=2, (1,2)=1, (1,3)=1? At 2x4 with mines (0,0),(0,2):
    # (1,0) touches (0,0),(0,1) -> 1
    # (1,1) touches (0,0),(0,1),(0,2) -> 2
    # (1,2) touches (0,1),(0,2),(0,3) -> 1
    # Plus (1,3)=1? Wait at (0,0),(0,2): (1,3) touches (0,2),(0,3) -> 1!
    # Let's check brute force on revealed={(1,0):1, (1,1):2, (1,2):1, (1,3):1}, mine_count=2 on 4x2!
    # With mines at {(0,0), (0,2)}: (1,0)=1, (1,1)=2, (1,2)=1, (1,3)=1.
    # Let's compute brute force & Solver both!
    revealed = {(1, 0): 1, (1, 1): 2, (1, 2): 1, (1, 3): 1}
    bf_safe, bf_mines = _bruteforce_forced_cells(4, 2, 2, revealed)
    res = MinesweeperSolver.analyze(width=4, height=2, mine_count=2, revealed_values=revealed)
    assert set(tuple(p) for p in res["safeCells"]) == bf_safe
    assert set(tuple(p) for p in res["mineCells"]) == bf_mines
    assert (0, 0) in bf_mines and (0, 2) in bf_mines
    assert (0, 1) in bf_safe and (0, 3) in bf_safe

    # 2. Pure non-subset Overlapping Constraints on 2x4 (neither equation is subset of the other!):
    # Revealed: (1, 0)=1 -> {(0,0),(0,1)}; (1, 2)=2 -> {(0,1),(0,2),(0,3)} (Wait: subset is not true: {0,0} not in V2!).
    # Wait: mines(V2 \ V1) = mines({(0,2),(0,3)}) and U = {(0,0)}: k2 - k1 = 2 - 1 = 1 != len(S)=2.
    # When is k2 - k1 == len(S)? When V1={A,B}=1 and V2={B,C}=2 (neither subset of other! Overlap=B, U={A}, S={C}, k2-k1=1=len(S)!).
    # In 2x4, make (1,0)=1 touches {(0,0),(0,1)}, (1,1) NOT revealed, WAIT how does V2 have ONLY {B, C}?
    # Border wall at col 3! Put width=3, height=2:
    # Actually at 2x3: (1, 0)=1 -> {(0,0),(0,1)}, (1, 2)=2 -> {(0,1),(0,2)}!
    # Neither is subset of the other! Overlap = {(0,1)}, U = {(0,0)}, S = {(0,2)}, k2 - k1 = 1 == len(S) -> (0,2) MINE & (0,0) SAFE!
    overlap_revealed = {(1, 0): 1, (1, 1): 2, (1, 2): 1}  # Wait with (0,2) mine, (0,1) mine -> let's use exact:
    # On 2x3 with 1 mine at (0, 2): (1,0)=0, (1,1)=1, (1,2)=1 -> trivial.
    # With 2 mines at (0, 1) & (0, 2)? Then (1,0)=1 {(0,0),(0,1)}, (1,2)=2 {(0,1),(0,2)} -> leave (1,1) unrevealed?! Or reveal (1,1)=2 {(0,0),(0,1),(0,2)}:
    # Wait: reveal ONLY (1, 0)=1 and (1, 2)=2, with remaining mine_count=2 and (1,1) ALSO mine or safe? Wait (1,1) unrevealed makes V1={(0,0),(0,1),(1,1)}, V2={(0,1),(0,2),(1,1)}!
    # S = {(0,2)}, U = {(0,0)}, V1 & V2 = {(0,1),(1,1)}, k2 - k1 = 2 - 1 = 1 == len(S)=1 -> forces (0,2) MINE and (0,0) SAFE purely by OVERLAPPING_CONSTRAINTS!
    ov_rev = {(1, 0): 1, (1, 2): 2}
    bf_ov_safe, bf_ov_mines = _bruteforce_forced_cells(3, 2, 2, ov_rev)
    res_ov = MinesweeperSolver.analyze(width=3, height=2, mine_count=2, revealed_values=ov_rev)
    assert set(tuple(p) for p in res_ov["safeCells"]) == bf_ov_safe
    assert set(tuple(p) for p in res_ov["mineCells"]) == bf_mines if False else set(tuple(p) for p in res_ov["mineCells"]) == bf_ov_mines
    assert res_ov["safeCells"] == [[0, 0]]
    assert res_ov["mineCells"] == [[0, 2]]
    assert "OVERLAPPING_CONSTRAINTS" in res_ov["techniquesUsed"]

    # 3. Subset + Constraint Propagation chain (brute-force cross-check)
    # 3x3 board with mine at (0, 2) and (2, 1), revealed: (0,0)=0, (1,0)=1, (1,1)=2, (0,1)=1
    prop_rev = {(0, 0): 0, (1, 0): 1, (0, 1): 1, (1, 1): 2}
    # Check neighbors of (0,1)=1: {(0,2), (1,2)}. Neighbors of (1,1)=2: {(0,2),(1,2),(2,0),(2,1),(2,2)}.
    # Subset gives {(2,0),(2,1),(2,2)} = 1; combined with (1,0)=1 -> {(2,0),(2,1)} = 1 -> Constraint Propagation gives (2,2) SAFE!
    bf_p_safe, bf_p_mines = _bruteforce_forced_cells(3, 3, 2, prop_rev)
    res_prop = MinesweeperSolver.analyze(width=3, height=3, mine_count=2, revealed_values=prop_rev)
    assert set(tuple(p) for p in res_prop["safeCells"]) == bf_p_safe
    assert set(tuple(p) for p in res_prop["mineCells"]) == bf_p_mines
    assert [2, 2] in res_prop["safeCells"]
    assert "CONSTRAINT_PROPAGATION" in res_prop["techniquesUsed"]


def test_solver_component_decomposition_backtracking_and_global_mine_count():
    # Two disconnected frontier regions linked ONLY via total remaining mineCount = 2:
    # 1x6 board (height=1, width=6):
    # (0,0)=1 -> {(0,1)}; wait use 2x5 board:
    # Revealed: (0,0)=1 -> {(0,1),(1,0),(1,1)} [Wait: keep simple with 1x5?];
    # Let's make 1x6 with revealed at (0,1)=1 -> {(0,0),(0,2)} [1 mine in Comp A],
    # and (0,4)=1 -> {(0,3),(0,5)} [1 mine in Comp B]? Wait neither forces safe unless Comp A forces 1 and total=1!
    # Make total mineCount = 2:
    # Row 0..1, Col 0..5 (6x2), mineCount = 3:
    # Comp A around (0,0): (0,0)=2 -> {(0,1),(1,0),(1,1)} (Wait: not all forced)
    # Instead: Comp A has valid mine counts {1, 2} (Wait if Comp B has {1} and total = 2, then Comp A MUST use 1 mine!)
    # Example on 1x6: mineCount = 1: wait Comp A={(0,0),(0,1)} has 1 mine -> forces ALL outside cells (Comp B / non-frontier) safe!
    # Let's test non-trivial Backtracking across 2 components where remaining mines forces exact count:
    # Board 2x5, mine_count = 3:
    # Comp A (left): (0,0)=1 -> {(0,1),(1,0)}, (1,1)=2 -> {(0,1),(1,0),(0,2),(1,2)}...
    # Simpler: 1x7 board, mine_count = 2:
    # Comp A: (0, 0) unrevealed, (0, 1)=1 -> {(0, 0), (0, 2)}.
    # Comp B: (0, 5)=2 -> needs BOTH {(0, 4), (0, 6)}? Too trivial by basic.
    # How about:
    # Comp A (x1, x2 in 0..1): (0, 0)=1 (1 mine in Comp A) -> after Basic doesn't solve Comp A,
    # Wait: if (0, 0) unrevealed, (0, 1)=1 -> Comp A = {(0,0),(0,2)} has EXACTLY 1 mine.
    # Comp B = non-frontier cell (0, 6) AND Comp C = {(0, 4)} if mineCount=2 -> then Comp C can have 1?
    # Better: use classic Tank/Backtracking local constraint where Subset doesn't solve it directly:
    # 3x4 board: three equations around a 2x2 unrevealed block where ONLY backtracking finds forced cells!
    # E.g. 2x4, mine_count = 2:
    # (0,0)=1 -> {A, B}; (0,2)=1 -> {C, D}; plus remaining corner {E, F} non-frontier.
    # If total mines = 2: Comp1={A,B}=1 and Comp2={C,D}=1 -> min_mines=2 == remaining_mines=2 ->
    # Global Component Decomposition + Backtracking proves ALL non-frontier cells {E, F} are 100% SAFE!
    grid = [
        [1, None, None, None],
        [None, None, None, None],
    ]
    # Use 1x7 where (0,1)=1 (Comp1={(0,0),(0,2)} = 1 mine), (0,5)=1 (Comp2={(0,4),(0,6)} = 1 mine), and (0,3) is non-frontier!
    # With mine_count = 2: Comp1 uses 1 mine, Comp2 uses 1 mine -> non-frontier (0,3) MUST BE SAFE!
    revealed_dc = {(0, 1): 1, (0, 5): 1}
    bf_safe, bf_mines = _bruteforce_forced_cells(7, 1, 2, revealed_dc)
    res = MinesweeperSolver.analyze(width=7, height=1, mine_count=2, revealed_values=revealed_dc)
    assert set(tuple(p) for p in res["safeCells"]) == bf_safe
    assert set(tuple(p) for p in res["mineCells"]) == bf_mines
    assert [0, 3] in res["safeCells"]
    assert "COMPONENT_BACKTRACKING" in res["techniquesUsed"]


def test_solver_trust_player_flags_and_contradiction_attribution():
    # Setup: 3x3 with actual unique mine at (1, 0).
    # Clues: (0,0)=1, (0,2)=0, (1,2)=0, (2,1)=1, (2,2)=0.
    # Player WRONGLY flags (0, 1) and (1, 1)!
    adj = [
        [1, None, 0],
        [None, None, 0],
        [None, 1, 0],
    ]
    wrong_flags = [[0, 1], [1, 1]]

    # Default trustPlayerFlags=False ignores wrong player flags and solves cleanly!
    res_untrusted = MinesweeperSolver.analyze(
        width=3,
        height=3,
        mine_count=1,
        adjacent_mine_counts=adj,
        flagged_cells=wrong_flags,
        config=SolverConfig(trust_player_flags=False),
    )
    assert res_untrusted["status"] == SolverStatus.SAFE_CELLS_FOUND.value
    assert res_untrusted["warnings"] == []
    assert [0, 1] in res_untrusted["safeCells"]
    assert [1, 0] in res_untrusted["mineCells"]

    # Opt-in trustPlayerFlags=True warns user AND detects CONTRADICTION naming the offending flag assumptions!
    res_trusted = MinesweeperSolver.analyze(
        width=3,
        height=3,
        mine_count=1,
        adjacent_mine_counts=adj,
        flagged_cells=wrong_flags,
        config=SolverConfig(trust_player_flags=True),
    )
    assert res_trusted["status"] == SolverStatus.CONTRADICTION.value
    assert any("trustPlayerFlags" in w for w in res_trusted["warnings"])
    assert len(res_trusted["contradictionFlags"]) >= 1
    assert res_trusted["steps"][-1]["isContradiction"] is True


def test_solver_all_eight_statuses_and_search_limit():
    # 1. INVALID_INPUT
    r_inv = MinesweeperSolver.analyze(width=0, height=5, mine_count=1)
    assert r_inv["status"] == SolverStatus.INVALID_INPUT.value

    # 2. CONTRADICTION (clue > neighbors or direct contradiction)
    r_con = MinesweeperSolver.analyze(
        width=3,
        height=3,
        mine_count=1,
        adjacent_mine_counts=[[0, 0, 0], [1, 1, 0], [None, None, None]],
        known_mines=[(2, 0), (2, 1)],  # exceeds mine_count=1 -> contradiction
    )
    assert r_con["status"] == SolverStatus.CONTRADICTION.value

    # 3. SAFE_CELLS_FOUND & 4. MINES_FOUND & 5. SOLVED
    r_solved = MinesweeperSolver.analyze(
        width=2,
        height=2,
        mine_count=1,
        adjacent_mine_counts=[[1, 1], [1, None]],
    )
    assert r_solved["status"] == SolverStatus.SOLVED.value

    # 6. LOGIC_STUCK (2x2 corner with 1 mine, only (0,0)=1 revealed -> symmetrical 3-way uncertainty)
    r_stuck = MinesweeperSolver.analyze(
        width=2,
        height=2,
        mine_count=1,
        adjacent_mine_counts=[[1, None], [None, None]],
    )
    assert r_stuck["status"] == SolverStatus.LOGIC_STUCK.value

    # 7. PROBABILITY_AVAILABLE (same ambiguous board with report_probability_available=True)
    r_prob = MinesweeperSolver.analyze(
        width=2,
        height=2,
        mine_count=1,
        adjacent_mine_counts=[[1, None], [None, None]],
        config=SolverConfig(report_probability_available=True),
    )
    assert r_prob["status"] == SolverStatus.PROBABILITY_AVAILABLE.value

    # 8. SEARCH_LIMIT_REACHED: ambiguous frontier (cannot be solved by Tier 1/2) with max_states=3
    #    Disconnected frontier components (no Tier 1/2 moves) trigger backtracking and stop at max_states=3.
    frontier_grid = [
        [1, None, None, 1, None, None],
        [None, None, None, None, None, None],
        [None, None, None, None, None, None],
    ]
    r_lim = MinesweeperSolver.analyze(
        width=6,
        height=3,
        mine_count=3,
        adjacent_mine_counts=frontier_grid,
        config=SolverConfig(max_states=3, timeout_seconds=1.5),
    )
    assert r_lim["status"] == SolverStatus.SEARCH_LIMIT_REACHED.value
    assert r_lim["searchLimitReached"] is True


def test_solver_ground_truth_isolation_and_api_endpoint():
    import ast

    # AST inspection: solver.py must never import BoardModel/MinesweeperEngine or access .mines / ._board / minePositions
    solver_src = (
        Path(__file__).resolve().parents[1] / "app" / "engine" / "solver.py"
    ).read_text(encoding="utf-8")
    tree = ast.parse(solver_src)
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            assert node.module not in ("board_model", "game_engine", "creator_manager")
        if isinstance(node, ast.Name):
            assert node.id not in ("BoardModel", "MinesweeperEngine", "minePositions")
        if isinstance(node, ast.Attribute):
            assert node.attr not in ("_board", "mines", "adjacent_counts", "minePositions")

    # Start real gameplay session via API and analyze strictly via sessionId
    client = TestClient(app)
    r_new = client.post(
        "/api/play/new",
        json={"difficulty": "beginner", "seed": 21, "firstClickMode": "SAFE_ZERO_REGION"},
    )
    sid = r_new.json()["sessionId"]
    r_open = client.post(f"/api/play/{sid}/reveal", json={"row": 4, "col": 4})
    st = r_open.json()["state"]
    assert "minePositions" not in st

    # Solver via HTTP API analyzes sessionId without ever touching internal mines
    r_solve = client.post("/api/solver/analyze", json={"sessionId": sid, "trustPlayerFlags": False})
    assert r_solve.status_code == 200
    body = r_solve.json()
    assert body["status"] in (
        SolverStatus.SAFE_CELLS_FOUND.value,
        SolverStatus.MINES_FOUND.value,
        SolverStatus.LOGIC_STUCK.value,
        SolverStatus.SOLVED.value,
    )

    # Attempting to pass minePositions explicitly to /api/solver/analyze is forbidden by schema
    r_forbidden = client.post(
        "/api/solver/analyze",
        json={
            "width": 3,
            "height": 3,
            "mineCount": 1,
            "adjacentMineCounts": [[0, 1, None], [0, 1, None], [0, 0, 0]],
            "minePositions": [[0, 2]],
        },
    )
    assert r_forbidden.status_code == 422


def test_solver_performance_beginner_intermediate_and_expert():
    timings_ms: dict[str, int] = {}
    for label, diff, width, height, mines, click in [
        ("beginner", "beginner", 9, 9, 10, (4, 4)),
        ("intermediate", "intermediate", 16, 16, 40, (8, 8)),
        ("expert", "expert", 30, 16, 99, (8, 15)),
    ]:
        eng = MinesweeperEngine(difficulty=diff, first_click_mode=FirstClickMode.SAFE_ZERO_REGION, seed=42)
        st = eng.reveal_cell(*click)
        t0 = time.monotonic()
        res = MinesweeperSolver.analyze(
            width=width,
            height=height,
            mine_count=mines,
            adjacent_mine_counts=st["adjacentMineCounts"],
            revealed_cells=st["revealedCells"],
            config=SolverConfig(max_states=25_000, timeout_seconds=1.5),
        )
        elapsed_ms = int((time.monotonic() - t0) * 1000)
        timings_ms[label] = elapsed_ms
        assert res["status"] in {s.value for s in SolverStatus}
        assert elapsed_ms < 1500

    # Verify Generator Seed determinism still holds after integrating Phase 5 Solver
    g_cfg = GeneratorConfig(
        width=9,
        height=9,
        mine_count=10,
        mode=GenerationMode.LOGIC_SOLVABLE,
        seed=100,
        start_cell=(4, 4),
    )
    r1 = BoardGenerator.generate(g_cfg)
    r2 = BoardGenerator.generate(g_cfg)
    assert r1["status"] == "GENERATED"
    assert r1["minePositions"] == r2["minePositions"]
    assert timings_ms["expert"] < 1500
