"""Phase 2 Unit Tests for Minesweeper Core Game Engine."""

from __future__ import annotations

import pytest

from app.engine import (
    BoardModel,
    BoardValidationError,
    DifficultyPreset,
    FirstClickMode,
    GameStatus,
    InvalidMoveError,
    MarkState,
    MinesweeperEngine,
)


def test_standard_difficulties_and_invalid_board_validation():
    b_beg = MinesweeperEngine(difficulty="beginner")
    assert (b_beg.width, b_beg.height, b_beg.mine_count) == (9, 9, 10)

    b_int = MinesweeperEngine(difficulty=DifficultyPreset.INTERMEDIATE)
    assert (b_int.width, b_int.height, b_int.mine_count) == (16, 16, 40)

    b_exp = MinesweeperEngine(difficulty="expert")
    assert (b_exp.width, b_exp.height, b_exp.mine_count) == (30, 16, 99)

    b_cust = MinesweeperEngine(difficulty="custom", width=12, height=8, mine_count=15)
    assert (b_cust.width, b_cust.height, b_cust.mine_count) == (12, 8, 15)

    with pytest.raises(BoardValidationError):
        BoardModel(0, 5, 1)
    with pytest.raises(BoardValidationError):
        BoardModel(5, -1, 1)
    with pytest.raises(BoardValidationError):
        BoardModel(4, 4, 17)  # exceeds total cells
    with pytest.raises(BoardValidationError):
        BoardModel(4, 4, 16)  # no safe cell for first click
    with pytest.raises(BoardValidationError):
        BoardModel(4, 4, 2, mine_positions=[(0, 0), (0, 0)])  # duplicate mine in same cell
    with pytest.raises(BoardValidationError):
        BoardModel(4, 4, 2, mine_positions=[(0, 0), (1, 1), (2, 2)])  # count mismatch


def test_neighbor_calculation_and_zero_mines_flood_fill_win():
    # Zero mines -> first click flood-fills entire board and wins immediately
    zero_eng = MinesweeperEngine(difficulty="custom", width=5, height=4, mine_count=0, seed=1)
    st = zero_eng.reveal_cell(2, 2)
    assert st["gameStatus"] == GameStatus.WON.value
    assert len(st["revealedCells"]) == 20
    assert st["remainingMineCounter"] == 0
    assert "minePositions" in st  # exposed only after game ends

    # Exact neighbor counts with deterministic mines
    bm = BoardModel(4, 4, 2, mine_positions=[(0, 0), (1, 2)])
    assert bm.get_adjacent_mine_count(0, 1) == 2  # adjacent to both (0,0) and (1,2)
    assert bm.get_adjacent_mine_count(1, 0) == 1
    assert bm.get_adjacent_mine_count(3, 3) == 0


def test_first_click_safety_safe_zero_region_and_dense_fallback():
    # Default SAFE_ZERO_REGION guarantees clicked cell == 0 and expands flood fill
    for seed in range(5):
        eng = MinesweeperEngine(difficulty="beginner", seed=seed)
        assert eng.get_state()["firstClick"] is True
        assert "minePositions" not in eng.get_state()  # must stay hidden during READY

        st = eng.reveal_cell(4, 4)
        assert st["gameStatus"] in (GameStatus.PLAYING.value, GameStatus.WON.value)
        assert st["firstClick"] is False
        assert st["adjacentMineCounts"][4][4] == 0
        assert len(st["revealedCells"]) >= 9
        if st["gameStatus"] == GameStatus.PLAYING.value:
            assert "minePositions" not in st  # still hidden while PLAYING!

    # Dense 3×3 board with 7 mines cannot clear full 3×3 region, falls back safely to SAFE_CELL
    dense = MinesweeperEngine(
        difficulty="custom",
        width=3,
        height=3,
        mine_count=7,
        first_click_mode=FirstClickMode.SAFE_ZERO_REGION,
        seed=99,
    )
    st_dense = dense.reveal_cell(1, 1)
    assert st_dense["gameStatus"] == GameStatus.PLAYING.value
    assert st_dense["effectiveFirstClickMode"] == FirstClickMode.SAFE_CELL.value
    assert [1, 1] in st_dense["revealedCells"]


