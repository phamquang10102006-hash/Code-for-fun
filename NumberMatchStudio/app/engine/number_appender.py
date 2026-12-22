"""NumberAppender: extracts remaining numbers and appends them with configurable order/placement."""

from __future__ import annotations

from .board_manager import BoardManager


class AddLimitExceededError(ValueError):
    """Raised when attempting to append numbers past the configured limit."""


class NumberAppender:
    """Implements Number Match Add Numbers rule with selectable traversal order and placement."""

    VALID_ORDERS = ("bottom_to_top", "top_to_bottom")
    VALID_PLACEMENTS = ("after_last_number", "new_row")

    @classmethod
    def validate_rules(cls, append_order: str, append_placement: str) -> None:
        if append_order not in cls.VALID_ORDERS:
            raise ValueError(
                f"Unsupported append_order '{append_order}'. Allowed: {cls.VALID_ORDERS}"
            )
        if append_placement not in cls.VALID_PLACEMENTS:
            raise ValueError(
                f"Unsupported append_placement '{append_placement}'. Allowed: {cls.VALID_PLACEMENTS}"
            )

    @classmethod
    def extract_sequence(
        cls,
        board: BoardManager,
        append_order: str = "bottom_to_top",
    ) -> list[int]:
        """Collect remaining numbers using bottom_to_top (default) or top_to_bottom row order."""
        if append_order not in cls.VALID_ORDERS:
            raise ValueError(
                f"Unsupported append_order '{append_order}'. Allowed: {cls.VALID_ORDERS}"
            )
        sequence: list[int] = []
        grid = board.to_grid()
        row_indices = (
            range(len(grid) - 1, -1, -1)
            if append_order == "bottom_to_top"
            else range(len(grid))
        )
        for r in row_indices:
            for cell in grid[r]:
                if cell is not None:
                    sequence.append(cell)
        return sequence

    @staticmethod
    def can_append(board: BoardManager, adds_used: int, max_adds: int) -> bool:
        return adds_used < max_adds and board.remaining_count() > 0

    @classmethod
    def append_numbers(
        cls,
        board: BoardManager,
        adds_used: int,
        max_adds: int,
        append_order: str = "bottom_to_top",
        append_placement: str = "after_last_number",
    ) -> tuple[BoardManager, list[int], int]:
        """Return (new_board, appended_sequence, new_adds_used)."""
        cls.validate_rules(append_order, append_placement)
        if adds_used >= max_adds:
            raise AddLimitExceededError(
                f"Add numbers limit reached ({adds_used}/{max_adds})."
            )
        if board.remaining_count() == 0:
            raise AddLimitExceededError("Cannot add numbers when the board is already empty.")

        sequence = cls.extract_sequence(board, append_order=append_order)
        last_pos = board.last_occupied_position()
        assert last_pos is not None

        cols = board.cols
        new_grid = board.to_grid()
        if append_placement == "new_row":
            start_idx = (last_pos[0] + 1) * cols
        else:
            start_idx = last_pos[0] * cols + last_pos[1] + 1

        for offset, val in enumerate(sequence):
            target_idx = start_idx + offset
            target_r = target_idx // cols
            target_c = target_idx % cols
            while target_r >= len(new_grid):
                new_grid.append([None] * cols)
            new_grid[target_r][target_c] = val

        return BoardManager(new_grid, cols=cols), sequence, adds_used + 1
