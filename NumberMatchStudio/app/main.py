"""FastAPI application for Number Match Studio."""

from __future__ import annotations

import json
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .engine import (
    AddLimitExceededError,
    BoardManager,
    BoardValidationError,
    ConnectionValidator,
    HintManager,
    LevelManager,
    LevelNotFoundError,
    LevelValidationError,
    NumberAppender,
    PairFinder,
    PairValidator,
    PuzzleSolver,
    ScoreManager,
    ScoringConfig,
)
from .schemas import (
    AppendMoveRequest,
    BoardInputRequest,
    HintRequest,
    LevelCopyRequest,
    LevelImportRequest,
    LevelPayload,
    MatchMoveRequest,
    SolveRequest,
)

STATIC_DIR = Path(__file__).resolve().parent / "static"


def _get_level_manager() -> LevelManager:
    override_dir = os.environ.get("NUMBER_MATCH_LEVELS_DIR")
    return LevelManager(storage_dir=override_dir if override_dir else None, seed_defaults=True)


def _parse_board(grid: list[list[int | None]] | None, board_text: str | None, expected_cols: int | None = None) -> BoardManager:
    if grid is not None:
        return BoardManager(grid, cols=expected_cols)
    if board_text is not None:
        return BoardManager.from_text(board_text, expected_cols=expected_cols)
    raise BoardValidationError("Vui lòng cung cấp 'grid' hoặc 'board_text'.")


