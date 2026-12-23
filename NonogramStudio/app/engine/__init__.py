"""NonogramStudio core engine modules."""

from .cell_manager import CellManager, CellState
from .board_manager import BoardManager, BoardValidationError
from .clue_generator import ClueGenerator
from .clue_validator import ClueValidator, ClueValidationError
from .puzzle_validator import PuzzleValidator, PuzzleValidationError
from .score_manager import ScoreManager, ScoringConfig
from .puzzle_solver import PuzzleSolver, SolverResult, SolutionStep
from .puzzle_analyzer import PuzzleAnalyzer
from .level_manager import LevelManager, LevelValidationError, LevelNotFoundError
from .game_manager import GameManager
from .hint_manager import HintManager
from .solution_player import SolutionPlayer

__all__ = [
    "CellState",
    "CellManager",
    "BoardManager",
    "BoardValidationError",
    "ClueGenerator",
    "ClueValidator",
    "ClueValidationError",
    "PuzzleValidator",
    "PuzzleValidationError",
    "ScoreManager",
    "ScoringConfig",
    "PuzzleSolver",
    "SolverResult",
    "SolutionStep",
    "PuzzleAnalyzer",
    "LevelManager",
    "LevelValidationError",
    "LevelNotFoundError",
    "GameManager",
    "HintManager",
    "SolutionPlayer",
]
