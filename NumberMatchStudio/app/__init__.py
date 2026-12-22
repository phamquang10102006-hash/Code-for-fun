"""Number Match Studio application package."""

from .engine import (
    AddLimitExceededError,
    BoardManager,
    BoardValidationError,
    CellPos,
    ConnectionValidator,
    HintManager,
    NumberAppender,
    PairFinder,
    PairValidator,
    ScoreManager,
    ScoringConfig,
    ValidPair,
)

__all__ = [
    "BoardManager",
    "BoardValidationError",
    "CellPos",
    "PairValidator",
    "ConnectionValidator",
    "PairFinder",
    "ValidPair",
    "NumberAppender",
    "AddLimitExceededError",
    "ScoreManager",
    "ScoringConfig",
    "HintManager",
]
