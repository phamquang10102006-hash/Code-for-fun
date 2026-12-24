"""FastAPI application for MinesweeperStudio (Phase 4 — Creator, Generator & Gameplay)."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .engine import (
    BoardGenerator,
    BoardValidationError,
    CreatorMapNotFoundError,
    CreatorStorage,
    CreatorValidationError,
    DifficultyPreset,
    FirstClickMode,
    GameplaySessionManager,
    GenerationMode,
    GeneratorConfig,
    InvalidMoveError,
    MinesweeperSolver,
    ProbabilityAnalyzer,
    ProbabilityConfig,
    SessionNotFoundError,
    SolverConfig,
    resolve_board_config,
    validate_creator_board,
)
from .schemas import (
    CellActionRequest,
    CreatorGenerateRequest,
    CreatorSaveMapRequest,
    CreatorValidateRequest,
    HintRequest,
    MarkActionRequest,
    NewGameRequest,
    RestartRequest,
    SettingsUpdateRequest,
    SolverAnalyzeRequest,
)

STATIC_DIR = Path(__file__).resolve().parent / "static"


def _get_creator_storage() -> CreatorStorage:
    return CreatorStorage()


def create_app() -> FastAPI:
    app = FastAPI(title="Minesweeper Studio", version="0.4.0")
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
    sessions = GameplaySessionManager()
    app.state.sessions = sessions

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(str(STATIC_DIR / "index.html"))

    @app.get("/api/health")
    def health() -> dict:
        return {
            "status": "ok",
            "app": "Minesweeper Studio",
            "phase": 1,
        }

    @app.get("/api/presets")
    def list_presets() -> dict:
        presets = []
        for preset in (
            DifficultyPreset.BEGINNER,
            DifficultyPreset.INTERMEDIATE,
            DifficultyPreset.EXPERT,
        ):
            cfg = resolve_board_config(difficulty=preset)
            presets.append(
                {
                    "difficulty": cfg.difficulty.value,
                    "width": cfg.width,
                    "height": cfg.height,
                    "mineCount": cfg.mine_count,
                }
            )
        return {
            "presets": presets,
            "defaults": {
                "difficulty": "beginner",
                "firstClickMode": "SAFE_ZERO_REGION",
                "questionMarkEnabled": False,
                "chordingEnabled": True,
            },
        }

    # --- Phase 3 Gameplay Endpoints ---
    @app.post("/api/play/new")
    def play_new(req: NewGameRequest) -> dict:
        try:
            return sessions.create_session(
                difficulty=req.difficulty,
                width=req.width,
                height=req.height,
                mine_count=req.mineCount,
                play_mode=req.playMode,
                mine_positions=req.minePositions,
                start_cell=req.startCell,
                first_click_mode=req.firstClickMode,
                allow_first_click_relocation=req.allowFirstClickRelocation,
                question_mark_enabled=req.questionMarkEnabled,
                chording_enabled=req.chordingEnabled,
                seed=req.seed,
            )
        except (BoardValidationError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/play/{session_id}")
    def play_state(session_id: str) -> dict:
        try:
            return sessions.get_state(session_id)
        except SessionNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/api/play/{session_id}/reveal")
    def play_reveal(session_id: str, req: CellActionRequest) -> dict:
        try:
            return sessions.reveal(session_id, req.row, req.col)
        except SessionNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except (BoardValidationError, InvalidMoveError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/play/{session_id}/mark")
    def play_mark(session_id: str, req: MarkActionRequest) -> dict:
        try:
            return sessions.mark(session_id, req.row, req.col, mode=req.mode)
        except SessionNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except (BoardValidationError, InvalidMoveError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/play/{session_id}/chord")
    def play_chord(session_id: str, req: CellActionRequest) -> dict:
        try:
            return sessions.chord(session_id, req.row, req.col)
        except SessionNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except (BoardValidationError, InvalidMoveError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/play/{session_id}/settings")
    def play_settings(session_id: str, req: SettingsUpdateRequest) -> dict:
        try:
            return sessions.update_settings(
                session_id,
                question_mark_enabled=req.questionMarkEnabled,
                chording_enabled=req.chordingEnabled,
            )
        except SessionNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except (BoardValidationError, InvalidMoveError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/play/{session_id}/pause")
    def play_pause(session_id: str) -> dict:
        try:
            return sessions.pause(session_id)
        except SessionNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/api/play/{session_id}/resume")
    def play_resume(session_id: str) -> dict:
        try:
            return sessions.resume(session_id)
        except SessionNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/api/play/{session_id}/restart")
    def play_restart(session_id: str, req: RestartRequest | None = None) -> dict:
        try:
            return sessions.restart(session_id, new_seed=req.newSeed if req else None)
        except SessionNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except (BoardValidationError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/play/{session_id}/hint")
    def play_hint(session_id: str, req: HintRequest | None = None) -> dict:
        payload = req or HintRequest()
        try:
            return sessions.request_hint(
                session_id,
                trust_player_flags=payload.trustPlayerFlags,
                allow_probability=payload.allowProbability,
                preferred_type=payload.preferredType,
            )
        except SessionNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except (BoardValidationError, InvalidMoveError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    # --- Phase 4 Creator & Board Generator Endpoints ---
    @app.post("/api/creator/validate")
    def creator_validate(req: CreatorValidateRequest) -> dict:
        try:
            return validate_creator_board(
                width=req.width,
                height=req.height,
                mine_count=req.mineCount,
                mine_positions=req.minePositions,
                start_cell=req.startCell,
                first_click_mode=req.firstClickMode,
                published=req.published,
                allow_first_click_relocation=req.allowFirstClickRelocation,
                check_logic_solvable=req.checkLogicSolvable,
            )
        except (BoardValidationError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/creator/generate")
    def creator_generate(req: CreatorGenerateRequest) -> dict:
        try:
            start_tuple = None
            if req.startCell is not None:
                if len(req.startCell) != 2:
                    raise BoardValidationError("startCell must be [row, col].")
                start_tuple = (int(req.startCell[0]), int(req.startCell[1]))
            cfg = GeneratorConfig(
                width=req.width,
                height=req.height,
                mine_count=req.mineCount,
                mode=GenerationMode(req.mode),
                first_click_mode=FirstClickMode(req.firstClickMode),
                seed=req.seed,
                start_cell=start_tuple,
                max_attempts=req.maxAttempts,
                timeout_seconds=req.timeoutSeconds,
            )
            return BoardGenerator.generate(cfg)
        except (BoardValidationError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/creator/maps")
    def creator_list_maps() -> dict:
        storage = _get_creator_storage()
        return {"maps": storage.list_maps()}

    @app.post("/api/creator/maps")
    def creator_save_map(req: CreatorSaveMapRequest) -> dict:
        storage = _get_creator_storage()
        try:
            saved = storage.save_map(req.model_dump())
            return {"map": saved}
        except (CreatorValidationError, BoardValidationError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/creator/maps/{map_id}")
    def creator_get_map(map_id: str) -> dict:
        storage = _get_creator_storage()
        try:
            return {"map": storage.load_map(map_id)}
        except CreatorValidationError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except CreatorMapNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.delete("/api/creator/maps/{map_id}", status_code=204)
    def creator_delete_map(map_id: str) -> Response:
        storage = _get_creator_storage()
        try:
            storage.delete_map(map_id)
            return Response(status_code=204)
        except CreatorValidationError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except CreatorMapNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    # --- Phase 5 & 6 Solver + Probability Analyzer Endpoint (Observable State Only) ---
    @app.post("/api/solver/analyze")
    def solver_analyze(req: SolverAnalyzeRequest) -> dict:
        if req.sessionId is not None:
            try:
                snapshot = sessions.get_state(req.sessionId)["state"]
            except SessionNotFoundError as exc:
                raise HTTPException(status_code=404, detail=str(exc)) from exc
            w = snapshot["boardWidth"]
            h = snapshot["boardHeight"]
            m = snapshot["mineCount"]
            adj = snapshot["adjacentMineCounts"]
            rev = snapshot["revealedCells"]
            flg = snapshot["flaggedCells"]
        else:
            w = req.width if req.width is not None else -1
            h = req.height if req.height is not None else -1
            m = req.mineCount if req.mineCount is not None else -1
            adj = req.adjacentMineCounts
            rev = req.revealedCells
            flg = req.flaggedCells

        if req.includeProbabilities:
            p_cfg = ProbabilityConfig(
                trust_player_flags=req.trustPlayerFlags,
                max_states=req.maxStates,
                timeout_seconds=req.timeoutSeconds,
                max_component_vars=req.maxComponentVars,
                allow_estimation=req.allowEstimation,
                estimation_samples=req.estimationSamples,
                report_probability_available=req.reportProbabilityAvailable,
            )
            return ProbabilityAnalyzer.analyze(
                width=w,
                height=h,
                mine_count=m,
                adjacent_mine_counts=adj,
                revealed_cells=rev,
                flagged_cells=flg,
                config=p_cfg,
            )

        cfg = SolverConfig(
            trust_player_flags=req.trustPlayerFlags,
            max_states=req.maxStates,
            timeout_seconds=req.timeoutSeconds,
            max_component_vars=req.maxComponentVars,
            report_probability_available=req.reportProbabilityAvailable,
        )
        return MinesweeperSolver.analyze(
            width=w,
            height=h,
            mine_count=m,
            adjacent_mine_counts=adj,
            revealed_cells=rev,
            flagged_cells=flg,
            config=cfg,
        )

    return app


app = create_app()
