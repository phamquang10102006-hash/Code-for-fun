"""FastAPI application for SudokuStudio (Phase 3 Creator & Level Management)."""

from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .engine import (
    BoardConfig,
    BoardConfigError,
    BoardValidationError,
    DifficultyAnalyzer,
    GameManager,
    HintManager,
    InvalidGivenError,
    LevelManager,
    LevelNotFoundError,
    LevelValidationError,
    ScoringConfig,
    SudokuBoard,
    SudokuGenerator,
    SudokuSolver,
    SudokuValidationError,
    SudokuValidator,
)
from .schemas import (
    CreatorGeneratePuzzleRequest,
    CreatorGenerateSolutionRequest,
    CreatorValidateRequest,
    HintRequest,
    HistoryEntryRequest,
    LevelCopyRequest,
    LevelImportRequest,
    LevelPayload,
    ParseJsonRequest,
    ParseTextRequest,
    PlayEvaluateRequest,
    SaveProgressRequest,
    SolveSudokuRequest,
)

STATIC_DIR = Path(__file__).resolve().parent / "static"


def _get_level_manager() -> LevelManager:
    override_dir = os.environ.get("SUDOKU_DATA_DIR")
    return LevelManager(storage_dir=override_dir if override_dir else None, seed_defaults=True)


def _resolve_config(size: int, box_rows: int | None, box_cols: int | None, symbols: list[str] | None) -> BoardConfig:
    return BoardConfig.from_dict({
        "size": size,
        "boxRows": box_rows,
        "boxColumns": box_cols,
        "symbols": symbols,
    })


