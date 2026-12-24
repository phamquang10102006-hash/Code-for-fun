"""Phase 7 & 8 Tests: HintManager, SolutionPlayer, ScoreManager profiles, Progress & History Persistence."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.engine import (
    BoardConfig,
    HintManager,
    LevelManager,
    ScoreManager,
    ScoringConfig,
    SolutionPlayer,
    SudokuBoard,
    SudokuGenerator,
    SudokuSolver,
)
from app.main import create_app


@pytest.mark.parametrize("size", [4, 9, 16])
def test_hint_manager_logical_deductions_and_contradiction_guard(size: int):
    cfg = BoardConfig.for_size(size)
    gen = SudokuGenerator.generate_puzzle(config=cfg, difficulty="easy", seed=88 + size)
    puzzle = gen["puzzle"]
    solution = gen["solution"]

    # 1. Valid partial board produces a deterministic logical hint (or valid hint) matching solution
    h1 = HintManager.get_hint(config=cfg, player_grid=puzzle, hints_used=0, errors=0)
    assert h1["hintFound"] is True
    assert h1["hintsUsed"] == 1
    assert h1["scoreBreakdown"]["hintPenalty"] == 5
    if not h1["isGuess"]:
        assert h1["status"] in ("LOGICAL_HINT", "CANDIDATE_REDUCTION_HINT")
    if h1["value"] is not None:
        assert h1["value"] == solution[h1["r"]][h1["c"]]

    # 2. Board with a rule duplicate conflict refuses hint & does NOT increment hint penalty
    bad = [list(row) for row in puzzle]
    er, ec = next((r, c) for r in range(size) for c in range(size) if bad[r][c] is None)
    # Place a value already present in row `er`
    existing_in_row = next(v for v in bad[er] if v is not None)
    bad[er][ec] = existing_in_row
    h_err = HintManager.get_hint(config=cfg, player_grid=bad, hints_used=1, errors=1)
    assert h_err["hintFound"] is False
    assert h_err["status"] == "CONTRADICTION"
    assert h_err["hintsUsed"] == 1  # No extra penalty!


def test_hint_manager_distinguishes_backtracking_guess_and_refuses_empty_board_fabrication():
    cfg4 = BoardConfig.for_size(4)
    # Empty 4×4 board has many valid completions -> must NOT fabricate a random symbol as certain!
    empty_4 = [[None] * 4 for _ in range(4)]
    h_emp = HintManager.get_hint(config=cfg4, player_grid=empty_4)
    assert h_emp["hintFound"] is False
    assert h_emp["status"] == "INSUFFICIENT_INFO"

    # Hard 9×9 requiring Backtracking -> returns BACKTRACKING_HINT explicitly marked isGuess=True
    cfg9 = BoardConfig.for_size(9)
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
    h_bt = HintManager.get_hint(config=cfg9, player_grid=hard_bt)
    assert h_bt["hintFound"] is True
    assert h_bt["isGuess"] is True
    assert h_bt["status"] == "BACKTRACKING_HINT"


def test_solution_player_navigation_candidate_diffs_and_no_fake_history():
    cfg = BoardConfig.for_size(4)
    gen = SudokuGenerator.generate_puzzle(config=cfg, difficulty="easy", seed=12)
    board = SudokuBoard(config=cfg, grid=gen["puzzle"], mark_initial_as_given=True)
    res = SudokuSolver.solve(board=board, record_steps=True)
    assert res.status == "UNIQUE_SOLUTION"

    player = SolutionPlayer.from_solver_result(board, res)
    assert player.total_steps == len(res.steps)
    s0 = player.get_state()
    assert s0["hasHistory"] is True
    assert s0["currentStepIndex"] == 0

    s1 = player.next_step()
    assert s1["currentStepIndex"] == 1
    assert s1["technique"] in SudokuSolver.TECHNIQUE_ORDER
    assert s1["explanation"]

    s_back = player.previous_step()
    assert s_back["currentStepIndex"] == 0
    s_end = player.jump_to(player.total_steps)
    assert s_end["board"] == res.solutions[0]

    # Empty history never invents fake explanations
    empty_player = SolutionPlayer(initial_grid=gen["puzzle"], steps=[], config=cfg)
    st_empty = empty_player.get_state()
    assert st_empty["hasHistory"] is False
    assert "Không có lịch sử" in st_empty["explanation"]


def test_score_manager_profiles_and_no_score_mode():
    sm_default = ScoreManager()
    assert sm_default.calculate_score(completed=True, hints_used=0, errors=0)["total"] == 140
    assert sm_default.calculate_score(completed=True, hints_used=100, errors=100)["total"] == 0  # non-negative clamp

    sm_16_exp = ScoreManager(ScoringConfig.for_profile(size=16, difficulty="expert"))
    assert sm_16_exp.config.base == 300

    sm_off = ScoreManager(ScoringConfig(enabled=False))
    assert sm_off.calculate_score(completed=True, hints_used=0, errors=0)["total"] == 0


def test_isolated_progress_persistence_incompatibility_and_history_api(tmp_path, monkeypatch):
    monkeypatch.setenv("SUDOKU_DATA_DIR", str(tmp_path))
    app = create_app()
    client = TestClient(app)

    html = client.get("/").text
    assert 'id="sp-play-btn"' in html
    assert 'id="sp-candidate-changes"' in html
    assert 'id="play-hint-btn"' in html
    assert 'id="play-save-progress-btn"' in html
    assert 'id="play-history-list"' in html

    lvl = client.get("/api/levels/starter-4x4").json()["level"]
    orig_puzzle = [list(r) for r in lvl["puzzle"]]
    er, ec = next((r, c) for r in range(4) for c in range(4) if orig_puzzle[r][c] is None)

    player_grid = [list(r) for r in orig_puzzle]
    player_grid[er][ec] = "2"

    # Save progress without modifying level file
    r_save = client.post(
        "/api/levels/starter-4x4/progress",
        json={
            "playerGrid": player_grid,
            "elapsedSeconds": 18,
            "hintsUsed": 1,
            "errors": 0,
            "completed": False,
            "score": 0,
        },
    )
    assert r_save.status_code == 200
    assert r_save.json()["progress"]["compatible"] is True

    # Confirm original level puzzle was NOT mutated
    lvl_after = client.get("/api/levels/starter-4x4").json()["level"]
    assert lvl_after["puzzle"][er][ec] is None

    # Test Hint API
    r_hint = client.post(
        "/api/play/hint",
        json={"size": 4, "playerGrid": orig_puzzle, "hintsUsed": 0, "errors": 0},
    )
    assert r_hint.status_code == 200
    assert r_hint.json()["hintFound"] is True

    # If the creator modifies the level puzzle, saved progress MUST flag compatible=False!
    modified_puzzle = [list(r) for r in orig_puzzle]
    modified_puzzle[er][ec] = lvl_after["solution"][er][ec]
    r_upd = client.put(
        "/api/levels/starter-4x4",
        json={
            "id": "starter-4x4",
            "name": lvl_after["name"],
            "size": 4,
            "boxRows": 2,
            "boxColumns": 2,
            "symbols": ["1", "2", "3", "4"],
            "puzzle": modified_puzzle,
            "solution": lvl_after["solution"],
        },
    )
    assert r_upd.status_code == 200
    r_prog_stale = client.get("/api/levels/starter-4x4/progress")
    assert r_prog_stale.status_code == 200
    assert r_prog_stale.json()["progress"]["compatible"] is False

    # Record & fetch play history
    r_hist_post = client.post(
        "/api/history",
        json={
            "levelId": "starter-4x4",
            "levelName": "Starter 4×4",
            "size": 4,
            "difficulty": "easy",
            "elapsedSeconds": 25,
            "hintsUsed": 0,
            "errors": 0,
            "score": 140,
        },
    )
    assert r_hist_post.status_code == 201
    r_hist = client.get("/api/history")
    assert r_hist.status_code == 200
    assert len(r_hist.json()["history"]) == 1
