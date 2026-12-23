"""Phase 7 tests for HintManager (logical soundness) and SolutionPlayer."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.engine import (
    BoardManager,
    CellState,
    HintManager,
    PuzzleSolver,
    SolutionPlayer,
)
from app.main import app


def test_hint_manager_logic_reasoning_and_no_random_guesses():
    # 5x5 where row 1 has [5] -> deterministic FULL_LINE
    board = BoardManager(width=5, height=5)
    hint_line = HintManager.get_hint(
        width=5,
        height=5,
        rows=[[1, 1], [5], [5], [3], [1]],
        columns=[[2], [4], [4], [4], [2]],
        board=board,
        hint_mode="line",
    )
    assert hint_line["status"] == "HINT_FOUND"
    assert hint_line["hint_found"] is True
    assert hint_line["technique"] == "FULL_LINE"
    assert len(hint_line["affectedCells"]) == 5
    assert hint_line["hints_used"] == 1
    assert "gợi ý [5]" in hint_line["explanation"].lower()

    # Guaranteed EMPTY cell on a board with an empty clue []
    b_empty = BoardManager(width=3, height=2)
    hint_e = HintManager.get_hint(
        width=3,
        height=2,
        rows=[[], [3]],
        columns=[[1], [1], [1]],
        board=b_empty,
        hint_mode="empty",
    )
    assert hint_e["status"] == "HINT_FOUND"
    assert hint_e["suggestedState"] == CellState.EMPTY.value

    # Ambiguous 2x2 puzzle with 2 valid solutions: NO cell can be proven certain -> MUST NOT guess randomly!
    b_amb = BoardManager(width=2, height=2)
    hint_amb = HintManager.get_hint(
        width=2,
        height=2,
        rows=[[1], [1]],
        columns=[[1], [1]],
        board=b_amb,
        hint_mode="auto",
    )
    assert hint_amb["status"] == "NO_CERTAIN_HINT"
    assert hint_amb["hint_found"] is False
    assert hint_amb["affectedCells"] == []
    assert hint_amb["hints_used"] == 0


def test_hint_manager_rejects_contradiction_without_penalty():
    # Row 0=[] cannot have FILLED at (0,0)
    b = BoardManager(width=2, height=2)
    b.SetCellState(0, 0, CellState.FILLED)
    hint = HintManager.get_hint(
        width=2,
        height=2,
        rows=[[], [2]],
        columns=[[1], [1]],
        board=b,
        hint_mode="auto",
        hints_used=0,
    )
    assert hint["status"] == "CONTRADICTION"
    assert hint["hint_found"] is False
    assert hint["hints_used"] == 0


def test_solution_player_replay_and_no_fake_explanations():
    # No steps (unsolvable) -> never fabricates explanations
    no_sol = PuzzleSolver.solve(width=3, height=3, rows=[[3], [], [1]], columns=[[1], [1], [2]])
    empty_player = SolutionPlayer.from_solver_result(3, 3, no_sol)
    assert empty_player.get_state()["has_history"] is False
    assert empty_player.total_steps == 0

    # Unique 5x5 Heart
    solved = PuzzleSolver.solve(
        width=5,
        height=5,
        rows=[[1, 1], [5], [5], [3], [1]],
        columns=[[2], [4], [4], [4], [2]],
        record_steps=True,
    )
    player = SolutionPlayer.from_solver_result(5, 5, solved)
    assert player.total_steps > 0
    s0 = player.get_state()
    assert s0["step_index"] == 0
    assert s0["is_start"] is True

    s1 = player.next_step()
    assert s1["step_index"] == 1
    assert s1["current_step"]["technique"] in ("FULL_LINE", "OVERLAP", "CROSS_REFERENCE", "BACKTRACKING_GUESS")

    s_prev = player.prev_step()
    assert s_prev["step_index"] == 0

    s_end = player.jump_to(player.total_steps)
    assert s_end["is_end"] is True

    s_reset = player.reset()
    assert s_reset["step_index"] == 0


def test_api_play_hint_and_phase7_ui_controls():
    client = TestClient(app)
    html = client.get("/").text
    assert 'id="play-hint-filled-btn"' in html
    assert 'id="play-hint-empty-btn"' in html
    assert 'id="play-hint-line-btn"' in html
    assert 'id="sp-reset-btn"' in html
    assert 'id="sp-play-btn"' in html
    assert 'id="sp-timeline"' in html

    r_hint = client.post(
        "/api/play/hint",
        json={
            "width": 5,
            "height": 5,
            "rows": [[1, 1], [5], [5], [3], [1]],
            "columns": [[2], [4], [4], [4], [2]],
            "board": [["UNKNOWN"] * 5 for _ in range(5)],
            "hint_mode": "filled",
            "hints_used": 0,
            "error_count": 0,
        },
    )
    assert r_hint.status_code == 200
    data = r_hint.json()
    assert data["status"] == "HINT_FOUND"
    assert data["suggestedState"] == "FILLED"
    assert data["hints_used"] == 1
