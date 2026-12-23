"""CellManager: defines CellState (UNKNOWN, FILLED, EMPTY) and state transitions."""

from __future__ import annotations

from enum import Enum
from typing import Iterable


class CellState(str, Enum):
    """Three-valued Nonogram cell state."""

    UNKNOWN = "UNKNOWN"
    FILLED = "FILLED"
    EMPTY = "EMPTY"


class CellManager:
    """Validates, parses, cycles, and converts cell states."""

    _CYCLE_ORDER: tuple[CellState, ...] = (
        CellState.UNKNOWN,
        CellState.FILLED,
        CellState.EMPTY,
    )

    @staticmethod
    def parse_state(raw: CellState | str | int | None) -> CellState:
        if isinstance(raw, CellState):
            return raw
        if raw is None or raw == "?" or raw == "UNKNOWN":
            return CellState.UNKNOWN
        if isinstance(raw, bool):
            raise ValueError(f"Boolean value {raw!r} is not a valid Nonogram CellState.")
        if raw == 1 or raw == "#" or raw == "FILLED":
            return CellState.FILLED
        if raw == 0 or raw == "X" or raw == "x" or raw == "." or raw == "EMPTY":
            return CellState.EMPTY
        raise ValueError(f"Invalid Nonogram cell state: {raw!r}")

    @classmethod
    def cycle_state(cls, current: CellState) -> CellState:
        idx = cls._CYCLE_ORDER.index(current)
        return cls._CYCLE_ORDER[(idx + 1) % len(cls._CYCLE_ORDER)]

    @staticmethod
    def to_binary(state: CellState) -> int | None:
        if state == CellState.FILLED:
            return 1
        if state == CellState.EMPTY:
            return 0
        return None

    @staticmethod
    def to_symbol(state: CellState) -> str:
        if state == CellState.FILLED:
            return "#"
        if state == CellState.EMPTY:
            return "X"
        return "."

    @staticmethod
    def apply_paint_stroke(
        board: "BoardManager",
        coordinates: Iterable[tuple[int, int]],
        target_state: CellState,
        visited: set[tuple[int, int]] | None = None,
    ) -> list[tuple[int, int]]:
        """Paint multiple cells at most once per gesture stroke; returns cells actually changed."""
        seen = visited if visited is not None else set()
        changed: list[tuple[int, int]] = []
        for pos in coordinates:
            if pos in seen:
                continue
            seen.add(pos)
            r, c = pos
            if board.in_bounds(r, c) and board.get_cell_state(r, c) != target_state:
                board.set_cell_state(r, c, target_state)
                changed.append(pos)
        return changed
