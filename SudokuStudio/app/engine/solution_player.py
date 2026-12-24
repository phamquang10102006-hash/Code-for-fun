"""SolutionPlayer: step-by-step replay controller strictly backed by real Solver step records."""

from __future__ import annotations

from typing import Any, Sequence

from .board_config import BoardConfig
from .sudoku_board import SudokuBoard
from .sudoku_solver import SolutionStep, SolverResult


class SolutionPlayer:
    """Navigates actual recorded Solver steps without fabricating missing explanations."""

    def __init__(
        self,
        *,
        initial_grid: Sequence[Sequence[str | None]],
        steps: Sequence[SolutionStep | dict[str, Any]],
        config: BoardConfig | None = None,
    ) -> None:
        self.initial_grid: list[list[str | None]] = [list(row) for row in initial_grid]
        self.size = len(self.initial_grid)
        self.config = config if config is not None else BoardConfig.for_size(self.size)

        self.steps: list[dict[str, Any]] = [
            step.to_dict() if isinstance(step, SolutionStep) else dict(step)
            for step in steps
        ]
        self.current_index: int = 0  # 0 = initial board before step 1

    @classmethod
    def from_solver_result(
        cls,
        initial_board: SudokuBoard,
        result: SolverResult,
    ) -> "SolutionPlayer":
        return cls(
            initial_grid=initial_board.to_canonical_grid(),
            steps=result.steps,
            config=initial_board.config,
        )

    @property
    def total_steps(self) -> int:
        return len(self.steps)

    def reset(self) -> dict[str, Any]:
        self.current_index = 0
        return self.get_state()

    def next_step(self) -> dict[str, Any]:
        if self.current_index < len(self.steps):
            self.current_index += 1
        return self.get_state()

    def previous_step(self) -> dict[str, Any]:
        if self.current_index > 0:
            self.current_index -= 1
        return self.get_state()

    def jump_to(self, step_index: int) -> dict[str, Any]:
        if step_index < 0 or step_index > len(self.steps):
            raise ValueError(f"step_index {step_index} out of range [0, {len(self.steps)}].")
        self.current_index = step_index
        return self.get_state()

    def get_state(self) -> dict[str, Any]:
        if not self.steps:
            return {
                "hasHistory": False,
                "currentStepIndex": 0,
                "totalSteps": 0,
                "board": [list(r) for r in self.initial_grid],
                "step": None,
                "explanation": "Không có lịch sử bước suy luận thực tế từ Solver cho bảng này.",
                "isGuess": False,
                "isContradiction": False,
                "candidateChanges": [],
                "affectedCells": [],
            }

        if self.current_index == 0:
            return {
                "hasHistory": True,
                "currentStepIndex": 0,
                "totalSteps": len(self.steps),
                "board": [list(r) for r in self.initial_grid],
                "step": None,
                "explanation": "Bước 0: Trạng thái đề Sudoku ban đầu.",
                "isGuess": False,
                "isContradiction": False,
                "candidateChanges": [],
                "affectedCells": [],
            }

        active = self.steps[self.current_index - 1]
        return {
            "hasHistory": True,
            "currentStepIndex": self.current_index,
            "totalSteps": len(self.steps),
            "board": [list(r) for r in active["boardStateAfterStep"]],
            "step": active,
            "explanation": active["explanation"],
            "technique": active["technique"],
            "isGuess": bool(active.get("isGuess", False)),
            "isContradiction": bool(active.get("isContradiction", False)),
            "candidateChanges": active.get("candidateChanges", []),
            "affectedCells": active.get("affectedCells", []),
        }