def test_flood_fill_stops_at_flagged_and_protects_revealed_and_flagged_cells():
    # 4×4 board with 1 mine at (3, 3); mark (0, 2) with a Flag before clicking (0, 0)
    eng = MinesweeperEngine(
        difficulty="custom",
        width=4,
        height=4,
        mine_count=1,
        mine_positions=[(3, 3)],
    )
    eng.toggle_flag(0, 2)
    with pytest.raises(InvalidMoveError):
        eng.reveal_cell(0, 2)  # cannot reveal a flagged cell!

    st = eng.reveal_cell(0, 0)
    assert st["gameStatus"] == GameStatus.PLAYING.value
    assert [0, 2] not in st["revealedCells"]  # flagged cell skipped by flood fill

    # Cannot flag or question an already revealed cell
    with pytest.raises(InvalidMoveError):
        eng.toggle_flag(0, 0)
    with pytest.raises(InvalidMoveError):
        eng.cycle_mark(0, 0)
    # Cannot reveal an already revealed cell
    with pytest.raises(InvalidMoveError):
        eng.reveal_cell(0, 0)

    # Unflagging (0, 2) and revealing it wins even with flagCount == 0 (!= mineCount)
    eng.toggle_flag(0, 2)
    st_win = eng.reveal_cell(0, 2)
    assert st_win["gameStatus"] == GameStatus.WON.value
    assert st_win["flagCount"] == 0
    assert len(st_win["revealedCells"]) == 15


def test_question_mark_mode_cycle_and_mine_counter_invariance():
    # 1. Default (`question_mark_enabled=False`): Unmarked <-> Flagged
    eng = MinesweeperEngine(difficulty="beginner", question_mark_enabled=False, seed=3)
    s1 = eng.cycle_mark(0, 0)
    assert eng.get_cell_mark(0, 0) == MarkState.FLAGGED
    assert s1["remainingMineCounter"] == 9
    assert s1["questionCells"] == []

    s2 = eng.cycle_mark(0, 0)
    assert eng.get_cell_mark(0, 0) == MarkState.UNMARKED
    assert s2["remainingMineCounter"] == 10

    with pytest.raises(InvalidMoveError):
        eng.set_mark(0, 0, MarkState.QUESTION)  # rejected while disabled

    # 2. Enabled (`question_mark_enabled=True`): Unmarked -> Flagged -> Question -> Unmarked
    eng.set_question_mark_enabled(True)
    eng.cycle_mark(0, 0)
    assert eng.get_cell_mark(0, 0) == MarkState.FLAGGED
    assert eng.remaining_mine_counter == 9

    s_q = eng.cycle_mark(0, 0)
    assert eng.get_cell_mark(0, 0) == MarkState.QUESTION
    assert s_q["questionCells"] == [[0, 0]]
    assert s_q["flaggedCells"] == []
    assert s_q["remainingMineCounter"] == 10  # Question does NOT affect mine counter!

    s_back = eng.cycle_mark(0, 0)
    assert eng.get_cell_mark(0, 0) == MarkState.UNMARKED
    assert s_back["questionCells"] == []
    assert s_back["remainingMineCounter"] == 10


def test_lose_condition_wrong_flags_chording_pause_and_restart():
    eng = MinesweeperEngine(
        difficulty="custom",
        width=4,
        height=4,
        mine_count=2,
        mine_positions=[(0, 3), (3, 3)],
        first_click_mode=FirstClickMode.SAFE_CELL,
    )
    # Safe first click at numbered cell (0, 2) -> reveals only (0, 2)
    st0 = eng.reveal_cell(0, 2)
    assert st0["gameStatus"] == GameStatus.PLAYING.value

    # Pause blocks interactions until resumed
    eng.pause()
    with pytest.raises(InvalidMoveError):
        eng.reveal_cell(1, 0)
    eng.resume()

    # Place one wrong flag at (1, 0) and hit mine at (0, 3) -> LOST
    eng.toggle_flag(1, 0)
    st_lost = eng.reveal_cell(0, 3)
    assert st_lost["gameStatus"] == GameStatus.LOST.value
    assert st_lost["explodedCell"] == [0, 3]
    assert st_lost["wrongFlags"] == [[1, 0]]
    assert st_lost["minePositions"] == [[0, 3], [3, 3]]

    # No further board mutations allowed after LOST
    with pytest.raises(InvalidMoveError):
        eng.reveal_cell(2, 0)
    with pytest.raises(InvalidMoveError):
        eng.toggle_flag(2, 0)

    # Restart resets back to READY cleanly
    st_reset = eng.restart()
    assert st_reset["gameStatus"] == GameStatus.READY.value
    assert st_reset["revealedCells"] == []
    assert st_reset["flaggedCells"] == []
    assert st_reset["firstClick"] is True

    # Verify chording on numbered cell (0, 2) with matching true flag at (0, 3)
    eng.reveal_cell(0, 2)
    eng.toggle_flag(0, 3)  # true flag at (0, 3)
    assert eng.get_revealed_number(0, 2) == 1
    st_chord = eng.chord_cell(0, 2)
    assert st_chord["gameStatus"] in (GameStatus.PLAYING.value, GameStatus.WON.value)
    assert [1, 3] in st_chord["revealedCells"]


