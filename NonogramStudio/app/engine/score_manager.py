"""ScoreManager: configurable per-level Nonogram scoring without duplicate-error penalties."""

from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class ScoringConfig:
    """Configurable Nonogram scoring parameters."""

    enabled: bool = True
    base_completion: int = 100
    no_hint_bonus: int = 20
    no_error_bonus: int = 20
    hint_penalty: int = 5
    error_penalty: int = 2

    @classmethod
    def from_dict(cls, data: dict | None) -> ScoringConfig:
        if not data:
            return cls()
        allowed = {f.name for f in cls.__dataclass_fields__.values()}
        filtered = {k: v for k, v in data.items() if k in allowed}
        cfg = cls(**filtered)
        for field_name in (
            "base_completion",
            "no_hint_bonus",
            "no_error_bonus",
            "hint_penalty",
            "error_penalty",
        ):
            val = getattr(cfg, field_name)
            if isinstance(val, bool) or not isinstance(val, int) or val < 0:
                raise ValueError(f"Scoring field '{field_name}' must be a non-negative integer.")
        return cfg

    def to_dict(self) -> dict:
        return asdict(self)


class ScoreManager:
    """Calculates Score = max(0, Base + Bonus - Penalty) with no-score mode support."""

    def __init__(self, config: ScoringConfig | None = None) -> None:
        self.config = config or ScoringConfig()

    def calculate_score(
        self,
        completed: bool,
        hints_used: int = 0,
        error_count: int = 0,
    ) -> dict[str, int | bool]:
        if not self.config.enabled:
            return {
                "enabled": False,
                "base": 0,
                "bonus": 0,
                "penalty": 0,
                "total": 0,
            }

        base = self.config.base_completion if completed else 0
        bonus = 0
        if completed:
            if hints_used == 0:
                bonus += self.config.no_hint_bonus
            if error_count == 0:
                bonus += self.config.no_error_bonus

        penalty = (max(0, hints_used) * self.config.hint_penalty) + (
            max(0, error_count) * self.config.error_penalty
        )
        total = max(0, base + bonus - penalty)
        return {
            "enabled": True,
            "base": base,
            "bonus": bonus,
            "penalty": penalty,
            "total": total,
        }
