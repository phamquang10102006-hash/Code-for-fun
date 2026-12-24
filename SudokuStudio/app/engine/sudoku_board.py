"""SudokuBoard: dynamic size×size Sudoku board using BoardConfig (no hardcoded 9×9)."""

from __future__ import annotations

from typing import Any, Sequence

from .board_config import BoardConfig, BoardConfigError
from .sudoku_cell import SudokuCell


class BoardValidationError(ValueError):
    """Raised when board coordinates, dimensions, or given-cell constraints are violated."""


class InvalidGivenError(PermissionError):
    """Raised when code or player attempts to overwrite/clear a given clue cell."""


class SudokuBoard:
    """Represents a Sudoku grid of size × size partitioned into boxRows × boxColumns blocks."""

    def __init__(
        self,
        config: BoardConfig | None = None,
        *,
        size: int | None = None,
        grid: Sequence[Sequence[Any]] | None = None,
        givens: Sequence[Sequence[bool]] | None = None,
        mark_initial_as_given: bool = False,
        compat: bool = True,
    ) -> None:
        if config is None:
            config = BoardConfig.for_size(size if size is not None else 9)
        self.config: BoardConfig = config
        self.size: int = config.size
        self.box_rows: int = config.box_rows
        self.box_columns: int = config.box_columns
        self.symbols: tuple[str, ...] = config.symbols

        if grid is not None:
            if len(grid) != self.size:
                raise BoardValidationError(
                    f"Expected {self.size} rows, got {len(grid)}."
                )
            for r, row in enumerate(grid):
                if len(row) != self.size:
                    raise BoardValidationError(
                        f"Row {r} must have {self.size} columns, got {len(row)}."
                    )

        if givens is not None:
            if len(givens) != self.size:
                raise BoardValidationError(
                    f"Expected {self.size} rows in givens mask, got {len(givens)}."
                )
            for r, grow in enumerate(givens):
                if len(grow) != self.size:
                    raise BoardValidationError(
                        f"Givens row {r} must have {self.size} columns, got {len(grow)}."
                    )

        self.cells: list[list[SudokuCell]] = []
        for r in range(self.size):
            cell_row: list[SudokuCell] = []
            for c in range(self.size):
                val: str | None = None
                if grid is not None:
                    try:
                        val = self.config.normalize_cell_value(grid[r][c], compat=compat)
                    except BoardConfigError as exc:
                        raise BoardValidationError(f"Cell ({r}, {c}): {exc}") from exc
                is_given = (
                    bool(givens[r][c])
                    if givens is not None
                    else (mark_initial_as_given and val is not None)
                )
                cell_row.append(SudokuCell(row=r, col=c, value=val, is_given=is_given))
            self.cells.append(cell_row)

        # Number of boxes horizontally and vertically
        self.boxes_per_row_band: int = self.size // self.box_columns  # == box_rows
        self.boxes_per_col_stack: int = self.size // self.box_rows    # == box_columns

    def in_bounds(self, r: int, c: int) -> bool:
        return 0 <= r < self.size and 0 <= c < self.size

    def _require_in_bounds(self, r: int, c: int) -> None:
        if not self.in_bounds(r, c):
            raise BoardValidationError(
                f"Coordinates ({r}, {c}) out of bounds for {self.size}×{self.size} board."
            )

    def get_cell(self, r: int, c: int) -> SudokuCell:
        self._require_in_bounds(r, c)
        return self.cells[r][c]

    def get_value(self, r: int, c: int) -> str | None:
        return self.get_cell(r, c).value

    def is_given(self, r: int, c: int) -> bool:
        return self.get_cell(r, c).is_given

    def mark_given(self, r: int, c: int, is_given: bool = True) -> None:
        self.get_cell(r, c).is_given = bool(is_given)

    def set_value(
        self,
        r: int,
        c: int,
        raw_value: Any,
        *,
        force: bool = False,
        compat: bool = True,
    ) -> str | None:
        cell = self.get_cell(r, c)
        if cell.is_given and not force:
            raise InvalidGivenError(
                f"Cannot modify given cell at ({r}, {c})."
            )
        try:
            normalized = self.config.normalize_cell_value(raw_value, compat=compat)
        except BoardConfigError as exc:
            raise BoardValidationError(str(exc)) from exc
        cell.set_value(normalized, force=force)
        return normalized

    def clear_cell(self, r: int, c: int, *, force: bool = False) -> None:
        self.set_value(r, c, None, force=force)

    def get_box_coords(self, r: int, c: int) -> tuple[int, int]:
        """Return (box_row, box_col) indices for cell (r, c)."""
        self._require_in_bounds(r, c)
        return (r // self.box_rows, c // self.box_columns)

    def get_box_index(self, r: int, c: int) -> int:
        """Return 0-based box index (left-to-right, top-to-bottom) for cell (r, c)."""
        br, bc = self.get_box_coords(r, c)
        return br * self.boxes_per_row_band + bc

    def get_row_coords(self, r: int) -> list[tuple[int, int]]:
        if not (0 <= r < self.size):
            raise BoardValidationError(f"Row index {r} out of bounds.")
        return [(r, c) for c in range(self.size)]

    def get_column_coords(self, c: int) -> list[tuple[int, int]]:
        if not (0 <= c < self.size):
            raise BoardValidationError(f"Column index {c} out of bounds.")
        return [(r, c) for r in range(self.size)]

    def get_box_cell_coords(self, box_r: int, box_c: int) -> list[tuple[int, int]]:
        if not (0 <= box_r < self.boxes_per_col_stack and 0 <= box_c < self.boxes_per_row_band):
            raise BoardValidationError(f"Box coords ({box_r}, {box_c}) out of bounds.")
        start_r = box_r * self.box_rows
        start_c = box_c * self.box_columns
        return [
            (r, c)
            for r in range(start_r, start_r + self.box_rows)
            for c in range(start_c, start_c + self.box_columns)
        ]

    def get_box_coords_for_cell(self, r: int, c: int) -> list[tuple[int, int]]:
        br, bc = self.get_box_coords(r, c)
        return self.get_box_cell_coords(br, bc)

    def get_peers(self, r: int, c: int) -> list[tuple[int, int]]:
        """Return all unique peer coordinates in the same row, column, or box."""
        self._require_in_bounds(r, c)
        seen: set[tuple[int, int]] = set()
        peers: list[tuple[int, int]] = []
        for coords in (
            self.get_row_coords(r),
            self.get_column_coords(c),
            self.get_box_coords_for_cell(r, c),
        ):
            for pos in coords:
                if pos != (r, c) and pos not in seen:
                    seen.add(pos)
                    peers.append(pos)
        return peers

    def get_row(self, r: int) -> list[str | None]:
        return [self.cells[r][c].value for _, c in self.get_row_coords(r)]

    def get_column(self, c: int) -> list[str | None]:
        return [self.cells[r][c].value for r, _ in self.get_column_coords(c)]

    def get_box(self, box_r: int, box_c: int) -> list[str | None]:
        return [self.cells[r][c].value for r, c in self.get_box_cell_coords(box_r, box_c)]

    def empty_coords(self) -> list[tuple[int, int]]:
        return [
            (r, c)
            for r in range(self.size)
            for c in range(self.size)
            if self.cells[r][c].value is None
        ]

    def count_empty(self) -> int:
        return sum(
            1 for r in range(self.size) for c in range(self.size) if self.cells[r][c].value is None
        )

    def count_filled(self) -> int:
        return self.size * self.size - self.count_empty()

    def to_canonical_grid(self) -> list[list[str | None]]:
        """Export board as canonical list[list[str | None]] where empty cells are None/null."""
        return [[cell.value for cell in row] for row in self.cells]

    def to_givens_mask(self) -> list[list[bool]]:
        return [[cell.is_given for cell in row] for row in self.cells]

    def clone(self) -> "SudokuBoard":
        cloned = SudokuBoard(config=self.config)
        cloned.cells = [[cell.clone() for cell in row] for row in self.cells]
        return cloned
