"""BoardManager: grid storage, validation, row collapse, and serialization."""

from __future__ import annotations

from typing import Iterable, Sequence

CellPos = tuple[int, int]


class BoardValidationError(ValueError):
    """Raised when board dimensions or cell values are invalid."""


class BoardManager:
    """Manages a rectangular grid of digits (1-9) and empty cells (None)."""

    MIN_VALUE = 1
    MAX_VALUE = 9

    def __init__(
        self,
        grid: Sequence[Sequence[int | None]] | None = None,
        cols: int | None = None,
    ) -> None:
        if grid is None:
            resolved_cols = cols if cols is not None else 9
            if not isinstance(resolved_cols, int) or isinstance(resolved_cols, bool) or resolved_cols < 1:
                raise BoardValidationError("Column count must be a positive integer.")
            self._cols = resolved_cols
            self._grid: list[list[int | None]] = []
            return

        if not isinstance(grid, (list, tuple)):
            raise BoardValidationError("Grid must be a list of rows.")

        if len(grid) == 0:
            resolved_cols = cols if cols is not None else 9
            if not isinstance(resolved_cols, int) or isinstance(resolved_cols, bool) or resolved_cols < 1:
                raise BoardValidationError("Column count must be a positive integer.")
            self._cols = resolved_cols
            self._grid = []
            return

        first_len = len(grid[0]) if isinstance(grid[0], (list, tuple)) else -1
        if first_len < 1:
            raise BoardValidationError("Each row must be a non-empty list with at least 1 column.")
        if cols is not None and cols != first_len:
            raise BoardValidationError(f"Expected {cols} columns, got {first_len}.")

        validated: list[list[int | None]] = []
        for r_idx, row in enumerate(grid):
            if not isinstance(row, (list, tuple)):
                raise BoardValidationError(f"Row {r_idx} must be a list.")
            if len(row) != first_len:
                raise BoardValidationError(
                    f"Row {r_idx} has {len(row)} columns, expected {first_len}."
                )
            clean_row: list[int | None] = []
            for c_idx, val in enumerate(row):
                clean_row.append(self._validate_cell_value(val, r_idx, c_idx))
            validated.append(clean_row)

        self._cols = first_len
        self._grid = validated

    @classmethod
    def _validate_cell_value(cls, val: int | None, r_idx: int = 0, c_idx: int = 0) -> int | None:
        if val is None:
            return None
        if isinstance(val, bool) or not isinstance(val, int):
            raise BoardValidationError(
                f"Invalid cell value at ({r_idx}, {c_idx}): {val!r}. Must be an integer 1..9 or None."
            )
        if val < cls.MIN_VALUE or val > cls.MAX_VALUE:
            raise BoardValidationError(
                f"Cell value out of range at ({r_idx}, {c_idx}): {val}. Allowed range is 1..9."
            )
        return val

    @classmethod
    def from_text(cls, text: str, expected_cols: int | None = None) -> BoardManager:
        """Parse text representation where '.' is empty and digits '1'..'9' are numbers."""
        if not isinstance(text, str):
            raise BoardValidationError("Board text must be a string.")

        raw_lines = [line.strip() for line in text.replace("\r\n", "\n").split("\n")]
        lines = [line for line in raw_lines if line != ""]
        if not lines:
            raise BoardValidationError("Board text cannot be empty.")

        parsed_rows: list[list[int | None]] = []
        for r_idx, line in enumerate(lines):
            # Support both compact ('2..3') and space-separated single-char tokens ('2 . . 3').
            tokens = line.split()
            if len(tokens) > 1 and all(len(tok) == 1 for tok in tokens):
                chars: Iterable[str] = tokens
            elif len(tokens) > 1:
                raise BoardValidationError(
                    f"Invalid token in row {r_idx + 1}: '{line}'. Only digits 1-9 and '.' are allowed."
                )
            else:
                chars = line

            row: list[int | None] = []
            for ch in chars:
                if ch == ".":
                    row.append(None)
                elif ch in "123456789":
                    row.append(int(ch))
                else:
                    raise BoardValidationError(
                        f"Invalid character '{ch}' in row {r_idx + 1}. Only digits 1-9 and '.' are allowed."
                    )
            if not row:
                raise BoardValidationError(f"Row {r_idx + 1} is empty.")
            parsed_rows.append(row)

        row_widths = {len(r) for r in parsed_rows}
        if len(row_widths) > 1:
            raise BoardValidationError("All rows in text input must have the exact same column count.")

        cols = len(parsed_rows[0])
        if expected_cols is not None and cols != expected_cols:
            raise BoardValidationError(f"Expected {expected_cols} columns, got {cols}.")

        return cls(parsed_rows, cols=cols)

    @property
    def rows(self) -> int:
        return len(self._grid)

    @property
    def cols(self) -> int:
        return self._cols

    def clone(self) -> BoardManager:
        return BoardManager([row[:] for row in self._grid], cols=self._cols)

    def in_bounds(self, pos: CellPos) -> bool:
        r, c = pos
        return 0 <= r < len(self._grid) and 0 <= c < self._cols

    def get(self, r: int, c: int) -> int | None:
        if not self.in_bounds((r, c)):
            raise BoardValidationError(f"Position ({r}, {c}) is out of bounds.")
        return self._grid[r][c]

    def set_cell(self, r: int, c: int, value: int | None) -> None:
        if not self.in_bounds((r, c)):
            raise BoardValidationError(f"Position ({r}, {c}) is out of bounds.")
        self._grid[r][c] = self._validate_cell_value(value, r, c)

    def add_row(self, values: Sequence[int | None] | None = None) -> None:
        if values is None:
            self._grid.append([None] * self._cols)
            return
        if len(values) != self._cols:
            raise BoardValidationError(f"New row must have {self._cols} columns.")
        r_idx = len(self._grid)
        self._grid.append([self._validate_cell_value(v, r_idx, c_idx) for c_idx, v in enumerate(values)])

    def remove_row(self, row_index: int) -> None:
        if not (0 <= row_index < len(self._grid)):
            raise BoardValidationError(f"Row index {row_index} out of range.")
        del self._grid[row_index]

    def add_col(self) -> None:
        for row in self._grid:
            row.append(None)
        self._cols += 1

    def remove_col(self, col_index: int) -> None:
        if self._cols <= 1:
            raise BoardValidationError("Board must keep at least 1 column.")
        if not (0 <= col_index < self._cols):
            raise BoardValidationError(f"Column index {col_index} out of range.")
        for row in self._grid:
            del row[col_index]
        self._cols -= 1

    def collapse_empty_rows(self) -> int:
        """Remove completely empty rows (rows with no numbers left at all)."""
        before = len(self._grid)
        self._grid = [row for row in self._grid if any(cell is not None for cell in row)]
        return before - len(self._grid)

    def remove_pair(self, p1: CellPos, p2: CellPos) -> int:
        """Clear both cells and immediately collapse any completely empty rows."""
        if p1 == p2:
            raise BoardValidationError("Cannot remove the exact same cell twice.")
        if not self.in_bounds(p1) or not self.in_bounds(p2):
            raise BoardValidationError("Pair coordinates are out of bounds.")
        if self._grid[p1[0]][p1[1]] is None or self._grid[p2[0]][p2[1]] is None:
            raise BoardValidationError("Cannot select an already cleared cell.")
        self._grid[p1[0]][p1[1]] = None
        self._grid[p2[0]][p2[1]] = None
        return self.collapse_empty_rows()

    def remaining_count(self) -> int:
        return sum(1 for row in self._grid for cell in row if cell is not None)

    def empty_count(self) -> int:
        return sum(1 for row in self._grid for cell in row if cell is None)

    def is_empty(self) -> bool:
        return self.remaining_count() == 0

    def occupied_positions(self) -> list[CellPos]:
        return [
            (r, c)
            for r, row in enumerate(self._grid)
            for c, cell in enumerate(row)
            if cell is not None
        ]

    def last_occupied_position(self) -> CellPos | None:
        for r in range(len(self._grid) - 1, -1, -1):
            row = self._grid[r]
            for c in range(self._cols - 1, -1, -1):
                if row[c] is not None:
                    return (r, c)
        return None

    def to_grid(self) -> list[list[int | None]]:
        return [row[:] for row in self._grid]

    def to_text(self) -> str:
        return "\n".join(
            "".join("." if cell is None else str(cell) for cell in row)
            for row in self._grid
        )

    def canonical_key(self) -> tuple[tuple[int | None, ...], ...]:
        return tuple(tuple(row) for row in self._grid)
