"""Phase 8 & 9 — ProgressManager & StatisticsManager with safe atomic JSON persistence,
schema-version compatibility, session recovery isolation, backup/restore, and integrity repair.

Stores strictly under `data/progress/`:
  - `data/progress/player_progress.json`
  - `data/progress/history.json`
  - `data/progress/statistics.json`
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .persistence_utils import (
    CURRENT_SCHEMA_VERSION,
    atomic_write_json,
    get_data_root,
    get_file_lock,
    safe_read_json,
)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _default_progress() -> dict[str, Any]:
    return {
        "schemaVersion": CURRENT_SCHEMA_VERSION,
        "totalGames": 0,
        "wins": 0,
        "losses": 0,
        "abandonedGames": 0,
        "completedLevels": {},
        "highestScore": 0,
        "bestCompletionTimeSeconds": None,
        "totalHintsUsed": 0,
        "activeGames": {},
        "updatedAt": None,
    }


def _default_history() -> list[dict[str, Any]]:
    return []


def _sanitize_active_entry(key: str, raw: dict[str, Any]) -> dict[str, Any]:
    """Strip hidden ground-truth (`minePositions`, `chargedHintSignatures`, `seed`) for UI APIs."""
    snap = raw.get("recoverySnapshot") if isinstance(raw.get("recoverySnapshot"), dict) else raw
    return {
        "sessionId": raw.get("sessionId") or key,
        "levelId": raw.get("levelId"),
        "levelName": raw.get("levelName"),
        "difficulty": snap.get("difficulty") or raw.get("difficulty") or "custom",
        "playMode": raw.get("playMode", "random"),
        "width": snap.get("width") or raw.get("width"),
        "height": snap.get("height") or raw.get("height"),
        "mineCount": snap.get("mineCount") if snap.get("mineCount") is not None else raw.get("mineCount"),
        "elapsedSeconds": int(snap.get("elapsedSeconds", raw.get("elapsedSeconds", 0))),
        "gameStatus": snap.get("gameStatus") or raw.get("gameStatus") or "PLAYING",
        "revealedCount": len(snap.get("revealedCells", raw.get("revealedCells", []))),
        "flagCount": len(snap.get("flaggedCells", raw.get("flaggedCells", []))),
        "hintsUsed": int(snap.get("hintsUsed", raw.get("hintsUsed", 0))),
        "puzzleSignature": raw.get("puzzleSignature"),
        "updatedAt": raw.get("updatedAt"),
        "recoverable": isinstance(raw.get("recoverySnapshot"), dict),
    }


def _compute_bucket_stats(entries: list[dict[str, Any]]) -> dict[str, Any]:
    total = len(entries)
    if total == 0:
        return {
            "totalGames": 0,
            "wins": 0,
            "losses": 0,
            "winRate": 0.0,
            "averageCompletionTime": None,
            "bestCompletionTime": None,
            "averageScore": 0.0,
            "highestScore": 0,
            "averageHintsUsed": 0.0,
        }

    wins_list = [e for e in entries if e.get("gameStatus") == "WON"]
    losses_list = [e for e in entries if e.get("gameStatus") == "LOST"]
    win_times = [int(e["elapsedSeconds"]) for e in wins_list if isinstance(e.get("elapsedSeconds"), (int, float))]
    scores = [int(e.get("finalScore", 0)) for e in entries]
    hints = [int(e.get("hintsUsed", 0)) for e in entries]

    return {
        "totalGames": total,
        "wins": len(wins_list),
        "losses": len(losses_list),
        "winRate": round(len(wins_list) / total, 4),
        "averageCompletionTime": round(sum(win_times) / len(win_times), 2) if win_times else None,
        "bestCompletionTime": min(win_times) if win_times else None,
        "averageScore": round(sum(scores) / total, 2),
        "highestScore": max(scores) if scores else 0,
        "averageHintsUsed": round(sum(hints) / total, 2),
    }


class StatisticsManager:
    """Computes live player statistics purely from `data/progress/history.json`."""

    @staticmethod
    def compute_from_history(history: list[dict[str, Any]]) -> dict[str, Any]:
        overall = _compute_bucket_stats(history)

        by_difficulty: dict[str, Any] = {}
        for diff in ("beginner", "intermediate", "expert", "custom"):
            subset = [e for e in history if str(e.get("difficulty", "")).lower() == diff]
            by_difficulty[diff] = _compute_bucket_stats(subset)

        level_ids = sorted({str(e["levelId"]) for e in history if e.get("levelId")})
        by_level: dict[str, Any] = {}
        for lid in level_ids:
            subset = [e for e in history if str(e.get("levelId")) == lid]
            bucket = _compute_bucket_stats(subset)
            bucket["levelName"] = subset[-1].get("levelName") or lid
            by_level[lid] = bucket

        return {
            "schemaVersion": CURRENT_SCHEMA_VERSION,
            **overall,
            "byDifficulty": by_difficulty,
            "byLevel": by_level,
            "updatedAt": _utc_now_iso(),
        }


class ProgressManager:
    """Thread-safe atomic JSON manager for player progress, session recovery, history, and stats."""

    def __init__(self, data_dir: str | Path | None = None) -> None:
        self.root = get_data_root(data_dir)
        self.progress_dir = self.root / "progress"
        self.progress_dir.mkdir(parents=True, exist_ok=True)
        self.progress_path = self.progress_dir / "player_progress.json"
        self.history_path = self.progress_dir / "history.json"
        self.statistics_path = self.progress_dir / "statistics.json"

    def _read_raw_progress_unlocked(self) -> tuple[dict[str, Any], bool]:
        data, recovered = safe_read_json(self.progress_path, _default_progress)
        defaults = _default_progress()
        # Backward-compatible schema upgrade: fill missing fields without erasing legacy data
        for k, v in defaults.items():
            data.setdefault(k, v)
        if not isinstance(data.get("activeGames"), dict):
            data["activeGames"] = {}
        if not isinstance(data.get("completedLevels"), dict):
            data["completedLevels"] = {}
        data["schemaVersion"] = CURRENT_SCHEMA_VERSION
        return data, recovered

    def get_progress(self, *, include_internal: bool = False) -> dict[str, Any]:
        """Return progress summary. Strips hidden `minePositions` unless `include_internal=True`."""
        lock = get_file_lock(self.progress_path)
        with lock:
            data, recovered = self._read_raw_progress_unlocked()
            out = dict(data)
            out["corruptedRecovered"] = recovered
            if not include_internal:
                sanitized_active = {
                    k: _sanitize_active_entry(k, v)
                    for k, v in data.get("activeGames", {}).items()
                    if isinstance(v, dict)
                }
                out["activeGames"] = sanitized_active
                sessions_list = sorted(
                    [v for v in sanitized_active.values() if v.get("recoverable")],
                    key=lambda x: str(x.get("updatedAt") or ""),
                    reverse=True,
                )
                out["activeSessions"] = sessions_list
            return out

    def get_history(self, *, limit: int | None = None) -> list[dict[str, Any]]:
        lock = get_file_lock(self.history_path)
        with lock:
            entries, _ = safe_read_json(self.history_path, _default_history)
            ordered = list(reversed(entries))
            if limit is not None and limit >= 0:
                return ordered[:limit]
            return ordered

    def get_statistics(self) -> dict[str, Any]:
        h_lock = get_file_lock(self.history_path)
        s_lock = get_file_lock(self.statistics_path)
        with h_lock:
            entries, _ = safe_read_json(self.history_path, _default_history)
        stats = StatisticsManager.compute_from_history(entries)
        with s_lock:
            atomic_write_json(self.statistics_path, stats)
        return stats

    def save_active_snapshot(
        self,
        *,
        level_id: str,
        snapshot: dict[str, Any],
        puzzle_signature: str | None = None,
    ) -> None:
        """Legacy helper: save a lightweight active snapshot without touching completed totals."""
        if not level_id:
            return
        p_lock = get_file_lock(self.progress_path)
        with p_lock:
            prog, _ = self._read_raw_progress_unlocked()
            active = prog.setdefault("activeGames", {})
            active[str(level_id)] = {
                "levelId": str(level_id),
                "revealedCells": snapshot.get("revealedCells", []),
                "flaggedCells": snapshot.get("flaggedCells", []),
                "questionCells": snapshot.get("questionCells", []),
                "questionMarkEnabled": bool(snapshot.get("questionMarkEnabled", False)),
                "elapsedSeconds": int(snapshot.get("elapsedSeconds", 0)),
                "gameStatus": snapshot.get("gameStatus", "PLAYING"),
                "hintsUsed": int(snapshot.get("hintsUsed", 0)),
                "puzzleSignature": puzzle_signature,
                "updatedAt": _utc_now_iso(),
            }
            prog["updatedAt"] = _utc_now_iso()
            atomic_write_json(self.progress_path, prog)

    def save_active_session(
        self,
        *,
        session_id: str,
        level_id: str | None,
        level_name: str | None,
        play_mode: str,
        chording_enabled: bool,
        recovery_snapshot: dict[str, Any],
        puzzle_signature: str | None = None,
    ) -> None:
        """Persist full server-side recovery snapshot for an ongoing (READY/PLAYING/PAUSED) game."""
        if recovery_snapshot.get("gameStatus") in ("WON", "LOST"):
            return
        p_lock = get_file_lock(self.progress_path)
        with p_lock:
            prog, _ = self._read_raw_progress_unlocked()
            active = prog.setdefault("activeGames", {})
            active[session_id] = {
                "schemaVersion": CURRENT_SCHEMA_VERSION,
                "sessionId": session_id,
                "levelId": level_id,
                "levelName": level_name,
                "playMode": play_mode,
                "chordingEnabled": bool(chording_enabled),
                "puzzleSignature": puzzle_signature,
                "recoverySnapshot": recovery_snapshot,
                "updatedAt": _utc_now_iso(),
            }
            # Cap stored active snapshots cleanly at 30 most recent
            if len(active) > 30:
                sorted_keys = sorted(
                    active.keys(),
                    key=lambda k: str(active[k].get("updatedAt") or ""),
                    reverse=True,
                )
                prog["activeGames"] = {k: active[k] for k in sorted_keys[:30]}
            prog["updatedAt"] = _utc_now_iso()
            atomic_write_json(self.progress_path, prog)

    def load_active_session_snapshot(self, session_id: str) -> dict[str, Any] | None:
        """Backend-internal lookup returning the full recovery entry if present."""
        p_lock = get_file_lock(self.progress_path)
        with p_lock:
            prog, _ = self._read_raw_progress_unlocked()
            rec = prog.get("activeGames", {}).get(session_id)
            if not isinstance(rec, dict) or not isinstance(rec.get("recoverySnapshot"), dict):
                return None
            return dict(rec)

    def abandon_active_session(self, session_id: str, *, count_as_abandoned: bool = True) -> bool:
        """Remove an ongoing session from `activeGames` without marking it completed or won/lost."""
        p_lock = get_file_lock(self.progress_path)
        with p_lock:
            prog, _ = self._read_raw_progress_unlocked()
            active = prog.setdefault("activeGames", {})
            removed = active.pop(session_id, None) is not None
            if removed and count_as_abandoned:
                prog["abandonedGames"] = int(prog.get("abandonedGames", 0)) + 1
            if removed:
                prog["updatedAt"] = _utc_now_iso()
                atomic_write_json(self.progress_path, prog)
            return removed

    def record_completed_game(
        self,
        *,
        session_id: str,
        level_id: str | None,
        level_name: str | None,
        difficulty: str,
        play_mode: str,
        width: int,
        height: int,
        mine_count: int,
        game_status: str,
        elapsed_seconds: int,
        hints_used: int,
        reveal_actions: int,
        score_breakdown: dict[str, Any],
    ) -> dict[str, Any]:
        """Persist a legitimately completed game (`WON` or `LOST`) once and update stats."""
        status = str(game_status).strip().upper()
        if status not in ("WON", "LOST"):
            raise ValueError(f"Only finished games (WON/LOST) may be recorded, got '{game_status}'.")

        now = _utc_now_iso()
        elapsed = max(0, int(elapsed_seconds))
        hints = max(0, int(hints_used))
        final_score = int(score_breakdown.get("finalScore", 0))
        resolved_level_id = level_id or f"freeplay-{difficulty}-{width}x{height}-{mine_count}"
        resolved_level_name = level_name or f"{str(difficulty).title()} ({width}×{height})"

        entry = {
            "schemaVersion": CURRENT_SCHEMA_VERSION,
            "sessionId": session_id,
            "levelId": resolved_level_id,
            "levelName": resolved_level_name,
            "difficulty": str(difficulty).lower(),
            "playMode": play_mode,
            "width": width,
            "height": height,
            "mineCount": mine_count,
            "gameStatus": status,
            "elapsedSeconds": elapsed,
            "hintsUsed": hints,
            "revealActions": int(reveal_actions),
            "baseScore": int(score_breakdown.get("baseScore", 0)),
            "completionBonus": int(score_breakdown.get("completionBonus", 0)),
            "efficiencyBonus": int(score_breakdown.get("efficiencyBonus", 0)),
            "hintPenalty": int(score_breakdown.get("hintPenalty", 0)),
            "errorPenalty": 0,
            "finalScore": final_score,
            "completedAt": now,
        }

        h_lock = get_file_lock(self.history_path)
        with h_lock:
            history, _ = safe_read_json(self.history_path, _default_history)
            if any(item.get("sessionId") == session_id for item in history):
                return self.get_progress()
            history.append(entry)
            if len(history) > 2000:
                history = history[-2000:]
            atomic_write_json(self.history_path, history)

        p_lock = get_file_lock(self.progress_path)
        with p_lock:
            prog, _ = self._read_raw_progress_unlocked()
            prog["totalGames"] = int(prog.get("totalGames", 0)) + 1
            prog["totalHintsUsed"] = int(prog.get("totalHintsUsed", 0)) + hints
            if status == "WON":
                prog["wins"] = int(prog.get("wins", 0)) + 1
                if final_score > int(prog.get("highestScore", 0)):
                    prog["highestScore"] = final_score
                best_t = prog.get("bestCompletionTimeSeconds")
                if best_t is None or elapsed < int(best_t):
                    prog["bestCompletionTimeSeconds"] = elapsed

                completed_levels = prog.setdefault("completedLevels", {})
                lvl_rec = completed_levels.get(
                    resolved_level_id,
                    {
                        "levelId": resolved_level_id,
                        "levelName": resolved_level_name,
                        "completions": 0,
                        "bestScore": 0,
                        "bestTimeSeconds": None,
                    },
                )
                lvl_rec["completions"] = int(lvl_rec.get("completions", 0)) + 1
                lvl_rec["bestScore"] = max(int(lvl_rec.get("bestScore", 0)), final_score)
                prev_best_t = lvl_rec.get("bestTimeSeconds")
                lvl_rec["bestTimeSeconds"] = (
                    elapsed if prev_best_t is None else min(int(prev_best_t), elapsed)
                )
                lvl_rec["lastPlayedAt"] = now
                completed_levels[resolved_level_id] = lvl_rec
            else:
                prog["losses"] = int(prog.get("losses", 0)) + 1

            # Clear BOTH session_id and level_id active keys on completion
            active = prog.setdefault("activeGames", {})
            active.pop(session_id, None)
            active.pop(resolved_level_id, None)
            prog["updatedAt"] = now
            atomic_write_json(self.progress_path, prog)

        stats = StatisticsManager.compute_from_history(history)
        s_lock = get_file_lock(self.statistics_path)
        with s_lock:
            atomic_write_json(self.statistics_path, stats)

        return self.get_progress()

    def verify_and_repair_integrity(self) -> dict[str, Any]:
        """Audit & repair consistency between `history.json`, `player_progress.json`, and `statistics.json`."""
        h_lock = get_file_lock(self.history_path)
        p_lock = get_file_lock(self.progress_path)
        s_lock = get_file_lock(self.statistics_path)

        issues: list[str] = []
        with h_lock:
            raw_history, hist_corrupt = safe_read_json(self.history_path, _default_history)
            if hist_corrupt:
                issues.append("history.json corrupted or missing; recovered empty history.")
            seen_sids: set[str] = set()
            deduped_history: list[dict[str, Any]] = []
            duplicates_removed = 0
            for item in raw_history:
                if not isinstance(item, dict):
                    continue
                sid = item.get("sessionId")
                if sid and sid in seen_sids:
                    duplicates_removed += 1
                    continue
                if sid:
                    seen_sids.add(str(sid))
                item.setdefault("schemaVersion", CURRENT_SCHEMA_VERSION)
                deduped_history.append(item)
            if duplicates_removed:
                issues.append(f"Removed {duplicates_removed} duplicate history entries.")
            atomic_write_json(self.history_path, deduped_history)

        recomputed_stats = StatisticsManager.compute_from_history(deduped_history)
        with s_lock:
            atomic_write_json(self.statistics_path, recomputed_stats)

        with p_lock:
            prog, prog_corrupt = self._read_raw_progress_unlocked()
            repaired_progress = bool(prog_corrupt)
            if prog_corrupt:
                issues.append("player_progress.json corrupted or missing; rebuilt from history.")
            # Check mismatches against canonical history
            if (
                int(prog.get("totalGames", 0)) != recomputed_stats["totalGames"]
                or int(prog.get("wins", 0)) != recomputed_stats["wins"]
                or int(prog.get("losses", 0)) != recomputed_stats["losses"]
            ):
                repaired_progress = True
                issues.append("Progress totals diverged from history.json; reconciled cleanly.")

            completed_levels: dict[str, Any] = {}
            total_hints = 0
            for item in deduped_history:
                total_hints += int(item.get("hintsUsed", 0))
                if item.get("gameStatus") == "WON":
                    lid = str(item.get("levelId") or f"freeplay-{item.get('difficulty')}")
                    lvl = completed_levels.setdefault(
                        lid,
                        {
                            "levelId": lid,
                            "levelName": item.get("levelName") or lid,
                            "completions": 0,
                            "bestScore": 0,
                            "bestTimeSeconds": None,
                        },
                    )
                    lvl["completions"] += 1
                    lvl["bestScore"] = max(lvl["bestScore"], int(item.get("finalScore", 0)))
                    el = int(item.get("elapsedSeconds", 0))
                    lvl["bestTimeSeconds"] = el if lvl["bestTimeSeconds"] is None else min(lvl["bestTimeSeconds"], el)
                    lvl["lastPlayedAt"] = item.get("completedAt")

            prog["schemaVersion"] = CURRENT_SCHEMA_VERSION
            prog["totalGames"] = recomputed_stats["totalGames"]
            prog["wins"] = recomputed_stats["wins"]
            prog["losses"] = recomputed_stats["losses"]
            prog["highestScore"] = recomputed_stats["highestScore"]
            prog["bestCompletionTimeSeconds"] = recomputed_stats["bestCompletionTime"]
            prog["totalHintsUsed"] = total_hints
            prog["completedLevels"] = completed_levels
            prog["updatedAt"] = _utc_now_iso()
            atomic_write_json(self.progress_path, prog)

        return {
            "consistent": len(issues) == 0,
            "issuesFound": issues,
            "duplicatesRemoved": duplicates_removed,
            "repairedProgressFromHistory": repaired_progress,
            "rebuiltStatistics": True,
            "historyCount": len(deduped_history),
            "totalGames": recomputed_stats["totalGames"],
            "activeSessionsCount": len(prog.get("activeGames", {})),
            "activeGamesCount": len(prog.get("activeGames", {})),
            "corruptedRecovered": bool(hist_corrupt or prog_corrupt),
        }

    def create_backup(self) -> dict[str, Any]:
        """Create an atomic JSON backup bundle of progress, history, and statistics."""
        p_lock = get_file_lock(self.progress_path)
        h_lock = get_file_lock(self.history_path)
        with p_lock:
            prog, _ = self._read_raw_progress_unlocked()
        with h_lock:
            hist, _ = safe_read_json(self.history_path, _default_history)
        stats = StatisticsManager.compute_from_history(hist)
        return {
            "schemaVersion": CURRENT_SCHEMA_VERSION,
            "format": "minesweeper-studio-backup",
            "backedUpAt": _utc_now_iso(),
            "playerProgress": prog,
            "history": hist,
            "statistics": stats,
        }

    def restore_backup(self, bundle: dict[str, Any]) -> dict[str, Any]:
        """Validate and atomically restore a previously exported progress/history backup bundle."""
        if not isinstance(bundle, dict) or bundle.get("format") != "minesweeper-studio-backup":
            raise ValueError("Invalid backup format (expected 'minesweeper-studio-backup').")
        ver = int(bundle.get("schemaVersion", 0))
        if ver < 1 or ver > CURRENT_SCHEMA_VERSION:
            raise ValueError(f"Unsupported backup schemaVersion: {ver}.")
        prog = bundle.get("playerProgress")
        hist = bundle.get("history")
        if not isinstance(prog, dict) or not isinstance(hist, list):
            raise ValueError("Backup bundle missing valid 'playerProgress' or 'history'.")

        p_lock = get_file_lock(self.progress_path)
        h_lock = get_file_lock(self.history_path)
        s_lock = get_file_lock(self.statistics_path)
        with h_lock:
            atomic_write_json(self.history_path, hist)
        with p_lock:
            prog["schemaVersion"] = CURRENT_SCHEMA_VERSION
            atomic_write_json(self.progress_path, prog)
        recomputed = StatisticsManager.compute_from_history(hist)
        with s_lock:
            atomic_write_json(self.statistics_path, recomputed)
        report = self.verify_and_repair_integrity()
        report["restoredHistoryCount"] = len(hist)
        return report
