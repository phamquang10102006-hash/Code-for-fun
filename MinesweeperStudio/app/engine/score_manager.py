"""Phase 8 — Independent ScoreManager for Classic Mode Minesweeper.

Formula (Classic Mode):
    Score = max(0, Base + CompletionBonus + EfficiencyBonus - HintPenalty)

Rules:
- Zero `ErrorPenalty` in Classic Mode.
- No points awarded until a game finishes legitimately (`WON`).
- Viewing Solver / Probability, duplicate hints, or `NO_LOGIC_MOVE` hints never incur penalties.
- Server-only calculation; weights are configurable per difficulty.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class DifficultyScoreRule:
    base_score: int
    completion_bonus: int
    target_time_seconds: int
    max_efficiency_bonus: int


@dataclass(frozen=True)
class ScoreConfig:
    enabled: bool = True
    hint_penalty_per_hint: int = 5
    rules_by_difficulty: dict[str, DifficultyScoreRule] = field(
        default_factory=lambda: {
            "beginner": DifficultyScoreRule(
                base_score=100,
                completion_bonus=50,
                target_time_seconds=90,
                max_efficiency_bonus=50,
            ),
            "intermediate": DifficultyScoreRule(
                base_score=200,
                completion_bonus=100,
                target_time_seconds=240,
                max_efficiency_bonus=100,
            ),
            "expert": DifficultyScoreRule(
                base_score=350,
                completion_bonus=150,
                target_time_seconds=480,
                max_efficiency_bonus=150,
            ),
            "custom": DifficultyScoreRule(
                base_score=150,
                completion_bonus=75,
                target_time_seconds=180,
                max_efficiency_bonus=75,
            ),
        }
    )

    def get_rule(
        self,
        difficulty: str,
        *,
        width: int = 9,
        height: int = 9,
        mine_count: int = 10,
    ) -> DifficultyScoreRule:
        key = str(difficulty or "custom").strip().lower()
        if key in self.rules_by_difficulty and key != "custom":
            return self.rules_by_difficulty[key]
        base_rule = self.rules_by_difficulty.get(
            "custom",
            DifficultyScoreRule(
                base_score=150,
                completion_bonus=75,
                target_time_seconds=180,
                max_efficiency_bonus=75,
            ),
        )
        # Scale custom target time reasonably by safe cells count when custom dimensions vary
        safe_cells = max(1, int(width) * int(height) - int(mine_count))
        scaled_target = max(20, min(600, max(base_rule.target_time_seconds, safe_cells * 2)))
        return DifficultyScoreRule(
            base_score=base_rule.base_score,
            completion_bonus=base_rule.completion_bonus,
            target_time_seconds=scaled_target,
            max_efficiency_bonus=base_rule.max_efficiency_bonus,
        )


class ScoreManager:
    """Computes Classic Mode Minesweeper scores strictly from finished server game states."""

    def __init__(self, config: ScoreConfig | None = None) -> None:
        self.config = config or ScoreConfig()

    def calculate(
        self,
        *,
        difficulty: str,
        game_status: str,
        elapsed_seconds: int,
        hints_used: int,
        width: int = 9,
        height: int = 9,
        mine_count: int = 10,
    ) -> dict[str, Any]:
        """Compute full score breakdown. Returns 0 for incomplete or lost games."""
        safe_hints = max(0, int(hints_used))
        hint_penalty = safe_hints * max(0, int(self.config.hint_penalty_per_hint))
        status = str(game_status).strip().upper()
        diff_key = str(difficulty or "custom").strip().lower()

        if not self.config.enabled:
            return {
                "enabled": False,
                "formula": "Scoring disabled",
                "difficulty": diff_key,
                "gameStatus": status,
                "baseScore": 0,
                "completionBonus": 0,
                "efficiencyBonus": 0,
                "hintPenalty": 0,
                "hintsUsed": safe_hints,
                "errorPenalty": 0,
                "finalScore": 0,
            }

        if status != "WON":
            return {
                "enabled": True,
                "formula": "Score = max(0, Base + CompletionBonus + EfficiencyBonus - HintPenalty)",
                "difficulty": diff_key,
                "gameStatus": status,
                "baseScore": 0,
                "completionBonus": 0,
                "efficiencyBonus": 0,
                "hintPenalty": hint_penalty,
                "hintsUsed": safe_hints,
                "errorPenalty": 0,
                "finalScore": 0,
            }

        rule = self.config.get_rule(
            diff_key,
            width=width,
            height=height,
            mine_count=mine_count,
        )
        safe_elapsed = max(0, int(elapsed_seconds))
        time_ratio = max(
            0.0,
            (rule.target_time_seconds - safe_elapsed) / max(1, rule.target_time_seconds),
        )
        efficiency_bonus = round(rule.max_efficiency_bonus * time_ratio)
        raw_total = rule.base_score + rule.completion_bonus + efficiency_bonus - hint_penalty
        final_score = max(0, int(raw_total))

        return {
            "enabled": True,
            "formula": "Score = max(0, Base + CompletionBonus + EfficiencyBonus - HintPenalty)",
            "difficulty": diff_key,
            "gameStatus": status,
            "baseScore": rule.base_score,
            "completionBonus": rule.completion_bonus,
            "efficiencyBonus": efficiency_bonus,
            "hintPenalty": hint_penalty,
            "hintsUsed": safe_hints,
            "errorPenalty": 0,
            "targetTimeSeconds": rule.target_time_seconds,
            "finalScore": final_score,
        }
