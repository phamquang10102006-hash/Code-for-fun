"""Number Match Studio engine modules."""

from .board_manager import BoardManager, BoardValidationError, CellPos
from .pair_validator import PairValidator
from .connection_validator import ConnectionValidator
from .pair_finder import PairFinder, ValidPair
from .number_appender import NumberAppender, AddLimitExceededError
from .score_manager import ScoreManager, ScoringConfig
from .hint_manager import HintManager
from .level_manager import LevelManager, LevelValidationError, LevelNotFoundError
from .puzzle_solver import PuzzleSolver, SolverResult, SolverStep
from .solution_player import SolutionPlayer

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
    "LevelManager",
    "LevelValidationError",
    "LevelNotFoundError",
    "PuzzleSolver",
    "SolverResult",
    "SolverStep",
    "SolutionPlayer",
]
