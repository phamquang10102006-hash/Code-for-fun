"""Pydantic schemas for SudokuStudio API (Phase 3 Creator & Level Management)."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class ScoringConfigSchema(BaseModel):
    enabled: bool = True
    base: int = 100
    noHintBonus: int = 20
    noErrorBonus: int = 20
    hintPenalty: int = 5
    errorPenalty: int = 2


class LevelPayload(BaseModel):
    id: str = Field(..., min_length=1, max_length=64)
    name: str = Field(..., min_length=1)
    description: str = ""
    size: int = Field(default=9, ge=1, le=25)
    boxRows: int | None = Field(default=None, ge=1, le=25)
    boxColumns: int | None = Field(default=None, ge=1, le=25)
    symbols: list[str] | None = None
    puzzle: list[list[Any]]
    solution: list[list[Any]] | None = None
    difficulty: str | None = None
    requiredTechniques: list[str] | None = None
    scoreReward: ScoringConfigSchema = Field(default_factory=ScoringConfigSchema)
    hasUniqueSolution: bool | None = None
    isFavorite: bool = False
    published: bool = True


class LevelCopyRequest(BaseModel):
    new_id: str | None = None
    new_name: str | None = None


class LevelImportRequest(BaseModel):
    raw_json: str
    overwrite: bool = False


class CreatorGenerateSolutionRequest(BaseModel):
    size: int = Field(default=9, ge=1, le=25)
    boxRows: int | None = None
    boxColumns: int | None = None
    symbols: list[str] | None = None
    seed: int | None = None


class CreatorGeneratePuzzleRequest(BaseModel):
    size: int = Field(default=9, ge=1, le=25)
    boxRows: int | None = None
    boxColumns: int | None = None
    symbols: list[str] | None = None
    difficulty: str = "easy"
    source_solution: list[list[Any]] | None = None
    require_unique: bool = True
    seed: int | None = None
    timeout_seconds: float = Field(default=4.0, gt=0.1, le=30.0)


class CreatorValidateRequest(BaseModel):
    size: int = Field(default=9, ge=1, le=25)
    boxRows: int | None = None
    boxColumns: int | None = None
    symbols: list[str] | None = None
    grid: list[list[Any]]
    max_states: int = Field(default=30_000, ge=1, le=500_000)
    timeout_seconds: float = Field(default=4.0, gt=0.1, le=30.0)


class ParseTextRequest(BaseModel):
    text: str
    size: int | None = Field(default=None, ge=1, le=25)
    compat: bool = True


class ParseJsonRequest(BaseModel):
    raw_json: str
    compat: bool = True


class SolveSudokuRequest(BaseModel):
    size: int | None = Field(default=None, ge=1, le=25)
    boxRows: int | None = None
    boxColumns: int | None = None
    symbols: list[str] | None = None
    grid: list[list[Any]] | None = None
    board_text: str | None = None
    raw_json: str | None = None
    max_states: int = Field(default=50_000, ge=1, le=500_000)
    timeout_seconds: float = Field(default=5.0, gt=0.1, le=60.0)
    max_solutions: int = Field(default=2, ge=1, le=20)
    record_steps: bool = True
    compat: bool = True


class PlayMoveSchema(BaseModel):
    r: int
    c: int
    value: Any = None
    is_note: bool = False


class PlayEvaluateRequest(BaseModel):
    level_id: str | None = None
    size: int | None = Field(default=None, ge=1, le=25)
    boxRows: int | None = None
    boxColumns: int | None = None
    symbols: list[str] | None = None
    puzzle: list[list[Any]] | None = None
    solution: list[list[Any]] | None = None
    hasUniqueSolution: bool = True
    scoreReward: ScoringConfigSchema = Field(default_factory=ScoringConfigSchema)
    playerGrid: list[list[Any]] | None = None
    notes: list[list[list[str]]] | None = None
    move: PlayMoveSchema | None = None
    hintsUsed: int = 0
    errors: int = 0


class HintRequest(BaseModel):
    size: int = Field(default=9, ge=1, le=25)
    boxRows: int | None = None
    boxColumns: int | None = None
    symbols: list[str] | None = None
    puzzle: list[list[Any]] | None = None
    playerGrid: list[list[Any]]
    scoreReward: ScoringConfigSchema = Field(default_factory=ScoringConfigSchema)
    hintsUsed: int = 0
    errors: int = 0


class SaveProgressRequest(BaseModel):
    playerGrid: list[list[Any]]
    notes: list[list[list[str]]] | None = None
    elapsedSeconds: int = 0
    hintsUsed: int = 0
    errors: int = 0
    completed: bool = False
    score: int = 0


class HistoryEntryRequest(BaseModel):
    levelId: str
    levelName: str
    size: int = 9
    difficulty: str = "custom"
    elapsedSeconds: int = 0
    hintsUsed: int = 0
    errors: int = 0
    score: int = 0
