"""Public exports for SudokuStudio Engine modules."""

from .board_config import BoardConfig, BoardConfigError
from .candidate_manager import CandidateManager
from .difficulty_analyzer import DifficultyAnalyzer
from .game_manager import GameManager
from .hint_manager import HintManager
from .level_manager import LevelManager, LevelNotFoundError, LevelValidationError, compute_puzzle_signature
from .score_manager import ScoreManager, ScoringConfig
from .solution_player import SolutionPlayer
from .sudoku_board import BoardValidationError, InvalidGivenError, SudokuBoard
from .sudoku_cell import SudokuCell
from .sudoku_engine import SudokuEngine
from .sudoku_generator import SudokuGenerator
from .sudoku_solver import SolutionStep, SolverResult, SudokuSolver
from .sudoku_validator import SudokuValidationError, SudokuValidator, ValidationCode

__all__ = [
    "BoardConfig",
    "BoardConfigError",
    "BoardValidationError",
    "CandidateManager",
    "DifficultyAnalyzer",
    "GameManager",
    "HintManager",
    "InvalidGivenError",
    "LevelManager",
    "LevelNotFoundError",
    "LevelValidationError",
    "ScoreManager",
    "ScoringConfig",
    "SolutionPlayer",
    "SolutionStep",
    "SolverResult",
    "SudokuBoard",
    "SudokuCell",
    "SudokuEngine",
    "SudokuGenerator",
    "SudokuSolver",
    "SudokuValidationError",
    "SudokuValidator",
    "ValidationCode",
    "compute_puzzle_signature",
]
