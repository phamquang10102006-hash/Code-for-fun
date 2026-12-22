"""ConnectionValidator: checks directional & wrap-around paths between two cells."""

from __future__ import annotations

from .board_manager import BoardManager, CellPos


class ConnectionValidator:
    """Validates whether two distinct occupied cells can connect without crossing numbers."""

    DIRECTIONS = ("horizontal", "vertical", "diagonal_lr", "diagonal_rl", "wrap_around")

    @staticmethod
    def check_connection(board: BoardManager, p1: CellPos, p2: CellPos) -> list[str]:
        """Return list of valid connection directions between p1 and p2 (empty if invalid)."""
        if p1 == p2:
            return []
        if not board.in_bounds(p1) or not board.in_bounds(p2):
            return []
        if board.get(p1[0], p1[1]) is None or board.get(p2[0], p2[1]) is None:
            return []

        r1, c1 = p1
        r2, c2 = p2
        dr = r2 - r1
        dc = c2 - c1

        directions: list[str] = []

        # Horizontal: same row
        if dr == 0:
            step = 1 if dc > 0 else -1
            if all(board.get(r1, c) is None for c in range(c1 + step, c2, step)):
                directions.append("horizontal")

        # Vertical: same column
        if dc == 0:
            step = 1 if dr > 0 else -1
            if all(board.get(r, c1) is None for r in range(r1 + step, r2, step)):
                directions.append("vertical")

        # Diagonal left-to-right (dr == dc) and right-to-left (dr == -dc)
        if dr != 0 and abs(dr) == abs(dc):
            r_step = 1 if dr > 0 else -1
            c_step = 1 if dc > 0 else -1
            dist = abs(dr)
            if all(board.get(r1 + k * r_step, c1 + k * c_step) is None for k in range(1, dist)):
                if r_step == c_step:
                    directions.append("diagonal_lr")
                else:
                    directions.append("diagonal_rl")

        # Wrap-around: end of row (or after empty gap) to first number in a later row
        if r1 != r2:
            cols = board.cols
            i1 = r1 * cols + c1
            i2 = r2 * cols + c2
            lo, hi = (i1, i2) if i1 < i2 else (i2, i1)
            if all(board.get(idx // cols, idx % cols) is None for idx in range(lo + 1, hi)):
                directions.append("wrap_around")

        return directions

    @staticmethod
    def is_connected(board: BoardManager, p1: CellPos, p2: CellPos) -> bool:
        return len(ConnectionValidator.check_connection(board, p1, p2)) > 0
