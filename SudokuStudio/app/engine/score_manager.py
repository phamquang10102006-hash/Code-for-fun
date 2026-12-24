"""ScoreManager: configurable Sudoku scoring engine using canonical default formula."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


@dataclass
class ScoringConfig:
    """Per-level / per-size scoring rules (Score = max(0, Base + Bonuses - Penalties))."""

    enabled: bool = True
    base: int = 100
    no_hint_bonus: int = 20
    no_error_bonus: int = 20
    hint_penalty: int = 5
    error_penalty: int = 2

    @classmethod
    def for_profile(cls, size: int = 9, difficulty: str = "easy") -> "ScoringConfig":
        """Allow scaling defaults cleanly by size and difficulty if desired."""
        mult = 1.0
        if size == 4:
            mult = 0.6
        elif size == 16:
            mult = 2.0
        diff_bonus = {"easy": 0, "medium": 30, "hard": 60, "expert": 100}.get(difficulty, 0)
        if size == 9 and difficulty == "easy":
            return cls()
        return cls(
            enabled=True,
            base=int(100 * mult) + diff_bonus,
            no_hint_bonus=20,
            no_error_bonus=20,
            hint_penalty=5,
            error_penalty=2,
        )

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> "ScoringConfig":
        if not data:
            return cls()
        return cls(
            enabled=bool(data.get("enabled", True)),
            base=max(0, int(data.get("base", data.get("base_completion", 100)))),
            no_hint_bonus=max(0, int(data.get("noHintBonus", data.get("no_hint_bonus", 20)))),
            no_error_bonus=max(0, int(data.get("noErrorBonus", data.get("no_error_bonus", 20)))),
            hint_penalty=max(0, int(data.get("hintPenalty", data.get("hint_penalty", 5)))),
            error_penalty=max(0, int(data.get("errorPenalty", data.get("error_penalty", 2)))),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "enabled": self.enabled,
            "base": self.base,
            "noHintBonus": self.no_hint_bonus,
            "noErrorBonus": self.no_error_bonus,
            "hintPenalty": self.hint_penalty,
            "errorPenalty": self.error_penalty,
        }


class ScoreManager:
    """Computes final and live Sudoku scores without ever returning negative values."""

    def __init__(self, config: ScoringConfig | None = None) -> None:
        self.config = config or ScoringConfig()

    def calculate_score(
        self,
        *,
        completed: bool,
        hints_used: int = 0,
        errors: int = 0,
    ) -> dict[str, Any]:
        cfg = self.config
        if not cfg.enabled:
            return {
                "enabled": False,
                "base": 0,
                "noHintBonus": 0,
                "noErrorBonus": 0,
                "bonus": 0,
                "hintPenalty": 0,
                "errorPenalty": 0,
                "penalty": 0,
                "total": 0,
            }

        hints = max(0, int(hints_used))
        errs = max(0, int(errors))
        base = cfg.base if completed else 0
        no_hint_bonus = cfg.no_hint_bonus if (completed and hints == 0) else 0
        no_error_bonus = cfg.no_error_bonus if (completed and errs == 0) else 0
        bonus = no_hint_bonus + no_error_bonus

        hint_pen = cfg.hint_penalty * hints
        err_pen = cfg.error_penalty * errs
        penalty = hint_pen + err_pen
        total = max(0, base + bonus - penalty)

        return {
            "enabled": True,
            "base": base,
            "noHintBonus": no_hint_bonus,
            "noErrorBonus": no_error_bonus,
            "bonus": bonus,
            "hintPenalty": hint_pen,
            "errorPenalty": err_pen,
            "penalty": penalty,
            "total": total,
        }
