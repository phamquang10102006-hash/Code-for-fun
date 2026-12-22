"""Pydantic schemas for Number Match Studio API."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class ScoringConfigSchema(BaseModel):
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
    formula_mode: str = "standard"


class LevelPayload(BaseModel):
    id: str = Field(..., min_length=1, max_length=64)
    name: str = Field(..., min_length=1)
    description: str = ""
    grid: list[list[int | None]] | None = None
    board_text: str | None = None
    max_adds: int = 5
    max_hints: int | None = None
    append_order: str = "bottom_to_top"
    append_placement: str = "after_last_number"
    scoring: ScoringConfigSchema = Field(default_factory=ScoringConfigSchema)
    extra_rules: dict[str, Any] = Field(default_factory=dict)


class LevelCopyRequest(BaseModel):
    new_id: str | None = None
    new_name: str | None = None


class LevelImportRequest(BaseModel):
    raw_json: str
    overwrite: bool = False


class BoardInputRequest(BaseModel):
    grid: list[list[int | None]] | None = None
    board_text: str | None = None
    expected_cols: int | None = None
    adds_used: int = 0
    max_adds: int = 5


class MatchMoveRequest(BaseModel):
    grid: list[list[int | None]]
    used: list[list[bool]] | None = None
    pos1: tuple[int, int]
    pos2: tuple[int, int]
    adds_used: int = 0
    max_adds: int = 5
    current_score: int = 0
    scoring: ScoringConfigSchema = Field(default_factory=ScoringConfigSchema)


class AppendMoveRequest(BaseModel):
    grid: list[list[int | None]]
    used: list[list[bool]] | None = None
    adds_used: int = 0
    max_adds: int = 5
    current_score: int = 0
    append_order: str = "bottom_to_top"
    append_placement: str = "after_last_number"


class HintRequest(BaseModel):
    grid: list[list[int | None]]
    hints_used: int = 0
    max_hints: int | None = None
    adds_used: int = 0
    max_adds: int = 5
    current_score: int = 0
    scoring: ScoringConfigSchema = Field(default_factory=ScoringConfigSchema)


class SolveRequest(BaseModel):
    grid: list[list[int | None]] | None = None
    board_text: str | None = None
    max_adds: int = 5
    optimization_target: str = "fewest_adds"
    max_states: int = Field(default=50000, ge=1, le=500000)
    timeout_seconds: float = Field(default=5.0, gt=0.0, le=30.0)
    append_order: str = "bottom_to_top"
    append_placement: str = "after_last_number"
    scoring: ScoringConfigSchema = Field(default_factory=ScoringConfigSchema)
