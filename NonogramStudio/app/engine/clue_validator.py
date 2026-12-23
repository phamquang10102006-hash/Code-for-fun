"""ClueValidator: validates individual lines, clues lists, and board-against-clue matches."""

from __future__ import annotations

from typing import Sequence

from .board_manager import BoardManager
from .cell_manager import CellState
from .clue_generator import ClueGenerator


class ClueValidationError(ValueError):
    """Raised when clues violate Nonogram format or structural invariants."""


class ClueValidator:
    """Validates clues, normalizes [] convention, and checks board rows/columns."""

    @staticmethod
    def normalize_clue_line(raw_line: Sequence[int], compat_zero: bool = True) -> list[int]:
        if not isinstance(raw_line, (list, tuple)):
            raise ClueValidationError(f"Clue line must be a list of integers, got {type(raw_line).__name__}.")

        if len(raw_line) == 0:
            return []

        if len(raw_line) == 1 and raw_line[0] == 0 and not isinstance(raw_line[0], bool):
            if compat_zero:
                return []
            raise ClueValidationError("Canonical JSON clues must use [] for empty lines instead of [0].")

        normalized: list[int] = []
        for val in raw_line:
            if isinstance(val, bool) or not isinstance(val, int):
                raise ClueValidationError(f"Clue element must be an integer, got {val!r}.")
            if val <= 0:
                raise ClueValidationError(
                    f"Clue group length must be >= 1 (found {val} in {list(raw_line)})."
                )
            normalized.append(val)
        return normalized

    @staticmethod
    def validate_line_clue(clue: Sequence[int], line_length: int) -> None:
        if line_length < 1:
            raise ClueValidationError("Line length must be >= 1.")
        if not clue:
            return
        for group in clue:
            if group > line_length:
                raise ClueValidationError(
                    f"Clue group {group} exceeds line length {line_length}."
                )
        min_required = sum(clue) + len(clue) - 1
        if min_required > line_length:
            raise ClueValidationError(
                f"Clue {list(clue)} requires at least {min_required} cells, exceeding line length {line_length}."
            )

    @classmethod
    def validate_clues(
        cls,
        width: int,
        height: int,
        rows: Sequence[Sequence[int]],
        columns: Sequence[Sequence[int]],
        compat_zero: bool = False,
    ) -> dict:
        if isinstance(width, bool) or not isinstance(width, int) or width < 1:
            raise ClueValidationError("Puzzle width must be an integer >= 1.")
        if isinstance(height, bool) or not isinstance(height, int) or height < 1:
            raise ClueValidationError("Puzzle height must be an integer >= 1.")
        if not isinstance(rows, (list, tuple)) or len(rows) != height:
            raise ClueValidationError(f"Expected {height} row clue lists, got {len(rows) if isinstance(rows, (list, tuple)) else type(rows).__name__}.")
        if not isinstance(columns, (list, tuple)) or len(columns) != width:
            raise ClueValidationError(f"Expected {width} column clue lists, got {len(columns) if isinstance(columns, (list, tuple)) else type(columns).__name__}.")

        norm_rows: list[list[int]] = []
        for idx, line in enumerate(rows):
            norm = cls.normalize_clue_line(line, compat_zero=compat_zero)
            try:
                cls.validate_line_clue(norm, width)
            except ClueValidationError as exc:
                raise ClueValidationError(f"Row {idx + 1}: {exc}") from exc
            norm_rows.append(norm)

        norm_cols: list[list[int]] = []
        for idx, line in enumerate(columns):
            norm = cls.normalize_clue_line(line, compat_zero=compat_zero)
            try:
                cls.validate_line_clue(norm, height)
            except ClueValidationError as exc:
                raise ClueValidationError(f"Column {idx + 1}: {exc}") from exc
            norm_cols.append(norm)

        row_sum = sum(sum(r) for r in norm_rows)
        col_sum = sum(sum(c) for c in norm_cols)
        if row_sum != col_sum:
            raise ClueValidationError(
                f"Total filled count mismatch: sum(rows)={row_sum} != sum(columns)={col_sum}."
            )

        return {
            "width": width,
            "height": height,
            "rows": norm_rows,
            "columns": norm_cols,
        }

    @classmethod
    def ValidateClues(
        cls,
        width: int,
        height: int,
        rows: Sequence[Sequence[int]],
        columns: Sequence[Sequence[int]],
        compat_zero: bool = False,
    ) -> dict:
        return cls.validate_clues(width, height, rows, columns, compat_zero=compat_zero)

    @staticmethod
    def validate_line_complete(line: Sequence[CellState], expected_clue: Sequence[int]) -> bool:
        """Check whether a line has zero UNKNOWN cells and matches expected_clue."""
        if any(cell == CellState.UNKNOWN for cell in line):
            return False
        return ClueGenerator.extract_line_clues(line) == list(expected_clue)

    @classmethod
    def validate_row(cls, board: BoardManager, row_index: int, expected_clue: Sequence[int]) -> bool:
        return cls.validate_line_complete(board.get_row(row_index), expected_clue)

    @classmethod
    def ValidateRow(cls, board: BoardManager, row_index: int, expected_clue: Sequence[int]) -> bool:
        return cls.validate_row(board, row_index, expected_clue)

    @classmethod
    def validate_column(cls, board: BoardManager, col_index: int, expected_clue: Sequence[int]) -> bool:
        return cls.validate_line_complete(board.get_column(col_index), expected_clue)

    @classmethod
    def ValidateColumn(cls, board: BoardManager, col_index: int, expected_clue: Sequence[int]) -> bool:
        return cls.validate_column(board, col_index, expected_clue)
