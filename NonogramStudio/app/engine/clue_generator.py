"""ClueGenerator: computes canonical []-normalized Nonogram clues from board state."""

from __future__ import annotations

from typing import Sequence

from .board_manager import BoardManager
from .cell_manager import CellState


class ClueGenerator:
    """Generates row and column clues where an all-white line is canonically []."""

    @staticmethod
    def extract_line_clues(line: Sequence[CellState | int | None]) -> list[int]:
        """Convert a line of cells into consecutive FILLED block lengths ([] if none)."""
        clues: list[int] = []
        run = 0
        for cell in line:
            is_filled = cell == CellState.FILLED or cell == 1
            if is_filled:
                run += 1
            elif run > 0:
                clues.append(run)
                run = 0
        if run > 0:
            clues.append(run)
        return clues

    @classmethod
    def generate_row_clues(cls, board: BoardManager) -> list[list[int]]:
        return [cls.extract_line_clues(board.get_row(r)) for r in range(board.height)]

    @classmethod
    def GenerateRowClues(cls, board: BoardManager) -> list[list[int]]:
        return cls.generate_row_clues(board)

    @classmethod
    def generate_column_clues(cls, board: BoardManager) -> list[list[int]]:
        return [cls.extract_line_clues(board.get_column(c)) for c in range(board.width)]

    @classmethod
    def GenerateColumnClues(cls, board: BoardManager) -> list[list[int]]:
        return cls.generate_column_clues(board)

    @classmethod
    def generate_clues(cls, board: BoardManager) -> dict:
        return {
            "width": board.width,
            "height": board.height,
            "rows": cls.generate_row_clues(board),
            "columns": cls.generate_column_clues(board),
        }

    @staticmethod
    def evaluate_hidden_clues(
        board: BoardManager,
        *,
        enabled: bool = False,
        threshold: int = 3,
        hidden_rows: Sequence[int] = (),
        hidden_columns: Sequence[int] = (),
    ) -> dict:
        """Compute which hidden rows/columns have reached at least `threshold` marked cells."""
        req = max(1, int(threshold))
        hidden_row_set = {int(r) for r in hidden_rows if 0 <= int(r) < board.height} if enabled else set()
        hidden_col_set = {int(c) for c in hidden_columns if 0 <= int(c) < board.width} if enabled else set()

        row_marked_counts = [
            sum(1 for cell in board.get_row(r) if cell != CellState.UNKNOWN)
            for r in range(board.height)
        ]
        column_marked_counts = [
            sum(1 for cell in board.get_column(c) if cell != CellState.UNKNOWN)
            for c in range(board.width)
        ]

        row_req = min(req, board.width) if board.width > 0 else req
        col_req = min(req, board.height) if board.height > 0 else req

        rows_revealed = [
            (r not in hidden_row_set) or (row_marked_counts[r] >= row_req)
            for r in range(board.height)
        ]
        columns_revealed = [
            (c not in hidden_col_set) or (column_marked_counts[c] >= col_req)
            for c in range(board.width)
        ]

        return {
            "enabled": bool(enabled),
            "threshold": req,
            "hidden_rows": sorted(hidden_row_set),
            "hidden_columns": sorted(hidden_col_set),
            "row_marked_counts": row_marked_counts,
            "column_marked_counts": column_marked_counts,
            "rows_revealed": rows_revealed,
            "columns_revealed": columns_revealed,
        }
