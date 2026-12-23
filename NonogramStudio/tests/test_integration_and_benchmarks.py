"""Phase 9: End-to-end Integration, Boundary Edge-Case, and 5x5..25x25 Performance Benchmarks."""

from __future__ import annotations

import time
import pytest
from fastapi.testclient import TestClient

from app.engine import (
    BoardManager,
    ClueGenerator,
    PuzzleSolver,
    SolutionPlayer,
)
from app.main import app


def test_boundary_cases_1x1_white_black_rectangular_and_invalid():
    # 1x1 all-white
    res_1w = PuzzleSolver.solve(width=1, height=1, rows=[[]], columns=[[]])
    assert res_1w.status == "UNIQUE_SOLUTION"
    assert res_1w.solutions[0] == [[0]]

    # 1x1 all-black
    res_1b = PuzzleSolver.solve(width=1, height=1, rows=[[1]], columns=[[1]])
    assert res_1b.status == "UNIQUE_SOLUTION"
    assert res_1b.solutions[0] == [[1]]

    # 5x5 all-white
    res_5w = PuzzleSolver.solve(width=5, height=5, rows=[[]] * 5, columns=[[]] * 5)
    assert res_5w.status == "UNIQUE_SOLUTION"
    assert res_5w.solutions[0] == [[0] * 5 for _ in range(5)]

    # 5x5 all-black
    res_5b = PuzzleSolver.solve(width=5, height=5, rows=[[5]] * 5, columns=[[5]] * 5)
    assert res_5b.status == "UNIQUE_SOLUTION"
    assert res_5b.solutions[0] == [[1] * 5 for _ in range(5)]

    # Rectangular 2x7
    rect = [
        [1, 1, 0, 1, 0, 1, 1],
        [0, 1, 1, 1, 1, 1, 0],
    ]
    c_rect = ClueGenerator.generate_clues(BoardManager.from_binary_grid(rect))
    res_rect = PuzzleSolver.solve(
        width=7, height=2, rows=c_rect["rows"], columns=c_rect["columns"]
    )
    assert res_rect.status in ("UNIQUE_SOLUTION", "MULTIPLE_SOLUTIONS")
    assert rect in res_rect.solutions

    # Tight alternating 11-length group: [1,1,1,1,1,1] forces exact 1-space separation
    res_tight = PuzzleSolver.solve(
        width=11,
        height=1,
        rows=[[1, 1, 1, 1, 1, 1]],
        columns=[[1], [], [1], [], [1], [], [1], [], [1], [], [1]],
    )
    assert res_tight.status == "UNIQUE_SOLUTION"
    assert res_tight.solutions[0] == [[1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1]]

    # Oversized clues, missing fields, wrong types -> INVALID_INPUT
    assert PuzzleSolver.solve(width=5, height=1, rows=[[6]], columns=[[1]] * 5).status == "INVALID_INPUT"
    assert PuzzleSolver.solve_from_json({"width": 5, "height": 5, "rows": [[]]}).status == "INVALID_INPUT"
    assert PuzzleSolver.solve_from_json({"width": 2, "height": 2, "rows": [[True], [1]], "columns": [[1], [1]]}).status == "INVALID_INPUT"
    assert PuzzleSolver.solve_from_json({"width": 2, "height": 2, "rows": [[1.5], [1]], "columns": [[1], [1]]}).status == "INVALID_INPUT"


def test_e2e_creator_to_clues_save_play_solver_solution_player(tmp_path, monkeypatch):
    monkeypatch.setenv("NONOGRAM_LEVELS_DIR", str(tmp_path))
    client = TestClient(app)

    # 1. Creator draws 4x4 L-shape
    grid = [
        ["FILLED", "EMPTY", "EMPTY", "EMPTY"],
        ["FILLED", "EMPTY", "FILLED", "EMPTY"],
        ["FILLED", "EMPTY", "EMPTY", "EMPTY"],
        ["FILLED", "FILLED", "FILLED", "EMPTY"],
    ]
    clues = client.post("/api/creator/clues", json={"grid": grid}).json()

    # 2. Check uniqueness
    chk = client.post(
        "/api/creator/check",
        json={"width": 4, "height": 4, "rows": clues["rows"], "columns": clues["columns"]},
    ).json()
    assert chk["status"] == "UNIQUE_SOLUTION"

    # 3. Save level
    saved = client.post(
        "/api/levels",
        json={
            "id": "e2e-letter-l",
            "name": "Letter L",
            "width": 4,
            "height": 4,
            "rows": clues["rows"],
            "columns": clues["columns"],
            "answer": [[1, 0, 0, 0], [1, 0, 1, 0], [1, 0, 0, 0], [1, 1, 1, 0]],
            "difficulty": "easy",
            "pack": "E2E",
        },
    )
    assert saved.status_code == 201

    # 4. Play: ask Hint then apply winning solution
    hint = client.post(
        "/api/play/hint",
        json={
            "width": 4,
            "height": 4,
            "rows": clues["rows"],
            "columns": clues["columns"],
            "board": [["UNKNOWN"] * 4 for _ in range(4)],
            "hint_mode": "auto",
            "hints_used": 0,
        },
    ).json()
    assert hint["hint_found"] is True

    win_moves = [
        {"r": r, "c": c, "state": "FILLED"}
        for r in range(4)
        for c in range(4)
        if grid[r][c] == "FILLED"
    ]
    play_res = client.post(
        "/api/play/evaluate",
        json={
            "level_id": "e2e-letter-l",
            "moves": win_moves,
            "hints_used": hint["hints_used"],
            "error_count": 0,
        },
    ).json()
    assert play_res["completed"] is True
    assert play_res["score_breakdown"]["total"] == 115  # 100 base + 20 no_error - 5 hint

    # 5. Solve & replay in SolutionPlayer
    solved = client.post(
        "/api/solver/solve",
        json={"width": 4, "height": 4, "rows": clues["rows"], "columns": clues["columns"], "record_steps": True},
    ).json()
    assert solved["status"] == "UNIQUE_SOLUTION"
    assert len(solved["steps"]) > 0
    assert solved["steps"][-1]["boardStateAfterStep"][3][0] == "FILLED"


def test_performance_benchmarks_5x5_to_25x25_and_resource_limit():
    for size in (5, 10, 15, 20, 25):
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

        clues = ClueGenerator.generate_clues(BoardManager.from_binary_grid(grid))
        t0 = time.perf_counter()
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
        wall_ms = (time.perf_counter() - t0) * 1000.0
        print(f"BENCHMARK {size}x{size}: status={res.status} states={res.states_explored} elapsed_ms={res.elapsed_ms:.2f} wall_ms={wall_ms:.2f}")
        assert res.status in ("UNIQUE_SOLUTION", "MULTIPLE_SOLUTIONS")
        assert res.elapsed_ms < 5000.0

    # Sparse 25x25 diagonal under tiny state limit must cleanly report SEARCH_LIMIT_REACHED
    sparse = PuzzleSolver.solve(
        width=25,
        height=25,
        rows=[[1]] * 25,
        columns=[[1]] * 25,
        max_states=5,
        timeout_seconds=2.0,
        max_solutions=2,
        record_steps=False,
    )
    assert sparse.status == "SEARCH_LIMIT_REACHED"
    assert sparse.limit_hit == "max_states"

    # Verify in-app Guide tab exists in UI HTML
    html = TestClient(app).get("/").text
    assert 'id="view-guide"' in html
    assert 'data-view="guide"' in html
