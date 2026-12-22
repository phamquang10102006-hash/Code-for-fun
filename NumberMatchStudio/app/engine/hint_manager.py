"""HintManager: suggests valid pairs or recommends adding numbers without mutating the board."""

from __future__ import annotations

from .board_manager import BoardManager
from .number_appender import NumberAppender
from .pair_finder import PairFinder, ValidPair
from .score_manager import ScoreManager


class HintManager:
    """Provides non-destructive hints with optional limit and score penalty."""

    @staticmethod
    def _rank_pair(board: BoardManager, pair: ValidPair) -> tuple[int, int, int]:
        # Prefer pairs whose removal clears a row, then shorter gap, then top-left order.
        r1, _ = pair.pos1
        r2, _ = pair.pos2
        grid = board.to_grid()
        rows_emitted = 0
        for r in {r1, r2}:
            non_empty = [c for c, val in enumerate(grid[r]) if val is not None]
            removed_in_r = [c for pr, c in (pair.pos1, pair.pos2) if pr == r]
            if len(non_empty) == len(removed_in_r):
                rows_emitted += 1
        return (-rows_emitted, pair.gap_cells, pair.pos1[0] * board.cols + pair.pos1[1])

    @classmethod
    def get_hint(
        cls,
        board: BoardManager,
        hints_used: int = 0,
        max_hints: int | None = None,
        adds_used: int = 0,
        max_adds: int = 0,
        current_score: int = 0,
        score_manager: ScoreManager | None = None,
    ) -> dict:
        if max_hints is not None and hints_used >= max_hints:
            return {
                "action": "hint_limit_reached",
                "pair": None,
                "hints_used": hints_used,
                "max_hints": max_hints,
                "score": current_score,
                "message": "Đã hết lượt gợi ý cho màn chơi này.",
            }

        pairs = PairFinder.find_all_pairs(board)
        if pairs:
            chosen = min(pairs, key=lambda p: cls._rank_pair(board, p))
            new_score = (
                score_manager.apply_hint_penalty(current_score)
                if score_manager is not None
                else current_score
            )
            return {
                "action": "highlight_pair",
                "pair": chosen.to_dict(),
                "hints_used": hints_used + 1,
                "max_hints": max_hints,
                "score": new_score,
                "message": f"Gợi ý ghép ({chosen.pos1[0] + 1},{chosen.pos1[1] + 1}) [{chosen.val1}] và ({chosen.pos2[0] + 1},{chosen.pos2[1] + 1}) [{chosen.val2}] ({chosen.reason}).",
            }

        if NumberAppender.can_append(board, adds_used, max_adds):
            return {
                "action": "suggest_add",
                "pair": None,
                "hints_used": hints_used + 1,
                "max_hints": max_hints,
                "score": current_score,
                "message": "Không còn cặp hợp lệ nào. Đề xuất nhấn Thêm số để tiếp tục!",
            }

        return {
            "action": "no_moves",
            "pair": None,
            "hints_used": hints_used,
            "max_hints": max_hints,
            "score": current_score,
            "message": "Không còn cặp hợp lệ và đã hết lượt thêm số.",
        }