def test_no_ground_truth_leak_in_public_state_or_attributes():
    eng = MinesweeperEngine(
        difficulty="custom",
        width=5,
        height=5,
        mine_count=4,
        mine_positions=[(0, 4), (4, 0), (4, 4), (2, 4)],
        first_click_mode=FirstClickMode.SAFE_ZERO_REGION,
    )
    # Public ground-truth attributes or parameters must not exist on engine
    assert not hasattr(eng, "board")
    assert not hasattr(eng, "seed")
    with pytest.raises(TypeError):
        eng.get_state(include_ground_truth=True)  # type: ignore[call-arg]

    # READY: every adjacentMineCounts entry is None; minePositions hidden
    st_ready = eng.get_state()
    assert "minePositions" not in st_ready
    assert all(cell is None for row in st_ready["adjacentMineCounts"] for cell in row)

    # PLAYING: reveal numbered cell (0, 3) (only 1 cell opens) and place wrong flag at (1, 0)
    st_play = eng.reveal_cell(0, 3)
    eng.toggle_flag(1, 0)
    st_play = eng.get_state()
    assert st_play["gameStatus"] == GameStatus.PLAYING.value
    assert "minePositions" not in st_play
    assert st_play["wrongFlags"] == []  # must not reveal whether current flags are right/wrong
    assert st_play["explodedCell"] is None

    revealed_set = {tuple(pos) for pos in st_play["revealedCells"]}
    for r in range(eng.height):
        for c in range(eng.width):
            val = st_play["adjacentMineCounts"][r][c]
            if (r, c) in revealed_set:
                assert isinstance(val, int) and 0 <= val <= 8
                assert eng.get_revealed_number(r, c) == val
            else:
                assert val is None
                assert eng.get_revealed_number(r, c) is None

    # PAUSED: still hidden
    eng.pause()
    st_paused = eng.get_state()
    assert "minePositions" not in st_paused
    assert all(
        st_paused["adjacentMineCounts"][r][c] is None
        for r in range(eng.height)
        for c in range(eng.width)
        if (r, c) not in revealed_set
    )
    eng.resume()

    # LOST: minePositions exposed, wrongFlags reported, exploded mine does not expose -1
    st_lost = eng.reveal_cell(0, 4)
    assert st_lost["gameStatus"] == GameStatus.LOST.value
    assert "minePositions" in st_lost
    assert st_lost["adjacentMineCounts"][0][4] is None
    assert eng.get_revealed_number(0, 4) is None


def test_safe_zero_region_on_random_boards_and_preplaced_distinction():
    # Random boards guarantee full 3x3 safe zero region across corner, edge, and center
    for pos in [(0, 0), (0, 4), (4, 4)]:
        for seed in (0, 7, 42):
            eng = MinesweeperEngine(
                difficulty="beginner",
                first_click_mode=FirstClickMode.SAFE_ZERO_REGION,
                seed=seed,
            )
            st = eng.reveal_cell(*pos)
            assert st["effectiveFirstClickMode"] == FirstClickMode.SAFE_ZERO_REGION.value
            assert st["adjacentMineCounts"][pos[0]][pos[1]] == 0
            revealed = {tuple(p) for p in st["revealedCells"]}
            for dr in (-1, 0, 1):
                for dc in (-1, 0, 1):
                    nr, nc = pos[0] + dr, pos[1] + dc
                    if 0 <= nr < eng.height and 0 <= nc < eng.width:
                        assert (nr, nc) in revealed

    # 2. Fixed Published Level (`allow_first_click_relocation=False` default):
    #    NEVER alters minePositions and NEVER silently downgrades SAFE_ZERO_REGION -> SAFE_CELL.
    fixed = MinesweeperEngine(
        difficulty="custom",
        width=4,
        height=4,
        mine_count=1,
        mine_positions=[(1, 1)],
        first_click_mode=FirstClickMode.SAFE_ZERO_REGION,
        allow_first_click_relocation=False,
    )
    st_num = fixed.reveal_cell(0, 0)
    assert st_num["allowFirstClickRelocation"] is False
    assert st_num["adjacentMineCounts"][0][0] == 1
    assert st_num["effectiveFirstClickMode"] == FirstClickMode.SAFE_ZERO_REGION.value
    st_lost = fixed.reveal_cell(1, 1)
    assert st_lost["minePositions"] == [[1, 1]]

    # 3. Remix / Sandbox (`allow_first_click_relocation=True`):
    #    Relocates conflicting mines in full 3x3 neighborhood around (0, 0), even though (0, 0) was safe.
    remix = MinesweeperEngine(
        difficulty="custom",
        width=4,
        height=4,
        mine_count=1,
        mine_positions=[(1, 1)],
        first_click_mode=FirstClickMode.SAFE_ZERO_REGION,
        allow_first_click_relocation=True,
    )
    st_remix = remix.reveal_cell(0, 0)
    assert st_remix["allowFirstClickRelocation"] is True
    assert st_remix["effectiveFirstClickMode"] == FirstClickMode.SAFE_ZERO_REGION.value
    assert st_remix["adjacentMineCounts"][0][0] == 0
    for nr, nc in [(0, 0), (0, 1), (1, 0), (1, 1)]:
        assert [nr, nc] in st_remix["revealedCells"]
