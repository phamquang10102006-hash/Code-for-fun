"""Phase 2 Unit Tests for Nonogram Engine (Cell, Board, ClueGenerator, ClueValidator, PuzzleValidator)."""

from __future__ import annotations

import pytest

from app.engine import (
    BoardManager,
    BoardValidationError,
    CellManager,
    CellState,
    ClueGenerator,
    ClueValidationError,
    ClueValidator,
    PuzzleValidationError,
    PuzzleValidator,
)


def test_cell_states_board_sizes_and_editor_undo_redo():
    for size in (5, 10, 15, 20, 25):
        b = BoardManager(width=size, height=size)
        assert b.width == size
        assert b.height == size
        assert b.GetCellState(0, 0) == CellState.UNKNOWN

    board = BoardManager(width=4, height=3)
    board.SetCellState(0, 0, CellState.FILLED, record_undo=True)
    board.SetCellState(0, 1, CellState.EMPTY, record_undo=True)
    assert board.GetCellState(0, 0) == CellState.FILLED
    assert board.GetCellState(0, 1) == CellState.EMPTY

    assert board.undo() is True
    assert board.GetCellState(0, 1) == CellState.UNKNOWN
    assert board.redo() is True
    assert board.GetCellState(0, 1) == CellState.EMPTY

    board.ResetBoard()
    assert all(board.GetCellState(r, c) == CellState.UNKNOWN for r in range(3) for c in range(4))


def test_multi_cell_paint_stroke_processes_each_cell_once():
    board = BoardManager(width=4, height=2)
    visited: set[tuple[int, int]] = set()
    # Path visits (0,1) twice in one drag gesture
    changed = CellManager.apply_paint_stroke(
        board,
        [(0, 0), (0, 1), (0, 1), (0, 2)],
        CellState.FILLED,
        visited=visited,
    )
    assert changed == [(0, 0), (0, 1), (0, 2)]
    # Even if board cell changes externally, same stroke won't touch visited cell again
    board.SetCellState(0, 1, CellState.EMPTY)
    changed_again = CellManager.apply_paint_stroke(
        board,
        [(0, 1), (0, 3)],
        CellState.FILLED,
        visited=visited,
    )
    assert changed_again == [(0, 3)]
    assert board.GetCellState(0, 1) == CellState.EMPTY


def test_clue_generation_edge_cases_and_canonical_empty():
    # All-white line -> [] (not [0])
    assert ClueGenerator.extract_line_clues([0, 0, 0, 0, 0]) == []
    # All-black line
    assert ClueGenerator.extract_line_clues([1, 1, 1, 1, 1]) == [5]
    # Single group
    assert ClueGenerator.extract_line_clues([0, 1, 1, 1, 0]) == [3]
    # Multiple groups (spec example)
    assert ClueGenerator.extract_line_clues([0, 1, 1, 1, 0, 1, 1, 0]) == [3, 2]
    # Group at start and group at end
    assert ClueGenerator.extract_line_clues([1, 1, 0, 0, 1]) == [2, 1]
    # Groups separated by exactly 1 empty cell
    assert ClueGenerator.extract_line_clues([1, 0, 1, 0, 1]) == [1, 1, 1]


def test_rectangular_non_square_board_clues_and_validation():
    # 3 rows x 5 columns
    grid = [
        [1, 1, 0, 1, 0],
        [0, 0, 0, 0, 0],
        [1, 1, 1, 1, 1],
    ]
    board = BoardManager.from_binary_grid(grid)
    assert board.width == 5
    assert board.height == 3

    row_clues = ClueGenerator.GenerateRowClues(board)
    col_clues = ClueGenerator.GenerateColumnClues(board)
    assert row_clues == [[2, 1], [], [5]]
    assert col_clues == [[1, 1], [1, 1], [1], [1, 1], [1]]

    for r, expected in enumerate(row_clues):
        assert ClueValidator.ValidateRow(board, r, expected) is True
    for c, expected in enumerate(col_clues):
        assert ClueValidator.ValidateColumn(board, c, expected) is True

    assert PuzzleValidator.validate_board_against_clues(board, row_clues, col_clues) is True

    # Marking a cell UNKNOWN invalidates complete validation
    incomplete = board.clone()
    incomplete.SetCellState(0, 0, CellState.UNKNOWN)
    assert ClueValidator.ValidateRow(incomplete, 0, row_clues[0]) is False
    assert PuzzleValidator.validate_board_against_clues(incomplete, row_clues, col_clues) is False


def test_clue_validator_and_json_compat_normalization():
    # Strict mode rejects [0]
    with pytest.raises(ClueValidationError):
        ClueValidator.ValidateClues(width=3, height=2, rows=[[0], [3]], columns=[[1], [1], [1]], compat_zero=False)

    # JSON compat mode normalizes [0] -> []
    normalized = PuzzleValidator.validate_json_input(
        {"width": 3, "height": 2, "rows": [[0], [3]], "columns": [[1], [1], [1]]},
        compat_zero=True,
    )
    assert normalized["rows"] == [[], [3]]

    # Exceeding line size (sum + gaps > width)
    with pytest.raises(PuzzleValidationError):
        PuzzleValidator.validate_json_input(
            {"width": 5, "height": 1, "rows": [[3, 2]], "columns": [[1], [1], [1], [1], [1]]}
        )

    # Row sum != Column sum
    with pytest.raises(PuzzleValidationError):
        PuzzleValidator.validate_json_input(
            {"width": 3, "height": 2, "rows": [[3], [2]], "columns": [[1], [1], [1]]}
        )


def test_text_input_parser_standard_and_error_cases():
    # Consistent 5x5 grid testing spaces, commas, and multi-group clues
    text = """
    Rows:
    1
    3
    1 1
    3, 1
    5

    Columns:
    3
    2 1
    2, 2
    1 1
    3
    """
    parsed = PuzzleValidator.parse_text_input(text)
    assert parsed == {
        "width": 5,
        "height": 5,
        "rows": [[1], [3], [1, 1], [3, 1], [5]],
        "columns": [[3], [2, 1], [2, 2], [1, 1], [3]],
    }

    # Mismatched sums (e.g. sum(rows)=15 != sum(columns)=13) must be rejected
    with pytest.raises(PuzzleValidationError):
        PuzzleValidator.parse_text_input(
            "Rows:\n1\n3\n1 1\n3, 1\n5\n\nColumns:\n1\n3\n5\n3\n1\n"
        )

    # Empty lines using ., 0, [], and interior blank line -> []
    text_with_empty_lines = (
        "rows:\n"
        ".\n"
        "0\n"
        "\n"
        "[]\n"
        "2, 1\n"
        "columns:\n"
        "1\n"
        "1\n"
        "0\n"
        "1\n"
    )
    parsed_empty = PuzzleValidator.parse_text_input(text_with_empty_lines)
    assert parsed_empty["height"] == 5
    assert parsed_empty["width"] == 4
    assert parsed_empty["rows"] == [[], [], [], [], [2, 1]]
    assert parsed_empty["columns"] == [[1], [1], [], [1]]

    # Invalid negative, decimal, alpha, missing section
    for bad in (
        "Rows:\n-1\nColumns:\n1",
        "Rows:\n1.5\nColumns:\n1",
        "Rows:\nabc\nColumns:\n1",
        "Rows:\n1\n2",
        "1\n2",
    ):
        with pytest.raises(PuzzleValidationError):
            PuzzleValidator.parse_text_input(bad)

    with pytest.raises(BoardValidationError):
        BoardManager(width=0, height=5)
