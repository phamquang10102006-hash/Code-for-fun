"""FastAPI application for NonogramStudio (Creator, Solver, Gameplay)."""

from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .engine import (
    BoardManager,
    BoardValidationError,
    ClueGenerator,
    ClueValidationError,
    ClueValidator,
    GameManager,
    HintManager,
    LevelManager,
    LevelNotFoundError,
    LevelValidationError,
    PuzzleAnalyzer,
    PuzzleSolver,
    PuzzleValidationError,
    PuzzleValidator,
    ScoringConfig,
)
from .schemas import (
    CheckCluesRequest,
    CreatorCluesRequest,
    HintRequest,
    LevelCopyRequest,
    LevelImportRequest,
    LevelPayload,
    ParseJsonRequest,
    ParseTextRequest,
    PlayEvaluateRequest,
    SolvePuzzleRequest,
)

STATIC_DIR = Path(__file__).resolve().parent / "static"


def _get_level_manager() -> LevelManager:
    override_dir = os.environ.get("NONOGRAM_LEVELS_DIR")
    return LevelManager(storage_dir=override_dir if override_dir else None, seed_defaults=True)


def create_app() -> FastAPI:
    app = FastAPI(title="Nonogram Studio", version="1.0.0")
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(str(STATIC_DIR / "index.html"))

    @app.get("/api/health")
    def health() -> dict:
        return {"status": "ok", "app": "Nonogram Studio"}

    # --- Creator Endpoints ---
    @app.post("/api/creator/clues")
    def generate_creator_clues(req: CreatorCluesRequest) -> dict:
        try:
            if not req.grid or not req.grid[0]:
                raise BoardValidationError("Board grid cannot be empty.")
            board = BoardManager(width=len(req.grid[0]), height=len(req.grid), grid=req.grid)
            return ClueGenerator.generate_clues(board)
        except BoardValidationError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/creator/check")
    def check_creator_puzzle(req: CheckCluesRequest) -> dict:
        try:
            ClueValidator.validate_clues(
                width=req.width,
                height=req.height,
                rows=req.rows,
                columns=req.columns,
                compat_zero=True,
            )
        except ClueValidationError as exc:
            return {
                "status": "INVALID_INPUT",
                "solutions_count": 0,
                "solutions": [],
                "states_explored": 0,
                "elapsed_ms": 0.0,
                "limit_hit": None,
                "message": str(exc),
            }
        result = PuzzleAnalyzer.check_uniqueness(
            width=req.width,
            height=req.height,
            rows=req.rows,
            columns=req.columns,
            max_states=req.max_states,
            timeout_seconds=req.timeout_seconds,
            max_line_patterns=req.max_line_patterns,
        )
        return result.to_dict()

    # --- Level Management Endpoints ---
    @app.get("/api/levels")
    def list_levels(
        query: str | None = None,
        difficulty: str | None = None,
        pack: str | None = None,
        favorite_only: bool = False,
    ) -> dict:
        mgr = _get_level_manager()
        return {
            "levels": mgr.list_levels(
                query=query,
                difficulty=difficulty,
                pack=pack,
                favorite_only=favorite_only,
            )
        }

    @app.get("/api/levels/export-all")
    def export_all_levels() -> Response:
        mgr = _get_level_manager()
        return Response(
            content=mgr.export_batch_json(),
            media_type="application/json",
            headers={"Content-Disposition": 'attachment; filename="nonogram-levels.json"'},
        )

    @app.get("/api/levels/packs")
    def list_level_packs() -> dict:
        mgr = _get_level_manager()
        packs = sorted({lvl.get("pack", "Custom") for lvl in mgr.list_levels()})
        return {"packs": packs}

    @app.post("/api/levels/{level_id}/favorite")
    def toggle_level_favorite(level_id: str) -> dict:
        mgr = _get_level_manager()
        try:
            lvl = mgr.get_level(level_id)
            lvl["is_favorite"] = not bool(lvl.get("is_favorite", False))
            updated = mgr.update_level(level_id, lvl)
            return {"level": updated}
        except LevelNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except LevelValidationError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/levels/{level_id}")
    def get_level(level_id: str) -> dict:
        mgr = _get_level_manager()
        try:
            return {"level": mgr.get_level(level_id)}
        except LevelNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except LevelValidationError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/levels", status_code=201)
    def create_level(payload: LevelPayload) -> dict:
        mgr = _get_level_manager()
        try:
            return {"level": mgr.create_level(payload.model_dump())}
        except LevelValidationError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.put("/api/levels/{level_id}")
    def update_level(level_id: str, payload: LevelPayload) -> dict:
        mgr = _get_level_manager()
        try:
            return {"level": mgr.update_level(level_id, payload.model_dump())}
        except LevelNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except LevelValidationError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/levels/{level_id}/copy", status_code=201)
    def copy_level(level_id: str, body: LevelCopyRequest) -> dict:
        mgr = _get_level_manager()
        try:
            return {"level": mgr.copy_level(level_id, new_id=body.new_id, new_name=body.new_name)}
        except LevelNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except LevelValidationError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.delete("/api/levels/{level_id}")
    def delete_level(level_id: str) -> dict:
        mgr = _get_level_manager()
        try:
            mgr.delete_level(level_id)
            return {"deleted": True, "id": level_id}
        except LevelNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except LevelValidationError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/levels/{level_id}/export")
    def export_level(level_id: str) -> Response:
        mgr = _get_level_manager()
        try:
            return Response(
                content=mgr.export_level_json(level_id),
                media_type="application/json",
                headers={"Content-Disposition": f'attachment; filename="{level_id}.json"'},
            )
        except LevelNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/api/levels/import", status_code=201)
    def import_levels(body: LevelImportRequest) -> dict:
        mgr = _get_level_manager()
        try:
            levels = mgr.import_json(body.raw_json, overwrite=body.overwrite)
            return {"imported_count": len(levels), "levels": levels}
        except LevelValidationError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    # --- Solver Endpoints ---
    @app.post("/api/solver/parse-text")
    def parse_solver_text(req: ParseTextRequest) -> dict:
        try:
            return PuzzleValidator.parse_text_input(req.text)
        except PuzzleValidationError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/solver/parse-json")
    def parse_solver_json(req: ParseJsonRequest) -> dict:
        try:
            return PuzzleValidator.validate_json_input(req.raw_json, compat_zero=req.compat_zero)
        except PuzzleValidationError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/solver/solve")
    def solve_puzzle(req: SolvePuzzleRequest) -> dict:
        kwargs = {
            "max_states": req.max_states,
            "timeout_seconds": req.timeout_seconds,
            "max_solutions": req.max_solutions,
            "max_line_patterns": req.max_line_patterns,
            "record_steps": req.record_steps,
        }
        if req.board_text is not None:
            return PuzzleSolver.solve_from_text(req.board_text, **kwargs).to_dict()
        if req.raw_json is not None:
            return PuzzleSolver.solve_from_json(
                req.raw_json, compat_zero=req.compat_zero, **kwargs
            ).to_dict()
        if req.width is not None and req.height is not None and req.rows is not None and req.columns is not None:
            return PuzzleSolver.solve(
                width=req.width,
                height=req.height,
                rows=req.rows,
                columns=req.columns,
                compat_zero=req.compat_zero,
                **kwargs,
            ).to_dict()
        return {
            "status": "INVALID_INPUT",
            "solutions_count": 0,
            "solutions": [],
            "states_explored": 0,
            "elapsed_ms": 0.0,
            "limit_hit": None,
            "steps": [],
            "certain_cells": {"filled": [], "empty": []},
            "message": "Vui lòng cung cấp gợi ý (width/height/rows/columns), board_text hoặc raw_json.",
        }

    # --- Gameplay Endpoints ---
    @app.post("/api/play/evaluate")
    def play_evaluate(req: PlayEvaluateRequest) -> dict:
        width = req.width
        height = req.height
        rows = req.rows
        columns = req.columns
        original_answer = req.original_answer
        scoring_dict = req.scoring.model_dump()
        hidden_enabled = bool(req.hidden_clues_enabled) if req.hidden_clues_enabled is not None else False
        hidden_threshold = req.hidden_reveal_threshold if req.hidden_reveal_threshold is not None else 3
        hidden_rows = list(req.hidden_rows) if req.hidden_rows is not None else []
        hidden_columns = list(req.hidden_columns) if req.hidden_columns is not None else []

        if req.level_id:
            mgr = _get_level_manager()
            try:
                lvl = mgr.get_level(req.level_id)
            except LevelNotFoundError as exc:
                raise HTTPException(status_code=404, detail=str(exc)) from exc
            width = lvl["width"]
            height = lvl["height"]
            rows = lvl["rows"]
            columns = lvl["columns"]
            original_answer = lvl.get("answer")
            scoring_dict = lvl.get("scoring") or scoring_dict
            if req.hidden_clues_enabled is None:
                hidden_enabled = bool(lvl.get("hidden_clues_enabled", False))
            if req.hidden_reveal_threshold is None:
                hidden_threshold = int(lvl.get("hidden_reveal_threshold", 3))
            if req.hidden_rows is None:
                hidden_rows = list(lvl.get("hidden_rows", []))
            if req.hidden_columns is None:
                hidden_columns = list(lvl.get("hidden_columns", []))

        if width is None or height is None or rows is None or columns is None:
            raise HTTPException(status_code=400, detail="Missing puzzle dimensions or clues.")

        try:
            board_obj = (
                BoardManager(width=width, height=height, grid=req.board)
                if req.board is not None
                else BoardManager(width=width, height=height)
            )
            gm = GameManager(
                width=width,
                height=height,
                rows=rows,
                columns=columns,
                original_answer=original_answer,
                scoring_config=ScoringConfig.from_dict(scoring_dict),
                validation_mode=req.validation_mode,
                check_errors_immediately=req.check_errors_immediately,
                initial_board=board_obj,
                hints_used=req.hints_used,
                error_count=req.error_count,
                prev_contradicting_cells=req.contradicting_cells,
                hidden_clues_enabled=hidden_enabled,
                hidden_reveal_threshold=hidden_threshold,
                hidden_rows=hidden_rows,
                hidden_columns=hidden_columns,
            )
            if req.moves:
                return gm.apply_moves([(m.r, m.c, m.state) for m in req.moves])
            return gm.get_state()
        except (BoardValidationError, ClueValidationError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/play/hint")
    def play_hint(req: HintRequest) -> dict:
        try:
            board_obj = BoardManager(width=req.width, height=req.height, grid=req.board)
            return HintManager.get_hint(
                width=req.width,
                height=req.height,
                rows=req.rows,
                columns=req.columns,
                board=board_obj,
                hint_mode=req.hint_mode,
                hints_used=req.hints_used,
                error_count=req.error_count,
                scoring_config=ScoringConfig.from_dict(req.scoring.model_dump()),
            )
        except (BoardValidationError, ClueValidationError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    return app


app = create_app()
