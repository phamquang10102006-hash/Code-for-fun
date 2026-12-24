"""Phase 3 Tests: Sudoku Creator, Generator, DifficultyAnalyzer, LevelManager & API."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from app.engine import (
    BoardConfig,
    DifficultyAnalyzer,
    LevelManager,
    SudokuBoard,
    SudokuGenerator,
    SudokuSolver,
    SudokuValidator,
    ValidationCode,
)
from app.main import create_app


@pytest.mark.parametrize("size", [4, 9, 16])
def test_generate_multiple_unique_puzzles_across_4x4_9x9_and_16x16(size: int):
    cfg = BoardConfig.for_size(size)
    # Generate 2 sequential puzzles with different seeds per size
    for seed in (101, 202):
        res = SudokuGenerator.generate_puzzle(
            config=cfg,
            difficulty="easy" if size == 16 else "medium",
            require_unique=True,
            seed=seed,
            timeout_seconds=3.5,
        )
        assert res["size"] == size
        assert res["boxRows"] == cfg.box_rows
        assert res["boxColumns"] == cfg.box_columns
        assert res["symbols"] == list(cfg.symbols)
        assert res["hasUniqueSolution"] is True

        puzzle = res["puzzle"]
        solution = res["solution"]
        assert len(puzzle) == size and all(len(row) == size for row in puzzle)
        assert len(solution) == size and all(len(row) == size for row in solution)

        # Verify puzzle validity & solution completeness + exact match on givens
        p_check = SudokuValidator.validate_board(SudokuBoard(config=cfg, grid=puzzle))
        assert p_check["valid"] is True
        s_check = SudokuValidator.validate_board(SudokuBoard(config=cfg, grid=solution))
        assert s_check["status"] == ValidationCode.VALID_COMPLETED_BOARD.value

        for r in range(size):
            for c in range(size):
                if puzzle[r][c] is not None:
                    assert puzzle[r][c] == solution[r][c]


def test_difficulty_analyzer_never_relies_solely_on_empty_cell_count():
    # Craft two 9x9 puzzles with the EXACT same empty cell count (50 empty = 31 givens),
    # one solvable purely by Singles, and one requiring Backtracking!
    cfg = BoardConfig.for_size(9)
    full = SudokuGenerator.generate_full_solution(config=cfg, seed=7)

    singles_grid = [list(row) for row in full]
    removed = 0
    for r in range(9):
        for c in range(9):
            if removed >= 50:
                break
            saved = singles_grid[r][c]
            singles_grid[r][c] = None
            res = SudokuSolver.solve(
                config=cfg,
                grid=singles_grid,
                max_solutions=2,
                record_steps=False,
                allow_backtracking=False,
            )
            if res.status == "UNIQUE_SOLUTION":
                removed += 1
            else:
                singles_grid[r][c] = saved

    hard_seed = [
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
    hard_sol = SudokuSolver.solve(config=cfg, grid=hard_seed, max_solutions=1, record_steps=False).solutions[0]

    target_empty = sum(1 for row in singles_grid for v in row if v is None)
    assert target_empty == 50
    hard_matched = [list(row) for row in hard_seed]
    cur_empty = sum(1 for row in hard_matched for v in row if v is None)
    for r in range(9):
        for c in range(9):
            if cur_empty <= target_empty:
                break
            if hard_matched[r][c] is None:
                hard_matched[r][c] = hard_sol[r][c]
                cur_empty -= 1

    a_easy = DifficultyAnalyzer.analyze(config=cfg, grid=singles_grid)
    a_hard = DifficultyAnalyzer.analyze(config=cfg, grid=hard_matched)
    assert a_easy["emptyCellCount"] == a_hard["emptyCellCount"] == 50
    assert a_easy["usedBacktracking"] is False
    assert a_hard["usedBacktracking"] is True
    assert a_easy["difficulty"] != a_hard["difficulty"]
    assert a_hard["difficulty"] == "expert"


def test_creator_api_and_level_crud_json_canonical_null(tmp_path, monkeypatch):
    monkeypatch.setenv("SUDOKU_DATA_DIR", str(tmp_path))
    app = create_app()
    client = TestClient(app)

    # 1. UI HTML check
    html = client.get("/").text
    assert 'id="view-creator"' in html
    assert 'data-size="4"' in html
    assert 'data-size="9"' in html
    assert 'data-size="16"' in html
    assert 'id="creator-gen-puzzle-btn"' in html

    # 2. Seeded defaults contain 4x4, 9x9, 16x16
    r_list = client.get("/api/levels")
    assert r_list.status_code == 200
    sizes = {lvl["size"] for lvl in r_list.json()["levels"]}
    assert {4, 9, 16}.issubset(sizes)

    # 3. Generate puzzle 4×4 -> Validate -> Save -> Copy -> Export JSON (canonical null) -> Import
    r_gen = client.post(
        "/api/creator/generate-puzzle",
        json={"size": 4, "difficulty": "medium", "seed": 42},
    )
    assert r_gen.status_code == 200
    gen = r_gen.json()

    r_check = client.post(
        "/api/creator/validate-and-analyze",
        json={"size": 4, "grid": gen["puzzle"]},
    )
    assert r_check.status_code == 200
    assert r_check.json()["valid"] is True
    assert r_check.json()["hasUniqueSolution"] is True

    r_save = client.post(
        "/api/levels",
        json={
            "id": "custom-4x4-test",
            "name": "Custom 4x4",
            "size": 4,
            "boxRows": 2,
            "boxColumns": 2,
            "symbols": ["1", "2", "3", "4"],
            "puzzle": gen["puzzle"],
            "solution": gen["solution"],
        },
    )
    assert r_save.status_code == 201
    saved = r_save.json()["level"]
    # Verify canonical None/null empty representation in exported JSON
    flat_vals = [v for row in saved["puzzle"] for v in row]
    assert None in flat_vals
    assert 0 not in flat_vals and "" not in flat_vals

    r_copy = client.post("/api/levels/custom-4x4-test/copy", json={})
    assert r_copy.status_code == 201
    copy_id = r_copy.json()["level"]["id"]

    # Export all -> raw JSON import with overwrite
    r_exp = client.get("/api/levels/export-all")
    assert r_exp.status_code == 200
    exported = json.loads(r_exp.text)
    assert any(item["id"] == "custom-4x4-test" for item in exported)

    r_del = client.delete(f"/api/levels/{copy_id}")
    assert r_del.status_code == 200
