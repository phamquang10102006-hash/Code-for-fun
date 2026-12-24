"""Pydantic API contracts for Minesweeper Studio (Phase 3 Gameplay & Phase 4 Creator)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class NewGameRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    difficulty: Literal["beginner", "intermediate", "expert", "custom"] = "beginner"
    width: int | None = Field(default=None, ge=1, le=60)
    height: int | None = Field(default=None, ge=1, le=50)
    mineCount: int | None = Field(default=None, ge=0, le=2999)
    playMode: Literal["random", "fixed", "remix"] = "random"
    minePositions: list[list[int]] | None = None
    startCell: list[int] | None = None
    firstClickMode: Literal["SAFE_ZERO_REGION", "SAFE_CELL"] = "SAFE_ZERO_REGION"
    allowFirstClickRelocation: bool = False
    questionMarkEnabled: bool = False
    chordingEnabled: bool = True
    seed: int | None = None
    levelId: str | None = None
    levelName: str | None = None


class CellActionRequest(BaseModel):
    row: int = Field(..., ge=0)
    col: int = Field(..., ge=0)


class MarkActionRequest(BaseModel):
    row: int = Field(..., ge=0)
    col: int = Field(..., ge=0)
    mode: Literal["cycle", "toggle_flag", "unmarked", "flagged", "question"] = "cycle"


class SettingsUpdateRequest(BaseModel):
    questionMarkEnabled: bool | None = None
    chordingEnabled: bool | None = None


class RestartRequest(BaseModel):
    newSeed: int | None = None


class CreatorValidateRequest(BaseModel):
    width: int = Field(..., ge=1, le=60)
    height: int = Field(..., ge=1, le=50)
    mineCount: int = Field(..., ge=0, le=2999)
    minePositions: list[list[int]] = Field(default_factory=list)
    startCell: list[int] | None = None
    firstClickMode: Literal["SAFE_ZERO_REGION", "SAFE_CELL"] = "SAFE_ZERO_REGION"
    published: bool = False
    allowFirstClickRelocation: bool = False
    checkLogicSolvable: bool = False


class CreatorGenerateRequest(BaseModel):
    width: int = Field(..., ge=1, le=60)
    height: int = Field(..., ge=1, le=50)
    mineCount: int = Field(..., ge=0, le=2999)
    mode: Literal["CLASSIC_RANDOM", "LOGIC_SOLVABLE"] = "CLASSIC_RANDOM"
    firstClickMode: Literal["SAFE_ZERO_REGION", "SAFE_CELL"] = "SAFE_ZERO_REGION"
    seed: int | None = None
    startCell: list[int] | None = None
    maxAttempts: int = Field(default=120, ge=1, le=2000)
    timeoutSeconds: float = Field(default=3.0, ge=0.1, le=15.0)


class CreatorSaveMapRequest(BaseModel):
    id: str | None = None
    name: str = Field(..., min_length=1, max_length=100)
    description: str = Field(default="", max_length=500)
    width: int = Field(..., ge=1, le=60)
    height: int = Field(..., ge=1, le=50)
    mineCount: int = Field(..., ge=0, le=2999)
    seed: int | None = None
    minePositions: list[list[int]]
    startCell: list[int] | None = None
    firstClickMode: Literal["SAFE_ZERO_REGION", "SAFE_CELL"] = "SAFE_ZERO_REGION"
    solvabilityMode: Literal["CLASSIC_RANDOM", "LOGIC_SOLVABLE"] = "CLASSIC_RANDOM"
    allowFirstClickRelocation: bool = False
    published: bool = False


class SolverAnalyzeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sessionId: str | None = None
    width: int | None = Field(default=None, ge=1, le=60)
    height: int | None = Field(default=None, ge=1, le=50)
    mineCount: int | None = Field(default=None, ge=0, le=2999)
    revealedCells: list[list[int]] | None = None
    adjacentMineCounts: list[list[int | None]] | None = None
    flaggedCells: list[list[int]] | None = None
    trustPlayerFlags: bool = False
    maxStates: int = Field(default=25_000, ge=1, le=200_000)
    timeoutSeconds: float = Field(default=1.5, ge=0.01, le=10.0)
    maxComponentVars: int = Field(default=28, ge=1, le=50)
    reportProbabilityAvailable: bool = False
    includeProbabilities: bool = True
    allowEstimation: bool = True
    estimationSamples: int = Field(default=200, ge=10, le=2000)


class HintRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    trustPlayerFlags: bool = False
    allowProbability: bool = True
    preferredType: Literal["SAFE_CELL", "MINE_CELL", "LOGIC_EXPLANATION", "PROBABILITY_HINT"] | None = None


class LevelCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str | None = None
    name: str = Field(..., min_length=1, max_length=100)
    description: str = Field(default="", max_length=500)
    width: int = Field(..., ge=1, le=60)
    height: int = Field(..., ge=1, le=50)
    mineCount: int = Field(..., ge=0, le=2999)
    difficulty: Literal["beginner", "intermediate", "expert", "custom"] = "custom"
    playMode: Literal["random", "fixed"] | None = None
    seed: int | None = None
    minePositions: list[list[int]] | None = None
    startCell: list[int] | None = None
    firstClickMode: Literal["SAFE_ZERO_REGION", "SAFE_CELL"] = "SAFE_ZERO_REGION"
    solvabilityMode: Literal["CLASSIC_RANDOM", "LOGIC_SOLVABLE"] = "CLASSIC_RANDOM"
    published: bool = False
    overwritePublished: bool = False


class LevelUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=500)
    width: int | None = Field(default=None, ge=1, le=60)
    height: int | None = Field(default=None, ge=1, le=50)
    mineCount: int | None = Field(default=None, ge=0, le=2999)
    difficulty: Literal["beginner", "intermediate", "expert", "custom"] | None = None
    playMode: Literal["random", "fixed"] | None = None
    seed: int | None = None
    minePositions: list[list[int]] | None = None
    startCell: list[int] | None = None
    firstClickMode: Literal["SAFE_ZERO_REGION", "SAFE_CELL"] | None = None
    solvabilityMode: Literal["CLASSIC_RANDOM", "LOGIC_SOLVABLE"] | None = None
    published: bool | None = None
    overwritePublished: bool = False


class DifficultyAnalyzeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    levelId: str | None = None
    sessionId: str | None = None
    width: int | None = Field(default=None, ge=1, le=60)
    height: int | None = Field(default=None, ge=1, le=50)
    mineCount: int | None = Field(default=None, ge=0, le=2999)
    minePositions: list[list[int]] | None = None
    startCell: list[int] | None = None
    adjacentMineCounts: list[list[int | None]] | None = None


class LevelImportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    payload: dict
    conflictPolicy: Literal["reject", "rename", "overwrite"] = "reject"
    overwritePublished: bool = False


class LevelBundleExportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    levelIds: list[str] | None = None
    includeBuiltins: bool = False


class BackupRestoreRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    bundle: dict
