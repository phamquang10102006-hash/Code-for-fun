"""SudokuCell: cell state container protecting given clues and separating notes from values."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable


@dataclass
class SudokuCell:
    """Represents a single cell on a SudokuBoard."""

    row: int
    col: int
    value: str | None = None
    is_given: bool = False
    candidates: set[str] = field(default_factory=set)
    notes: set[str] = field(default_factory=set)

    @property
    def is_empty(self) -> bool:
        return self.value is None

    def set_value(self, value: str | None, *, force: bool = False) -> None:
        if self.is_given and not force:
            raise PermissionError(
                f"Cannot modify given cell at ({self.row}, {self.col})."
            )
        self.value = value
        if value is not None:
            self.notes.clear()

    def clear(self, *, force: bool = False) -> None:
        self.set_value(None, force=force)

    def set_notes(self, notes: Iterable[str]) -> None:
        self.notes = set(notes)

    def toggle_note(self, symbol: str) -> bool:
        """Toggle a candidate note on an empty cell; returns True if now present."""
        if self.value is not None:
            return False
        if symbol in self.notes:
            self.notes.remove(symbol)
            return False
        self.notes.add(symbol)
        return True

    def clone(self) -> "SudokuCell":
        return SudokuCell(
            row=self.row,
            col=self.col,
            value=self.value,
            is_given=self.is_given,
            candidates=set(self.candidates),
            notes=set(self.notes),
        )

    def to_dict(self) -> dict:
        return {
            "row": self.row,
            "col": self.col,
            "value": self.value,
            "isGiven": self.is_given,
            "notes": sorted(self.notes),
        }