def create_app() -> FastAPI:
    app = FastAPI(title="Sudoku Studio", version="1.0.0")
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(str(STATIC_DIR / "index.html"))

    @app.get("/api/health")
    def health() -> dict:
        return {"status": "ok", "app": "Sudoku Studio"}

    @app.get("/api/presets")
    def list_presets() -> dict:
        return {
            "presets": [
                BoardConfig.for_size(4).to_dict(),
                BoardConfig.for_size(9).to_dict(),
                BoardConfig.for_size(16).to_dict(),
            ]
        }

    # --- Creator Endpoints ---
    @app.post("/api/creator/generate-solution")
    def creator_generate_solution(req: CreatorGenerateSolutionRequest) -> dict:
        try:
            cfg = _resolve_config(req.size, req.boxRows, req.boxColumns, req.symbols)
            sol = SudokuGenerator.generate_full_solution(config=cfg, seed=req.seed)
            return {"config": cfg.to_dict(), "solution": sol}
        except (BoardConfigError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/creator/generate-puzzle")
    def creator_generate_puzzle(req: CreatorGeneratePuzzleRequest) -> dict:
        try:
            cfg = _resolve_config(req.size, req.boxRows, req.boxColumns, req.symbols)
            return SudokuGenerator.generate_puzzle(
                config=cfg,
                difficulty=req.difficulty,
                source_solution=req.source_solution,
                require_unique=req.require_unique,
                seed=req.seed,
                timeout_seconds=req.timeout_seconds,
            )
        except (BoardConfigError, BoardValidationError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/creator/validate-and-analyze")
    def creator_validate_and_analyze(req: CreatorValidateRequest) -> dict:
        try:
            cfg = _resolve_config(req.size, req.boxRows, req.boxColumns, req.symbols)
            board = SudokuBoard(config=cfg, grid=req.grid, compat=True)
        except (BoardConfigError, BoardValidationError, ValueError) as exc:
            return {
                "valid": False,
                "status": "INVALID_INPUT",
                "message": str(exc),
                "errors": [{"code": "INVALID_SYMBOL", "message": str(exc)}],
                "conflicting_cells": [],
            }

        board_check = SudokuValidator.validate_board(board)
        if not board_check["valid"]:
            return {
                "valid": False,
                "status": board_check["status"],
                "codes": board_check["codes"],
                "errors": board_check["errors"],
                "conflicting_cells": board_check["conflicting_cells"],
                "emptyCellCount": board_check["empty_count"],
                "solverStatus": "INVALID_INPUT",
                "solutionsCount": 0,
                "solutions": [],
                "message": board_check["errors"][0]["message"],
            }

        solver_res = SudokuSolver.solve(
            board=board,
            max_states=req.max_states,
            timeout_seconds=req.timeout_seconds,
            max_solutions=2,
            record_steps=True,
        )
        analysis = DifficultyAnalyzer.analyze(
            board=board,
            max_states=req.max_states,
            timeout_seconds=req.timeout_seconds,
        )
        return {
            "valid": True,
            "status": board_check["status"],
            "codes": board_check["codes"],
            "errors": [],
            "conflicting_cells": [],
            "emptyCellCount": board_check["empty_count"],
            "solverStatus": solver_res.status,
            "solutionsCount": solver_res.solutions_count,
            "solutions": solver_res.solutions,
            "statesExplored": solver_res.states_explored,
            "elapsedMs": round(solver_res.elapsed_ms, 3),
            "difficulty": analysis["difficulty"],
            "requiredTechniques": analysis["requiredTechniques"],
            "hasUniqueSolution": solver_res.status == "UNIQUE_SOLUTION",
            "message": solver_res.message,
        }

    # --- Level Management Endpoints ---
    @app.get("/api/levels")
    def list_levels(
        query: str | None = None,
        size: int | None = None,
        difficulty: str | None = None,
        favorite_only: bool = False,
    ) -> dict:
        mgr = _get_level_manager()
        return {
            "levels": mgr.list_levels(
                query=query,
                size=size,
                difficulty=difficulty,
                favorite_only=favorite_only,
            )
        }

    @app.get("/api/levels/export-all")
    def export_all_levels() -> Response:
        mgr = _get_level_manager()
        return Response(
            content=mgr.export_batch_json(),
            media_type="application/json",
            headers={"Content-Disposition": 'attachment; filename="sudoku-levels.json"'},
        )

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

    @app.post("/api/levels/{level_id}/favorite")
    def toggle_favorite(level_id: str) -> dict:
        mgr = _get_level_manager()
        try:
            lvl = mgr.get_level(level_id)
            lvl["isFavorite"] = not bool(lvl.get("isFavorite", False))
            return {"level": mgr.update_level(level_id, lvl)}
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

    @app.post("/api/levels/import", status_code=201)
    def import_levels(body: LevelImportRequest) -> dict:
        mgr = _get_level_manager()
        try:
            levels = mgr.import_json(body.raw_json, overwrite=body.overwrite)
            return {"imported_count": len(levels), "levels": levels}
        except LevelValidationError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    # --- Solver Endpoints (Phase 5) ---
    @app.post("/api/solver/parse-text")
    def solver_parse_text(req: ParseTextRequest) -> dict:
        try:
            parsed = SudokuValidator.parse_text_input(req.text, size=req.size, compat=req.compat)
            return {
                "config": parsed["config"].to_dict(),
                "size": parsed["config"].size,
                "boxRows": parsed["config"].box_rows,
                "boxColumns": parsed["config"].box_columns,
                "symbols": list(parsed["config"].symbols),
                "grid": parsed["grid"],
            }
        except SudokuValidationError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/solver/parse-json")
    def solver_parse_json(req: ParseJsonRequest) -> dict:
        try:
            parsed = SudokuValidator.parse_json_input(req.raw_json, compat=req.compat)
            return {
                "config": parsed["config"].to_dict(),
                "size": parsed["config"].size,
                "boxRows": parsed["config"].box_rows,
                "boxColumns": parsed["config"].box_columns,
                "symbols": list(parsed["config"].symbols),
                "grid": parsed["grid"],
            }
        except SudokuValidationError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/solver/solve")
    def solver_solve(req: SolveSudokuRequest) -> dict:
        kwargs = {
            "max_states": req.max_states,
            "timeout_seconds": req.timeout_seconds,
            "max_solutions": req.max_solutions,
            "record_steps": req.record_steps,
            "compat": req.compat,
        }
        if req.board_text is not None:
            return SudokuSolver.solve_from_text(req.board_text, size=req.size, **kwargs).to_dict()
        if req.raw_json is not None:
            return SudokuSolver.solve_from_json(req.raw_json, **kwargs).to_dict()
        if req.grid is not None:
            try:
                cfg = _resolve_config(
                    req.size if req.size is not None else len(req.grid),
                    req.boxRows,
                    req.boxColumns,
                    req.symbols,
                )
            except (BoardConfigError, ValueError) as exc:
                return {
                    "status": "INVALID_INPUT",
                    "solutionsCount": 0,
                    "solutions": [],
                    "statesExplored": 0,
                    "elapsedMs": 0.0,
                    "limitHit": None,
                    "steps": [],
                    "requiredTechniques": [],
                    "usedBacktracking": False,
                    "message": str(exc),
                }
            return SudokuSolver.solve(config=cfg, grid=req.grid, **kwargs).to_dict()
        return {
            "status": "INVALID_INPUT",
            "solutionsCount": 0,
            "solutions": [],
            "statesExplored": 0,
            "elapsedMs": 0.0,
            "limitHit": None,
            "steps": [],
            "requiredTechniques": [],
            "usedBacktracking": False,
            "message": "Vui lòng cung cấp grid, board_text hoặc raw_json.",
        }

    # --- Gameplay Endpoints (Phase 6) ---
    @app.post("/api/play/evaluate")
    def play_evaluate(req: PlayEvaluateRequest) -> dict:
        size = req.size
        box_rows = req.boxRows
        box_cols = req.boxColumns
        symbols = req.symbols
        puzzle = req.puzzle
        solution = req.solution
        has_unique = req.hasUniqueSolution
        score_dict = req.scoreReward.model_dump()

        if req.level_id:
            mgr = _get_level_manager()
            try:
                lvl = mgr.get_level(req.level_id)
            except LevelNotFoundError as exc:
                raise HTTPException(status_code=404, detail=str(exc)) from exc
            size = lvl["size"]
            box_rows = lvl["boxRows"]
            box_cols = lvl["boxColumns"]
            symbols = lvl["symbols"]
            puzzle = lvl["puzzle"]
            solution = lvl.get("solution")
            has_unique = bool(lvl.get("hasUniqueSolution", solution is not None))
            score_dict = lvl.get("scoreReward") or score_dict

        if puzzle is None:
            raise HTTPException(status_code=400, detail="Missing puzzle or level_id.")

        try:
            cfg = _resolve_config(
                size if size is not None else len(puzzle),
                box_rows,
                box_cols,
                symbols,
            )
            gm = GameManager(
                config=cfg,
                puzzle=puzzle,
                solution=solution,
                has_unique_solution=has_unique,
                scoring_config=ScoringConfig.from_dict(score_dict),
                player_grid=req.playerGrid,
                notes=req.notes,
                hints_used=req.hintsUsed,
                errors=req.errors,
            )
            if req.move is not None:
                return gm.apply_move(
                    req.move.r,
                    req.move.c,
                    req.move.value,
                    is_note=req.move.is_note,
                )
            return gm.get_state()
        except InvalidGivenError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except (BoardConfigError, BoardValidationError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/play/hint")
    def play_hint(req: HintRequest) -> dict:
        try:
            cfg = _resolve_config(req.size, req.boxRows, req.boxColumns, req.symbols)
            return HintManager.get_hint(
                config=cfg,
                puzzle=req.puzzle,
                player_grid=req.playerGrid,
                hints_used=req.hintsUsed,
                errors=req.errors,
                scoring_config=ScoringConfig.from_dict(req.scoreReward.model_dump()),
            )
        except (BoardConfigError, BoardValidationError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    # --- Progress & History Persistence Endpoints (Phase 8) ---
    @app.get("/api/levels/{level_id}/progress")
    def get_level_progress(level_id: str) -> dict:
        mgr = _get_level_manager()
        try:
            return {"progress": mgr.load_progress(level_id)}
        except LevelNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except LevelValidationError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/levels/{level_id}/progress")
    def save_level_progress(level_id: str, req: SaveProgressRequest) -> dict:
        mgr = _get_level_manager()
        try:
            return {"progress": mgr.save_progress(level_id, req.model_dump())}
        except LevelNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except (LevelValidationError, BoardValidationError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.delete("/api/levels/{level_id}/progress")
    def reset_level_progress(level_id: str) -> dict:
        mgr = _get_level_manager()
        try:
            deleted = mgr.delete_progress(level_id)
            return {"deleted": deleted, "levelId": level_id}
        except LevelValidationError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/history")
    def list_play_history() -> dict:
        mgr = _get_level_manager()
        return {"history": mgr.list_history()}

    @app.post("/api/history", status_code=201)
    def record_play_history(req: HistoryEntryRequest) -> dict:
        mgr = _get_level_manager()
        return {"entry": mgr.record_history(req.model_dump())}

    return app


app = create_app()
