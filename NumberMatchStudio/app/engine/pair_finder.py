"""PairFinder: discovers all valid matchable pairs and connection metadata on a board."""

from __future__ import annotations

from dataclasses import dataclass

from .board_manager import BoardManager, CellPos
from .pair_validator import PairValidator


@dataclass(frozen=True)
class ValidPair:
    """Represents one valid matchable pair and its connection details."""

    pos1: CellPos
    pos2: CellPos
    val1: int
    val2: int
    directions: tuple[str, ...]
    reason: str
    gap_cells: int

    def to_dict(self) -> dict:
        return {
            "pos1": [self.pos1[0], self.pos1[1]],
            "pos2": [self.pos2[0], self.pos2[1]],
            "val1": self.val1,
            "val2": self.val2,
            "directions": list(self.directions),
            "reason": self.reason,
            "gap_cells": self.gap_cells,
        }


class PairFinder:
    """Finds all valid pairs on the current board in deterministic reading order."""

    _FORWARD_RAYS: tuple[tuple[int, int, str], ...] = (
        (0, 1, "horizontal"),
        (1, 0, "vertical"),
        (1, 1, "diagonal_lr"),
        (1, -1, "diagonal_rl"),
    )

    @classmethod
    def find_all_pairs(cls, board: BoardManager) -> list[ValidPair]:
        rows = board.rows
        cols = board.cols
        if rows == 0 or cols == 0:
            return []

        occupied = board.occupied_positions()
        if len(occupied) < 2:
            return []

        # Map pair (pos1, pos2) with pos1 < pos2 -> collected directions and min gap
        pair_map: dict[tuple[CellPos, CellPos], tuple[list[str], int]] = {}

        for idx, pos1 in enumerate(occupied):
            r1, c1 = pos1
            v1 = board.get(r1, c1)
            assert v1 is not None

            # 1. Check 4 forward rays from (r1, c1)
            for dr, dc, dir_name in cls._FORWARD_RAYS:
                step = 1
                while True:
                    nr = r1 + dr * step
                    nc = c1 + dc * step
                    if not (0 <= nr < rows and 0 <= nc < cols):
                        break
                    v2 = board.get(nr, nc)
                    if v2 is not None:
                        if PairValidator.is_valid_pair(v1, v2):
                            key = (pos1, (nr, nc))
                            gap = step - 1
                            if key not in pair_map:
                                pair_map[key] = ([dir_name], gap)
                            else:
                                pair_map[key][0].append(dir_name)
                        break
                    step += 1

            # 2. Check immediate next occupied cell in row-major order for wrap_around
            if idx + 1 < len(occupied):
                pos2 = occupied[idx + 1]
                r2, c2 = pos2
                if r2 != r1:
                    v2 = board.get(r2, c2)
                    assert v2 is not None
                    if PairValidator.is_valid_pair(v1, v2):
                        key = (pos1, pos2)
                        wrap_gap = (r2 * cols + c2) - (r1 * cols + c1) - 1
                        if key not in pair_map:
                            pair_map[key] = (["wrap_around"], wrap_gap)
                        else:
                            pair_map[key][0].append("wrap_around")

        results: list[ValidPair] = []
        for (pos1, pos2), (dirs, gap) in pair_map.items():
            v1 = board.get(pos1[0], pos1[1])
            v2 = board.get(pos2[0], pos2[1])
            assert v1 is not None and v2 is not None
            reason = PairValidator.explain_pair(v1, v2) or "valid"
            results.append(
                ValidPair(
                    pos1=pos1,
                    pos2=pos2,
                    val1=v1,
                    val2=v2,
                    directions=tuple(dirs),
                    reason=reason,
                    gap_cells=gap,
                )
            )
        return results

    @classmethod
    def analyze_board(cls, board: BoardManager, adds_used: int = 0, max_adds: int = 0) -> dict:
        pairs = cls.find_all_pairs(board)
        dir_counts: dict[str, int] = {}
        for pair in pairs:
            for d in pair.directions:
                dir_counts[d] = dir_counts.get(d, 0) + 1

        remaining_adds = max(0, max_adds - adds_used)
        return {
            "rows": board.rows,
            "cols": board.cols,
            "remaining_numbers": board.remaining_count(),
            "empty_cells": board.empty_count(),
            "valid_pair_count": len(pairs),
            "direction_counts": dir_counts,
            "adds_used": adds_used,
            "max_adds": max_adds,
            "remaining_adds": remaining_adds,
            "can_add_numbers": remaining_adds > 0 and board.remaining_count() > 0,
            "valid_pairs": [p.to_dict() for p in pairs],
        }
