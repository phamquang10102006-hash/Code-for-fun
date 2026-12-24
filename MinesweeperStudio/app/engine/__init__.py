"""Minesweeper Studio Engine package."""

from .board_generator import (
    BoardGenerator,
    GenerationMode,
    GeneratorConfig,
    check_zero_guess_logic_solvable,
)
from .board_model import (
    BoardModel,
    BoardValidationError,
    DifficultyConfig,
    DifficultyPreset,
    FirstClickMode,
    GameStatus,
    InvalidMoveError,
    MarkState,
    resolve_board_config,
    validate_dimensions_and_mines,
)
from .creator_manager import (
    CreatorMapNotFoundError,
    CreatorStorage,
    CreatorValidationError,
    validate_creator_board,
)
from .difficulty_analyzer import DifficultyAnalyzer
from .game_engine import MinesweeperEngine
from .hint_manager import HintManager, HintType
from .level_manager import (
    LevelManager,
    LevelNotFoundError,
    LevelProtectedError,
    LevelValidationError,
)
from .probability_analyzer import ProbabilityAnalyzer, ProbabilityConfig, ProbabilityStatus
from .progress_and_stats import ProgressManager, StatisticsManager
from .score_manager import DifficultyScoreRule, ScoreConfig, ScoreManager
from .session_manager import GameplaySessionManager, SessionNotFoundError
from .solver import MinesweeperSolver, SolutionStep, SolverConfig, SolverStatus

__all__ = [
    "BoardGenerator",
    "BoardModel",
    "BoardValidationError",
    "CreatorMapNotFoundError",
    "CreatorStorage",
    "CreatorValidationError",
    "DifficultyAnalyzer",
    "DifficultyConfig",
    "DifficultyPreset",
    "DifficultyScoreRule",
    "FirstClickMode",
    "GameStatus",
    "GameplaySessionManager",
    "GenerationMode",
    "GeneratorConfig",
    "HintManager",
    "HintType",
    "InvalidMoveError",
    "LevelManager",
    "LevelNotFoundError",
    "LevelProtectedError",
    "LevelValidationError",
    "MarkState",
    "MinesweeperEngine",
    "MinesweeperSolver",
    "ProbabilityAnalyzer",
    "ProbabilityConfig",
    "ProbabilityStatus",
    "ProgressManager",
    "ScoreConfig",
    "ScoreManager",
    "SessionNotFoundError",
    "SolutionStep",
    "SolverConfig",
    "SolverStatus",
    "StatisticsManager",
    "check_zero_guess_logic_solvable",
    "resolve_board_config",
    "validate_creator_board",
    "validate_dimensions_and_mines",
]
