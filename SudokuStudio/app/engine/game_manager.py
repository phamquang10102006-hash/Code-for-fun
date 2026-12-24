"""GameManager: manages live Sudoku gameplay across 4×4, 9×9, and 16×16 with always-on dual error checking."""

from __future__ import annotations

from typing import Any, Sequence

from .board_config import BoardConfig
from .candidate_manager import CandidateManager
from .score_manager import ScoreManager, ScoringConfig
from .sudoku_board import BoardValidationError, InvalidGivenError, SudokuBoard
from .sudoku_solver import SudokuSolver
from .sudoku_validator import SudokuValidator, ValidationCode


class GameManager:
    """Controls live Sudoku gameplay: moves, notes, always-on validation, progress, and scoring."""

    def __init__(
        self,
        *,
        config: BoardConfig | None = None,
        size: int = 9,
        puzzle: Sequence[Sequence[Any]],
        solution: Sequence[Sequence[Any]] | None = None,
        has_unique_solution: bool = True,
        scoring_config: ScoringConfig | None = None,
        player_grid: Sequence[Sequence[Any]] | None = None,
        notes: Sequence[Sequence[Sequence[str]]] | None = None,
        hints_used: int = 0,
        errors: int = 0,
    ) -> None:
        self.config = config if config is not None else BoardConfig.for_size(size)
        self.size = self.config.size
        self.puzzle_board = SudokuBoard(
            config=self.config,
            grid=puzzle,
            mark_initial_as_given=True,
            compat=True,
        )
        self.puzzle_grid = self.puzzle_board.to_canonical_grid()

        self.solution_grid: list[list[str]] | None = None
        if solution is not None:
            sol_board = SudokuBoard(config=self.config, grid=solution, compat=True)
            sol_check = SudokuValidator.validate_board(sol_board)
            if sol_check["completed"]:
                self.solution_grid = [[cell.value or "" for cell in row] for row in sol_board.cells]

        self.has_unique_solution = bool(has_unique_solution and self.solution_grid is not None)
        self.score_manager = ScoreManager(scoring_config or ScoringConfig())
        self.hints_used = max(0, int(hints_used))
        self.errors = max(0, int(errors))

        # Initialize live play board preserving puzzle givens as immutable
        self.board = SudokuBoard(
            config=self.config,
            grid=self.puzzle_grid,
            mark_initial_as_given=True,
            compat=False,
        )
        if player_grid is not None:
            if len(player_grid) != self.size:
                raise BoardValidationError(f"player_grid must have {self.size} rows.")
            for r in range(self.size):
                if len(player_grid[r]) != self.size:
                    raise BoardValidationError(f"player_grid row {r} must have {self.size} columns.")
                for c in range(self.size):
                    if self.board.is_given(r, c):
                        continue
                    norm = self.config.normalize_cell_value(player_grid[r][c], compat=True)
                    self.board.set_value(r, c, norm, force=False, compat=False)

        # Initialize notes ONLY on empty cells
        if notes is not None:
            if len(notes) != self.size:
                raise BoardValidationError("notes grid height mismatch.")
            for r in range(self.size):
                if len(notes[r]) != self.size:
                    raise BoardValidationError("notes grid width mismatch.")
                for c in range(self.size):
                    if self.board.is_given(r, c) or self.board.get_value(r, c) is not None:
                        continue
                    valid_notes = {
                        n for n in (self.config.normalize_cell_value(tok, compat=True) for tok in notes[r][c])
                        if n is not None
                    }
                    self.board.cells[r][c].set_notes(valid_notes)

        self.candidates = CandidateManager(self.board)
        self._penalized_moves: set[tuple[int, int, str]] = set()

    def _compute_errors(self) -> dict[str, Any]:
        """Run always-on error checking distinguishing rule conflicts vs unique-answer / CSP errors."""
        board_check = SudokuValidator.validate_board(self.board)
        rule_conflict_cells = {tuple(pos) for pos in board_check["conflicting_cells"]}
        answer_mismatch_cells: set[tuple[int, int]] = set()
        csp_status = "VALID"

        if self.has_unique_solution and self.solution_grid is not None:
            for r in range(self.size):
                for c in range(self.size):
                    val = self.board.cells[r][c].value
                    if val is None or self.board.is_given(r, c):
                        continue
                    if val != self.solution_grid[r][c]:
                        answer_mismatch_cells.add((r, c))
        elif board_check["valid"] and board_check["empty_count"] > 0:
            # Multi-solution or unconfirmed answer: verify CSP satisfiability without enforcing 1 arbitrary answer
            res = SudokuSolver.solve(
                board=self.board,
                max_states=3_000 if self.size == 16 else 10_000,
                timeout_seconds=0.35 if self.size == 16 else 0.8,
                max_solutions=1,
                record_steps=False,
            )
            csp_status = res.status

        error_cells = sorted(rule_conflict_cells | answer_mismatch_cells)
        return {
            "board_check": board_check,
            "rule_conflict_cells": sorted(rule_conflict_cells),
            "answer_mismatch_cells": sorted(answer_mismatch_cells),
            "error_cells": error_cells,
            "csp_status": csp_status,
        }

    def apply_move(self, r: int, c: int, raw_value: Any, *, is_note: bool = False) -> dict[str, Any]:
        """Apply a symbol placement, clear (`None`), or candidate note toggle on cell `(r, c)`."""
        if not self.board.in_bounds(r, c):
            raise BoardValidationError(f"Coordinates ({r}, {c}) out of bounds.")
        if self.board.is_given(r, c):
            raise InvalidGivenError(
                f"[{ValidationCode.INVALID_GIVEN.value}] Cannot edit fixed given cell ({r + 1}, {c + 1})."
            )

        norm = self.config.normalize_cell_value(raw_value, compat=True)

        if is_note:
            # Candidate notes never count as real cell values or trigger errors
            if norm is None:
                self.board.cells[r][c].notes.clear()
            else:
                self.board.cells[r][c].toggle_note(norm)
            return self.get_state()

        prev_val = self.board.get_value(r, c)
        self.board.set_value(r, c, norm, force=False, compat=False)
        self.candidates.refresh_all(self.board)

        err_info = self._compute_errors()
        # Only count an error if a non-empty value was placed/changed AND causes a rule/answer/CSP error
        if norm is not None and norm != prev_val:
            is_cell_error = (r, c) in set(map(tuple, err_info["error_cells"])) or err_info["csp_status"] == "NO_SOLUTION"
            if is_cell_error:
                sig = (r, c, norm)
                if sig not in self._penalized_moves:
                    self._penalized_moves.add(sig)
                    self.errors += 1

        return self.get_state(cached_err=err_info)

    def get_state(self, *, cached_err: dict[str, Any] | None = None) -> dict[str, Any]:
        err_info = cached_err if cached_err is not None else self._compute_errors()
        board_check = err_info["board_check"]
        self.candidates.refresh_all(self.board)

        if self.has_unique_solution:
            completed = (
                board_check["completed"]
                and len(err_info["answer_mismatch_cells"]) == 0
            )
        else:
            completed = bool(board_check["completed"])

        total_cells = self.size * self.size
        given_count = sum(1 for r in range(self.size) for c in range(self.size) if self.board.is_given(r, c))
        player_filled = board_check["filled_count"] - given_count
        fillable_total = total_cells - given_count
        progress_percent = (
            round((player_filled / fillable_total) * 100.0, 1)
            if fillable_total > 0
            else 100.0
        )

        notes_grid = [
            [sorted(cell.notes, key=lambda s: self.config.symbols.index(s)) for cell in row]
            for row in self.board.cells
        ]
        auto_candidates = [
            [
                sorted(self.candidates.get_candidates(r, c), key=lambda s: self.config.symbols.index(s))
                for c in range(self.size)
            ]
            for r in range(self.size)
        ]

        score_breakdown = self.score_manager.calculate_score(
            completed=completed,
            hints_used=self.hints_used,
            errors=self.errors,
        )

        return {
            "size": self.size,
            "boxRows": self.config.box_rows,
            "boxColumns": self.config.box_columns,
            "symbols": list(self.config.symbols),
            "validationMode": "unique_answer" if self.has_unique_solution else "puzzle_csp",
            "hasUniqueSolution": self.has_unique_solution,
            "playerGrid": self.board.to_canonical_grid(),
            "givens": self.board.to_givens_mask(),
            "notes": notes_grid,
            "autoCandidates": auto_candidates,
            "filledCount": board_check["filled_count"],
            "emptyCount": board_check["empty_count"],
            "playerFilledCount": player_filled,
            "fillableTotal": fillable_total,
            "progressPercent": progress_percent,
            "valid": len(err_info["error_cells"]) == 0 and err_info["csp_status"] != "NO_SOLUTION",
            "codes": board_check["codes"],
            "ruleConflictCells": [[r, c] for r, c in err_info["rule_conflict_cells"]],
            "answerMismatchCells": [[r, c] for r, c in err_info["answer_mismatch_cells"]],
            "errorCells": [[r, c] for r, c in err_info["error_cells"]],
            "cspStatus": err_info["csp_status"],
            "hintsUsed": self.hints_used,
            "errors": self.errors,
            "completed": completed,
            "scoreBreakdown": score_breakdown,
        }
