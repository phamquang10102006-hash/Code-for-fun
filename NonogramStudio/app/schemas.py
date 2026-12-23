"""Pydantic schemas for NonogramStudio API."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class ScoringConfigSchema(BaseModel):
    enabled: bool = True
    base_completion: int = 100
    no_hint_bonus: int = 20
    no_error_bonus: int = 20
    hint_penalty: int = 5
    error_penalty: int = 2


class LevelPayload(BaseModel):
    id: str = Field(..., min_length=1, max_length=64)
    name: str = Field(..., min_length=1)
    description: str = ""
    width: int = Field(..., ge=1, le=50)
    height: int = Field(..., ge=1, le=50)
    rows: list[list[int]]
    columns: list[list[int]]
    answer: list[list[int]] | None = None
    difficulty: str = "easy"
    pack: str = "Custom"
    is_favorite: bool = False
    published: bool = True
    scoring: ScoringConfigSchema = Field(default_factory=ScoringConfigSchema)
    hidden_clues_enabled: bool = False
    hidden_reveal_threshold: int = Field(default=3, ge=1, le=20)
    hidden_rows: list[int] = Field(default_factory=list)
    hidden_columns: list[int] = Field(default_factory=list)


class LevelCopyRequest(BaseModel):
    new_id: str | None = None
    new_name: str | None = None


class LevelImportRequest(BaseModel):
    raw_json: str
    overwrite: bool = False


class CreatorCluesRequest(BaseModel):
    grid: list[list[str | int | None]]


class CheckCluesRequest(BaseModel):
    width: int = Field(..., ge=1, le=50)
    height: int = Field(..., ge=1, le=50)
    rows: list[list[int]]
    columns: list[list[int]]
    max_states: int = Field(default=100_000, ge=1, le=500_000)
    timeout_seconds: float = Field(default=5.0, gt=0.0, le=60.0)
    max_line_patterns: int = Field(default=50_000, ge=1, le=200_000)


class ParseTextRequest(BaseModel):
    text: str


class ParseJsonRequest(BaseModel):
    raw_json: str
    compat_zero: bool = True


class SolvePuzzleRequest(BaseModel):
    width: int | None = Field(default=None, ge=1, le=50)
    height: int | None = Field(default=None, ge=1, le=50)
    rows: list[list[int]] | None = None
    columns: list[list[int]] | None = None
    board_text: str | None = None
    raw_json: str | None = None
    max_states: int = Field(default=100_000, ge=1, le=500_000)
    timeout_seconds: float = Field(default=10.0, gt=0.0, le=120.0)
    max_solutions: int = Field(default=2, ge=1, le=20)
    max_line_patterns: int = Field(default=50_000, ge=1, le=200_000)
    record_steps: bool = True
    compat_zero: bool = True


class PlayCellMove(BaseModel):
    r: int
    c: int
    state: str


class PlayEvaluateRequest(BaseModel):
    level_id: str | None = None
    width: int | None = Field(default=None, ge=1, le=50)
    height: int | None = Field(default=None, ge=1, le=50)
    rows: list[list[int]] | None = None
    columns: list[list[int]] | None = None
    original_answer: list[list[int]] | None = None
    scoring: ScoringConfigSchema = Field(default_factory=ScoringConfigSchema)
    board: list[list[str]] | None = None
    moves: list[PlayCellMove] = Field(default_factory=list)
    validation_mode: str = "puzzle"
    check_errors_immediately: bool = True
    hints_used: int = 0
    error_count: int = 0
    contradicting_cells: list[list[int]] = Field(default_factory=list)
    hidden_clues_enabled: bool | None = None
    hidden_reveal_threshold: int | None = Field(default=None, ge=1, le=20)
    hidden_rows: list[int] | None = None
    hidden_columns: list[int] | None = None


class HintRequest(BaseModel):
    width: int = Field(..., ge=1, le=50)
    height: int = Field(..., ge=1, le=50)
    rows: list[list[int]]
    columns: list[list[int]]
    board: list[list[str]]
    hint_mode: str = "auto"  # "auto" | "filled" | "empty" | "line"
    hints_used: int = 0
    error_count: int = 0
    scoring: ScoringConfigSchema = Field(default_factory=ScoringConfigSchema)
