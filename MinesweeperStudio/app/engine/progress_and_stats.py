"""Phase 8 — ProgressManager & StatisticsManager with safe JSON persistence under `data/progress/`.

Stores:
  - `data/progress/player_progress.json`
  - `data/progress/history.json`
  - `data/progress/statistics.json`
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .persistence_utils import atomic_write_json, get_data_root, get_file_lock, safe_read_json


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _default_progress() -> dict[str, Any]:
    return {
        "totalGames": 0,
        "wins": 0,
        "losses": 0,
        "completedLevels": {},
        "highestScore": 0,
        "bestCompletionTimeSeconds": None,
        "totalHintsUsed": 0,
        "activeGames": {},
        "updatedAt": None,
    }


def _default_history() -> list[dict[str, Any]]:
    return []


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
            **overall,
            "byDifficulty": by_difficulty,
            "byLevel": by_level,
            "updatedAt": _utc_now_iso(),
        }


class ProgressManager:
    """Thread-safe atomic JSON manager for player progress, game history, and statistics."""

    def __init__(self, data_dir: str | Path | None = None) -> None:
        self.root = get_data_root(data_dir)
        self.progress_dir = self.root / "progress"
        self.progress_dir.mkdir(parents=True, exist_ok=True)
        self.progress_path = self.progress_dir / "player_progress.json"
        self.history_path = self.progress_dir / "history.json"
        self.statistics_path = self.progress_dir / "statistics.json"

    def get_progress(self) -> dict[str, Any]:
        lock = get_file_lock(self.progress_path)
        with lock:
            data, recovered = safe_read_json(self.progress_path, _default_progress)
            defaults = _default_progress()
            for k, v in defaults.items():
                data.setdefault(k, v)
            data["corruptedRecovered"] = recovered
            return data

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
        """Save an in-progress snapshot without incrementing totalGames/wins/losses."""
        if not level_id:
            return
        p_lock = get_file_lock(self.progress_path)
        with p_lock:
            prog, _ = safe_read_json(self.progress_path, _default_progress)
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
                # Idempotent guard: already recorded
                return self.get_progress()
            history.append(entry)
            # Keep bounded recent history if huge while keeping reasonable size
            if len(history) > 2000:
                history = history[-2000:]
            atomic_write_json(self.history_path, history)

        p_lock = get_file_lock(self.progress_path)
        with p_lock:
            prog, _ = safe_read_json(self.progress_path, _default_progress)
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

            # Remove completed active snapshot if any
            prog.setdefault("activeGames", {}).pop(resolved_level_id, None)
            prog["updatedAt"] = now
            atomic_write_json(self.progress_path, prog)

        # Recompute and persist statistics.json cleanly
        stats = StatisticsManager.compute_from_history(history)
        s_lock = get_file_lock(self.statistics_path)
        with s_lock:
            atomic_write_json(self.statistics_path, stats)

        return prog
