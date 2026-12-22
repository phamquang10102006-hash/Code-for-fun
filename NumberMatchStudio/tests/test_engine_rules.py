"""Unit tests for Game Engine & Number Match rules (Cases 1-16, 19, 20 + edge cases)."""

from __future__ import annotations

import pytest

from app.engine import (
    AddLimitExceededError,
    BoardManager,
    BoardValidationError,
    ConnectionValidator,
    HintManager,
    NumberAppender,
    PairFinder,
    PairValidator,
    ScoreManager,
    ScoringConfig,
)


def test_01_equal_numbers_valid():
    assert PairValidator.is_valid_pair(1, 1)
    assert PairValidator.is_valid_pair(5, 5)
    assert PairValidator.is_valid_pair(9, 9)


def test_02_sum_to_ten_valid():
    assert PairValidator.is_valid_pair(1, 9)
    assert PairValidator.is_valid_pair(2, 8)
    assert PairValidator.is_valid_pair(3, 7)
    assert PairValidator.is_valid_pair(4, 6)


def test_03_sum_not_ten_and_unequal_invalid():
    assert not PairValidator.is_valid_pair(2, 3)
    assert not PairValidator.is_valid_pair(4, 7)
    assert not PairValidator.is_valid_pair(1, 8)
    assert not PairValidator.is_valid_pair(None, 5)


def test_04_horizontal_match():
    board = BoardManager.from_text("55..\n....")
    dirs = ConnectionValidator.check_connection(board, (0, 0), (0, 1))
    assert "horizontal" in dirs


def test_05_vertical_match():
    board = BoardManager.from_text("3.\n7.")
    dirs = ConnectionValidator.check_connection(board, (0, 0), (1, 0))
    assert "vertical" in dirs


def test_06_diagonal_both_directions():
    board = BoardManager.from_text(
        "2.8\n"
        "...\n"
        "2.8"
    )
    assert "diagonal_lr" in ConnectionValidator.check_connection(board, (0, 0), (2, 2))
    assert "diagonal_rl" in ConnectionValidator.check_connection(board, (0, 2), (2, 0))


def test_07_match_across_empty_cells():
    board = BoardManager.from_text(
        "4..6\n"
        "....\n"
        "4..."
    )
    assert "horizontal" in ConnectionValidator.check_connection(board, (0, 0), (0, 3))
    assert "vertical" in ConnectionValidator.check_connection(board, (0, 0), (2, 0))


def test_08_cannot_match_through_non_empty_cell():
    board = BoardManager.from_text(
        "258\n"
        "4..\n"
        "6.."
    )
    assert ConnectionValidator.check_connection(board, (0, 0), (0, 2)) == []
    # (0,0)=2 and (2,0)=6 wouldn't match anyway, use 5 blocking 4..6 vertically:
    board2 = BoardManager.from_text(
        "4..\n"
        "5..\n"
        "6.."
    )
    assert ConnectionValidator.check_connection(board2, (0, 0), (2, 0)) == []
    board3 = BoardManager.from_text(
        "3..\n"
        ".5.\n"
        "..7"
    )
    assert ConnectionValidator.check_connection(board3, (0, 0), (2, 2)) == []


def test_09_wrap_around_end_of_row_to_next_row_start():
    board = BoardManager.from_text(
        "123\n"
        "789"
    )
    dirs = ConnectionValidator.check_connection(board, (0, 2), (1, 0))
    assert "wrap_around" in dirs

    # Also across trailing empty cells on row 0 and leading empty cells on row 1
    board_gaps = BoardManager.from_text(
        "14.\n"
        ".69"
    )
    dirs_gaps = ConnectionValidator.check_connection(board_gaps, (0, 1), (1, 1))
    assert "wrap_around" in dirs_gaps


def test_10_cannot_select_cleared_cell():
    board = BoardManager.from_text("5.5")
    assert ConnectionValidator.check_connection(board, (0, 0), (0, 1)) == []
    with pytest.raises(BoardValidationError):
        board.remove_pair((0, 0), (0, 1))


def test_11_remove_pair_and_collapse_completely_empty_rows():
    board = BoardManager.from_text(
        "12\n"
        "55\n"
        "98"
    )
    rows_cleared = board.remove_pair((1, 0), (1, 1))
    assert rows_cleared == 1
    assert board.rows == 2
    assert board.to_text() == "12\n98"
    # Now (0,0)=1 and (1,0)=9 become vertically adjacent after empty row collapsed
    assert "vertical" in ConnectionValidator.check_connection(board, (0, 0), (1, 0))


def test_12_13_14_append_numbers_bottom_to_top_left_to_right_example_1423():
    board = BoardManager.from_text(
        "2..3\n"
        "1..4"
    )
    seq = NumberAppender.extract_sequence(board)
    assert seq == [1, 4, 2, 3]

    appended_board, returned_seq, adds_used = NumberAppender.append_numbers(board, 0, 5)
    assert returned_seq == [1, 4, 2, 3]
    assert adds_used == 1
    assert appended_board.to_text() == (
        "1423\n"
        "2..3\n"
        "1..4"
    )


def test_append_bottom_to_top_continues_onto_top_row_example_6123():
    board = BoardManager.from_text(
        "123.\n"
        "5..6"
    )
    appended_board, returned_seq, _ = NumberAppender.append_numbers(board, 0, 3)
    assert returned_seq == [5, 6, 1, 2, 3]
    assert appended_board.to_text() == (
        "6123\n"
        "1235\n"
        "5..6"
    )


