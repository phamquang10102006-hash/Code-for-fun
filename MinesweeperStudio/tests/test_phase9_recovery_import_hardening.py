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


def test_multi_session_ready_playing_paused_recovery_and_exact_adjacency():
    clock = _FakeClock(200.0)
    mgr1 = GameplaySessionManager(clock=clock)

    s_ready = mgr1.create_session(
        difficulty="custom",
        width=5,
        height=5,
        mine_count=3,
        play_mode="fixed",
        mine_positions=[[0, 0], [0, 4], [4, 0]],
        start_cell=[2, 2],
    )["sessionId"]

    s_playing = mgr1.create_session(
        difficulty="custom",
        width=5,
        height=5,
        mine_count=4,
        play_mode="fixed",
        mine_positions=[[0, 2], [1, 0], [1, 1], [1, 2]],
        start_cell=[4, 4],
    )["sessionId"]
    play_before = mgr1.reveal(s_playing, 4, 4)["state"]
    clock.advance(11.0)
    mgr1.mark(s_playing, 1, 0, mode="flagged")  # persists 11s timer

    s_paused = mgr1.create_session(
        difficulty="custom",
        width=5,
        height=5,
        mine_count=4,
        play_mode="fixed",
        mine_positions=[[0, 2], [1, 0], [1, 1], [1, 2]],
        start_cell=[4, 4],
    )["sessionId"]
    mgr1.reveal(s_paused, 4, 4)
    clock.advance(7.0)
    mgr1.pause(s_paused)

    # Long downtime + wall clock ticks while READY and PAUSED
    clock.advance(300.0)

    mgr2 = GameplaySessionManager(clock=clock)
    r_ready = mgr2.get_state(s_ready)["state"]
    r_playing = mgr2.get_state(s_playing)["state"]
    r_paused = mgr2.get_state(s_paused)["state"]

    # READY & PAUSED stay frozen across wall clock advance
    clock.advance(25.0)
    assert mgr2.get_state(s_ready)["state"]["gameStatus"] == "READY"
    assert mgr2.get_state(s_ready)["state"]["elapsedSeconds"] == 0
    assert mgr2.get_state(s_paused)["state"]["gameStatus"] == "PAUSED"
    assert mgr2.get_state(s_paused)["state"]["elapsedSeconds"] == 7

    # Exact revealed adjacency restored identically while unrevealed remain None
    assert r_playing["gameStatus"] == "PLAYING"
    assert r_playing["elapsedSeconds"] == 11
    for rr, cc in play_before["revealedCells"]:
        assert r_playing["adjacentMineCounts"][rr][cc] == play_before["adjacentMineCounts"][rr][cc]
    assert r_playing["adjacentMineCounts"][0][2] is None


def test_corrupt_snapshot_edge_cases_all_rejected_with_validation_error():
    eng = MinesweeperEngine(width=5, height=5, mine_count=2, mine_positions=[[0, 0], [4, 4]], start_cell=[2, 2])
    eng.reveal_cell(2, 2)
    base = eng.export_internal_recovery_snapshot()

    bad_variants = [
        "not-a-dict",
        {**base, "schemaVersion": True},
        {**base, "schemaVersion": 99},
        {**base, "width": True},
        {**base, "height": "5"},
        {**base, "mineCount": -1},
        {**base, "minePositions": [[99, 0], [4, 4]]},
        {**base, "minePositions": [[0, 0]]},  # count mismatch
        {**base, "revealedCells": "bad"},
        {**base, "revealedCells": [[True, 2]]},
        {**base, "flaggedCells": [[10, 10]]},
        {**base, "questionCells": [[2, 2]]},  # overlaps revealed
        {**base, "gameStatus": "READY", "revealedCells": [[2, 2]]},
        {**base, "firstClickPending": True, "revealedCells": [[2, 2]]},
        {**base, "elapsedSeconds": -5},
    ]
    for idx, bad in enumerate(bad_variants):
        try:
            MinesweeperEngine.from_internal_recovery_snapshot(bad)
            assert False, f"Variant #{idx} should have been rejected: {bad!r}"
        except ValueError:
            pass


