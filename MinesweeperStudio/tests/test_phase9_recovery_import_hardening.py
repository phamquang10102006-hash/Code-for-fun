"""Phase 9 Tests: Active Session Recovery, Level Import/Export, Data Integrity & UX Hardening."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi.testclient import TestClient

from app.engine import (
    CreatorStorage,
    GameStatus,
    GameplaySessionManager,
    LevelManager,
    MinesweeperEngine,
    ProgressManager,
    SessionNotFoundError,
)
from app.main import STATIC_DIR, app


class _FakeClock:
    def __init__(self, start: float = 1000.0) -> None:
        self.t = float(start)

    def __call__(self) -> float:
        return self.t

    def advance(self, seconds: float) -> None:
        self.t += float(seconds)


def test_session_recovery_timer_pause_flags_hints_and_no_leak():
    clock = _FakeClock(100.0)
    mgr1 = GameplaySessionManager(clock=clock)

    created = mgr1.create_session(
        difficulty="custom",
        width=5,
        height=5,
        mine_count=4,
        play_mode="fixed",
        mine_positions=[[0, 2], [1, 0], [1, 1], [1, 2]],
        start_cell=[4, 4],
        question_mark_enabled=True,
    )
    sid = created["sessionId"]

    # Play, advance timer, set flag + question mark, take hint, then pause
    mgr1.reveal(sid, 4, 4)
    clock.advance(14.0)
    mgr1.mark(sid, 1, 0, mode="flagged")
    mgr1.mark(sid, 0, 1, mode="question")
    hint_resp = mgr1.request_hint(sid)
    assert hint_resp["state"]["hintsUsed"] == 1
    assert hint_resp["state"]["hintPenalty"] == 5

    paused = mgr1.pause(sid)
    assert paused["state"]["gameStatus"] == "PAUSED"
    assert paused["state"]["elapsedSeconds"] == 14

    # Server downtime happens (clock moves forward 500s) while paused
    clock.advance(500.0)

    # Simulate server restart via fresh GameplaySessionManager with empty _sessions
    mgr2 = GameplaySessionManager(clock=clock)
    restored = mgr2.get_state(sid)
    assert restored["restored"] is True
    st = restored["state"]
    assert st["gameStatus"] == "PAUSED"
    assert st["elapsedSeconds"] == 14
    assert [1, 0] in st["flaggedCells"]
    assert [0, 1] in st["questionCells"]
    assert st["hintsUsed"] == 1
    assert st["hintPenalty"] == 5
    # Verify NO ground-truth minePositions or unrevealed adjacency leak
    assert "minePositions" not in st
    assert st["adjacentMineCounts"][1][0] is None
    assert st["adjacentMineCounts"][0][2] is None

    # Resume timer and check progression from 14s
    mgr2.resume(sid)
    clock.advance(6.0)
    resumed = mgr2.get_state(sid)
    assert resumed["state"]["gameStatus"] == "PLAYING"
    assert resumed["state"]["elapsedSeconds"] == 20

    # /api/progress must strip minePositions from activeGames & activeSessions
    prog = ProgressManager().get_progress()
    raw_entry = prog["activeGames"][sid]
    assert "minePositions" not in json.dumps(raw_entry)
    assert "chargedHintSignatures" not in json.dumps(raw_entry)


def test_session_recovery_playing_does_not_count_offline_gap_and_win_is_idempotent():
    clock = _FakeClock(50.0)
    mgr1 = GameplaySessionManager(clock=clock)
    mines = [[0, 2], [1, 0], [1, 1], [1, 2]]
    created = mgr1.create_session(
        difficulty="custom",
        width=5,
        height=5,
        mine_count=4,
        play_mode="fixed",
        mine_positions=mines,
        start_cell=[4, 4],
    )
    sid = created["sessionId"]
    mgr1.reveal(sid, 4, 4)
    clock.advance(9.0)
    # Force persist of updated timer via mark
    mgr1.mark(sid, 1, 0, mode="flagged")
    clock.advance(1000.0)  # simulated process crash/offline interval

    mgr2 = GameplaySessionManager(clock=clock)
    restored = mgr2.get_state(sid)
    # Saved elapsed before crash was 9s; server restart must resume from ~9s, not 1009s
    assert restored["state"]["elapsedSeconds"] == 9
    assert restored["state"]["gameStatus"] == "PLAYING"

    # Complete the game by revealing remaining safe cells
    for r in range(5):
        for c in range(5):
            if [r, c] not in mines and [r, c] not in mgr2.get_state(sid)["state"]["revealedCells"]:
                mgr2.reveal(sid, r, c)

    final_state = mgr2.get_state(sid)["state"]
    assert final_state["gameStatus"] == "WON"

    # Active session removed and only 1 history record exists even after multiple get_state/get_score calls
    mgr2.get_score(sid)
    prog = ProgressManager().get_progress()
    assert sid not in prog["activeGames"]
    history = ProgressManager().get_history()
    assert sum(1 for item in history if item["sessionId"] == sid) == 1

    # Fresh manager cannot restore a completed game as an active session
    mgr3 = GameplaySessionManager(clock=clock)
    try:
        mgr3.get_state(sid)
        assert False, "Completed game must not be restorable as active session"
    except SessionNotFoundError:
        pass


def test_abandoned_session_never_counts_as_completed_win_or_loss():
    client = TestClient(app)
    res = client.post(
        "/api/play/new",
        json={
            "difficulty": "custom",
            "width": 5,
            "height": 5,
            "mineCount": 3,
            "playMode": "random",
        },
    )
    sid = res.json()["sessionId"]
    client.post(f"/api/play/{sid}/reveal", json={"row": 2, "col": 2})

    abandoned = client.post(f"/api/play/{sid}/abandon")
    assert abandoned.status_code == 200
    assert abandoned.json()["abandoned"] is True

    prog = client.get("/api/progress").json()["progress"]
    assert prog["totalGames"] == 0
    assert prog["wins"] == 0
    assert prog["losses"] == 0
    assert prog["abandonedGames"] == 1
    assert sid not in prog["activeGames"]

    # Subsequent lookup must return 404
    assert client.get(f"/api/play/{sid}").status_code == 404


def test_active_session_signature_incompatibility_detected_when_level_changes():
    lm = LevelManager()
    lvl = lm.create_custom_level(
        {
            "id": "sig-fixed-test",
            "name": "Sig Test",
            "width": 5,
            "height": 5,
            "mineCount": 2,
            "playMode": "fixed",
            "minePositions": [[0, 0], [4, 4]],
            "startCell": [2, 2],
            "published": False,
        }
    )

    mgr1 = GameplaySessionManager()
    created = mgr1.create_session(
        difficulty="custom",
        width=5,
        height=5,
        mine_count=2,
        play_mode="fixed",
        mine_positions=lvl["minePositions"],
        start_cell=lvl["startCell"],
        level_id=lvl["id"],
        level_name=lvl["name"],
    )
    sid = created["sessionId"]

    # Mutate level mines underneath
    lm.update_custom_level(
        "sig-fixed-test",
        {"minePositions": [[0, 1], [4, 4]], "startCell": [2, 2]},
    )

    mgr2 = GameplaySessionManager()
    try:
        mgr2.get_state(sid)
        assert False, "Expected ValueError due to puzzleSignature mismatch"
    except ValueError as exc:
        assert "không tương thích" in str(exc) or "incompatible" in str(exc).lower()


def test_level_export_and_import_validation_policies_and_security():
    client = TestClient(app)

    # Create a custom fixed level & a published Creator Map
    c_resp = client.post(
        "/api/levels",
        json={
            "id": "lvl-export-one",
            "name": "Exportable Level",
            "width": 6,
            "height": 6,
            "mineCount": 3,
            "playMode": "fixed",
            "minePositions": [[0, 0], [5, 5], [0, 5]],
            "startCell": [3, 3],
        },
    )
    assert c_resp.status_code == 200

    CreatorStorage().save_map(
        {
            "id": "creator-pub-guard",
            "name": "Published Guarded Map",
            "width": 6,
            "height": 6,
            "mineCount": 2,
            "minePositions": [[0, 0], [5, 5]],
            "startCell": [3, 3],
            "published": True,
        }
    )

    # Single export
    exp = client.get("/api/levels/lvl-export-one/export")
    assert exp.status_code == 200
    exported_json = exp.json()
    assert exported_json["schemaVersion"] == 1
    assert exported_json["format"] == "minesweeper-studio-level"
    assert exported_json["puzzleSignature"]

    # Bundle export
    bundle_resp = client.post("/api/levels/export", json={"includeBuiltins": False})
    assert bundle_resp.status_code == 200
    bundle = bundle_resp.json()
    assert bundle["format"] == "minesweeper-studio-bundle"
    assert bundle["count"] >= 2

    # 1. Duplicate ID with reject -> 400
    dup_reject = client.post(
        "/api/levels/import",
        json={"payload": exported_json, "conflictPolicy": "reject"},
    )
    assert dup_reject.status_code == 400

    # 2. Duplicate ID with rename -> 200 and new ID created
    dup_rename = client.post(
        "/api/levels/import",
        json={"payload": exported_json, "conflictPolicy": "rename"},
    )
    assert dup_rename.status_code == 200
    assert dup_rename.json()["renamedIds"]["lvl-export-one"] != "lvl-export-one"

    # 3. Path traversal ID blocked
    bad_path = {**exported_json, "id": "../escape_evil"}
    res_path = client.post(
        "/api/levels/import",
        json={"payload": bad_path, "conflictPolicy": "rename"},
    )
    assert res_path.status_code == 400

    # 4. Banned/executable fields rejected by whitelist
    evil_field = {**exported_json, "id": "clean-new-id", "script": "rm -rf /", "command": "evil"}
    res_evil = client.post("/api/levels/import", json={"payload": evil_field})
    assert res_evil.status_code == 400

    # 5. Invalid schemaVersion rejected
    bad_ver = {**exported_json, "id": "ver-99", "schemaVersion": 99}
    assert client.post("/api/levels/import", json={"payload": bad_ver}).status_code == 400

    # 6. Published Creator Map protected on overwrite without explicit overwritePublished=True
    pub_export = client.get("/api/levels/creator-pub-guard/export").json()
    blocked_pub = client.post(
        "/api/levels/import",
        json={
            "payload": {**pub_export, "name": "Hacked Title"},
            "conflictPolicy": "overwrite",
            "overwritePublished": False,
        },
    )
    assert blocked_pub.status_code == 403

    # With explicit overwritePublished=True -> allowed and updated
    allowed_pub = client.post(
        "/api/levels/import",
        json={
            "payload": {**pub_export, "name": "Updated Published Map"},
            "conflictPolicy": "overwrite",
            "overwritePublished": True,
        },
    )
    assert allowed_pub.status_code == 200
    assert allowed_pub.json()["levels"][0]["name"] == "Updated Published Map"


def test_data_integrity_repair_backup_restore_and_concurrent_writes():
    client = TestClient(app)

    # Create 2 finished games (1 win, 1 loss) concurrently
    def play_and_finish(should_win: bool) -> None:
        m = GameplaySessionManager()
        created = m.create_session(
            difficulty="custom",
            width=4,
            height=4,
            mine_count=1,
            play_mode="fixed",
            mine_positions=[[0, 0]],
            start_cell=[3, 3],
        )
        sid = created["sessionId"]
        if should_win:
            for r in range(4):
                for c in range(4):
                    if [r, c] != [0, 0]:
                        st = m.get_state(sid)["state"]
                        if st["gameStatus"] in ("WON", "LOST"):
                            break
                        m.reveal(sid, r, c)
        else:
            m.reveal(sid, 0, 0)

    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = [pool.submit(play_and_finish, i % 2 == 0) for i in range(4)]
        for f in futures:
            f.result()

    pm = ProgressManager()
    stats_before = pm.get_statistics()
    assert stats_before["totalGames"] == 4
    assert stats_before["wins"] == 2
    assert stats_before["losses"] == 2

    # Corrupt statistics.json & player_progress.json counters, keep history intact, run integrity repair
    pm.statistics_path.write_text("{CORRUPTED", encoding="utf-8")
    raw_prog = json.loads(pm.progress_path.read_text(encoding="utf-8"))
    raw_prog["totalGames"] = 999
    raw_prog["wins"] = 999
    pm.progress_path.write_text(json.dumps(raw_prog), encoding="utf-8")

    rep_res = client.post("/api/integrity/repair")
    assert rep_res.status_code == 200
    rep = rep_res.json()
    assert rep["repairedProgressFromHistory"] is True
    assert rep["rebuiltStatistics"] is True

    stats_after = client.get("/api/statistics").json()["statistics"]
    assert stats_after["totalGames"] == 4
    assert stats_after["wins"] == 2
    prog_after = client.get("/api/progress").json()["progress"]
    assert prog_after["totalGames"] == 4
    assert prog_after["wins"] == 2

    # Backup & Restore round-trip
    backup = client.get("/api/integrity/backup").json()
    assert backup["schemaVersion"] == 1
    assert len(backup["history"]) == 4

    # Wipe progress + history cleanly on disk, then restore backup
    pm.history_path.write_text("[]", encoding="utf-8")
    pm.progress_path.write_text("{}", encoding="utf-8")
    restored_res = client.post("/api/integrity/restore", json={"bundle": backup})
    assert restored_res.status_code == 200
    assert restored_res.json()["restoredHistoryCount"] == 4
    assert client.get("/api/statistics").json()["statistics"]["totalGames"] == 4


def test_engine_snapshot_validation_rejects_tampered_snapshots():
    try:
        MinesweeperEngine.from_internal_recovery_snapshot({"boardWidth": 5})
        assert False, "Incomplete snapshot must raise ValueError"
    except ValueError:
        pass

    eng = MinesweeperEngine(width=5, height=5, mine_count=2, mine_positions=[[0, 0], [4, 4]], start_cell=[2, 2])
    eng.reveal_cell(2, 2)
    snap = eng.export_internal_recovery_snapshot()
    # Mark an already revealed cell in flaggedCells -> corrupt overlap must fail
    snap["flaggedCells"] = [[2, 2]]
    try:
        MinesweeperEngine.from_internal_recovery_snapshot(snap)
        assert False, "Overlapping revealed & flagged cells must fail validation"
    except ValueError:
        pass


def test_phase9_frontend_assets_contain_recovery_import_export_and_confirms():
    html = (STATIC_DIR / "index.html").read_text(encoding="utf-8")
    js = (STATIC_DIR / "app.js").read_text(encoding="utf-8")

    for html_id in (
        "resume-session-banner",
        "btn-resume-saved-session",
        "btn-abandon-saved-session",
        "btn-abandon-current",
        "active-sessions-list",
        "btn-integrity-check",
        "btn-backup-export",
        "btn-backup-restore",
        "btn-lvl-export-all",
        "lvl-import-json",
        "lvl-import-file",
        "lvl-import-policy",
        "lvl-import-overwrite-pub",
        "btn-lvl-import",
    ):
        assert html_id in html, f"Missing UI element #{html_id}"

    for js_hook in (
        "ACTIVE_SESSION_STORAGE_KEY",
        "resume-saved",
        "/abandon",
        "/api/levels/import",
        "/api/levels/export",
        "/api/integrity/repair",
        "/api/integrity/backup",
        "/api/integrity/restore",
        "window.confirm",
    ):
        assert js_hook in js, f"Missing JS hook {js_hook}"
