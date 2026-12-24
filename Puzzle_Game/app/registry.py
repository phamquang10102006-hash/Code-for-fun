"""Game catalog registry for the Puzzle_Game portal."""

from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class GameEntry:
    """Metadata describing one puzzle game in the portal."""

    id: str
    slug: str
    name: str
    display_name: str
    status: str  # "available" | "in_progress" | "planned"
    status_label: str
    category: str
    tagline: str
    description: str
    thumbnail: str
    launch_url: str
    accent_color: str
    features: tuple[str, ...]

    def to_dict(self) -> dict:
        data = asdict(self)
        data["features"] = list(self.features)
        return data


GAMES_REGISTRY: tuple[GameEntry, ...] = (
    GameEntry(
        id="number_match",
        slug="number-match",
        name="Number_Match",
        display_name="Number Match",
        status="available",
        status_label="Đã có",
        category="Logic Số học",
        tagline="Ghép cặp bằng nhau hoặc tổng bằng 10 • Level Creator & Solver",
        description=(
            "Trò chơi ghép cặp số theo đường ngang, dọc, chéo và nối dòng; "
            "tích hợp trình tạo màn chơi, chơi thử không Undo và bộ giải Backtracking + DFS."
        ),
        thumbnail="/static/images/number-match.svg",
        launch_url="/games/number-match/",
        accent_color="#38bdf8",
        features=(
            "Tạo & chỉnh sửa màn chơi tùy chỉnh hàng/cột",
            "Chơi thử trực tiếp theo luật chuẩn",
            "Puzzle Solver & trình phát từng bước",
        ),
    ),
    GameEntry(
        id="nonogram",
        slug="nonogram",
        name="Nonogram",
        display_name="Nonogram",
        status="available",
        status_label="Đã có",
        category="Logic Hình ảnh",
        tagline="Giải ô lưới theo gợi ý số hàng & cột • Creator & DP Line Solver",
        description=(
            "Trò chơi suy luận tô ô đen/trống dựa trên gợi ý hàng/cột (Picross), "
            "tích hợp Level Creator kéo tô đa ô, Gameplay kiểm lỗi CSP, Hint logic và Solution Player."
        ),
        thumbnail="/static/images/nonogram.svg",
        launch_url="/games/nonogram/",
        accent_color="#a78bfa",
        features=(
            "Tạo & lưu màn chơi (5×5 đến 25×25+)",
            "DP Line Solver + phát lại từng bước suy luận",
            "Chơi trực tiếp với Hint logic & Puzzle Validation",
        ),
    ),
    GameEntry(
        id="sudoku",
        slug="sudoku",
        name="Sudoku",
        display_name="Sudoku Studio",
        status="available",
        status_label="Đã có",
        category="Logic 4×4 • 9×9 • 16×16",
        tagline="Sudoku đa kích thước 4×4, 9×9 và 16×16 (1–9, A–G) • Creator, Solver & Play",
        description=(
            "Sudoku đa kích thước (4×4 khối 2×2, 9×9 khối 3×3, 16×16 khối 4×4 với ký hiệu 1–9 và A–G); "
            "tích hợp Creator, bộ giải logic + MRV Backtracking, Solution Player, Candidate Notes, Hint và kiểm lỗi trực tiếp."
        ),
        thumbnail="/static/images/sudoku.svg",
        launch_url="/games/sudoku/",
        accent_color="#34d399",
        features=(
            "Hỗ trợ đầy đủ 4×4, 9×9 và 16×16 (1–9, A–G)",
            "Creator & DifficultyAnalyzer kết hợp kỹ thuật giải",
            "Solver + SolutionPlayer + Hint logic & Lưu tiến độ riêng",
        ),
    ),
    GameEntry(
        id="minesweeper",
        slug="minesweeper",
        name="Minesweeper",
        display_name="Minesweeper Studio",
        status="available",
        status_label="Đã có",
        category="Logic & Xác suất",
        tagline="Dò mìn chuẩn mực (9×9, 16×16, 30×16) • Creator, Solver & Probability Analyzer",
        description=(
            "Minesweeper Studio tích hợp Gameplay Classic Mode (Beginner/Intermediate/Expert/Custom, Chording, Question Mark ?), "
            "Level Creator & Generator (Zero-Guess Logic Solvable), Constraint Solver không đọc mìn thật, "
            "Probability Analyzer (EXACT / ESTIMATED / UNAVAILABLE), Hint & Solution Player, Score/Stats, Session Recovery & Import/Export JSON."
        ),
        thumbnail="/static/images/minesweeper.svg",
        launch_url="/games/minesweeper/",
        accent_color="#f59e0b",
        features=(
            "Gameplay chuẩn Desktop & Mobile + Session Recovery tự động",
            "Constraint Solver & Probability Analyzer + Hint & Solution Player",
            "Level Creator, Statistics, Backup/Restore & Import/Export JSON",
        ),
    ),
)


def list_games(status: str | None = None) -> list[dict]:
    items = GAMES_REGISTRY
    if status and status != "all":
        items = tuple(g for g in items if g.status == status)
    return [g.to_dict() for g in items]


def get_game_by_slug(slug: str) -> GameEntry | None:
    for game in GAMES_REGISTRY:
        if game.slug == slug or game.id == slug:
            return game
    return None