def test_concurrent_same_session_complete_abandon_races_remain_linearizable():
    # 1. Two threads completing the same winning move concurrently -> single history entry & totalGames == 1
    mgr_win = GameplaySessionManager()
    sid_win = mgr_win.create_session(
        difficulty="custom",
        width=5,
        height=5,
        mine_count=4,
        play_mode="fixed",
        mine_positions=[[0, 2], [1, 0], [1, 1], [1, 2]],
        start_cell=[4, 4],
    )["sessionId"]
    mgr_win.reveal(sid_win, 4, 4)
    mgr_win.reveal(sid_win, 0, 0)  # leaves only (0, 1) safe

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(mgr_win.reveal, sid_win, 0, 1)
        f2 = pool.submit(mgr_win.reveal, sid_win, 0, 1)
        results = []
        for f in (f1, f2):
            try:
                results.append(("ok", f.result()))
            except Exception as exc:
                results.append(("err", exc))

    assert sum(1 for k, _ in results if k == "ok") >= 1
    pm = ProgressManager()
    assert pm.get_progress()["totalGames"] == 1
    assert pm.get_progress()["wins"] == 1
    assert len(pm.get_history()) == 1

    # 2. Concurrent abandon + abandon on same session -> abandonedGames increments ONCE
    sid_ab = mgr_win.create_session(
        difficulty="custom", width=5, height=5, mine_count=2, play_mode="random"
    )["sessionId"]
    with ThreadPoolExecutor(max_workers=2) as pool:
        fa = pool.submit(mgr_win.abandon_session, sid_ab)
        fb = pool.submit(mgr_win.abandon_session, sid_ab)
        ok_count = 0
        for f in (fa, fb):
            try:
                f.result()
                ok_count += 1
            except SessionNotFoundError:
                pass
    assert ok_count == 1
    assert pm.get_progress()["abandonedGames"] == 1

    # 3. Concurrent complete vs abandon race -> strictly mutually exclusive (totalGames vs abandonedGames)
    sid_race = mgr_win.create_session(
        difficulty="custom",
        width=5,
        height=5,
        mine_count=4,
        play_mode="fixed",
        mine_positions=[[0, 2], [1, 0], [1, 1], [1, 2]],
        start_cell=[4, 4],
    )["sessionId"]
    mgr_win.reveal(sid_race, 4, 4)
    mgr_win.reveal(sid_race, 0, 0)
    with ThreadPoolExecutor(max_workers=2) as pool:
        fr = pool.submit(mgr_win.reveal, sid_race, 0, 1)
        fa = pool.submit(mgr_win.abandon_session, sid_race)
        for f in (fr, fa):
            try:
                f.result()
            except Exception:
                pass
    p_after = pm.get_progress()
    # totalGames had 1 prior win, abandonedGames had 1 prior abandon -> total combined increase must be strictly +1
    assert (p_after["totalGames"] - 1) + (p_after["abandonedGames"] - 1) == 1


