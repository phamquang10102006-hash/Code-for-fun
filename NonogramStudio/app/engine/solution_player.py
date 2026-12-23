"""SolutionPlayer: navigates actual recorded Nonogram solver reasoning steps."""

from __future__ import annotations

from typing import Any

from .cell_manager import CellState
from .puzzle_solver import SolverResult


class SolutionPlayer:
    """Step-by-step replay controller over SolverResult.steps (Next/Prev/Jump/Reset)."""

    def __init__(self, width: int, height: int, steps: list[dict[str, Any]]) -> None:
        self.width = width
        self.height = height
        self.steps = list(steps)
        self.current_index = 0  # 0 = blank UNKNOWN grid; 1..N = after step k

    @classmethod
    def from_solver_result(cls, width: int, height: int, result: SolverResult) -> SolutionPlayer:
        return cls(width=width, height=height, steps=result.steps)

    @property
    def total_steps(self) -> int:
        return len(self.steps)

    def reset(self) -> dict[str, Any]:
        self.current_index = 0
        return self.get_state()

    def next_step(self) -> dict[str, Any]:
        if self.current_index < self.total_steps:
            self.current_index += 1
        return self.get_state()

    def prev_step(self) -> dict[str, Any]:
        if self.current_index > 0:
            self.current_index -= 1
        return self.get_state()

    def jump_to(self, step_index: int) -> dict[str, Any]:
        if step_index <= 0:
            self.current_index = 0
        elif step_index >= self.total_steps:
            self.current_index = self.total_steps
        else:
            self.current_index = step_index
        return self.get_state()

    def get_state(self) -> dict[str, Any]:
        if not self.steps:
            return {
                "step_index": 0,
                "total_steps": 0,
                "board": [[CellState.UNKNOWN.value for _ in range(self.width)] for _ in range(self.height)],
                "current_step": None,
                "has_history": False,
                "is_start": True,
                "is_end": True,
                "summary": "Không có lịch sử suy luận để phát lại.",
            }

        if self.current_index == 0:
            return {
                "step_index": 0,
                "total_steps": self.total_steps,
                "board": [[CellState.UNKNOWN.value for _ in range(self.width)] for _ in range(self.height)],
                "current_step": None,
                "has_history": True,
                "is_start": True,
                "is_end": False,
                "summary": f"Bước 0/{self.total_steps}: Bảng ban đầu (tất cả ô UNKNOWN).",
            }

        step = self.steps[self.current_index - 1]
        kind_tag = "[Giả thiết Backtracking]" if step.get("isGuess") else "[Suy luận chắc chắn]"
        return {
            "step_index": self.current_index,
            "total_steps": self.total_steps,
            "board": [row[:] for row in step["boardStateAfterStep"]],
            "current_step": step,
            "has_history": True,
            "is_start": False,
            "is_end": self.current_index == self.total_steps,
            "summary": f"Bước {self.current_index}/{self.total_steps} {kind_tag} [{step['technique']}]: {step['explanation']}",
        }
