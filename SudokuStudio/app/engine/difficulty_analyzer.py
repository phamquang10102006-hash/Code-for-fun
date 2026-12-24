"""DifficultyAnalyzer: combines size-specific empty-cell thresholds and Solver techniques."""

from __future__ import annotations

from typing import Any, Sequence

from .board_config import BoardConfig
from .sudoku_board import SudokuBoard
from .sudoku_solver import SudokuSolver


class DifficultyAnalyzer:
    """Classifies Sudoku difficulty from both per-size empty ratios and Solver logic depth."""

    _SIZE_THRESHOLDS: dict[int, dict[str, int]] = {
        # size -> inclusive upper bounds for easy/medium/hard empty counts
        4: {"easy_max": 6, "medium_max": 9, "hard_max": 11},
        9: {"easy_max": 41, "medium_max": 50, "hard_max": 56},
        16: {"easy_max": 100, "medium_max": 132, "hard_max": 156},
    }

    _TECHNIQUE_TIER: dict[str, int] = {
        "NAKED_SINGLE": 1,
        "HIDDEN_SINGLE": 1,
        "NAKED_PAIR": 2,
        "HIDDEN_PAIR": 2,
        "POINTING_PAIR": 2,
        "BOX_LINE_REDUCTION": 2,
        "X_WING": 3,
        "BACKTRACKING_GUESS": 4,
    }

    @classmethod
    def empty_tier_for_size(cls, size: int, empty_count: int) -> int:
        """Compute 1..4 empty-cell tier using size-specific thresholds (never shared across sizes)."""
        total = size * size
        if size in cls._SIZE_THRESHOLDS:
            t = cls._SIZE_THRESHOLDS[size]
            if empty_count <= t["easy_max"]:
                return 1
            if empty_count <= t["medium_max"]:
                return 2
            if empty_count <= t["hard_max"]:
                return 3
            return 4

        ratio = (empty_count / total) if total else 0.0
        if ratio <= 0.48:
            return 1
        if ratio <= 0.60:
            return 2
        if ratio <= 0.70:
            return 3
        return 4

    @classmethod
    def analyze(
        cls,
        *,
        config: BoardConfig | None = None,
        size: int | None = None,
        grid: Sequence[Sequence[Any]] | None = None,
        board: SudokuBoard | None = None,
        max_states: int = 30_000,
        timeout_seconds: float = 4.0,
    ) -> dict[str, Any]:
        """Run Solver and classify puzzle difficulty using both empty metrics and required techniques."""
        if board is not None:
            work_board = board.clone()
            cfg = work_board.config
        else:
            cfg = config if config is not None else BoardConfig.for_size(size or (len(grid) if grid else 9))
            work_board = SudokuBoard(config=cfg, grid=grid)

        total_cells = cfg.size * cfg.size
        empty_count = work_board.count_empty()
        empty_ratio = round(empty_count / total_cells, 4) if total_cells else 0.0

        solver_res = SudokuSolver.solve(
            board=work_board,
            max_states=max_states,
            timeout_seconds=timeout_seconds,
            max_solutions=2,
            record_steps=True,
        )

        techniques = solver_res.required_techniques
        tech_tier = max(
            (cls._TECHNIQUE_TIER.get(t, 1) for t in techniques),
            default=1,
        )
        empty_tier = cls.empty_tier_for_size(cfg.size, empty_count)

        # Combine technique complexity & size-specific empty tier:
        # Higher required logic technique elevates difficulty even with moderate empty counts,
        # while pure singles never jump straight to hard/expert on empty count alone.
        if solver_res.status == "INVALID_INPUT" or solver_res.status == "NO_SOLUTION":
            difficulty = "custom"
        elif solver_res.used_backtracking or tech_tier >= 4:
            difficulty = "expert"
        elif tech_tier == 3:
            difficulty = "expert" if empty_tier >= 4 else "hard"
        elif tech_tier == 2:
            difficulty = "hard" if empty_tier >= 3 else "medium"
        else:
            difficulty = "medium" if empty_tier >= 2 else "easy"

        return {
            "size": cfg.size,
            "emptyCellCount": empty_count,
            "emptyRatio": empty_ratio,
            "emptyTier": empty_tier,
            "techniqueTier": tech_tier,
            "requiredTechniques": techniques,
            "stepCount": len(solver_res.steps),
            "usedBacktracking": solver_res.used_backtracking,
            "status": solver_res.status,
            "hasUniqueSolution": solver_res.status == "UNIQUE_SOLUTION",
            "difficulty": difficulty,
            "solutions": solver_res.solutions,
            "elapsedMs": round(solver_res.elapsed_ms, 3),
        }
