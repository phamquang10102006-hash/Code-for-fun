"""SolutionPlayer: navigates solver step history without mutating gameplay rules."""

from __future__ import annotations

from typing import Any

from .puzzle_solver import SolverResult


class SolutionPlayer:
    """Provides step-by-step replay controls (next, prev in history, jump, reset)."""

    def __init__(self, initial_board: list[list[int | None]], steps: list[dict[str, Any]]) -> None:
        self.initial_board = [row[:] for row in initial_board]
        self.steps = list(steps)
        self.current_index = 0  # 0 = initial board; k = after step k

    @classmethod
    def from_solver_result(cls, result: SolverResult) -> SolutionPlayer:
        return cls(result.initial_board, result.steps)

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
        # Strictly navigates solver replay history (NOT gameplay Undo).
        if self.current_index > 0:
            self.current_index -= 1
        return self.get_state()

    def jump_to(self, step_index: int) -> dict[str, Any]:
        if step_index < 0:
            self.current_index = 0
        elif step_index > self.total_steps:
            self.current_index = self.total_steps
        else:
            self.current_index = step_index
        return self.get_state()

    def get_state(self) -> dict[str, Any]:
        if self.current_index == 0:
            return {
                "step_index": 0,
                "total_steps": self.total_steps,
                "board": [row[:] for row in self.initial_board],
                "current_step": None,
                "cumulative_score": 0,
                "adds_used": 0,
                "is_start": True,
                "is_end": self.total_steps == 0,
                "summary": "Trạng thái ban đầu trước khi giải.",
            }

        step = self.steps[self.current_index - 1]
        if step["action"] == "match_pair":
            p1 = step["pos1"]
            p2 = step["pos2"]
            summary = (
                f"Bước {self.current_index}/{self.total_steps}: Ghép ({p1[0]+1},{p1[1]+1}) [{step['val1']}] "
                f"với ({p2[0]+1},{p2[1]+1}) [{step['val2']}] — {step['reason']} "
                f"({', '.join(step['directions'])}) | +{step['score_delta']} điểm."
            )
        else:
            summary = (
                f"Bước {self.current_index}/{self.total_steps}: Thêm số {step['appended_sequence']} "
                f"(duyệt từ dưới lên trên, trái sang phải)."
            )

        return {
            "step_index": self.current_index,
            "total_steps": self.total_steps,
            "board": [row[:] for row in step["board_after"]],
            "current_step": step,
            "cumulative_score": step["cumulative_score"],
            "adds_used": step["adds_used_after"],
            "is_start": False,
            "is_end": self.current_index == self.total_steps,
            "summary": summary,
        }
