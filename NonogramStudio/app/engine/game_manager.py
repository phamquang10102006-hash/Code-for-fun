"""GameManager: manages Nonogram gameplay, Puzzle vs Answer validation, progress, and scoring."""

from __future__ import annotations

from typing import Any, Sequence

from .board_manager import BoardManager, BoardValidationError
from .cell_manager import CellManager, CellState
from .clue_generator import ClueGenerator
from .clue_validator import ClueValidator
from .puzzle_solver import PuzzleSolver
from .score_manager import ScoreManager, ScoringConfig


class GameManager:
    """Controls live Nonogram gameplay state, error detection, progress, and scoring."""

    VALID_MODES = ("puzzle", "answer")

    def __init__(
        self,
        width: int,
        height: int,
        rows: Sequence[Sequence[int]],
        columns: Sequence[Sequence[int]],
        original_answer: Sequence[Sequence[int]] | None = None,
        scoring_config: ScoringConfig | None = None,
        validation_mode: str = "puzzle",
        check_errors_immediately: bool = True,
        initial_board: BoardManager | None = None,
        hints_used: int = 0,
        error_count: int = 0,
        prev_contradicting_cells: Sequence[Sequence[int]] | None = None,
        hidden_clues_enabled: bool = False,
        hidden_reveal_threshold: int = 3,
        hidden_rows: Sequence[int] = (),
        hidden_columns: Sequence[int] = (),
    ) -> None:
        validated = ClueValidator.validate_clues(width, height, rows, columns, compat_zero=True)
        self.width: int = validated["width"]
        self.height: int = validated["height"]
        self.rows: list[list[int]] = validated["rows"]
        self.columns: list[list[int]] = validated["columns"]
        self.original_answer: list[list[int]] | None = (
            [list(r) for r in original_answer] if original_answer is not None else None
        )

        if validation_mode not in self.VALID_MODES:
            raise ValueError(f"Unsupported validation_mode: {validation_mode}")
        if validation_mode == "answer" and self.original_answer is None:
            raise ValueError("Answer Validation mode requires an original answer on this level.")

        self.validation_mode = validation_mode
        self.check_errors_immediately = bool(check_errors_immediately)
        self.score_manager = ScoreManager(scoring_config or ScoringConfig())
        self.board = (
            initial_board.clone()
            if initial_board is not None
            else BoardManager(width=self.width, height=self.height)
        )
        self.hints_used = max(0, int(hints_used))
        self.error_count = max(0, int(error_count))
        self.has_active_contradiction = False
        self.contradicting_cells: list[list[int]] = (
            [list(p) for p in prev_contradicting_cells] if prev_contradicting_cells else []
        )
        self.hidden_clues_enabled = bool(hidden_clues_enabled)
        self.hidden_reveal_threshold = max(1, int(hidden_reveal_threshold))
        self.hidden_rows = list(hidden_rows)
        self.hidden_columns = list(hidden_columns)
        self._penalized_answer_cells: set[tuple[int, int, str]] = set()
        self._refresh_contradiction_state(record_new_error=False, changed_cells=[])

    def _is_puzzle_satisfiable(self, board: BoardManager) -> bool:
        """Fast DP propagation first; falls back to bounded CSP search if needed."""
        ok, _ = PuzzleSolver.propagate(board.clone(), self.rows, self.columns, record_steps=False)
        if not ok:
            return False
        res = PuzzleSolver.solve(
            width=self.width,
            height=self.height,
            rows=self.rows,
            columns=self.columns,
            initial_board=board,
            max_states=20_000,
            timeout_seconds=2.0,
            max_solutions=1,
            record_steps=False,
        )
        return res.status != "NO_SOLUTION"

    def _find_answer_conflicts(self, board: BoardManager) -> list[list[int]]:
        if self.original_answer is None:
            return []
        conflicts: list[list[int]] = []
        for r in range(self.height):
            for c in range(self.width):
                st = board.get_cell_state(r, c)
                if st == CellState.UNKNOWN:
                    continue
                expected = self.original_answer[r][c]
                if (st == CellState.FILLED and expected != 1) or (st == CellState.EMPTY and expected != 0):
                    conflicts.append([r, c])
        return conflicts

    def _refresh_contradiction_state(
        self,
        record_new_error: bool,
        changed_cells: list[tuple[int, int]],
    ) -> None:
        if not changed_cells and record_new_error:
            return

        if self.validation_mode == "answer":
            conflicts = self._find_answer_conflicts(self.board)
            self.contradicting_cells = conflicts
            self.has_active_contradiction = len(conflicts) > 0
            if record_new_error and conflicts:
                conflict_set = {(r, c) for r, c in conflicts}
                new_error = False
                for r, c in changed_cells:
                    if (r, c) in conflict_set:
                        sig = (r, c, self.board.get_cell_state(r, c).value)
                        if sig not in self._penalized_answer_cells:
                            self._penalized_answer_cells.add(sig)
                            new_error = True
                if new_error:
                    self.error_count += 1
            return

        # Default: Puzzle Validation (CSP satisfiability)
        was_contradicted = self.has_active_contradiction
        prev_bad = list(self.contradicting_cells)
        satisfiable = self._is_puzzle_satisfiable(self.board)
        if satisfiable:
            self.has_active_contradiction = False
            self.contradicting_cells = []
            return

        self.has_active_contradiction = True

        # Keep existing contradicting cells that are still non-UNKNOWN, plus newly broken ones
        prev_bad_coords = {
            (r, c)
            for r, c in prev_bad
            if self.board.in_bounds(r, c) and self.board.get_cell_state(r, c) != CellState.UNKNOWN
        }

        if not was_contradicted or not prev_bad_coords:
            self.contradicting_cells = [[r, c] for r, c in changed_cells] or list(prev_bad)
            if record_new_error:
                self.error_count += 1
            return

        # Test whether changed_cells introduce a NEW contradiction even when prior bad cells are ignored.
        cleaned_board = self.board.clone()
        for br, bc in prev_bad_coords:
            if (br, bc) not in set(changed_cells):
                cleaned_board.SetCellState(br, bc, CellState.UNKNOWN)

        if self._is_puzzle_satisfiable(cleaned_board):
            # New move is compatible with a valid solution; keep prior contradicting cells only.
            self.contradicting_cells = [[r, c] for r, c in sorted(prev_bad_coords)]
            return

        new_bad = prev_bad_coords | {
            (r, c)
            for r, c in changed_cells
            if self.board.get_cell_state(r, c) != CellState.UNKNOWN
        }
        self.contradicting_cells = [[r, c] for r, c in sorted(new_bad)]
        if record_new_error:
            added_new = False
            for r, c in changed_cells:
                if (r, c) not in prev_bad_coords and self.board.get_cell_state(r, c) != CellState.UNKNOWN:
                    sig = (r, c, self.board.get_cell_state(r, c).value)
                    if sig not in self._penalized_answer_cells:
                        self._penalized_answer_cells.add(sig)
                        added_new = True
            if added_new:
                self.error_count += 1

    def is_completed(self) -> bool:
        if self.validation_mode == "answer" and self.original_answer is not None:
            for r in range(self.height):
                for c in range(self.width):
                    st = self.board.get_cell_state(r, c)
                    expected_filled = self.original_answer[r][c] == 1
                    if expected_filled and st != CellState.FILLED:
                        return False
                    if not expected_filled and st == CellState.FILLED:
                        return False
            return True

        # Puzzle Validation accepts any valid board matching all row and column clues.
        return (
            ClueGenerator.generate_row_clues(self.board) == self.rows
            and ClueGenerator.generate_column_clues(self.board) == self.columns
        )

    def apply_moves(
        self,
        moves: Sequence[tuple[int, int, CellState | str | int | None]],
    ) -> dict[str, Any]:
        changed_cells: list[tuple[int, int]] = []
        for r, c, raw_state in moves:
            if not self.board.in_bounds(r, c):
                raise BoardValidationError(f"Position ({r}, {c}) out of bounds.")
            parsed = CellManager.parse_state(raw_state)
            if self.board.get_cell_state(r, c) != parsed:
                self.board.SetCellState(r, c, parsed)
                changed_cells.append((r, c))

        if changed_cells:
            any_non_unknown = any(
                self.board.get_cell_state(r, c) != CellState.UNKNOWN for r, c in changed_cells
            )
            self._refresh_contradiction_state(
                record_new_error=any_non_unknown,
                changed_cells=changed_cells,
            )

        return self.get_state()

    def apply_move(self, r: int, c: int, state: CellState | str | int | None) -> dict[str, Any]:
        return self.apply_moves([(r, c, state)])

    def get_state(self) -> dict[str, Any]:
        completed = self.is_completed()
        determined = self.board.count_determined()
        total = self.width * self.height
        row_clues_now = ClueGenerator.generate_row_clues(self.board)
        col_clues_now = ClueGenerator.generate_column_clues(self.board)
        row_done = [row_clues_now[r] == self.rows[r] for r in range(self.height)]
        col_done = [col_clues_now[c] == self.columns[c] for c in range(self.width)]
        score_breakdown = self.score_manager.calculate_score(
            completed=completed,
            hints_used=self.hints_used,
            error_count=self.error_count,
        )

        show_contradiction = self.check_errors_immediately and self.has_active_contradiction
        hidden_clues_status = ClueGenerator.evaluate_hidden_clues(
            self.board,
            enabled=self.hidden_clues_enabled,
            threshold=self.hidden_reveal_threshold,
            hidden_rows=self.hidden_rows,
            hidden_columns=self.hidden_columns,
        )
        return {
            "width": self.width,
            "height": self.height,
            "validation_mode": self.validation_mode,
            "check_errors_immediately": self.check_errors_immediately,
            "board": self.board.to_state_grid(),
            "determined_cells": determined,
            "total_cells": total,
            "progress_percent": round((determined / total) * 100, 1) if total else 100.0,
            "rows_satisfied": row_done,
            "columns_satisfied": col_done,
            "hidden_clues": hidden_clues_status,
            "hints_used": self.hints_used,
            "error_count": self.error_count,
            "has_active_contradiction": show_contradiction,
            "contradicting_cells": self.contradicting_cells if show_contradiction else [],
            "completed": completed,
            "score_breakdown": score_breakdown,
        }
