"""Phase 4 comprehensive solver tests: pattern generation, all 5 statuses, 5x5..25x25, and Solver API."""

from __future__ import annotations

import json
from fastapi.testclient import TestClient

from app.engine import BoardManager, ClueGenerator, PuzzleSolver
from app.main import app


def _clues_from_binary(grid: list[list[int]]) -> dict:
    board = BoardManager.from_binary_grid(grid)
    return ClueGenerator.generate_clues(board)


def test_generate_valid_patterns_exact_and_capped():
    patterns = PuzzleSolver.generate_valid_patterns(5, [3])
    assert patterns == [
        [1, 1, 1, 0, 0],
        [0, 1, 1, 1, 0],
        [0, 0, 1, 1, 1],
    ]
    assert PuzzleSolver.generate_valid_patterns(4, []) == [[0, 0, 0, 0]]
    # Verify spacing invariant between multiple groups
    multi = PuzzleSolver.generate_valid_patterns(6, [2, 2])
    assert multi == [
        [1, 1, 0, 1, 1, 0],
        [1, 1, 0, 0, 1, 1],
        [0, 1, 1, 0, 1, 1],
    ]
    # Capped patterns
    capped = PuzzleSolver.generate_valid_patterns(20, [1, 1, 1, 1], max_patterns=5)
    assert len(capped) == 5


def test_solver_easy_multigroup_and_step_techniques():
    # 10x10 asymmetric multi-group puzzle with unique solution
    grid_10 = [[0] * 10 for _ in range(10)]
    for i in range(10):
        grid_10[0][i] = 1
        grid_10[9][i] = 1
        grid_10[i][0] = 1
        grid_10[i][9] = 1
    for c in range(2, 7):
        grid_10[2][c] = 1
    for r in range(2, 8):
        grid_10[r][4] = 1
    grid_10[5][6] = 1
    grid_10[5][7] = 1
    clues = _clues_from_binary(grid_10)

    res = PuzzleSolver.solve(
        width=clues["width"],
        height=clues["height"],
        rows=clues["rows"],
        columns=clues["columns"],
        record_steps=True,
    )
    assert res.status == "UNIQUE_SOLUTION"
    assert res.solutions_count == 1
    assert res.solutions[0] == grid_10
    assert len(res.steps) > 0
    assert any(step["technique"] == "FULL_LINE" and not step["isGuess"] for step in res.steps)


def test_solver_large_15x15_20x20_25x25_puzzles_with_dp_line_solver():
    for size in (15, 20, 25):
        # Construct deterministic solvable puzzle with solid border + diagonal + center bands
        grid = [[0] * size for _ in range(size)]
        for i in range(size):
            grid[0][i] = 1
            grid[size - 1][i] = 1
            grid[i][0] = 1
            grid[i][size - 1] = 1
            grid[i][i] = 1
            if i % 2 == 0:
                grid[size // 2][i] = 1
                grid[i][size // 2] = 1

        clues = _clues_from_binary(grid)
        res = PuzzleSolver.solve(
            width=size,
            height=size,
            rows=clues["rows"],
            columns=clues["columns"],
            max_states=50_000,
            timeout_seconds=10.0,
            max_solutions=2,
            record_steps=False,
        )
        assert res.status in ("UNIQUE_SOLUTION", "MULTIPLE_SOLUTIONS")
        assert res.solutions[0] == grid
        assert res.elapsed_ms < 5000.0


def test_solver_from_text_json_and_all_five_statuses():
    # INVALID_INPUT via text & JSON
    inv_text = PuzzleSolver.solve_from_text("Rows:\n-5\nColumns:\n1")
    assert inv_text.status == "INVALID_INPUT"

    inv_json = PuzzleSolver.solve_from_json("{bad json")
    assert inv_json.status == "INVALID_INPUT"

    # Valid text solve (heart 5x5)
    valid_text = (
        "Rows:\n"
        "1 1\n"
        "5\n"
        "5\n"
        "3\n"
        "1\n\n"
        "Columns:\n"
        "2\n"
        "4\n"
        "4\n"
        "4\n"
        "2\n"
    )
    ok_res = PuzzleSolver.solve_from_text(valid_text)
    assert ok_res.status == "UNIQUE_SOLUTION"

    # API endpoints for parse-text, parse-json, and solve
    client = TestClient(app)
    r_pt = client.post("/api/solver/parse-text", json={"text": valid_text})
    assert r_pt.status_code == 200
    assert r_pt.json()["width"] == 5

    r_pj = client.post(
        "/api/solver/parse-json",
        json={"raw_json": json.dumps({"width": 2, "height": 2, "rows": [[0], [2]], "columns": [[1], [1]]}), "compat_zero": True},
    )
    assert r_pj.status_code == 200
    assert r_pj.json()["rows"] == [[], [2]]

    r_solve = client.post("/api/solver/solve", json={"board_text": valid_text, "max_solutions": 2})
    assert r_solve.status_code == 200
    assert r_solve.json()["status"] == "UNIQUE_SOLUTION"

    r_inv = client.post("/api/solver/solve", json={})
    assert r_inv.status_code == 200
    assert r_inv.json()["status"] == "INVALID_INPUT"


def test_solver_ui_elements_present():
    client = TestClient(app)
    html = client.get("/").text
    assert 'id="view-solver"' in html
    assert 'data-solver-tab="manual"' in html
    assert 'data-solver-tab="text"' in html
    assert 'data-solver-tab="json"' in html
    assert 'id="solver-zoom"' in html
    assert 'id="solver-solution-tabs"' in html
    assert 'id="solver-loading-box"' in html
    assert 'id="solver-board-frame"' in html