def test_append_selectable_rules_top_to_bottom_downward_and_new_row():
    board = BoardManager.from_text(
        "2.3.\n"
        "14.."
    )
    # top_to_bottom + after_last_number (downward after last cell on bottom row)
    b_top, seq_top, _ = NumberAppender.append_numbers(
        board, 0, 3, append_order="top_to_bottom", append_placement="after_last_number"
    )
    assert seq_top == [2, 3, 1, 4]
    assert b_top.to_text() == (
        "2.3.\n"
        "1423\n"
        "14.."
    )

    # bottom_to_top + new_row (stacks new row strictly above top row without filling top trailing dots)
    b_top_new_row, seq_bottom, _ = NumberAppender.append_numbers(
        BoardManager.from_text("123.\n5..6"),
        0,
        3,
        append_order="bottom_to_top",
        append_placement="new_row",
    )
    assert seq_bottom == [5, 6, 1, 2, 3]
    assert b_top_new_row.to_text() == (
        "3...\n"
        "5612\n"
        "123.\n"
        "5..6"
    )

    # bottom_to_top_downward + after_last_number
    b_down, _, _ = NumberAppender.append_numbers(
        board, 0, 3, append_order="bottom_to_top_downward", append_placement="after_last_number"
    )
    assert b_down.to_text() == (
        "2.3.\n"
        "1414\n"
        "23.."
    )


def test_used_cells_retain_footprint_and_are_never_overwritten_until_row_collapses():
    # Row 0: 1 2 3 4, Row 1: 5 6 7 8
    board = BoardManager.from_text(
        "1234\n"
        "5678"
    )
    # Match (0,3)=4 with (1,1)=6 -> (0,3) becomes USED, (1,1) becomes USED
    board.remove_pair((0, 3), (1, 1))
    assert board.to_text() == "123.\n5.78"
    assert board.is_used(0, 3) is True
    assert board.is_used(1, 1) is True

    # Upward bottom_to_top add MUST NOT overwrite USED cell (0,3); new rows go above Row 0!
    up_board, seq_up, _ = NumberAppender.append_numbers(
        board, 0, 3, append_order="bottom_to_top", append_placement="after_last_number"
    )
    assert seq_up == [5, 7, 8, 1, 2, 3]
    assert up_board.to_text() == (
        "23..\n"
        "5781\n"
        "123.\n"
        "5.78"
    )
    # Old (0,3) -> now at (2,3) — still retains its USED trace!
    assert up_board.is_used(2, 3) is True

    # Downward top_to_bottom add MUST NOT overwrite USED cell (1,3) either!
    board_down = BoardManager.from_text("1234\n5678")
    board_down.remove_pair((0, 1), (1, 3))  # 2 and 8 -> (1,3) is USED
    down_board, _, _ = NumberAppender.append_numbers(
        board_down, 0, 3, append_order="top_to_bottom", append_placement="after_last_number"
    )
    assert down_board.to_text() == (
        "1.34\n"
        "567.\n"
        "1345\n"
        "67.."
    )


def test_15_cannot_exceed_add_numbers_limit():
    board = BoardManager.from_text("12\n34")
    with pytest.raises(AddLimitExceededError):
        NumberAppender.append_numbers(board, adds_used=2, max_adds=2)


def test_16_no_valid_pairs_and_hint_behavior():
    board = BoardManager.from_text(
        "123\n"
        "456"
    )
    # 1..6: let's check pairs carefully! Wait: 4+6=10 across 5 is blocked, wrap 3->4 !=10,
    # diag 3->5 blocked? no, not equal/10. 1+6=7, 2+5=7, 3+4=7, 2+4=6, 2+6=8, 1+5=6... zero pairs!
    assert PairFinder.find_all_pairs(board) == []

    hint_with_add = HintManager.get_hint(board, hints_used=0, max_hints=3, adds_used=0, max_adds=2)
    assert hint_with_add["action"] == "suggest_add"
    assert hint_with_add["pair"] is None

    hint_no_moves = HintManager.get_hint(board, hints_used=0, max_hints=3, adds_used=2, max_adds=2)
    assert hint_no_moves["action"] == "no_moves"


def test_19_configurable_per_level_scoring():
    board = BoardManager.from_text("3..7")
    pairs = PairFinder.find_all_pairs(board)
    assert len(pairs) == 1
    pair = pairs[0]

    cfg_flat = ScoringConfig(pair_base_score=25, score_multiplier=2.0, formula_mode="flat", row_clear_bonus=10, level_complete_bonus=50)
    res_flat = ScoreManager(cfg_flat).calculate_pair_score(pair, rows_cleared=1, board_cleared=True)
    assert res_flat["pair_points"] == 50
    assert res_flat["row_bonus"] == 20
    assert res_flat["completion_bonus"] == 100
    assert res_flat["total_delta"] == 170

    cfg_std = ScoringConfig(pair_base_score=10, ten_sum_bonus=5, distance_bonus_per_cell=3, score_multiplier=1.0, formula_mode="standard")
    res_std = ScoreManager(cfg_std).calculate_pair_score(pair, rows_cleared=0, board_cleared=False)
    # 10 base + 5 ten_sum + 2 empty cells * 3 = 21
    assert res_std["pair_points"] == 21


def test_20_reject_invalid_input_data():
    with pytest.raises(BoardValidationError):
        BoardManager.from_text("")
    with pytest.raises(BoardValidationError):
        BoardManager.from_text("102\n345")
    with pytest.raises(BoardValidationError):
        BoardManager.from_text("1a2\n345")
    with pytest.raises(BoardValidationError):
        BoardManager.from_text("123\n45")  # ragged rows
    with pytest.raises(BoardValidationError):
        BoardManager([[1, 10], [2, 3]])
    with pytest.raises(BoardValidationError):
        BoardManager([[True, 2]])
