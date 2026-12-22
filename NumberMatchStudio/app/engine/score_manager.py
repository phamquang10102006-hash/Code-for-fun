"""ScoreManager: configurable per-level scoring formulas and penalties."""

from __future__ import annotations

from dataclasses import asdict, dataclass

from .pair_finder import ValidPair


@dataclass(frozen=True)
class ScoringConfig:
    """Configurable per-level scoring parameters."""

    pair_base_score: int = 10
    equal_pair_bonus: int = 0
    ten_sum_bonus: int = 2
    distance_bonus_per_cell: int = 1
    wrap_bonus: int = 3
    row_clear_bonus: int = 15
    level_complete_bonus: int = 100
    hint_penalty: int = 5
    value_weight: float = 0.0
    score_multiplier: float = 1.0
    formula_mode: str = "standard"  # "standard" | "flat" | "custom_weighted"

    @classmethod
    def from_dict(cls, data: dict | None) -> ScoringConfig:
        if not data:
            return cls()
        allowed = {f.name for f in cls.__dataclass_fields__.values()}
        filtered = {k: v for k, v in data.items() if k in allowed}
        cfg = cls(**filtered)
        if cfg.formula_mode not in {"standard", "flat", "custom_weighted"}:
            raise ValueError(f"Unsupported formula_mode: {cfg.formula_mode}")
        if cfg.score_multiplier <= 0:
            raise ValueError("score_multiplier must be greater than 0.")
        return cfg

    def to_dict(self) -> dict:
        return asdict(self)


class ScoreManager:
    """Calculates move points, row bonuses, completion bonuses, and hint penalties."""

    def __init__(self, config: ScoringConfig | None = None) -> None:
        self.config = config or ScoringConfig()

    def calculate_pair_score(
        self,
        pair: ValidPair,
        rows_cleared: int = 0,
        board_cleared: bool = False,
    ) -> dict[str, int]:
        cfg = self.config
        if cfg.formula_mode == "flat":
            base_points = cfg.pair_base_score
        else:
            match_bonus = cfg.equal_pair_bonus if pair.val1 == pair.val2 else cfg.ten_sum_bonus
            gap_bonus = pair.gap_cells * cfg.distance_bonus_per_cell
            dir_bonus = cfg.wrap_bonus if "wrap_around" in pair.directions else 0
            weighted_bonus = (
                (pair.val1 + pair.val2) * cfg.value_weight
                if cfg.formula_mode == "custom_weighted"
                else 0.0
            )
            base_points = cfg.pair_base_score + match_bonus + gap_bonus + dir_bonus + weighted_bonus

        pair_points = max(0, int(round(base_points * cfg.score_multiplier)))
        row_bonus = max(0, int(round(rows_cleared * cfg.row_clear_bonus * cfg.score_multiplier)))
        completion_bonus = (
            max(0, int(round(cfg.level_complete_bonus * cfg.score_multiplier)))
            if board_cleared
            else 0
        )

        return {
            "pair_points": pair_points,
            "row_bonus": row_bonus,
            "completion_bonus": completion_bonus,
            "total_delta": pair_points + row_bonus + completion_bonus,
        }

    def apply_hint_penalty(self, current_score: int) -> int:
        return max(0, current_score - max(0, self.config.hint_penalty))
