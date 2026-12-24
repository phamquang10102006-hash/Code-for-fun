"""SudokuEngine: core UI-free coordinator for Sudoku board state, rules, conflicts, and candidates."""

from __future__ import annotations

from typing import Any, Sequence

from .board_config import BoardConfig
from .candidate_manager import CandidateManager
from .sudoku_board import InvalidGivenError, SudokuBoard
from .sudoku_validator import SudokuValidator, ValidationCode


class SudokuEngine:
    """High-level Sudoku core orchestrating board, validation, candidates, and unit queries."""

    def __init__(
        self,
        config: BoardConfig | None = None,
        *,
        size: int = 9,
        puzzle: Sequence[Sequence[Any]] | None = None,
        compat: bool = True,
    ) -> None:
        cfg = config if config is not None else BoardConfig.for_size(size)
        self.board = SudokuBoard(
            config=cfg,
            grid=puzzle,
            mark_initial_as_given=puzzle is not None,
            compat=compat,
        )
        self.candidates = CandidateManager(self.board)

    @property
    def config(self) -> BoardConfig:
        return self.board.config

    @property
    def size(self) -> int:
        return self.board.size

    def get_box_coords(self, r: int, c: int) -> tuple[int, int]:
        return self.board.get_box_coords(r, c)

    def get_box_index(self, r: int, c: int) -> int:
        return self.board.get_box_index(r, c)

    def get_row(self, r: int) -> list[str | None]:
        return self.board.get_row(r)

    def get_column(self, c: int) -> list[str | None]:
        return self.board.get_column(c)

    def get_box(self, box_r: int, box_c: int) -> list[str | None]:
        return self.board.get_box(box_r, box_c)

    def check_placement(self, r: int, c: int, raw_value: Any, *, compat: bool = True) -> dict[str, Any]:
        return SudokuValidator.validate_placement(self.board, r, c, raw_value, compat=compat)

    def set_cell(
        self,
        r: int,
        c: int,
        raw_value: Any,
        *,
        force: bool = False,
        compat: bool = True,
    ) -> dict[str, Any]:
        """Set or clear a cell value (rejects given-cell edits with INVALID_GIVEN unless forced)."""
        if self.board.is_given(r, c) and not force:
            raise InvalidGivenError(
                f"[{ValidationCode.INVALID_GIVEN.value}] Given cell at ({r + 1}, {c + 1}) cannot be edited."
            )

        placement = SudokuValidator.validate_placement(self.board, r, c, raw_value, compat=compat)
        if ValidationCode.INVALID_SYMBOL.value in placement["codes"]:
            raise ValueError(placement["conflicts"][0]["message"])

        normalized = placement["normalized_value"]
        self.board.set_value(r, c, normalized, force=force, compat=False)
        self.candidates.refresh_all(self.board)
        validation = self.validate_board()
        return {
            "r": r,
            "c": c,
            "value": normalized,
            "placement_valid": placement["valid"],
            "placement_codes": placement["codes"],
            "validation": validation,
        }

    def clear_cell(self, r: int, c: int, *, force: bool = False) -> dict[str, Any]:
        return self.set_cell(r, c, None, force=force)

    def set_given(self, r: int, c: int, raw_value: Any, *, compat: bool = True) -> dict[str, Any]:
        """Creator/setup helper to set and lock a given cell (or unlock if None)."""
        res = self.set_cell(r, c, raw_value, force=True, compat=compat)
        self.board.mark_given(r, c, res["value"] is not None)
        return res

    def validate_board(self) -> dict[str, Any]:
        return SudokuValidator.validate_board(self.board)

    def is_valid(self) -> bool:
        return bool(self.validate_board()["valid"])

    def is_completed(self) -> bool:
        return bool(self.validate_board()["completed"])

    def get_cell_candidates(self, r: int, c: int) -> list[str]:
        return sorted(
            self.candidates.get_candidates(r, c),
            key=lambda s: self.board.symbols.index(s),
        )

    def export_canonical_grid(self) -> list[list[str | None]]:
        return self.board.to_canonical_grid()