def create_app() -> FastAPI:
    app = FastAPI(title="Number Match Studio", version="1.0.0")
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(str(STATIC_DIR / "index.html"))

    @app.get("/api/health")
    def health() -> dict:
        return {"status": "ok", "app": "Number Match Studio"}

    # --- Level Creator Endpoints ---
    @app.get("/api/levels")
    def list_levels() -> dict:
        mgr = _get_level_manager()
        return {"levels": mgr.list_levels()}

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
            level = mgr.create_level(payload.model_dump())
            return {"level": level}
        except LevelValidationError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.put("/api/levels/{level_id}")
    def update_level(level_id: str, payload: LevelPayload) -> dict:
        mgr = _get_level_manager()
        try:
            level = mgr.update_level(level_id, payload.model_dump())
            return {"level": level}
        except LevelNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except LevelValidationError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/levels/{level_id}/copy", status_code=201)
    def copy_level(level_id: str, body: LevelCopyRequest) -> dict:
        mgr = _get_level_manager()
        try:
            level = mgr.copy_level(level_id, new_id=body.new_id, new_name=body.new_name)
            return {"level": level}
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
            raw = mgr.export_level_json(level_id)
            return Response(
                content=raw,
                media_type="application/json",
                headers={"Content-Disposition": f'attachment; filename="{level_id}.json"'},
            )
        except LevelNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/api/levels/import", status_code=201)
    def import_level(body: LevelImportRequest) -> dict:
        mgr = _get_level_manager()
        try:
            level = mgr.import_level_json(body.raw_json, overwrite=body.overwrite)
            return {"level": level}
        except LevelValidationError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    # --- Engine Analysis & Playtest Gameplay Endpoints ---
    @app.post("/api/engine/analyze")
    def analyze_board(req: BoardInputRequest) -> dict:
        try:
            board = _parse_board(req.grid, req.board_text, req.expected_cols)
            analysis = PairFinder.analyze_board(board, adds_used=req.adds_used, max_adds=req.max_adds)
            analysis["grid"] = board.to_grid()
            analysis["used"] = board.to_used_grid()
            analysis["board_text"] = board.to_text()
            return analysis
        except BoardValidationError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/engine/match")
    def play_match(req: MatchMoveRequest) -> dict:
        try:
            board = BoardManager(req.grid, used=req.used)
            p1, p2 = req.pos1, req.pos2
            if p1 == p2:
                raise BoardValidationError("Không thể chọn cùng một ô hai lần.")
            v1 = board.get(p1[0], p1[1])
            v2 = board.get(p2[0], p2[1])
            if v1 is None or v2 is None:
                raise BoardValidationError("Không được chọn ô đã xóa hoặc ô trống.")
            if not PairValidator.is_valid_pair(v1, v2):
                raise BoardValidationError(f"Cặp ({v1}, {v2}) không bằng nhau và tổng không bằng 10.")

            directions = ConnectionValidator.check_connection(board, p1, p2)
            if not directions:
                raise BoardValidationError("Hai ô không thỏa mãn đường kết nối (bị chặn bởi số khác hoặc sai hướng).")

            matching_pairs = [
                p
                for p in PairFinder.find_all_pairs(board)
                if {p.pos1, p.pos2} == {p1, p2}
            ]
            pair_obj = matching_pairs[0]
            rows_cleared = board.remove_pair(p1, p2)
            board_cleared = board.is_empty()

            score_cfg = ScoringConfig.from_dict(req.scoring.model_dump())
            score_info = ScoreManager(score_cfg).calculate_pair_score(
                pair_obj, rows_cleared=rows_cleared, board_cleared=board_cleared
            )
            new_score = req.current_score + score_info["total_delta"]

            analysis = PairFinder.analyze_board(board, adds_used=req.adds_used, max_adds=req.max_adds)
            analysis.update(
                {
                    "grid": board.to_grid(),
                    "used": board.to_used_grid(),
                    "board_text": board.to_text(),
                    "score": new_score,
                    "score_info": score_info,
                    "rows_cleared": rows_cleared,
                    "board_cleared": board_cleared,
                    "matched_reason": pair_obj.reason,
                    "matched_directions": directions,
                }
            )
            return analysis
        except (BoardValidationError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/engine/append")
    def play_append(req: AppendMoveRequest) -> dict:
        try:
            board = BoardManager(req.grid, used=req.used)
            new_board, seq, new_adds_used = NumberAppender.append_numbers(
                board,
                req.adds_used,
                req.max_adds,
                append_order=req.append_order,
                append_placement=req.append_placement,
            )
            analysis = PairFinder.analyze_board(
                new_board, adds_used=new_adds_used, max_adds=req.max_adds
            )
            analysis.update(
                {
                    "grid": new_board.to_grid(),
                    "used": new_board.to_used_grid(),
                    "board_text": new_board.to_text(),
                    "appended_sequence": seq,
                    "score": req.current_score,
                    "append_order": req.append_order,
                    "append_placement": req.append_placement,
                }
            )
            return analysis
        except (BoardValidationError, AddLimitExceededError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/engine/hint")
    def get_hint(req: HintRequest) -> dict:
        try:
            board = BoardManager(req.grid)
            score_cfg = ScoringConfig.from_dict(req.scoring.model_dump())
            score_mgr = ScoreManager(score_cfg)
            return HintManager.get_hint(
                board,
                hints_used=req.hints_used,
                max_hints=req.max_hints,
                adds_used=req.adds_used,
                max_adds=req.max_adds,
                current_score=req.current_score,
                score_manager=score_mgr,
            )
        except (BoardValidationError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    # --- Puzzle Solver Endpoint ---
    @app.post("/api/solver/solve")
    def solve_puzzle(req: SolveRequest) -> dict:
        try:
            board = _parse_board(req.grid, req.board_text)
            if req.max_adds < 0:
                raise BoardValidationError("max_adds không được âm.")
            score_cfg = ScoringConfig.from_dict(req.scoring.model_dump())
            result = PuzzleSolver.solve(
                board,
                max_adds=req.max_adds,
                scoring_config=score_cfg,
                optimization_target=req.optimization_target,
                max_states=req.max_states,
                timeout_seconds=req.timeout_seconds,
                append_order=req.append_order,
                append_placement=req.append_placement,
            )
            return result.to_dict()
        except (BoardValidationError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/solver/parse-json")
    def parse_solver_json(payload: dict) -> dict:
        """Accepts a raw level JSON or {grid/board_text, max_adds, scoring} to load into Solver."""
        raw = payload.get("raw_json", "")
        if isinstance(raw, str):
            try:
                data = json.loads(raw)
            except json.JSONDecodeError as exc:
                raise HTTPException(status_code=400, detail=f"JSON không hợp lệ: {exc}") from exc
        elif isinstance(raw, dict):
            data = raw
        else:
            raise HTTPException(status_code=400, detail="Dữ liệu JSON không đúng định dạng.")

        try:
            board = _parse_board(data.get("grid"), data.get("board_text"))
            max_adds = int(data.get("max_adds", 5))
            if max_adds < 0:
                raise BoardValidationError("max_adds không được âm.")
            scoring = ScoringConfig.from_dict(data.get("scoring")).to_dict()
            append_order = str(data.get("append_order") or "bottom_to_top")
            append_placement = str(data.get("append_placement") or "after_last_number")
            NumberAppender.validate_rules(append_order, append_placement)
            return {
                "grid": board.to_grid(),
                "board_text": board.to_text(),
                "rows": board.rows,
                "cols": board.cols,
                "max_adds": max_adds,
                "append_order": append_order,
                "append_placement": append_placement,
                "scoring": scoring,
                "name": data.get("name", ""),
            }
        except (BoardValidationError, ValueError, TypeError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    return app


app = create_app()
