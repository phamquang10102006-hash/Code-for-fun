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
    DifficultyAnalyzer,
    DifficultyPreset,
    FirstClickMode,
    GameplaySessionManager,
    GenerationMode,
    GeneratorConfig,
    InvalidMoveError,
    LevelManager,
    LevelNotFoundError,
    LevelProtectedError,
    LevelValidationError,
    MinesweeperSolver,
    ProbabilityAnalyzer,
    ProbabilityConfig,
    ProgressManager,
    SessionNotFoundError,
    SolverConfig,
    resolve_board_config,
    validate_creator_board,
)
from .schemas import (
    BackupRestoreRequest,
    CellActionRequest,
    CreatorGenerateRequest,
    CreatorSaveMapRequest,
    CreatorValidateRequest,
    DifficultyAnalyzeRequest,
    HintRequest,
    LevelBundleExportRequest,
    LevelCreateRequest,
    LevelImportRequest,
    LevelUpdateRequest,
    MarkActionRequest,
    NewGameRequest,
    RestartRequest,
    SettingsUpdateRequest,
    SolverAnalyzeRequest,
)

STATIC_DIR = Path(__file__).resolve().parent / "static"


def _get_creator_storage() -> CreatorStorage:
    return CreatorStorage()


def _get_progress_manager() -> ProgressManager:
    return ProgressManager()


