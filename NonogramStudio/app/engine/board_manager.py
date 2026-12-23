"""BoardManager: manages configurable height x width Nonogram boards and editor history."""

from __future__ import annotations

from typing import Sequence

from .cell_manager import CellManager, CellState


class BoardValidationError(ValueError):
    """Raised when Nonogram board dimensions or coordinates are invalid."""


class BoardManager:
    """Manages an arbitrary width x height grid of CellState values."""

    MIN_DIM = 1
    MAX_DIM = 50

    def __init__(
        self,
        width: int = 5,
        height: int = 5,
        grid: Sequence[Sequence[CellState | str | int | None]] | None = None,
    ) -> None:
        if isinstance(width, bool) or not isinstance(width, int) or not (self.MIN_DIM <= width <= self.MAX_DIM):
            raise BoardValidationError(f"Board width must be an integer between {self.MIN_DIM} and {self.MAX_DIM}.")
        if isinstance(height, bool) or not isinstance(height, int) or not (self.MIN_DIM <= height <= self.MAX_DIM):
            raise BoardValidationError(f"Board height must be an integer between {self.MIN_DIM} and {self.MAX_DIM}.")

        self._width = width
        self._height = height
        self._undo_stack: list[list[list[CellState]]] = []
        self._redo_stack: list[list[list[CellState]]] = []

        if grid is None:
            self._grid: list[list[CellState]] = [
                [CellState.UNKNOWN for _ in range(width)] for _ in range(height)
            ]
        else:
            if len(grid) != height:
                raise BoardValidationError(f"Grid has {len(grid)} rows, expected height {height}.")
            parsed: list[list[CellState]] = []
            for r_idx, row in enumerate(grid):
                if len(row) != width:
                    raise BoardValidationError(f"Row {r_idx} has {len(row)} columns, expected width {width}.")
                try:
                    parsed.append([CellManager.parse_state(cell) for cell in row])
                except ValueError as exc:
                    raise BoardValidationError(str(exc)) from exc
            self._grid = parsed

    @classmethod
    def from_binary_grid(cls, binary_grid: Sequence[Sequence[int]]) -> BoardManager:
        if not binary_grid or not isinstance(binary_grid, (list, tuple)):
            raise BoardValidationError("Binary grid cannot be empty.")
        height = len(binary_grid)
        width = len(binary_grid[0])
        if width < 1:
            raise BoardValidationError("Binary grid width must be >= 1.")
        states: list[list[CellState]] = []
        for r_idx, row in enumerate(binary_grid):
            if len(row) != width:
                raise BoardValidationError(f"Row {r_idx} length {len(row)} != {width}.")
            state_row: list[CellState] = []
            for cell in row:
                if isinstance(cell, bool) or cell not in (0, 1):
                    raise BoardValidationError(f"Binary grid cell must be 0 or 1, got {cell!r}.")
                state_row.append(CellState.FILLED if cell == 1 else CellState.EMPTY)
            states.append(state_row)
        return cls(width=width, height=height, grid=states)

    @property
    def width(self) -> int:
        return self._width

    @property
    def height(self) -> int:
        return self._height

    def in_bounds(self, r: int, c: int) -> bool:
        return 0 <= r < self._height and 0 <= c < self._width

    def clone(self) -> BoardManager:
        return BoardManager(
            width=self._width,
            height=self._height,
            grid=[row[:] for row in self._grid],
        )

    def _snapshot(self) -> list[list[CellState]]:
        return [row[:] for row in self._grid]

    def push_undo_snapshot(self) -> None:
        self._undo_stack.append(self._snapshot())
        self._redo_stack.clear()

    def can_undo(self) -> bool:
        return len(self._undo_stack) > 0

    def can_redo(self) -> bool:
        return len(self._redo_stack) > 0

    def undo(self) -> bool:
        if not self._undo_stack:
            return False
        self._redo_stack.append(self._snapshot())
        self._grid = self._undo_stack.pop()
        self._height = len(self._grid)
        self._width = len(self._grid[0]) if self._grid else self._width
        return True

    def redo(self) -> bool:
        if not self._redo_stack:
            return False
        self._undo_stack.append(self._snapshot())
        self._grid = self._redo_stack.pop()
        self._height = len(self._grid)
        self._width = len(self._grid[0]) if self._grid else self._width
        return True

    def get_cell_state(self, r: int, c: int) -> CellState:
        if not self.in_bounds(r, c):
            raise BoardValidationError(f"Position ({r}, {c}) is out of bounds for {self._height}x{self._width}.")
        return self._grid[r][c]

    # Required PascalCase aliases matching specification section 2.4
    def GetCellState(self, r: int, c: int) -> CellState:
        return self.get_cell_state(r, c)

    def set_cell_state(
        self,
        r: int,
        c: int,
        state: CellState | str | int | None,
        record_undo: bool = False,
    ) -> None:
        if not self.in_bounds(r, c):
            raise BoardValidationError(f"Position ({r}, {c}) is out of bounds for {self._height}x{self._width}.")
        try:
            parsed = CellManager.parse_state(state)
        except ValueError as exc:
            raise BoardValidationError(str(exc)) from exc
        if record_undo and self._grid[r][c] != parsed:
            self.push_undo_snapshot()
        self._grid[r][c] = parsed

    def SetCellState(
        self,
        r: int,
        c: int,
        state: CellState | str | int | None,
        record_undo: bool = False,
    ) -> None:
        self.set_cell_state(r, c, state, record_undo=record_undo)

    def reset_board(self, state: CellState = CellState.UNKNOWN, record_undo: bool = False) -> None:
        if record_undo:
            self.push_undo_snapshot()
        self._grid = [[state for _ in range(self._width)] for _ in range(self._height)]

    def ResetBoard(self, state: CellState = CellState.UNKNOWN, record_undo: bool = False) -> None:
        self.reset_board(state=state, record_undo=record_undo)

    def resize(self, new_width: int, new_height: int, record_undo: bool = False) -> None:
        if isinstance(new_width, bool) or not isinstance(new_width, int) or not (self.MIN_DIM <= new_width <= self.MAX_DIM):
            raise BoardValidationError(f"Width must be between {self.MIN_DIM} and {self.MAX_DIM}.")
        if isinstance(new_height, bool) or not isinstance(new_height, int) or not (self.MIN_DIM <= new_height <= self.MAX_DIM):
            raise BoardValidationError(f"Height must be between {self.MIN_DIM} and {self.MAX_DIM}.")
        if record_undo:
            self.push_undo_snapshot()
        resized: list[list[CellState]] = []
        for r in range(new_height):
            row: list[CellState] = []
            for c in range(new_width):
                row.append(self._grid[r][c] if (r < self._height and c < self._width) else CellState.UNKNOWN)
            resized.append(row)
        self._width = new_width
        self._height = new_height
        self._grid = resized

    def get_row(self, r: int) -> list[CellState]:
        if not (0 <= r < self._height):
            raise BoardValidationError(f"Row index {r} out of range (0..{self._height - 1}).")
        return self._grid[r][:]

    def get_column(self, c: int) -> list[CellState]:
        if not (0 <= c < self._width):
            raise BoardValidationError(f"Column index {c} out of range (0..{self._width - 1}).")
        return [self._grid[r][c] for r in range(self._height)]

    def count_determined(self) -> int:
        return sum(1 for row in self._grid for cell in row if cell != CellState.UNKNOWN)

    def is_fully_determined(self) -> bool:
        return all(cell != CellState.UNKNOWN for row in self._grid for cell in row)

    def to_state_grid(self) -> list[list[str]]:
        return [[cell.value for cell in row] for row in self._grid]

    def to_binary_grid(self) -> list[list[int]]:
        """Treat FILLED as 1 and EMPTY/UNKNOWN as 0 (used for Creator answers)."""
        return [[1 if cell == CellState.FILLED else 0 for cell in row] for row in self._grid]