def test_backup_restore_failures_rollback_and_active_session_resync(monkeypatch):
    client = TestClient(app)

    # Play 1 won game and take baseline backup
    s1 = client.post(
        "/api/play/new",
        json={
            "difficulty": "custom",
            "width": 5,
            "height": 5,
            "mineCount": 1,
            "playMode": "fixed",
            "minePositions": [[0, 0]],
            "startCell": [4, 4],
        },
    ).json()["sessionId"]
    client.post(f"/api/play/{s1}/reveal", json={"row": 4, "col": 4})
    assert client.get("/api/progress").json()["progress"]["totalGames"] == 1
    valid_backup = client.get("/api/integrity/backup").json()

    # Invalid backup payloads (wrong schemaVersion bool/99, corrupt active snapshot, missing history) must not touch disk
    for bad_bundle in (
        {"format": "minesweeper-studio-backup", "schemaVersion": True, "playerProgress": {}, "history": []},
        {"format": "minesweeper-studio-backup", "schemaVersion": 99, "playerProgress": {}, "history": []},
        {"format": "minesweeper-studio-backup", "schemaVersion": 1, "playerProgress": {}},
        {
            "format": "minesweeper-studio-backup",
            "schemaVersion": 1,
            "playerProgress": {"activeGames": {"x": {"recoverySnapshot": {"width": "bad"}}}},
            "history": [],
        },
    ):
        r = client.post("/api/integrity/restore", json={"bundle": bad_bundle})
        assert r.status_code == 400
    assert client.get("/api/progress").json()["progress"]["totalGames"] == 1

    # Simulated mid-restore write failure rolls back all 3 files without data loss
    from app.engine import progress_and_stats as ps_mod

    orig_atomic = ps_mod.atomic_write_json
    write_counter = {"n": 0}

    def flaky_atomic(path, payload):
        write_counter["n"] += 1
        if write_counter["n"] == 2:
            raise OSError("Simulated mid-restore disk failure")
        return orig_atomic(path, payload)

    monkeypatch.setattr(ps_mod, "atomic_write_json", flaky_atomic)
    bad_mid = client.post("/api/integrity/restore", json={"bundle": valid_backup})
    assert bad_mid.status_code == 400
    monkeypatch.setattr(ps_mod, "atomic_write_json", orig_atomic)
    assert client.get("/api/progress").json()["progress"]["totalGames"] == 1
    assert len(client.get("/api/history").json()["history"]) == 1

    # Start an active session AFTER baseline backup, then restore baseline -> RAM cache clears so orphaned session is gone
    s_extra = client.post(
        "/api/play/new",
        json={"difficulty": "custom", "width": 5, "height": 5, "mineCount": 2, "playMode": "random"},
    ).json()["sessionId"]
    assert client.get(f"/api/play/{s_extra}").status_code == 200
    assert client.post("/api/integrity/restore", json={"bundle": valid_backup}).status_code == 200
    assert client.get(f"/api/play/{s_extra}").status_code == 404


def test_import_export_layout_preservation_bundle_atomicity_and_progress_isolation():
    client = TestClient(app)

    # Record a completed game first to ensure level import never touches progress/history
    sid = client.post(
        "/api/play/new",
        json={
            "difficulty": "custom",
            "width": 5,
            "height": 5,
            "mineCount": 1,
            "playMode": "fixed",
            "minePositions": [[0, 0]],
            "startCell": [4, 4],
        },
    ).json()["sessionId"]
    client.post(f"/api/play/{sid}/reveal", json={"row": 4, "col": 4})

    created = client.post(
        "/api/levels",
        json={
            "id": "roundtrip-fixed-1",
            "name": "Roundtrip Fixed",
            "width": 6,
            "height": 6,
            "mineCount": 3,
            "playMode": "fixed",
            "minePositions": [[0, 0], [0, 5], [5, 0]],
            "startCell": [3, 3],
        },
    ).json()["level"]

    exported = client.get("/api/levels/roundtrip-fixed-1/export").json()
    reimported = client.post(
        "/api/levels/import",
        json={"payload": exported, "conflictPolicy": "rename"},
    )
    assert reimported.status_code == 200
    new_lvl = reimported.json()["levels"][0]
    assert new_lvl["minePositions"] == created["minePositions"]
    assert new_lvl["startCell"] == created["startCell"]
    assert new_lvl["puzzleSignature"] == created["puzzleSignature"]

    # Multi-level bundle where item #2 is invalid must not leave item #1 behind on disk
    bad_bundle = {
        "schemaVersion": 1,
        "format": "minesweeper-studio-bundle",
        "levels": [
            {**exported, "id": "bundle-atomic-1", "name": "Valid One"},
            {**exported, "id": "bundle-atomic-2", "name": "Invalid Two", "width": 999},
        ],
    }
    res_bad_bundle = client.post("/api/levels/import", json={"payload": bad_bundle})
    assert res_bad_bundle.status_code == 400
    assert client.get("/api/levels/bundle-atomic-1").status_code == 404

    # Progress & history remain completely unchanged by level import/export
    assert client.get("/api/progress").json()["progress"]["totalGames"] == 1
    assert len(client.get("/api/history").json()["history"]) == 1