def _get_level_manager() -> LevelManager:
    return LevelManager()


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
                level_id=req.levelId,
                level_name=req.levelName,
            )
        except (BoardValidationError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/play/{session_id}")
    def play_state(session_id: str) -> dict:
        try:
            return sessions.get_state(session_id)
        except SessionNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except (BoardValidationError, LevelValidationError, ValueError) as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.post("/api/play/{session_id}/resume-saved")
    def play_resume_saved(session_id: str) -> dict:
        try:
            return sessions.get_state(session_id)
        except SessionNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except (BoardValidationError, LevelValidationError, ValueError) as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.post("/api/play/{session_id}/abandon")
    def play_abandon(session_id: str) -> dict:
        try:
            return sessions.abandon_session(session_id)
        except SessionNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except (InvalidMoveError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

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

    @app.get("/api/play/{session_id}/score")
    def play_score(session_id: str) -> dict:
        try:
            return sessions.get_score(session_id)
        except SessionNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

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

    # --- Phase 8 Progress, History, Statistics, Level Management & Difficulty Analysis ---
    @app.get("/api/progress")
    def get_player_progress() -> dict:
        return {"progress": _get_progress_manager().get_progress()}

    @app.get("/api/history")
    def get_game_history(limit: int | None = None) -> dict:
        if limit is not None and limit < 0:
            raise HTTPException(status_code=400, detail="limit must be >= 0.")
        items = _get_progress_manager().get_history(limit=limit)
        return {"history": items, "count": len(items)}

    @app.get("/api/statistics")
    def get_player_statistics() -> dict:
        return {"statistics": _get_progress_manager().get_statistics()}

    @app.get("/api/levels")
    def list_all_levels() -> dict:
        return _get_level_manager().list_levels()

    @app.post("/api/levels/export")
    def export_level_bundle(req: LevelBundleExportRequest | None = None) -> dict:
        payload = req or LevelBundleExportRequest()
        try:
            return _get_level_manager().export_bundle(
                level_ids=payload.levelIds,
                include_builtins=payload.includeBuiltins,
            )
        except LevelNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except (LevelValidationError, CreatorValidationError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/levels/import")
    def import_level_payload(req: LevelImportRequest) -> dict:
        try:
            return _get_level_manager().import_levels(
                req.payload,
                conflict_policy=req.conflictPolicy,
                overwrite_published=req.overwritePublished,
            )
        except LevelProtectedError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except (LevelValidationError, CreatorValidationError, BoardValidationError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/levels/{level_id}/export")
    def export_single_level(level_id: str) -> dict:
        try:
            return _get_level_manager().export_level(level_id)
        except LevelNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except (LevelValidationError, CreatorValidationError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/levels/{level_id}")
    def get_level_detail(level_id: str, includeLayout: bool = False) -> dict:
        try:
            return {"level": _get_level_manager().get_level(level_id, include_layout=includeLayout)}
        except LevelValidationError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except LevelNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/api/levels")
    def create_custom_level(req: LevelCreateRequest) -> dict:
        try:
            saved = _get_level_manager().create_custom_level(req.model_dump())
            return {"level": saved}
        except LevelProtectedError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except (LevelValidationError, CreatorValidationError, BoardValidationError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.put("/api/levels/{level_id}")
    def update_custom_level(level_id: str, req: LevelUpdateRequest) -> dict:
        try:
            patch = {k: v for k, v in req.model_dump().items() if v is not None}
            saved = _get_level_manager().update_custom_level(level_id, patch)
            return {"level": saved}
        except LevelProtectedError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except LevelNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except (LevelValidationError, CreatorValidationError, BoardValidationError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.delete("/api/levels/{level_id}", status_code=204)
    def delete_level(level_id: str, overwritePublished: bool = False) -> Response:
        try:
            _get_level_manager().delete_level(level_id, overwrite_published=overwritePublished)
            return Response(status_code=204)
        except LevelProtectedError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except LevelNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except (LevelValidationError, CreatorValidationError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/levels/{level_id}/play")
    def play_level(level_id: str, questionMarkEnabled: bool = False, chordingEnabled: bool = True) -> dict:
        try:
            lvl = _get_level_manager().get_level(level_id, include_layout=True)
            play_mode = "fixed" if lvl.get("minePositions") is not None else "random"
            return sessions.create_session(
                difficulty=lvl.get("difficulty", "custom"),
                width=lvl["width"],
                height=lvl["height"],
                mine_count=lvl["mineCount"],
                play_mode=play_mode,
                mine_positions=lvl.get("minePositions"),
                start_cell=lvl.get("startCell"),
                first_click_mode=lvl.get("firstClickMode", FirstClickMode.SAFE_ZERO_REGION.value),
                allow_first_click_relocation=False,
                question_mark_enabled=questionMarkEnabled,
                chording_enabled=chordingEnabled,
                seed=lvl.get("seed"),
                level_id=lvl["id"],
                level_name=lvl["name"],
            )
        except LevelNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except (LevelValidationError, BoardValidationError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/difficulty/analyze")
    def analyze_difficulty(req: DifficultyAnalyzeRequest) -> dict:
        stats = _get_progress_manager().get_statistics()
        try:
            if req.levelId is not None:
                lvl = _get_level_manager().get_level(req.levelId, include_layout=True)
                emp = stats.get("byLevel", {}).get(lvl["id"]) or stats.get("byDifficulty", {}).get(
                    str(lvl.get("difficulty", "")).lower()
                )
                analysis = DifficultyAnalyzer.analyze_board(
                    width=lvl["width"],
                    height=lvl["height"],
                    mine_count=lvl["mineCount"],
                    mine_positions=lvl.get("minePositions"),
                    start_cell=lvl.get("startCell"),
                    empirical_stats=emp,
                )
                return {"levelId": lvl["id"], "levelName": lvl["name"], "analysis": analysis}

            if req.sessionId is not None:
                # Strictly observable snapshot only — zero ground-truth access during active play
                snapshot = sessions.get_state(req.sessionId)["state"]
                emp = stats.get("byDifficulty", {}).get(str(snapshot.get("difficulty", "")).lower())
                analysis = DifficultyAnalyzer.analyze_board(
                    width=snapshot["boardWidth"],
                    height=snapshot["boardHeight"],
                    mine_count=snapshot["mineCount"],
                    adjacent_mine_counts=snapshot["adjacentMineCounts"],
                    empirical_stats=emp,
                )
                return {"sessionId": req.sessionId, "analysis": analysis}

            if req.width is None or req.height is None or req.mineCount is None:
                raise BoardValidationError("Cần levelId, sessionId, hoặc (width, height, mineCount).")

            analysis = DifficultyAnalyzer.analyze_board(
                width=req.width,
                height=req.height,
                mine_count=req.mineCount,
                mine_positions=req.minePositions,
                start_cell=req.startCell,
                adjacent_mine_counts=req.adjacentMineCounts,
                empirical_stats=None,
            )
            return {"analysis": analysis}
        except SessionNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except LevelNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except (LevelValidationError, BoardValidationError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    # --- Phase 9 Data Integrity & Backup/Restore Endpoints ---
    @app.get("/api/integrity/check")
    def integrity_check() -> dict:
        return _get_progress_manager().verify_and_repair_integrity()

    @app.post("/api/integrity/repair")
    def integrity_repair() -> dict:
        return _get_progress_manager().verify_and_repair_integrity()

    @app.get("/api/integrity/backup")
    def integrity_backup() -> dict:
        return _get_progress_manager().create_backup()

    @app.post("/api/integrity/restore")
    def integrity_restore(req: BackupRestoreRequest) -> dict:
        try:
            res = _get_progress_manager().restore_backup(req.bundle)
            sessions.clear_in_memory_cache()
            return res
        except (ValueError, OSError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    return app


app = create_app()
