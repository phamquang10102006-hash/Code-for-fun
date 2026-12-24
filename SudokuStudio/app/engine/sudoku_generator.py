"""SudokuGenerator: generates valid full boards and unique-solution puzzles for 4×4, 9×9, 16×16."""

from __future__ import annotations

import random
import time
from typing import Any, Sequence

from .board_config import BoardConfig
from .difficulty_analyzer import DifficultyAnalyzer
from .sudoku_board import SudokuBoard
from .sudoku_solver import SudokuSolver
from .sudoku_validator import SudokuValidator


class SudokuGenerator:
    """Generates complete valid Sudoku boards and carves clues while verifying uniqueness."""

    _TARGET_EMPTY_RANGES: dict[int, dict[str, tuple[int, int]]] = {
        4: {
            "easy": (4, 6),
            "medium": (7, 9),
            "hard": (10, 11),
            "expert": (11, 12),
        },
        9: {
            "easy": (32, 41),
            "medium": (43, 50),
            "hard": (51, 56),
            "expert": (55, 62),
        },
        16: {
            "easy": (70, 100),
            "medium": (102, 132),
            "hard": (134, 154),
            "expert": (150, 172),
        },
    }

    @classmethod
    def generate_full_solution(
        cls,
        config: BoardConfig | None = None,
        *,
        size: int = 9,
        seed: int | None = None,
    ) -> list[list[str]]:
        """Generate a valid complete Sudoku board using canonical pattern + rule-preserving transforms."""
        cfg = config if config is not None else BoardConfig.for_size(size)
        rng = random.Random(seed)
        n = cfg.size
        br = cfg.box_rows
        bc = cfg.box_columns

        # Shuffle symbol mapping
        syms = list(cfg.symbols)
        rng.shuffle(syms)

        # Canonical mathematically valid base grid for any br × bc block layout
        base = [
            [syms[(bc * (r % br) + (r // br) + c) % n] for c in range(n)]
            for r in range(n)
        ]

        # Shuffle bands and rows within each band (row bands: bc groups of size br)
        bands = list(range(n // br))
        rng.shuffle(bands)
        row_order: list[int] = []
        for b in bands:
            inner = [b * br + offset for offset in range(br)]
            rng.shuffle(inner)
            row_order.extend(inner)
        row_shuffled = [base[r] for r in row_order]

        # Shuffle stacks and columns within each stack (col stacks: br groups of size bc)
        stacks = list(range(n // bc))
        rng.shuffle(stacks)
        col_order: list[int] = []
        for s in stacks:
            inner = [s * bc + offset for offset in range(bc)]
            rng.shuffle(inner)
            col_order.extend(inner)
        final_grid = [[row[c] for c in col_order] for row in row_shuffled]

        # Optional transpose when box is square (br == bc) for extra structural diversity
        if br == bc and rng.random() < 0.5:
            final_grid = [[final_grid[c][r] for c in range(n)] for r in range(n)]

        board = SudokuBoard(config=cfg, grid=final_grid)
        check = SudokuValidator.validate_board(board)
        if not check["completed"]:
            raise RuntimeError(f"Generated solution failed validation: {check}")
        return final_grid

    @classmethod
    def generate_puzzle(
        cls,
        config: BoardConfig | None = None,
        *,
        size: int = 9,
        difficulty: str = "easy",
        source_solution: Sequence[Sequence[Any]] | None = None,
        require_unique: bool = True,
        seed: int | None = None,
        timeout_seconds: float = 4.0,
        max_states_per_check: int = 15_000,
    ) -> dict[str, Any]:
        """Carve cells from a valid complete solution while enforcing uniqueness via SudokuSolver."""
        t_start = time.perf_counter()
        cfg = config if config is not None else BoardConfig.for_size(size)
        rng = random.Random(seed)
        n = cfg.size

        if source_solution is not None:
            sol_board = SudokuBoard(config=cfg, grid=source_solution)
            val_sol = SudokuValidator.validate_board(sol_board)
            if not val_sol["completed"]:
                raise ValueError(
                    f"Provided source_solution is not a valid completed {n}×{n} board ({val_sol['status']})."
                )
            solution = [[cell.value or "" for cell in row] for row in sol_board.cells]
        else:
            solution = cls.generate_full_solution(config=cfg, seed=seed)

        target_diff = difficulty.lower().strip()
        if target_diff not in ("easy", "medium", "hard", "expert"):
            target_diff = "medium"

        ranges = cls._TARGET_EMPTY_RANGES.get(n)
        if ranges and target_diff in ranges:
            min_empty, max_empty = ranges[target_diff]
        else:
            total = n * n
            ratios = {"easy": (0.38, 0.48), "medium": (0.49, 0.59), "hard": (0.60, 0.68), "expert": (0.66, 0.74)}
            r_lo, r_hi = ratios.get(target_diff, (0.45, 0.55))
            min_empty, max_empty = int(total * r_lo), int(total * r_hi)

        # For 16×16, keep uniqueness solver budget tight so carving stays responsive
        check_timeout = 0.25 if n == 16 else 0.6
        if target_diff in ("hard", "expert") and n <= 9:
            allow_bt = True
        elif n == 16 and target_diff in ("easy", "medium"):
            # Fast pure-logic uniqueness check ensures easy/medium 16×16 puzzles are cleanly logic-solvable
            allow_bt = False
        else:
            allow_bt = True

        puzzle: list[list[str | None]] = [list(row) for row in solution]
        coords = [(r, c) for r in range(n) for c in range(n)]
        rng.shuffle(coords)

        empty_count = 0
        for r, c in coords:
            if empty_count >= max_empty:
                break
            if (time.perf_counter() - t_start) >= timeout_seconds:
                break

            saved = puzzle[r][c]
            puzzle[r][c] = None

            if require_unique:
                res = SudokuSolver.solve(
                    config=cfg,
                    grid=puzzle,
                    max_states=max_states_per_check,
                    timeout_seconds=check_timeout,
                    max_solutions=2,
                    record_steps=False,
                    allow_backtracking=allow_bt,
                )
                if res.status != "UNIQUE_SOLUTION":
                    puzzle[r][c] = saved
                    continue

            empty_count += 1

        analysis = DifficultyAnalyzer.analyze(
            config=cfg,
            grid=puzzle,
            max_states=max(max_states_per_check, 20_000),
            timeout_seconds=max(1.5, timeout_seconds / 2),
        )

        # Keep uniqueness check authoritative
        has_unique = bool(analysis["hasUniqueSolution"])
        return {
            "config": cfg.to_dict(),
            "size": cfg.size,
            "boxRows": cfg.box_rows,
            "boxColumns": cfg.box_columns,
            "symbols": list(cfg.symbols),
            "puzzle": puzzle,
            "solution": solution,
            "requestedDifficulty": target_diff,
            "difficulty": analysis["difficulty"],
            "emptyCellCount": empty_count,
            "requiredTechniques": analysis["requiredTechniques"],
            "hasUniqueSolution": has_unique,
            "targetRange": [min_empty, max_empty],
            "elapsedMs": round((time.perf_counter() - t_start) * 1000.0, 2),
        }
