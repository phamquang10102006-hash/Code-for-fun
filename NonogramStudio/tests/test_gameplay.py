"""Phase 6 tests for GameManager (Puzzle vs Answer Validation, Scoring, Multi-Solution Win, API)."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.engine import CellState, GameManager, ScoringConfig
from app.main import app


def test_puzzle_validation_accepts_multiple_valid_solutions_without_forcing_original():
    # 2x2 puzzle with rows=[[1],[1]], columns=[[1],[1]] has two solutions:
    # A: [[1,0],[0,1]]  and  B: [[0,1],[1,0]].
    # Creator saved A as original_answer, but player solves using B!
    gm = GameManager(
        width=2,
        height=2,
        rows=[[1], [1]],
        columns=[[1], [1]],
        original_answer=[[1, 0], [0, 1]],
        validation_mode="puzzle",
        check_errors_immediately=True,
    )
    # Player marks (0, 1)=FILLED -> valid under Puzzle Validation (not in original answer A, but still valid under B!)
    s1 = gm.apply_move(0, 1, CellState.FILLED)
    assert s1["has_active_contradiction"] is False
    assert s1["error_count"] == 0

    # Complete solution B by marking (1, 0)=FILLED
    s2 = gm.apply_move(1, 0, CellState.FILLED)
    assert s2["completed"] is True
    assert s2["error_count"] == 0
    assert s2["score_breakdown"]["total"] == 140  # 100 base + 20 no-hint + 20 no-error


def test_answer_validation_flags_diff_from_original_answer_when_explicitly_selected():
    gm = GameManager(
        width=2,
        height=2,
        rows=[[1], [1]],
        columns=[[1], [1]],
        original_answer=[[1, 0], [0, 1]],
        validation_mode="answer",
        check_errors_immediately=True,
    )
    s1 = gm.apply_move(0, 1, CellState.FILLED)
    assert s1["has_active_contradiction"] is True
    assert s1["error_count"] == 1


def test_no_duplicate_penalty_and_toggle_without_error():
    # Unique 3x1: row=[[2]], cols=[[1],[1],[]] -> (0, 2) must be EMPTY!
    gm = GameManager(
        width=3,
        height=1,
        rows=[[2]],
        columns=[[1], [1], []],
        validation_mode="puzzle",
        check_errors_immediately=True,
    )
    # Toggling valid cell (0,0) FILLED -> UNKNOWN -> FILLED does not trigger error
    gm.apply_move(0, 0, CellState.FILLED)
    gm.apply_move(0, 0, CellState.UNKNOWN)
    s_clean = gm.apply_move(0, 0, CellState.FILLED)
    assert s_clean["error_count"] == 0

    # Painting (0, 2) FILLED violates col 3=[] -> error_count = 1
    s_err1 = gm.apply_move(0, 2, CellState.FILLED)
    assert s_err1["has_active_contradiction"] is True
    assert s_err1["error_count"] == 1

    # Unrelated valid move at (0, 1)=FILLED while (0, 2) already broken MUST NOT add another error penalty
    s_err_unrelated = gm.apply_move(0, 1, CellState.FILLED)
    assert s_err_unrelated["error_count"] == 1


def test_gameplay_api_and_ui_elements():
    client = TestClient(app)
    html = client.get("/").text
    assert 'id="view-play"' in html
    assert 'id="play-validation-mode"' in html
    assert 'id="play-check-immediate"' in html
    assert 'id="play-board-frame"' in html
    assert 'id="play-next-level-btn"' in html
    assert 'id="play-complete-actions"' in html
    assert 'id="play-banner-next-btn"' in html
    assert 'id="creator-hidden-clues-toggle"' in html
    assert 'id="solver-hidden-clues-toggle"' in html
    assert 'id="play-hidden-clues-toggle"' in html

    # Evaluate stroke via API on heart-5x5
    r_eval = client.post(
        "/api/play/evaluate",
        json={
            "level_id": "heart-5x5",
            "moves": [
                {"r": 1, "c": 0, "state": "FILLED"},
                {"r": 1, "c": 1, "state": "FILLED"},
                {"r": 1, "c": 2, "state": "FILLED"},
                {"r": 1, "c": 3, "state": "FILLED"},
                {"r": 1, "c": 4, "state": "FILLED"},
            ],
            "validation_mode": "puzzle",
            "check_errors_immediately": True,
        },
    )
    assert r_eval.status_code == 200
    data = r_eval.json()
    assert data["determined_cells"] == 5
    assert data["rows_satisfied"][1] is True
    assert data["has_active_contradiction"] is False
    assert data["completed"] is False


def test_hidden_clues_reveal_after_three_marked_cells_in_engine_and_api(tmp_path, monkeypatch):
    from NonogramStudio.app.engine import BoardManager, ClueGenerator

    monkeypatch.setenv("NONOGRAM_LEVELS_DIR", str(tmp_path))

    # 1. Engine check: hidden row 0 reveals only when >= 3 cells (FILLED or EMPTY) are marked
    board = BoardManager(width=5, height=5)
    s0 = ClueGenerator.evaluate_hidden_clues(
        board, enabled=True, threshold=3, hidden_rows=[0], hidden_columns=[2]
    )
    assert s0["rows_revealed"][0] is False
    assert s0["rows_revealed"][1] is True
    assert s0["columns_revealed"][2] is False

    board.SetCellState(0, 0, CellState.FILLED)
    board.SetCellState(0, 1, CellState.EMPTY)
    s2 = ClueGenerator.evaluate_hidden_clues(
        board, enabled=True, threshold=3, hidden_rows=[0], hidden_columns=[2]
    )
    assert s2["row_marked_counts"][0] == 2
    assert s2["rows_revealed"][0] is False

    # 3rd mark on row 0 (also the 1st mark on col 2) unlocks row 0, col 2 remains hidden
    board.SetCellState(0, 2, CellState.FILLED)
    s3 = ClueGenerator.evaluate_hidden_clues(
        board, enabled=True, threshold=3, hidden_rows=[0], hidden_columns=[2]
    )
    assert s3["row_marked_counts"][0] == 3
    assert s3["rows_revealed"][0] is True
    assert s3["column_marked_counts"][2] == 1
    assert s3["columns_revealed"][2] is False

    # 2. Persistence & Play API check
    client = TestClient(app)
    r_create = client.post(
        "/api/levels",
        json={
            "id": "hidden-heart",
            "name": "Hidden Heart",
            "width": 5,
            "height": 5,
            "rows": [[1, 1], [5], [5], [3], [1]],
            "columns": [[2], [4], [4], [4], [2]],
            "hidden_clues_enabled": True,
            "hidden_reveal_threshold": 3,
            "hidden_rows": [0, 1],
            "hidden_columns": [2],
        },
    )
    assert r_create.status_code == 201
    created = r_create.json()["level"]
    assert created["hidden_clues_enabled"] is True
    assert created["hidden_rows"] == [0, 1]
    assert created["hidden_columns"] == [2]

    # Mark 2 cells on row 0 -> still hidden; 3rd cell -> revealed!
    r_two = client.post(
        "/api/play/evaluate",
        json={
            "level_id": "hidden-heart",
            "moves": [
                {"r": 0, "c": 0, "state": "EMPTY"},
                {"r": 0, "c": 1, "state": "FILLED"},
            ],
        },
    )
    assert r_two.status_code == 200
    assert r_two.json()["hidden_clues"]["rows_revealed"][0] is False

    r_three = client.post(
        "/api/play/evaluate",
        json={
            "level_id": "hidden-heart",
            "board": r_two.json()["board"],
            "moves": [{"r": 0, "c": 2, "state": "EMPTY"}],
        },
    )
    assert r_three.status_code == 200
    hc3 = r_three.json()["hidden_clues"]
    assert hc3["rows_revealed"][0] is True
    assert hc3["rows_revealed"][1] is False
    assert hc3["columns_revealed"][2] is False
