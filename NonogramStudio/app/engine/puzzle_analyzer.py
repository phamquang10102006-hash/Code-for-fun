"""PuzzleAnalyzer: summarizes Nonogram solvability, uniqueness, and deterministic deductions."""

from __future__ import annotations

from typing import Sequence

from .board_manager import BoardManager
from .cell_manager import CellState
from .puzzle_solver import PuzzleSolver, SolverResult


class PuzzleAnalyzer:
    """High-level analysis facade over PuzzleSolver for Creator and Solver inspection."""

    @staticmethod
    def check_uniqueness(
        width: int,
        height: int,
        rows: Sequence[Sequence[int]],
        columns: Sequence[Sequence[int]],
        max_states: int = 100_000,
        timeout_seconds: float = 10.0,
        max_line_patterns: int = 50_000,
    ) -> SolverResult:
        """Stop early once 2 solutions are found to classify unique vs multiple vs unsolvable."""
        return PuzzleSolver.solve(
            width=width,
            height=height,
            rows=rows,
            columns=columns,
            max_states=max_states,
            timeout_seconds=timeout_seconds,
            max_solutions=2,
            max_line_patterns=max_line_patterns,
            record_steps=False,
        )

    @staticmethod
    def find_logically_certain_cells(
        width: int,
        height: int,
        rows: Sequence[Sequence[int]],
        columns: Sequence[Sequence[int]],
        current_board: BoardManager | None = None,
    ) -> dict:
        """Compute cells uniquely forced from current clues + known cells without guessing."""
        board = current_board.clone() if current_board is not None else BoardManager(width=width, height=height)
        before = board.clone()
        steps = []
        ok, _ = PuzzleSolver.propagate(
            board,
            rows,
            columns,
            record_steps=True,
            steps_out=steps,
        )
        forced_filled: list[list[int]] = []
        forced_empty: list[list[int]] = []
        if ok:
            for r in range(height):
                for c in range(width):
                    if before.get_cell_state(r, c) == CellState.UNKNOWN:
                        st = board.get_cell_state(r, c)
                        if st == CellState.FILLED:
                            forced_filled.append([r, c])
                        elif st == CellState.EMPTY:
                            forced_empty.append([r, c])

        return {
            "consistent": ok,
            "forced_filled": forced_filled,
            "forced_empty": forced_empty,
            "deduction_steps": [s.to_dict() for s in steps],
        }
