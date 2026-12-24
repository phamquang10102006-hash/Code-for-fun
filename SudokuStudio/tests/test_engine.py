"""Phase 2 Unit Tests for UI-independent Sudoku Core Engine (4×4, 9×9, 16×16)."""

from __future__ import annotations

import pytest

from app.engine import (
    BoardConfig,
    BoardConfigError,
    BoardValidationError,
    CandidateManager,
    InvalidGivenError,
    SudokuBoard,
    SudokuEngine,
    SudokuValidationError,
    SudokuValidator,
    ValidationCode,
)


def _make_valid_completed_grid(k: int) -> list[list[str]]:
    cfg = BoardConfig.for_size(k * k)
    n = cfg.size
    return [
        [cfg.symbols[(k * (r % k) + (r // k) + c) % n] for c in range(n)]
        for r in range(n)
    ]


@pytest.mark.parametrize("box_k", [2, 3, 4])
def test_empty_and_completed_valid_boards_for_all_sizes(box_k: int):
    size = box_k * box_k
    cfg = BoardConfig.for_size(size)

    # 1. Empty board is INCOMPLETE_BOARD and valid (empty cells never flagged as errors)
    empty_engine = SudokuEngine(config=cfg)
    res_empty = empty_engine.validate_board()
    assert res_empty["valid"] is True
    assert res_empty["completed"] is False
    assert res_empty["status"] == ValidationCode.INCOMPLETE_BOARD.value
    assert res_empty["errors"] == []
    assert res_empty["empty_count"] == size * size
    assert empty_engine.export_canonical_grid()[0][0] is None

    # 2. Valid completed board is VALID_COMPLETED_BOARD
    completed_grid = _make_valid_completed_grid(box_k)
    full_engine = SudokuEngine(config=cfg, puzzle=completed_grid)
    res_full = full_engine.validate_board()
    assert res_full["valid"] is True
    assert res_full["completed"] is True
    assert res_full["status"] == ValidationCode.VALID_COMPLETED_BOARD.value
    assert res_full["codes"] == [ValidationCode.VALID_COMPLETED_BOARD.value]
    assert res_full["empty_count"] == 0


@pytest.mark.parametrize("box_k", [2, 3, 4])
def test_incomplete_valid_board_and_candidate_updates(box_k: int):
    size = box_k * box_k
    cfg = BoardConfig.for_size(size)
    grid = _make_valid_completed_grid(box_k)
    expected_val = grid[0][0]
    grid[0][0] = None  # clear one cell -> valid but incomplete

    engine = SudokuEngine(config=cfg, puzzle=grid)
    res = engine.validate_board()
    assert res["valid"] is True
    assert res["completed"] is False
    assert res["status"] == ValidationCode.INCOMPLETE_BOARD.value
    assert engine.get_cell_candidates(0, 0) == [expected_val]

    # Placing the valid value completes the board
    out = engine.set_cell(0, 0, expected_val)
    assert out["placement_valid"] is True
    assert out["validation"]["status"] == ValidationCode.VALID_COMPLETED_BOARD.value


@pytest.mark.parametrize("box_k", [2, 3, 4])
def test_duplicate_row_column_box_and_multiple_errors_simultaneously(box_k: int):
    size = box_k * box_k
    cfg = BoardConfig.for_size(size)
    sym1, sym2 = cfg.symbols[0], cfg.symbols[1]

    # Duplicate row only: (0, 0) and (0, size - 1) share sym1 (different columns and different boxes)
    board_row = SudokuBoard(config=cfg)
    board_row.set_value(0, 0, sym1)
    board_row.set_value(0, size - 1, sym1)
    v_row = SudokuValidator.validate_board(board_row)
    assert v_row["valid"] is False
    assert v_row["codes"] == [ValidationCode.DUPLICATE_ROW.value]

    # Duplicate column only: (0, 0) and (size - 1, 0) share sym1
    board_col = SudokuBoard(config=cfg)
    board_col.set_value(0, 0, sym1)
    board_col.set_value(size - 1, 0, sym1)
    v_col = SudokuValidator.validate_board(board_col)
    assert v_col["valid"] is False
    assert v_col["codes"] == [ValidationCode.DUPLICATE_COLUMN.value]

    # Duplicate box only: (0, 0) and (1, 1) share sym1 (different row & col, same top-left box)
    board_box = SudokuBoard(config=cfg)
    board_box.set_value(0, 0, sym1)
    board_box.set_value(1, 1, sym1)
    v_box = SudokuValidator.validate_board(board_box)
    assert v_box["valid"] is False
    assert v_box["codes"] == [ValidationCode.DUPLICATE_BOX.value]

    # Multiple simultaneous errors: row + col + box duplicates + invalid symbol on raw board
    multi = SudokuBoard(config=cfg)
    multi.set_value(0, 0, sym1)
    multi.set_value(0, size - 1, sym1)  # row dup
    multi.set_value(size - 1, 0, sym1)  # col dup
    multi.set_value(1, 1, sym1)         # box dup
    multi.cells[1][0].value = "BAD!"    # bypass setter to verify validate_board catches INVALID_SYMBOL too
    multi.set_value(size - 1, size - 1, sym2)

    v_multi = SudokuValidator.validate_board(multi)
    assert v_multi["valid"] is False
    assert ValidationCode.DUPLICATE_ROW.value in v_multi["codes"]
    assert ValidationCode.DUPLICATE_COLUMN.value in v_multi["codes"]
    assert ValidationCode.DUPLICATE_BOX.value in v_multi["codes"]
    assert ValidationCode.INVALID_SYMBOL.value in v_multi["codes"]


@pytest.mark.parametrize("box_k", [2, 3, 4])
def test_given_cells_cannot_be_edited_and_invalid_symbols_rejected(box_k: int):
    size = box_k * box_k
    cfg = BoardConfig.for_size(size)
    grid: list[list[str | None]] = [[None for _ in range(size)] for _ in range(size)]
    grid[0][0] = cfg.symbols[0]

    engine = SudokuEngine(config=cfg, puzzle=grid)
    assert engine.board.is_given(0, 0) is True

    # Editing or clearing a given cell must be rejected
    with pytest.raises(InvalidGivenError):
        engine.set_cell(0, 0, cfg.symbols[1])
    with pytest.raises(InvalidGivenError):
        engine.clear_cell(0, 0)

    check_given = engine.check_placement(0, 0, cfg.symbols[1])
    assert check_given["valid"] is False
    assert ValidationCode.INVALID_GIVEN.value in check_given["codes"]

    # Invalid symbol checks (including out-of-range symbols per board size)
    bad_tok = "5" if size == 4 else ("H" if size == 16 else "A")
    check_bad = engine.check_placement(0, 1, bad_tok)
    assert check_bad["valid"] is False
    assert ValidationCode.INVALID_SYMBOL.value in check_bad["codes"]
    with pytest.raises(ValueError):
        engine.set_cell(0, 1, bad_tok)

    if size == 16:
        # "10" must be rejected for unified 1..9, A..G 16×16 board; lowercase "g" normalizes to "G"
        with pytest.raises(ValueError):
            engine.set_cell(0, 1, "10")
        ok_lower = engine.set_cell(0, 1, "g")
        assert ok_lower["value"] == "G"


@pytest.mark.parametrize("box_k", [2, 3, 4])
def test_exact_box_coordinates_for_every_cell(box_k: int):
    size = box_k * box_k
    board = SudokuBoard(size=size)
    for r in range(size):
        for c in range(size):
            expected_br, expected_bc = r // box_k, c // box_k
            expected_idx = expected_br * box_k + expected_bc
            assert board.get_box_coords(r, c) == (expected_br, expected_bc)
            assert board.get_box_index(r, c) == expected_idx
            box_cells = board.get_box_coords_for_cell(r, c)
            assert len(box_cells) == size
            assert (r, c) in box_cells


def test_dynamic_rectangular_6x6_board_without_hardcoded_9():
    cfg = BoardConfig(size=6, box_rows=2, box_columns=3, symbols=("1", "2", "3", "4", "5", "6"))
    board = SudokuBoard(config=cfg)
    assert board.get_box_coords(1, 2) == (0, 0)
    assert board.get_box_coords(1, 3) == (0, 1)
    assert board.get_box_coords(2, 0) == (1, 0)
    assert board.get_box_index(5, 5) == 5

    # Invalid BoardConfig when size != boxRows * boxColumns
    with pytest.raises(BoardConfigError):
        BoardConfig(size=9, box_rows=2, box_columns=4, symbols=tuple(str(i) for i in range(1, 10)))


def test_json_and_text_compatibility_normalization_to_canonical_null():
    # JSON compat converts 0, ".", "", null -> None and lowercase a-g -> A-G on 16×16
    raw_16 = {
        "size": 16,
        "boxRows": 4,
        "boxColumns": 4,
        "symbols": list("123456789ABCDEFG"),
        "grid": [
            ["1", 0, ".", "", None, "a", "g", None, None, None, None, None, None, None, None, None]
        ] + [[None] * 16 for _ in range(15)],
    }
    parsed_16 = SudokuValidator.parse_json_input(raw_16, compat=True)
    assert parsed_16["grid"][0][:7] == ["1", None, None, None, None, "A", "G"]

    # Strict mode rejects 0 / "." / lowercase "a"
    with pytest.raises(SudokuValidationError):
        SudokuValidator.parse_json_input(raw_16, compat=False)

    # Text parser 4×4
    parsed_text_4 = SudokuValidator.parse_text_input("10.4\n0000\n..3.\n4001", size=4)
    assert parsed_text_4["grid"][0] == ["1", None, None, "4"]
    assert parsed_text_4["grid"][2] == [None, None, "3", None]
    assert parsed_text_4["grid"][3] == ["4", None, None, "1"]

    # CandidateManager snapshot/undo support
    board = SudokuBoard(size=4, grid=parsed_text_4["grid"], mark_initial_as_given=True)
    cm = CandidateManager(board)
    cm.push_snapshot()
    before_01 = cm.get_candidates(0, 1)
    assert before_01 == {"2", "3"}
    cm.eliminate(0, 1, "2", board=board)
    assert cm.get_candidates(0, 1) == {"3"}
    assert cm.pop_snapshot(board=board) is True
    assert cm.get_candidates(0, 1) == {"2", "3"}
