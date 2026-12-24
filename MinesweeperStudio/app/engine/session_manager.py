"""Server-side Gameplay Session Manager coordinating Engine state and active timer tracking."""

from __future__ import annotations

import threading
import time
import uuid
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Any, Callable, Iterable, Sequence

from .board_model import BoardValidationError, FirstClickMode, GameStatus, InvalidMoveError, MarkState
from .game_engine import MinesweeperEngine
from .hint_manager import HintManager, HintType
from .progress_and_stats import ProgressManager
from .score_manager import ScoreConfig, ScoreManager


class SessionNotFoundError(KeyError):
    """Raised when a gameplay session ID does not exist or expired."""


@dataclass
class _SessionRecord:
    session_id: str
    engine: MinesweeperEngine
    play_mode: str = "random"
    chording_enabled: bool = True
    level_id: str | None = None
    level_name: str | None = None
    clock: Callable[[], float] = time.monotonic
    accumulated_seconds: float = 0.0
    playing_started_at: float | None = None
    completion_recorded: bool = False
    last_score_breakdown: dict[str, Any] | None = None
    lock: threading.Lock = field(default_factory=threading.Lock)

    def sync_timer_on_transition(self, prev_status: GameStatus, next_status: GameStatus) -> None:
        now = self.clock()
        if prev_status == GameStatus.PLAYING and self.playing_started_at is not None:
            self.accumulated_seconds += max(0.0, now - self.playing_started_at)
            self.playing_started_at = None

        if next_status == GameStatus.PLAYING:
            if self.playing_started_at is None:
                self.playing_started_at = now
        else:
            self.playing_started_at = None

        self.engine.set_elapsed_seconds(int(self.accumulated_seconds))

    def refresh_elapsed(self) -> None:
        if self.engine.game_status == GameStatus.PLAYING and self.playing_started_at is not None:
            live_total = self.accumulated_seconds + max(0.0, self.clock() - self.playing_started_at)
            self.engine.set_elapsed_seconds(int(live_total))
        else:
            self.engine.set_elapsed_seconds(int(self.accumulated_seconds))

    def reset_timer(self) -> None:
        self.accumulated_seconds = 0.0
        self.playing_started_at = None
        self.completion_recorded = False
        self.last_score_breakdown = None
        self.engine.set_elapsed_seconds(0)

    def build_response(self, state: dict[str, Any] | None = None) -> dict[str, Any]:
        payload_state = state if state is not None else self.engine.get_state()
        if self.last_score_breakdown is not None:
            payload_state["scoreBreakdown"] = self.last_score_breakdown
        if self.level_id is not None:
            payload_state["levelId"] = self.level_id
        if self.level_name is not None:
            payload_state["levelName"] = self.level_name
        return {
            "sessionId": self.session_id,
            "state": payload_state,
            "settings": {
                "playMode": self.play_mode,
                "questionMarkEnabled": self.engine.question_mark_enabled,
                "chordingEnabled": self.chording_enabled,
            },
        }


