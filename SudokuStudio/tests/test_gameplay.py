"""Phase 6 Tests: Sudoku Gameplay (4×4, 9×9, 16×16, Candidate Notes, Always-on Dual Error Checking, Completion)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.engine import (
    BoardConfig,
    GameManager,
    InvalidGivenError,
    SudokuGenerator,
    SudokuSolver,
)
from app.main import create_app


@pytest.mark.parametrize("size", [4, 9, 16])
def test_gameplay_unique_solution_error_checking_notes_and_completion(size: int):
    cfg = BoardConfig.for_size(size)
    gen = SudokuGenerator.generate_puzzle(config=cfg, difficulty="easy", seed=30 + size)
    puzzle = gen["puzzle"]
    solution = gen["solution"]

    gm = GameManager(
        config=cfg,
        puzzle=puzzle,
        solution=solution,
        has_unique_solution=True,
    )
    init_state = gm.get_state()
    assert init_state["valid"] is True
    assert init_state["errorCells"] == []  # Empty cells never marked as errors

    # Pick a given cell & verify it cannot be modified
    given_pos = next((r, c) for r in range(size) for c in range(size) if puzzle[r][c] is not None)
    with pytest.raises(InvalidGivenError):
        gm.apply_move(given_pos[0], given_pos[1], cfg.symbols[0])

    # Pick an empty cell and toggle Candidate Notes (never triggers error or counts as filled)
    empty_pos = next((r, c) for r in range(size) for c in range(size) if puzzle[r][c] is None)
    wrong_sym = next(s for s in cfg.symbols if s != solution[empty_pos[0]][empty_pos[1]])
    note_state = gm.apply_move(empty_pos[0], empty_pos[1], wrong_sym, is_note=True)
    assert note_state["playerGrid"][empty_pos[0]][empty_pos[1]] is None
    assert wrong_sym in note_state["notes"][empty_pos[0]][empty_pos[1]]
    assert note_state["valid"] is True
    assert note_state["errors"] == 0

    # Entering a wrong symbol triggers always-on answer/rule error checking immediately
    err_state = gm.apply_move(empty_pos[0], empty_pos[1], wrong_sym, is_note=False)
    assert err_state["valid"] is False
    assert [empty_pos[0], empty_pos[1]] in err_state["errorCells"]
    assert err_state["errors"] == 1

    # Clearing back to None removes active cell error cleanly
    clr_state = gm.apply_move(empty_pos[0], empty_pos[1], None)
    assert clr_state["valid"] is True
    assert clr_state["errorCells"] == []

    # Fill all empty cells with the exact solution -> completes & scores cleanly
    final_state = clr_state
    for r in range(size):
        for c in range(size):
            if puzzle[r][c] is None:
                final_state = gm.apply_move(r, c, solution[r][c])
    assert final_state["completed"] is True
    assert final_state["valid"] is True
    assert final_state["scoreBreakdown"]["total"] == 118  # 100 base + 20 no-hint + 0 no-err - 2*1 error


def test_gameplay_multiple_solutions_accepts_any_valid_solution_without_false_errors():
    cfg = BoardConfig.for_size(4)
    # 4×4 empty except row 0 = ["1", "2", None, None] -> multiple valid completions!
    puzzle = [
        ["1", "2", None, None],
        [None, None, None, None],
        [None, None, None, None],
        [None, None, None, None],
    ]
    sols = SudokuSolver.solve(config=cfg, grid=puzzle, max_solutions=2, record_steps=False).solutions
    assert len(sols) == 2
    assert sols[0] != sols[1]

    # Playing according to solution #2 (while sol #1 was stored as reference) MUST NOT raise answer errors!
    gm = GameManager(
        config=cfg,
        puzzle=puzzle,
        solution=sols[0],
        has_unique_solution=False,
    )
    assert gm.get_state()["validationMode"] == "puzzle_csp"
    state = gm.get_state()
    for r in range(4):
        for c in range(4):
            if puzzle[r][c] is None:
                state = gm.apply_move(r, c, sols[1][r][c])
                assert state["valid"] is True
    assert state["completed"] is True
    assert state["errors"] == 0


def test_play_api_and_ui_elements(tmp_path, monkeypatch):
    monkeypatch.setenv("SUDOKU_DATA_DIR", str(tmp_path))
    app = create_app()
    client = TestClient(app)

    html = client.get("/").text
    assert 'id="view-play"' in html
    assert 'id="play-note-mode-toggle"' in html
    assert 'id="play-show-candidates-toggle"' in html
    assert 'id="play-next-level-btn"' in html
    assert 'id="play-grid-wrap"' in html

    # Evaluate note move on starter-4x4 via API
    lvl = client.get("/api/levels/starter-4x4").json()["level"]
    er, ec = next((r, c) for r in range(4) for c in range(4) if lvl["puzzle"][r][c] is None)
    r_note = client.post(
        "/api/play/evaluate",
        json={"level_id": "starter-4x4", "move": {"r": er, "c": ec, "value": "2", "is_note": True}},
    )
    assert r_note.status_code == 200
    assert r_note.json()["playerGrid"][er][ec] is None
    assert "2" in r_note.json()["notes"][er][ec]
