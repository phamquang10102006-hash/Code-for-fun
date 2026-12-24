"""Minesweeper Studio Engine package (Core Engine, Session Manager, Creator & Generator)."""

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
from .game_engine import MinesweeperEngine
from .hint_manager import HintManager, HintType
from .probability_analyzer import ProbabilityAnalyzer, ProbabilityConfig, ProbabilityStatus
from .session_manager import GameplaySessionManager, SessionNotFoundError
from .solver import MinesweeperSolver, SolutionStep, SolverConfig, SolverStatus

__all__ = [
    "BoardGenerator",
    "BoardModel",
    "BoardValidationError",
    "CreatorMapNotFoundError",
    "CreatorStorage",
    "CreatorValidationError",
    "DifficultyConfig",
    "DifficultyPreset",
    "FirstClickMode",
    "GameStatus",
    "GameplaySessionManager",
    "GenerationMode",
    "GeneratorConfig",
    "HintManager",
    "HintType",
    "InvalidMoveError",
    "MarkState",
    "MinesweeperEngine",
    "MinesweeperSolver",
    "ProbabilityAnalyzer",
    "ProbabilityConfig",
    "ProbabilityStatus",
    "SessionNotFoundError",
    "SolutionStep",
    "SolverConfig",
    "SolverStatus",
    "check_zero_guess_logic_solvable",
    "resolve_board_config",
    "validate_creator_board",
    "validate_dimensions_and_mines",
]
