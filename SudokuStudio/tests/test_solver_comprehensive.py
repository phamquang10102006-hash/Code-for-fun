"""Phase 4 Tests: Comprehensive Sudoku Solver (4×4, 9×9, 16×16, logic techniques, backtracking, limits, memory/time)."""

from __future__ import annotations

import json
import tracemalloc

import pytest
from fastapi.testclient import TestClient

from app.engine import (
    BoardConfig,
    SudokuBoard,
    SudokuGenerator,
    SudokuSolver,
    SudokuValidator,
    ValidationCode,
)
from app.main import create_app


def _classic_9x9_easy() -> list[list[str | None]]:
    return SudokuValidator.parse_text_input(
        "530070000\n"
        "600195000\n"
        "098000060\n"
        "800060003\n"
        "400803001\n"
        "700020006\n"
        "060000280\n"
        "000419005\n"
        "000080079",
        size=9,
    )["grid"]


def test_solver_logic_techniques_pairs_pointing_and_x_wing():
    # Classic 9×9 puzzle with X-Wing & Pair eliminations (Arto/standard logic showcase)
    # Using text/JSON wrappers + verify deterministic deduction steps
    easy_res = SudokuSolver.solve_from_text(
        "530070000\n600195000\n098000060\n800060003\n400803001\n700020006\n060000280\n000419005\n000080079",
        size=9,
    )
    assert easy_res.status == "UNIQUE_SOLUTION"
    assert easy_res.used_backtracking is False
    assert len(easy_res.steps) > 0
    assert all(step.is_guess is False for step in easy_res.steps)
    assert SudokuValidator.validate_board(SudokuBoard(size=9, grid=easy_res.solutions[0]))["status"] == ValidationCode.VALID_COMPLETED_BOARD.value

    # Medium puzzle requiring Naked/Pointing/Hidden techniques (no guessing)
    med_res = SudokuSolver.solve_from_text(
        "003020600\n"
        "900305001\n"
        "001806400\n"
        "008102900\n"
        "700000008\n"
        "006708200\n"
        "002609500\n"
        "800203009\n"
        "005010300",
        size=9,
    )
    assert med_res.status == "UNIQUE_SOLUTION"
    assert med_res.used_backtracking is False
    assert all(not s.is_guess for s in med_res.steps)

    # Hard 9×9 solved purely with logic including X-Wing, Pointing Pair & Hidden Pair (no Backtracking!)
    xwing_text = (
        "100000569\n"
        "492056108\n"
        "056109240\n"
        "009640801\n"
        "064010000\n"
        "218035604\n"
        "040500016\n"
        "905061402\n"
        "621000005"
    )
    xw_res = SudokuSolver.solve_from_text(xwing_text, size=9, max_solutions=2)
    assert xw_res.status == "UNIQUE_SOLUTION"
    assert xw_res.used_backtracking is False
    assert "X_WING" in xw_res.required_techniques
    assert "POINTING_PAIR" in xw_res.required_techniques
    assert "HIDDEN_PAIR" in xw_res.required_techniques
    assert SudokuValidator.validate_board(SudokuBoard(size=9, grid=xw_res.solutions[0]))["status"] == ValidationCode.VALID_COMPLETED_BOARD.value


def test_solver_backtracking_trace_distinguishes_deduction_assumption_contradiction_and_recovery():
    # AI Escargot / Arto Inkala-style 9×9 requiring Backtracking with guesses, contradictions & recovery
    hard_bt = [
        ["8", None, None, None, None, None, None, None, None],
        [None, None, "3", "6", None, None, None, None, None],
        [None, "7", None, None, "9", None, "2", None, None],
        [None, "5", None, None, None, "7", None, None, None],
        [None, None, None, None, "4", "5", "7", None, None],
        [None, None, None, "1", None, None, None, "3", None],
        [None, None, "1", None, None, None, None, "6", "8"],
        [None, None, "8", "5", None, None, None, "1", None],
        [None, "9", None, None, None, None, "4", None, None],
    ]
    res = SudokuSolver.solve(size=9, grid=hard_bt, max_solutions=2, record_steps=True)
    assert res.status == "UNIQUE_SOLUTION"
    assert res.used_backtracking is True
    assert res.states_explored > 1

    techniques = [s.technique for s in res.steps]
    assert "BACKTRACKING_GUESS" in techniques
    assert "BACKTRACKING_CONTRADICTION" in techniques
    assert "BACKTRACKING_RECOVERY" in techniques
    # Deterministic deductions before the first guess MUST stay is_guess=False,
    # whereas guess/contradiction/recovery steps MUST stay is_guess=True.
    first_guess_idx = techniques.index("BACKTRACKING_GUESS")
    assert all(res.steps[i].is_guess is False for i in range(first_guess_idx))
    assert any(s.is_guess and s.is_contradiction for s in res.steps)