class GameplaySessionManager:
    """Thread-safe in-memory manager for active Minesweeper gameplay sessions."""

    def __init__(
        self,
        *,
        max_sessions: int = 200,
        clock: Callable[[], float] = time.monotonic,
        score_config: ScoreConfig | None = None,
        persist_progress: bool = True,
    ) -> None:
        self._max_sessions = max(1, int(max_sessions))
        self._clock = clock
        self._score_manager = ScoreManager(score_config)
        self._persist_progress = bool(persist_progress)
        self._sessions: OrderedDict[str, _SessionRecord] = OrderedDict()
        self._registry_lock = threading.Lock()

    def _finalize_score_and_progress(self, rec: _SessionRecord, state: dict[str, Any]) -> None:
        breakdown = self._score_manager.calculate(
            difficulty=rec.engine.difficulty.value,
            game_status=rec.engine.game_status.value,
            elapsed_seconds=rec.engine.elapsed_seconds,
            hints_used=rec.engine.hints_used,
            width=rec.engine.width,
            height=rec.engine.height,
            mine_count=rec.engine.mine_count,
        )
        rec.engine.score = int(breakdown["finalScore"])
        rec.last_score_breakdown = breakdown
        state["score"] = rec.engine.score
        state["scoreBreakdown"] = breakdown

        if (
            self._persist_progress
            and not rec.completion_recorded
            and rec.engine.game_status in (GameStatus.WON, GameStatus.LOST)
        ):
            rec.completion_recorded = True
            ProgressManager().record_completed_game(
                session_id=rec.session_id,
                level_id=rec.level_id,
                level_name=rec.level_name,
                difficulty=rec.engine.difficulty.value,
                play_mode=rec.play_mode,
                width=rec.engine.width,
                height=rec.engine.height,
                mine_count=rec.engine.mine_count,
                game_status=rec.engine.game_status.value,
                elapsed_seconds=rec.engine.elapsed_seconds,
                hints_used=rec.engine.hints_used,
                reveal_actions=rec.engine.reveal_actions,
                score_breakdown=breakdown,
            )

    def _get_record(self, session_id: str) -> _SessionRecord:
        with self._registry_lock:
            rec = self._sessions.get(session_id)
            if rec is None:
                raise SessionNotFoundError(f"Gameplay session '{session_id}' not found.")
            self._sessions.move_to_end(session_id)
            return rec

    def create_session(
        self,
        *,
        difficulty: str = "beginner",
        width: int | None = None,
        height: int | None = None,
        mine_count: int | None = None,
        play_mode: str = "random",
        mine_positions: Iterable[Sequence[int]] | None = None,
        start_cell: Sequence[int] | None = None,
        first_click_mode: FirstClickMode | str = FirstClickMode.SAFE_ZERO_REGION,
        allow_first_click_relocation: bool = False,
        question_mark_enabled: bool = False,
        chording_enabled: bool = True,
        seed: int | None = None,
        level_id: str | None = None,
        level_name: str | None = None,
    ) -> dict[str, Any]:
        normalized_play_mode = str(play_mode or "random").strip().lower()
        if normalized_play_mode not in ("random", "fixed", "remix"):
            raise BoardValidationError(
                f"Unsupported play_mode '{play_mode}'. Expected random, fixed, or remix."
            )

        if normalized_play_mode == "random":
            if mine_positions is not None:
                raise BoardValidationError("Random Free Play cannot accept pre-placed minePositions.")
            relocate = False
        elif normalized_play_mode == "fixed":
            if mine_positions is None:
                raise BoardValidationError("Fixed mode requires explicit minePositions.")
            if allow_first_click_relocation:
                raise BoardValidationError("Fixed Published Level cannot enable allowFirstClickRelocation.")
            relocate = False
        else:  # remix
            if mine_positions is None:
                raise BoardValidationError("Remix mode requires source minePositions.")
            relocate = True if allow_first_click_relocation or allow_first_click_relocation is False else True
            # Note: Remix defaults to True if caller chose play_mode='remix', honoring explicit flag if set True
            relocate = bool(allow_first_click_relocation) if allow_first_click_relocation else True

        engine = MinesweeperEngine(
            difficulty=difficulty,
            width=width,
            height=height,
            mine_count=mine_count,
            first_click_mode=first_click_mode,
            allow_first_click_relocation=relocate,
            question_mark_enabled=question_mark_enabled,
            seed=seed,
            mine_positions=mine_positions,
            start_cell=start_cell,
        )
        sid = uuid.uuid4().hex[:12]
        rec = _SessionRecord(
            session_id=sid,
            engine=engine,
            play_mode=normalized_play_mode,
            chording_enabled=bool(chording_enabled),
            level_id=level_id,
            level_name=level_name,
            clock=self._clock,
        )
        with self._registry_lock:
            self._sessions[sid] = rec
            while len(self._sessions) > self._max_sessions:
                self._sessions.popitem(last=False)
        st = rec.engine.get_state()
        self._finalize_score_and_progress(rec, st)
        return rec.build_response(st)

    def get_state(self, session_id: str) -> dict[str, Any]:
        rec = self._get_record(session_id)
        with rec.lock:
            rec.refresh_elapsed()
            st = rec.engine.get_state()
            self._finalize_score_and_progress(rec, st)
            return rec.build_response(st)

    def get_score(self, session_id: str) -> dict[str, Any]:
        rec = self._get_record(session_id)
        with rec.lock:
            rec.refresh_elapsed()
            st = rec.engine.get_state()
            self._finalize_score_and_progress(rec, st)
            return {
                "sessionId": rec.session_id,
                "scoreBreakdown": rec.last_score_breakdown,
                "gameStatus": rec.engine.game_status.value,
            }

    def reveal(self, session_id: str, row: int, col: int) -> dict[str, Any]:
        rec = self._get_record(session_id)
        with rec.lock:
            prev = rec.engine.game_status
            rec.refresh_elapsed()
            state = rec.engine.reveal_cell(row, col)
            rec.sync_timer_on_transition(prev, rec.engine.game_status)
            state["elapsedSeconds"] = rec.engine.elapsed_seconds
            self._finalize_score_and_progress(rec, state)
            return rec.build_response(state)

    def mark(
        self,
        session_id: str,
        row: int,
        col: int,
        mode: str = "cycle",
    ) -> dict[str, Any]:
        rec = self._get_record(session_id)
        with rec.lock:
            prev = rec.engine.game_status
            rec.refresh_elapsed()
            normalized = mode.strip().lower()
            if normalized == "cycle":
                state = rec.engine.cycle_mark(row, col)
            elif normalized == "toggle_flag":
                state = rec.engine.toggle_flag(row, col)
            elif normalized in ("unmarked", "flagged", "question"):
                state = rec.engine.set_mark(row, col, MarkState(normalized.upper()))
            else:
                raise ValueError(
                    f"Unsupported mark mode '{mode}'. Use cycle, toggle_flag, unmarked, flagged, or question."
                )
            rec.sync_timer_on_transition(prev, rec.engine.game_status)
            state["elapsedSeconds"] = rec.engine.elapsed_seconds
            return rec.build_response(state)

    def chord(self, session_id: str, row: int, col: int) -> dict[str, Any]:
        rec = self._get_record(session_id)
        with rec.lock:
            if not rec.chording_enabled:
                raise ValueError("Chording is disabled in current game settings.")
            prev = rec.engine.game_status
            rec.refresh_elapsed()
            state = rec.engine.chord_cell(row, col)
            rec.sync_timer_on_transition(prev, rec.engine.game_status)
            state["elapsedSeconds"] = rec.engine.elapsed_seconds
            self._finalize_score_and_progress(rec, state)
            return rec.build_response(state)

    def update_settings(
        self,
        session_id: str,
        *,
        question_mark_enabled: bool | None = None,
        chording_enabled: bool | None = None,
    ) -> dict[str, Any]:
        rec = self._get_record(session_id)
        with rec.lock:
            if question_mark_enabled is not None:
                rec.engine.set_question_mark_enabled(question_mark_enabled)
            if chording_enabled is not None:
                rec.chording_enabled = bool(chording_enabled)
            rec.refresh_elapsed()
            return rec.build_response()

    def pause(self, session_id: str) -> dict[str, Any]:
        rec = self._get_record(session_id)
        with rec.lock:
            prev = rec.engine.game_status
            rec.refresh_elapsed()
            rec.engine.pause()
            rec.sync_timer_on_transition(prev, rec.engine.game_status)
            return rec.build_response()

    def resume(self, session_id: str) -> dict[str, Any]:
        rec = self._get_record(session_id)
        with rec.lock:
            prev = rec.engine.game_status
            rec.engine.resume()
            rec.sync_timer_on_transition(prev, rec.engine.game_status)
            return rec.build_response()

    def restart(self, session_id: str, *, new_seed: int | None = None) -> dict[str, Any]:
        rec = self._get_record(session_id)
        with rec.lock:
            state = rec.engine.restart(new_seed=new_seed)
            rec.reset_timer()
            state["elapsedSeconds"] = 0
            return rec.build_response(state)

    def request_hint(
        self,
        session_id: str,
        *,
        trust_player_flags: bool = False,
        allow_probability: bool = True,
        preferred_type: HintType | str | None = None,
    ) -> dict[str, Any]:
        """Generate a Hint solely from observable GameState and apply deduplicated penalty."""
        rec = self._get_record(session_id)
        with rec.lock:
            status = rec.engine.game_status
            if status in (GameStatus.WON, GameStatus.LOST):
                raise InvalidMoveError(f"Cannot request hint when game is {status.value}.")
            if status == GameStatus.PAUSED:
                raise InvalidMoveError("Game is PAUSED; resume before requesting a Hint.")

            rec.refresh_elapsed()
            snapshot = rec.engine.get_state()
            hint = HintManager.generate_hint(
                width=snapshot["boardWidth"],
                height=snapshot["boardHeight"],
                mine_count=snapshot["mineCount"],
                adjacent_mine_counts=snapshot["adjacentMineCounts"],
                revealed_cells=snapshot["revealedCells"],
                flagged_cells=snapshot["flaggedCells"],
                start_cell=snapshot.get("startCell"),
                first_click_mode=snapshot["firstClickMode"],
                trust_player_flags=trust_player_flags,
                allow_probability=allow_probability,
                preferred_type=preferred_type,
            )
            billing = rec.engine.record_hint_usage(
                hint_signature=hint["hintSignature"],
                hint_type=hint["hintType"],
                suggested_cell=hint["suggestedCell"],
                is_deduction=hint["isDeduction"],
                is_probability=hint["isProbability"],
                charge_penalty=bool(hint["chargesPenalty"]),
            )
            hint["penaltyApplied"] = billing["penaltyApplied"]
            hint["penaltyAmount"] = billing["penaltyAmount"]
            hint["duplicateHint"] = billing["duplicateHint"]
            updated_state = rec.engine.get_state()
            resp = rec.build_response(updated_state)
            resp["hint"] = hint
            return resp
