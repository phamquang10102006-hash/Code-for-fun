"""HintManager: provides logically grounded Sudoku hints distinguishing deductions from backtracking."""

from __future__ import annotations

from typing import Any, Sequence

from .board_config import BoardConfig
from .score_manager import ScoreManager, ScoringConfig
from .sudoku_board import SudokuBoard
from .sudoku_solver import SudokuSolver
from .sudoku_validator import SudokuValidator


class HintManager:
    """Finds the next guaranteed Sudoku hint with technique name and explanation."""

    @staticmethod
    def get_hint(
        *,
        config: BoardConfig | None = None,
        size: int = 9,
        puzzle: Sequence[Sequence[Any]] | None = None,
        player_grid: Sequence[Sequence[Any]],
        hints_used: int = 0,
        errors: int = 0,
        scoring_config: ScoringConfig | None = None,
    ) -> dict[str, Any]:
        cfg = config if config is not None else BoardConfig.for_size(size)
        board = SudokuBoard(config=cfg, grid=player_grid, compat=True)
        score_mgr = ScoreManager(scoring_config or ScoringConfig())

        # 1. Check current board conflicts first; never guess over broken rules
        check = SudokuValidator.validate_board(board)
        if not check["valid"]:
            return {
                "hintFound": False,
                "status": "CONTRADICTION",
                "isGuess": False,
                "technique": None,
                "r": None,
                "c": None,
                "value": None,
                "affectedCells": [
                    {"r": r, "c": c} for r, c in check["conflicting_cells"]
                ],
                "explanation": (
                    f"Bảng hiện tại đang có lỗi ({check['errors'][0]['message']}). "
                    "Hãy sửa ô xung đột trước khi xin gợi ý (không trừ điểm Hint)."
                ),
                "hintsUsed": hints_used,
                "scoreBreakdown": score_mgr.calculate_score(
                    completed=False, hints_used=hints_used, errors=errors
                ),
            }

        if check["completed"]:
            return {
                "hintFound": False,
                "status": "ALREADY_COMPLETED",
                "isGuess": False,
                "technique": None,
                "r": None,
                "c": None,
                "value": None,
                "affectedCells": [],
                "explanation": "Bảng đã được hoàn thành hợp lệ.",
                "hintsUsed": hints_used,
                "scoreBreakdown": score_mgr.calculate_score(
                    completed=True, hints_used=hints_used, errors=errors
                ),
            }

        # 2. Try purely logical deduction first (allow_backtracking=False)
        logic_res = SudokuSolver.solve(
            board=board,
            max_states=20_000,
            timeout_seconds=2.5,
            max_solutions=1,
            record_steps=True,
            allow_backtracking=False,
        )

        # Find first deterministic step that assigns a cell value
        for step in logic_res.steps:
            if not step.is_guess and step.value_changes:
                vc = step.value_changes[0]
                new_hints = hints_used + 1
                return {
                    "hintFound": True,
                    "status": "LOGICAL_HINT",
                    "isGuess": False,
                    "technique": step.technique,
                    "r": vc["r"],
                    "c": vc["c"],
                    "value": vc["after"],
                    "affectedCells": step.affected_cells,
                    "candidateChanges": step.candidate_changes,
                    "explanation": f"[{step.technique}] {step.explanation}",
                    "hintsUsed": new_hints,
                    "scoreBreakdown": score_mgr.calculate_score(
                        completed=False, hints_used=new_hints, errors=errors
                    ),
                }

        # If pure logic narrowed candidates (Naked Pair, Pointing Pair, X-Wing, etc.) without immediate placement:
        for step in logic_res.steps:
            if not step.is_guess and step.candidate_changes:
                new_hints = hints_used + 1
                return {
                    "hintFound": True,
                    "status": "CANDIDATE_REDUCTION_HINT",
                    "isGuess": False,
                    "technique": step.technique,
                    "r": step.affected_cells[0]["r"] if step.affected_cells else None,
                    "c": step.affected_cells[0]["c"] if step.affected_cells else None,
                    "value": None,
                    "affectedCells": step.affected_cells,
                    "candidateChanges": step.candidate_changes,
                    "explanation": f"[{step.technique}] {step.explanation}",
                    "hintsUsed": new_hints,
                    "scoreBreakdown": score_mgr.calculate_score(
                        completed=False, hints_used=new_hints, errors=errors
                    ),
                }

        # 3. Pure logic could not deduce directly; run bounded CSP search
        full_res = SudokuSolver.solve(
            board=board,
            max_states=15_000 if cfg.size <= 9 else 5_000,
            timeout_seconds=2.5 if cfg.size <= 9 else 1.5,
            max_solutions=2,
            record_steps=True,
            allow_backtracking=True,
        )

        if full_res.status == "NO_SOLUTION":
            return {
                "hintFound": False,
                "status": "CONTRADICTION",
                "isGuess": False,
                "technique": None,
                "r": None,
                "c": None,
                "value": None,
                "affectedCells": [],
                "explanation": (
                    "Trạng thái hiện tại không còn lời giải hợp lệ theo luật Sudoku "
                    "(khả năng có nước đi sai trước đó; không trừ điểm Hint)."
                ),
                "hintsUsed": hints_used,
                "scoreBreakdown": score_mgr.calculate_score(
                    completed=False, hints_used=hints_used, errors=errors
                ),
            }

        if full_res.status == "UNIQUE_SOLUTION" and full_res.solutions:
            sol = full_res.solutions[0]
            # Pick the MRV empty cell (fewest candidates) rather than an arbitrary corner
            best_pos: tuple[int, int] | None = None
            best_cnt = cfg.size + 1
            for r in range(cfg.size):
                for c in range(cfg.size):
                    if board.cells[r][c].value is None:
                        used = {
                            board.cells[pr][pc].value
                            for pr, pc in board.get_peers(r, c)
                            if board.cells[pr][pc].value is not None
                        }
                        cnt = cfg.size - len(used)
                        if cnt < best_cnt:
                            best_cnt = cnt
                            best_pos = (r, c)
            if best_pos is not None:
                hr, hc = best_pos
                val = sol[hr][hc]
                new_hints = hints_used + 1
                return {
                    "hintFound": True,
                    "status": "BACKTRACKING_HINT",
                    "isGuess": True,
                    "technique": "BACKTRACKING_GUESS",
                    "r": hr,
                    "c": hc,
                    "value": val,
                    "affectedCells": [{"r": hr, "c": hc}],
                    "candidateChanges": [],
                    "explanation": (
                        f"[Giả thiết Backtracking] Các quy tắc logic cơ bản chưa xác định trực tiếp bước tiếp theo. "
                        f"Qua tìm kiếm MRV và kiểm chứng nghiệm duy nhất, ô ({hr + 1}, {hc + 1}) có giá trị '{val}'."
                    ),
                    "hintsUsed": new_hints,
                    "scoreBreakdown": score_mgr.calculate_score(
                        completed=False, hints_used=new_hints, errors=errors
                    ),
                }

        # Never fabricate a conclusion when multiple solutions disagree or resource limit hit
        return {
            "hintFound": False,
            "status": "INSUFFICIENT_INFO",
            "isGuess": False,
            "technique": None,
            "r": None,
            "c": None,
            "value": None,
            "affectedCells": [],
            "explanation": (
                "Không đủ thông tin suy luận chắc chắn một giá trị duy nhất "
                f"(Solver: {full_res.status}); hệ thống không đưa ra kết luận giả."
            ),
            "hintsUsed": hints_used,
            "scoreBreakdown": score_mgr.calculate_score(
                completed=False, hints_used=hints_used, errors=errors
            ),
        }
