"""NumberAppender: extracts remaining numbers and appends them without overwriting used footprints."""

from __future__ import annotations

from .board_manager import BoardManager


class AddLimitExceededError(ValueError):
    """Raised when attempting to append numbers past the configured limit."""


class NumberAppender:
    """Implements Number Match Add Numbers rule with selectable traversal/placement rules."""

    VALID_ORDERS = ("bottom_to_top", "top_to_bottom", "bottom_to_top_downward")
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
        """Collect remaining numbers according to the selected traversal order."""
        if append_order not in cls.VALID_ORDERS:
            raise ValueError(
                f"Unsupported append_order '{append_order}'. Allowed: {cls.VALID_ORDERS}"
            )
        sequence: list[int] = []
        grid = board.to_grid()
        row_indices = (
            range(len(grid) - 1, -1, -1)
            if append_order in ("bottom_to_top", "bottom_to_top_downward")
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
    def _append_upward_to_top(
        cls,
        grid: list[list[int | None]],
        used: list[list[bool]],
        cols: int,
        sequence: list[int],
        append_placement: str,
    ) -> tuple[list[list[int | None]], list[list[bool]]]:
        """Continue after the top row's active/used footprint, then stack new rows upward."""
        new_grid = [row[:] for row in grid]
        new_used = [row[:] for row in used]
        seq_idx = 0

        if append_placement == "after_last_number" and new_grid:
            top_row = new_grid[0]
            top_used = new_used[0]
            # Respect used footprints: never overwrite a cell that was cleared from gameplay.
            last_footprint_col = -1
            for c in range(cols - 1, -1, -1):
                if top_row[c] is not None or top_used[c]:
                    last_footprint_col = c
                    break
            for c in range(last_footprint_col + 1, cols):
                if seq_idx >= len(sequence):
                    break
                top_row[c] = sequence[seq_idx]
                top_used[c] = False
                seq_idx += 1

        remaining = sequence[seq_idx:]
        if remaining:
            chunks: list[list[int | None]] = []
            used_chunks: list[list[bool]] = []
            for start in range(0, len(remaining), cols):
                chunk: list[int | None] = list(remaining[start : start + cols])
                while len(chunk) < cols:
                    chunk.append(None)
                chunks.append(chunk)
                used_chunks.append([False] * cols)
            new_grid = list(reversed(chunks)) + new_grid
            new_used = list(reversed(used_chunks)) + new_used

        return new_grid, new_used

    @classmethod
    def _append_downward_to_bottom(
        cls,
        board: BoardManager,
        grid: list[list[int | None]],
        used: list[list[bool]],
        cols: int,
        sequence: list[int],
        append_placement: str,
    ) -> tuple[list[list[int | None]], list[list[bool]]]:
        """Continue strictly after the last active/used cell and append new rows at the bottom."""
        last_fp = board.last_footprint_position()
        assert last_fp is not None

        new_grid = [row[:] for row in grid]
        new_used = [row[:] for row in used]
        if append_placement == "new_row":
            start_idx = (last_fp[0] + 1) * cols
        else:
            start_idx = last_fp[0] * cols + last_fp[1] + 1

        for offset, val in enumerate(sequence):
            target_idx = start_idx + offset
            target_r = target_idx // cols
            target_c = target_idx % cols
            while target_r >= len(new_grid):
                new_grid.append([None] * cols)
                new_used.append([False] * cols)
            new_grid[target_r][target_c] = val
            new_used[target_r][target_c] = False

        return new_grid, new_used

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
        cols = board.cols
        grid = board.to_grid()
        used = board.to_used_grid()

        if append_order == "bottom_to_top":
            new_grid, new_used = cls._append_upward_to_top(grid, used, cols, sequence, append_placement)
        else:
            new_grid, new_used = cls._append_downward_to_bottom(board, grid, used, cols, sequence, append_placement)

        return BoardManager(new_grid, cols=cols, used=new_used), sequence, adds_used + 1
