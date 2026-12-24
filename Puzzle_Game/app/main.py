"""FastAPI hub application for Puzzle_Game portal."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from .registry import get_game_by_slug, list_games

HUB_STATIC_DIR = Path(__file__).resolve().parent / "static"
WORKSPACE_ROOT = Path(__file__).resolve().parents[2]


def _load_number_match_app() -> FastAPI:
    if str(WORKSPACE_ROOT) not in sys.path:
        sys.path.insert(0, str(WORKSPACE_ROOT))
    nm_module = importlib.import_module("NumberMatchStudio.app.main")
    return nm_module.create_app()


def _load_nonogram_app() -> FastAPI:
    if str(WORKSPACE_ROOT) not in sys.path:
        sys.path.insert(0, str(WORKSPACE_ROOT))
    ng_module = importlib.import_module("NonogramStudio.app.main")
    return ng_module.create_app()


def _load_sudoku_app() -> FastAPI:
    if str(WORKSPACE_ROOT) not in sys.path:
        sys.path.insert(0, str(WORKSPACE_ROOT))
    sk_module = importlib.import_module("SudokuStudio.app.main")
    return sk_module.create_app()


def _load_minesweeper_app() -> FastAPI:
    if str(WORKSPACE_ROOT) not in sys.path:
        sys.path.insert(0, str(WORKSPACE_ROOT))
    ms_module = importlib.import_module("MinesweeperStudio.app.main")
    return ms_module.create_app()


def create_hub_app() -> FastAPI:
    app = FastAPI(title="Puzzle_Game Portal", version="1.0.0")

    # Mount hub static assets
    app.mount("/static", StaticFiles(directory=str(HUB_STATIC_DIR)), name="hub_static")

    # Mount active implemented games
    nm_app = _load_number_match_app()
    app.mount("/games/number-match", nm_app)
    ng_app = _load_nonogram_app()
    app.mount("/games/nonogram", ng_app)
    sk_app = _load_sudoku_app()
    app.mount("/games/sudoku", sk_app)
    ms_app = _load_minesweeper_app()
    app.mount("/games/minesweeper", ms_app)

    @app.get("/")
    def game_home() -> FileResponse:
        return FileResponse(str(HUB_STATIC_DIR / "index.html"))

    @app.get("/game")
    def game_alias() -> FileResponse:
        return FileResponse(str(HUB_STATIC_DIR / "index.html"))

    @app.get("/api/health")
    def health() -> dict:
        return {"status": "ok", "portal": "Puzzle_Game"}

    @app.get("/api/games")
    def api_list_games(status: str | None = None) -> dict:
        return {"games": list_games(status=status)}

    @app.get("/api/games/{slug}")
    def api_get_game(slug: str) -> dict:
        game = get_game_by_slug(slug)
        if game is None:
            raise HTTPException(status_code=404, detail=f"Game '{slug}' not found.")
        return {"game": game.to_dict()}

    @app.get("/games/{slug}/")
    @app.get("/games/{slug}")
    def game_placeholder_or_detail(slug: str) -> HTMLResponse:
        game = get_game_by_slug(slug)
        if game is None:
            raise HTTPException(status_code=404, detail=f"Không tìm thấy trò chơi '{slug}'.")
        template = (HUB_STATIC_DIR / "game-coming.html").read_text(encoding="utf-8")
        features_html = "".join(f"<li>{feat}</li>" for feat in game.features)
        rendered = (
            template.replace("{{NAME}}", game.display_name)
            .replace("{{ID_NAME}}", game.name)
            .replace("{{STATUS_LABEL}}", game.status_label)
            .replace("{{CATEGORY}}", game.category)
            .replace("{{TAGLINE}}", game.tagline)
            .replace("{{DESCRIPTION}}", game.description)
            .replace("{{THUMBNAIL}}", game.thumbnail)
            .replace("{{ACCENT}}", game.accent_color)
            .replace("{{FEATURES}}", features_html)
        )
        return HTMLResponse(content=rendered)

    return app


app = create_hub_app()
