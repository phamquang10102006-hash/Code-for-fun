"""Phase 8 Tests: ScoreManager, ProgressManager, Statistics, LevelManager, DifficultyAnalyzer, Persistence & UI."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.engine import (
    CreatorStorage,
    DifficultyAnalyzer,
    LevelManager,
    ProgressManager,
    ScoreConfig,
    ScoreManager,
    StatisticsManager,
)
from app.main import app


def test_score_manager_formula_clamping_and_classic_mode_rules():
    sm = ScoreManager()

    # Fast Beginner win with 1 hint: Base(100) + Comp(50) + Eff(50 * (90-18)/90 = 40) - Hint(5) = 185
    win_fast = sm.calculate(
        difficulty="beginner",
        game_status="WON",
        elapsed_seconds=18,
        hints_used=1,
        width=9,
        height=9,
        mine_count=10,
    )
    assert win_fast["baseScore"] == 100
    assert win_fast["completionBonus"] == 50
    assert win_fast["efficiencyBonus"] == 40
    assert win_fast["hintPenalty"] == 5
    assert win_fast["errorPenalty"] == 0
    assert win_fast["finalScore"] == 185

    # Huge hints -> never negative (clamped to 0)
    win_clamped = sm.calculate(
        difficulty="beginner",
        game_status="WON",
        elapsed_seconds=90,
        hints_used=50,
    )
    assert win_clamped["finalScore"] == 0

    # Lost / Active game -> 0 completion points, zero ErrorPenalty
    lost = sm.calculate(difficulty="expert", game_status="LOST", elapsed_seconds=10, hints_used=2)
    assert lost["finalScore"] == 0
    assert lost["baseScore"] == 0
    assert lost["completionBonus"] == 0
    assert lost["errorPenalty"] == 0

    # Disabled scoring mode
    sm_off = ScoreManager(ScoreConfig(enabled=False))
    disabled = sm_off.calculate(difficulty="beginner", game_status="WON", elapsed_seconds=5, hints_used=0)
    assert disabled["enabled"] is False
    assert disabled["finalScore"] == 0


def test_progress_statistics_persistence_corruption_and_concurrency(tmp_path: Path):
    pm = ProgressManager(data_dir=tmp_path)

    # Empty data safety (no zero division)
    empty_stats = pm.get_statistics()
    assert empty_stats["totalGames"] == 0
    assert empty_stats["winRate"] == 0.0
    assert empty_stats["averageCompletionTime"] is None
    assert empty_stats["bestCompletionTime"] is None

    # Saving active incomplete snapshot NEVER increments completed counts
    pm.save_active_snapshot(
        level_id="preset-beginner",
        snapshot={"revealedCells": [[0, 0]], "elapsedSeconds": 12, "gameStatus": "PLAYING", "hintsUsed": 0},
    )
    prog_incomplete = pm.get_progress()
    assert prog_incomplete["totalGames"] == 0
    assert prog_incomplete["wins"] == 0
    assert "preset-beginner" in prog_incomplete["activeGames"]

    # Record WIN and LOSS and verify disk paths + restart recovery
    sm = ScoreManager()
    bd_win = sm.calculate(difficulty="beginner", game_status="WON", elapsed_seconds=20, hints_used=1)
    pm.record_completed_game(
        session_id="sess-1",
        level_id="preset-beginner",
        level_name="Beginner",
        difficulty="beginner",
        play_mode="random",
        width=9,
        height=9,
        mine_count=10,
        game_status="WON",
        elapsed_seconds=20,
        hints_used=1,
        reveal_actions=12,
        score_breakdown=bd_win,
    )
    # Duplicate recording of same session_id is idempotent
    pm.record_completed_game(
        session_id="sess-1",
        level_id="preset-beginner",
        level_name="Beginner",
        difficulty="beginner",
        play_mode="random",
        width=9,
        height=9,
        mine_count=10,
        game_status="WON",
        elapsed_seconds=20,
        hints_used=1,
        reveal_actions=12,
        score_breakdown=bd_win,
    )
    bd_loss = sm.calculate(difficulty="beginner", game_status="LOST", elapsed_seconds=15, hints_used=0)
    pm.record_completed_game(
        session_id="sess-2",
        level_id="preset-beginner",
        level_name="Beginner",
        difficulty="beginner",
        play_mode="random",
        width=9,
        height=9,
        mine_count=10,
        game_status="LOST",
        elapsed_seconds=15,
        hints_used=0,
        reveal_actions=3,
        score_breakdown=bd_loss,
    )

    assert (tmp_path / "progress" / "player_progress.json").exists()
    assert (tmp_path / "progress" / "history.json").exists()
    assert (tmp_path / "progress" / "statistics.json").exists()

    # Simulated server restart with fresh ProgressManager instance
    pm_restarted = ProgressManager(data_dir=tmp_path)
    p2 = pm_restarted.get_progress()
    s2 = pm_restarted.get_statistics()
    assert p2["totalGames"] == 2
    assert p2["wins"] == 1
    assert p2["losses"] == 1
    assert p2["highestScore"] == bd_win["finalScore"]
    assert p2["bestCompletionTimeSeconds"] == 20
    assert s2["winRate"] == 0.5
    assert s2["averageCompletionTime"] == 20.0
    assert s2["byDifficulty"]["beginner"]["totalGames"] == 2
    assert s2["byLevel"]["preset-beginner"]["wins"] == 1

    # Handle corrupted JSON gracefully without crashing
    (tmp_path / "progress" / "player_progress.json").write_text("{corrupt json", encoding="utf-8")
    recovered_p = pm_restarted.get_progress()
    assert recovered_p["corruptedRecovered"] is True
    assert recovered_p["totalGames"] == 0

    # Concurrent multi-thread writes preserve all completed records cleanly
    conc_dir = tmp_path / "conc"
    pm_conc = ProgressManager(data_dir=conc_dir)

    def write_worker(idx: int) -> None:
        bd = sm.calculate(difficulty="custom", game_status="WON", elapsed_seconds=10 + idx, hints_used=0)
        pm_conc.record_completed_game(
            session_id=f"c-{idx}",
            level_id="custom-conc",
            level_name="Concurrent",
            difficulty="custom",
            play_mode="random",
            width=5,
            height=5,
            mine_count=3,
            game_status="WON",
            elapsed_seconds=10 + idx,
            hints_used=0,
            reveal_actions=5,
            score_breakdown=bd,
        )

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(write_worker, range(20)))

    assert pm_conc.get_progress()["totalGames"] == 20
    assert len(pm_conc.get_history()) == 20


def test_api_gameplay_score_progress_history_statistics_and_security(tmp_path: Path):
    client = TestClient(app)

    # Client cannot tamper with finalScore on game creation
    r_forge = client.post(
        "/api/play/new",
        json={"difficulty": "beginner", "finalScore": 99999},
    )
    assert r_forge.status_code == 422

    # Play & win a 4x4 zero-mine game with 1 hint vs without hint, plus lose one game
    r_new = client.post(
        "/api/play/new",
        json={"difficulty": "custom", "width": 4, "height": 4, "mineCount": 0, "seed": 1},
    )
    sid = r_new.json()["sessionId"]
    # Opening Solver tab does NOT charge hint penalty or add score
    assert client.post("/api/solver/analyze", json={"sessionId": sid}).status_code == 200
    assert client.get(f"/api/play/{sid}/score").json()["scoreBreakdown"]["finalScore"] == 0

    # Win game in 1 click -> server calculates final score & persists progress + history + statistics
    r_win = client.post(f"/api/play/{sid}/reveal", json={"row": 1, "col": 1})
    assert r_win.status_code == 200
    st = r_win.json()["state"]
    assert st["gameStatus"] == "WON"
    bd = st["scoreBreakdown"]
    assert bd["finalScore"] == bd["baseScore"] + bd["completionBonus"] + bd["efficiencyBonus"] - bd["hintPenalty"]
    assert bd["errorPenalty"] == 0
    assert st["score"] == bd["finalScore"]

    r_prog = client.get("/api/progress").json()["progress"]
    r_hist = client.get("/api/history").json()["history"]
    r_stats = client.get("/api/statistics").json()["statistics"]
    assert r_prog["totalGames"] == 1
    assert r_prog["wins"] == 1
    assert len(r_hist) == 1
    assert r_stats["wins"] == 1
    assert r_stats["winRate"] == 1.0


def test_level_manager_crud_path_traversal_creator_protection_and_difficulty_analyzer():
    client = TestClient(app)

    # Create a published Creator map via Phase 4 CreatorStorage (reads isolated MINESWEEPER_DATA_DIR)
    cs = CreatorStorage()
    cs.save_map(
        {
            "id": "pub-creator-map",
            "name": "Published Creator",
            "width": 5,
            "height": 5,
            "mineCount": 1,
            "minePositions": [[4, 4]],
            "startCell": [0, 0],
            "firstClickMode": "SAFE_ZERO_REGION",
            "solvabilityMode": "LOGIC_SOLVABLE",
            "published": True,
        }
    )

    # 1. List distinguishes Presets, Built-in, Custom, and Creator Maps
    catalog = client.get("/api/levels").json()
    assert any(p["id"] == "preset-beginner" and p["category"] == "preset" for p in catalog["levels"])
    assert any(c["id"] == "pub-creator-map" and c["category"] == "creator" for c in catalog["levels"])

    # 2. Protected Published Creator map & Built-in Preset cannot be overwritten or deleted without explicit flag
    assert client.put("/api/levels/preset-beginner", json={"name": "Hacked"}).status_code == 403
    assert client.delete("/api/levels/preset-beginner").status_code == 403
    assert client.put("/api/levels/pub-creator-map", json={"name": "Overwrite"}).status_code == 403
    assert client.delete("/api/levels/pub-creator-map").status_code == 403

    # 3. Path traversal rejected cleanly
    assert client.get("/api/levels/bad.id").status_code == 400
    assert client.post(
        "/api/levels",
        json={"id": "bad/traversal", "name": "Evil", "width": 5, "height": 5, "mineCount": 2},
    ).status_code == 400

    # 4. Custom Level full CRUD lifecycle
    r_cr = client.post(
        "/api/levels",
        json={"id": "my-custom-8x8", "name": "My 8x8", "width": 8, "height": 8, "mineCount": 10},
    )
    assert r_cr.status_code == 200
    assert r_cr.json()["level"]["category"] == "custom"

    r_up = client.put("/api/levels/my-custom-8x8", json={"name": "My Updated 8x8", "mineCount": 12})
    assert r_up.status_code == 200
    assert r_up.json()["level"]["mineCount"] == 12

    # 5. Play built-in fixed level hides minePositions while active!
    r_play_lvl = client.post("/api/levels/builtin-logic-starter-7x7/play")
    assert r_play_lvl.status_code == 200
    st0 = r_play_lvl.json()["state"]
    assert st0["startCell"] == [3, 3]
    assert "minePositions" not in st0

    # 6. Difficulty Analyzer evaluates algorithmic structure + empirical player data
    r_diff = client.post("/api/difficulty/analyze", json={"levelId": "builtin-logic-starter-7x7"})
    assert r_diff.status_code == 200
    ana = r_diff.json()["analysis"]
    assert ana["presetDifficulty"] == "custom"
    assert ana["solvableByPureLogic"] is True
    assert ana["algorithmicDifficulty"] in ("EASY", "MEDIUM", "HARD")
    assert ana["playerEmpiricalDifficulty"]["rating"] == "NO_DATA"

    # Delete custom level cleanly
    assert client.delete("/api/levels/my-custom-8x8").status_code == 204
    assert client.get("/api/levels/my-custom-8x8").status_code == 404


def test_phase8_frontend_ui_elements_present():
    client = TestClient(app)
    html = client.get("/").text
    js = client.get("/static/app.js").text

    for marker in (
        'data-view="stats"',
        'id="view-stats"',
        'id="result-score-summary"',
        'id="progress-summary-cards"',
        'id="stats-difficulty-body"',
        'id="stats-level-body"',
        'id="history-table-body"',
        'id="levels-catalog-list"',
        'id="difficulty-analysis-box"',
        'id="btn-lvl-create"',
    ):
        assert marker in html

    for api_ref in ("/api/progress", "/api/statistics", "/api/history", "/api/levels", "/api/difficulty/analyze"):
        assert api_ref in js
