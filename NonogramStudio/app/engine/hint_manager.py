"""HintManager: provides strictly logically-proven Nonogram hints with reasoning explanations."""

from __future__ import annotations

from typing import Any, Sequence

from .board_manager import BoardManager
from .cell_manager import CellState
from .clue_validator import ClueValidator
from .puzzle_solver import PuzzleSolver
from .score_manager import ScoreManager, ScoringConfig


class HintManager:
    """Finds guaranteed FILLED / EMPTY cells or line deductions; never guesses randomly."""

    VALID_MODES = ("auto", "filled", "empty", "line")

    @classmethod
    def get_hint(
        cls,
        width: int,
        height: int,
        rows: Sequence[Sequence[int]],
        columns: Sequence[Sequence[int]],
        board: BoardManager,
        hint_mode: str = "auto",
        hints_used: int = 0,
        error_count: int = 0,
        scoring_config: ScoringConfig | None = None,
    ) -> dict[str, Any]:
        if hint_mode not in cls.VALID_MODES:
            raise ValueError(f"Unsupported hint_mode '{hint_mode}'. Allowed: {cls.VALID_MODES}")

        validated = ClueValidator.validate_clues(width, height, rows, columns, compat_zero=True)
        norm_rows = validated["rows"]
        norm_cols = validated["columns"]
        score_mgr = ScoreManager(scoring_config or ScoringConfig())

        def build_no_hint(status: str, message: str) -> dict[str, Any]:
            return {
                "status": status,
                "hint_found": False,
                "technique": None,
                "affectedCells": [],
                "suggestedState": None,
                "sourceLine": None,
                "explanation": message,
                "hints_used": hints_used,
                "score_breakdown": score_mgr.calculate_score(
                    completed=False, hints_used=hints_used, error_count=error_count
                ),
            }

        if board.is_fully_determined():
            return build_no_hint("ALREADY_COMPLETE", "Bảng đã xác định toàn bộ ô.")

        # 1. Deterministic DP Line Propagation from current board state
        prop_board = board.clone()
        steps = []
        ok, _ = PuzzleSolver.propagate(
            prop_board,
            norm_rows,
            norm_cols,
            record_steps=True,
            steps_out=steps,
        )
        if not ok:
            return build_no_hint(
                "CONTRADICTION",
                "Bảng hiện tại đang chứa mâu thuẫn với gợi ý, hãy sửa lỗi trước khi lấy gợi ý.",
            )

        # Search deterministic steps for requested hint mode
        if hint_mode == "line" and steps:
            s0 = steps[0]
            new_hints = hints_used + 1
            return {
                "status": "HINT_FOUND",
                "hint_found": True,
                "technique": s0.technique,
                "affectedCells": s0.affectedCells,
                "newStates": s0.newStates,
                "suggestedState": s0.newStates[0] if len(set(s0.newStates)) == 1 else "MIXED",
                "sourceLine": s0.sourceLine,
                "explanation": s0.explanation,
                "hints_used": new_hints,
                "score_breakdown": score_mgr.calculate_score(
                    completed=False, hints_used=new_hints, error_count=error_count
                ),
            }

        desired = None
        if hint_mode == "filled":
            desired = CellState.FILLED.value
        elif hint_mode == "empty":
            desired = CellState.EMPTY.value

        for step in steps:
            for cell_coord, state_str in zip(step.affectedCells, step.newStates):
                if desired is None or state_str == desired:
                    r, c = cell_coord
                    new_hints = hints_used + 1
                    return {
                        "status": "HINT_FOUND",
                        "hint_found": True,
                        "technique": step.technique,
                        "affectedCells": [[r, c]],
                        "newStates": [state_str],
                        "suggestedState": state_str,
                        "sourceLine": step.sourceLine,
                        "explanation": f"Ô ({r + 1}, {c + 1}) chắc chắn là {state_str}. {step.explanation}",
                        "hints_used": new_hints,
                        "score_breakdown": score_mgr.calculate_score(
                            completed=False, hints_used=new_hints, error_count=error_count
                        ),
                    }

        # 2. Fall back to ALL-solutions intersection (strictly when solver proves all valid solutions without hitting limit)
        solve_res = PuzzleSolver.solve(
            width=width,
            height=height,
            rows=norm_rows,
            columns=norm_cols,
            initial_board=board,
            max_states=20_000,
            timeout_seconds=2.0,
            max_solutions=20,
            record_steps=False,
        )
        if solve_res.status in ("UNIQUE_SOLUTION", "MULTIPLE_SOLUTIONS") and solve_res.limit_hit is None:
            sols = solve_res.solutions
            total_sols = len(sols)
            for r in range(height):
                for c in range(width):
                    if board.get_cell_state(r, c) != CellState.UNKNOWN:
                        continue
                    vals = {sol[r][c] for sol in sols}
                    if vals == {1} and desired in (None, CellState.FILLED.value):
                        new_hints = hints_used + 1
                        return {
                            "status": "HINT_FOUND",
                            "hint_found": True,
                            "technique": "ALL_SOLUTIONS_INTERSECTION",
                            "affectedCells": [[r, c]],
                            "newStates": [CellState.FILLED.value],
                            "suggestedState": CellState.FILLED.value,
                            "sourceLine": None,
                            "explanation": (
                                f"Trong toàn bộ {total_sols} nghiệm hợp lệ còn lại, ô ({r + 1}, {c + 1}) "
                                "đều bắt buộc là FILLED."
                            ),
                            "hints_used": new_hints,
                            "score_breakdown": score_mgr.calculate_score(
                                completed=False, hints_used=new_hints, error_count=error_count
                            ),
                        }
                    if vals == {0} and desired in (None, CellState.EMPTY.value):
                        new_hints = hints_used + 1
                        return {
                            "status": "HINT_FOUND",
                            "hint_found": True,
                            "technique": "ALL_SOLUTIONS_INTERSECTION",
                            "affectedCells": [[r, c]],
                            "newStates": [CellState.EMPTY.value],
                            "suggestedState": CellState.EMPTY.value,
                            "sourceLine": None,
                            "explanation": (
                                f"Trong toàn bộ {total_sols} nghiệm hợp lệ còn lại, ô ({r + 1}, {c + 1}) "
                                "đều bắt buộc là EMPTY (trắng)."
                            ),
                            "hints_used": new_hints,
                            "score_breakdown": score_mgr.calculate_score(
                                completed=False, hints_used=new_hints, error_count=error_count
                            ),
                        }

            return build_no_hint(
                "NO_CERTAIN_HINT",
                "Không có ô nào xác định chắc chắn theo yêu cầu (các ô còn lại thay đổi giữa nhiều nghiệm hợp lệ).",
            )

        if solve_res.status == "NO_SOLUTION":
            return build_no_hint(
                "CONTRADICTION",
                "Bảng hiện tại đang chứa mâu thuẫn, không còn nghiệm hợp lệ.",
            )

        return build_no_hint(
            "NO_CERTAIN_HINT",
            "Chưa chứng minh được thêm ô chắc chắn trong giới hạn suy luận hiện tại.",
        )