@pytest.mark.parametrize("size", [4, 9, 16])
def test_solver_all_five_statuses_and_counting_across_4x4_9x9_16x16(size: int):
    cfg = BoardConfig.for_size(size)

    # 1. INVALID_INPUT (bad token / rule conflict)
    bad_grid = [[None for _ in range(size)] for _ in range(size)]
    bad_grid[0][0] = cfg.symbols[0]
    bad_grid[0][size - 1] = cfg.symbols[0]  # duplicate row
    r_inv = SudokuSolver.solve(config=cfg, grid=bad_grid)
    assert r_inv.status == "INVALID_INPUT"
    assert r_inv.solutions_count == 0

    r_bad_json = SudokuSolver.solve_from_json({"size": size, "grid": [["BAD_SYM"] + [None] * (size - 1)] * size})
    assert r_bad_json.status == "INVALID_INPUT"

    # 2. NO_SOLUTION (cell with zero valid candidates because row+col contain all symbols)
    unsat_grid = [[None for _ in range(size)] for _ in range(size)]
    # Fill row 0 with symbols[0..size-2] (leaving col size-1 empty -> forced to symbols[-1]),
    # and place symbols[-1] in col (size - 1) row (size - 1) -> zero candidates at (0, size - 1)!
    for c in range(size - 1):
        unsat_grid[0][c] = cfg.symbols[c]
    unsat_grid[size - 1][size - 1] = cfg.symbols[-1]
    r_nosol = SudokuSolver.solve(config=cfg, grid=unsat_grid)
    assert r_nosol.status == "NO_SOLUTION"
    assert r_nosol.solutions_count == 0
    assert r_nosol.limit_hit is None

    # 3. UNIQUE_SOLUTION (generated valid unique puzzle)
    gen = SudokuGenerator.generate_puzzle(config=cfg, difficulty="easy", seed=55 + size, timeout_seconds=3.0)
    r_uniq = SudokuSolver.solve(config=cfg, grid=gen["puzzle"], max_solutions=2)
    assert r_uniq.status == "UNIQUE_SOLUTION"
    assert r_uniq.solutions_count == 1
    assert r_uniq.solutions[0] == gen["solution"]

    # 4. MULTIPLE_SOLUTIONS (empty board has >= max_solutions solutions!)
    empty_grid = [[None for _ in range(size)] for _ in range(size)]
    r_multi = SudokuSolver.solve(config=cfg, grid=empty_grid, max_solutions=3, record_steps=False, timeout_seconds=3.0)
    assert r_multi.status == "MULTIPLE_SOLUTIONS"
    assert r_multi.solutions_count == 3

    # 5. SEARCH_LIMIT_REACHED (must NOT be reported as NO_SOLUTION!)
    # Clear enough cells on a hard-ish board or set max_states=1 on empty board with backtracking allowed
    sparse = [list(row) for row in gen["solution"]]
    for r in range(size):
        for c in range(size):
            if r > 0:
                sparse[r][c] = None
    r_lim = SudokuSolver.solve(config=cfg, grid=sparse, max_states=1, max_solutions=2, record_steps=False)
    assert r_lim.status == "SEARCH_LIMIT_REACHED"
    assert r_lim.limit_hit == "max_states"


@pytest.mark.parametrize("size", [4, 9, 16])
def test_solver_performance_memory_and_states_metrics(size: int):
    cfg = BoardConfig.for_size(size)
    gen = SudokuGenerator.generate_puzzle(config=cfg, difficulty="medium" if size <= 9 else "easy", seed=77 + size)

    tracemalloc.start()
    res = SudokuSolver.solve(config=cfg, grid=gen["puzzle"], max_solutions=2, record_steps=True)
    _, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    assert res.status == "UNIQUE_SOLUTION"
    assert res.states_explored >= 1
    assert res.elapsed_ms >= 0.0
    assert peak_bytes > 0
    print(
        f"[BENCH size={size}x{size}] status={res.status} states={res.states_explored} "
        f"elapsed_ms={res.elapsed_ms:.2f} peak_kb={peak_bytes / 1024:.1f} steps={len(res.steps)}"
    )


def test_solver_ui_and_api_across_text_json_and_sizes():
    app = create_app()
    client = TestClient(app)

    html = client.get("/").text
    assert 'id="view-solver"' in html
    assert 'data-solver-size="4"' in html
    assert 'data-solver-size="9"' in html
    assert 'data-solver-size="16"' in html
    assert 'data-solver-tab="grid"' in html
    assert 'data-solver-tab="text"' in html
    assert 'data-solver-tab="json"' in html
    assert 'id="solver-loading-box"' in html
    assert 'id="solver-steps-list"' in html

    # Parse 4×4 Text and normalize to canonical null
    r_pt4 = client.post("/api/solver/parse-text", json={"text": "10.4\n0000\n..3.\n4001", "size": 4})
    assert r_pt4.status_code == 200
    assert r_pt4.json()["grid"][0] == ["1", None, None, "4"]

    # Reject invalid symbol in 16×16 text
    bad_16_line = "123456789ABCDEFH"
    bad_16_text = "\n".join([bad_16_line] + ["." * 16 for _ in range(15)])
    r_pt16_bad = client.post("/api/solver/parse-text", json={"text": bad_16_text, "size": 16})
    assert r_pt16_bad.status_code == 400

    # Parse JSON compat (0 -> null) & solve 9×9 via JSON
    sample_9_json = json.dumps({
        "size": 9,
        "boxRows": 3,
        "boxColumns": 3,
        "symbols": list("123456789"),
        "grid": [
            ["5", "3", 0, None, "7", None, None, None, None],
            ["6", None, None, "1", "9", "5", None, None, None],
            [None, "9", "8", None, None, None, None, "6", None],
            ["8", None, None, None, "6", None, None, None, "3"],
            ["4", None, None, "8", None, "3", None, None, "1"],
            ["7", None, None, None, "2", None, None, None, "6"],
            [None, "6", None, None, None, None, "2", "8", None],
            [None, None, None, "4", "1", "9", None, None, "5"],
            [None, None, None, None, "8", None, None, "7", "9"],
        ],
    })
    r_pj = client.post("/api/solver/parse-json", json={"raw_json": sample_9_json, "compat": True})
    assert r_pj.status_code == 200
    assert r_pj.json()["grid"][0][2] is None

    r_solve = client.post("/api/solver/solve", json={"raw_json": sample_9_json})
    assert r_solve.status_code == 200
    solved = r_solve.json()
    assert solved["status"] == "UNIQUE_SOLUTION"
    assert solved["solutionsCount"] == 1
    assert len(solved["steps"]) > 0
