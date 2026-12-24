"""Phase 3 Tests: Gameplay Session Manager, FastAPI Gameplay Endpoints, Timer, and UI Controls."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.engine import FirstClickMode, GameplaySessionManager, GameStatus, SessionNotFoundError
from app.main import app


def test_session_manager_timer_pause_resume_and_restart():
    now = [100.0]

    def fake_clock() -> float:
        return now[0]

    mgr = GameplaySessionManager(clock=fake_clock)
    created = mgr.create_session(difficulty="custom", width=5, height=5, mine_count=3, seed=7)
    sid = created["sessionId"]
    assert created["state"]["gameStatus"] == GameStatus.READY.value
    assert created["state"]["elapsedSeconds"] == 0

    # Advancing clock before first action does NOT increment timer while READY
    now[0] += 10.0
    assert mgr.get_state(sid)["state"]["elapsedSeconds"] == 0

    # Reveal starts PLAYING and starts clock
    mgr.reveal(sid, 0, 0)
    now[0] += 5.4
    assert mgr.get_state(sid)["state"]["elapsedSeconds"] == 5

    # Pause freezes timer
    paused = mgr.pause(sid)
    assert paused["state"]["gameStatus"] == GameStatus.PAUSED.value
    now[0] += 20.0
    assert mgr.get_state(sid)["state"]["elapsedSeconds"] == 5

    # Resume continues accumulating from frozen elapsed time
    mgr.resume(sid)
    now[0] += 3.0
    assert mgr.get_state(sid)["state"]["elapsedSeconds"] == 8

    # Restart resets timer and game state to READY
    restarted = mgr.restart(sid)
    assert restarted["state"]["gameStatus"] == GameStatus.READY.value
    assert restarted["state"]["elapsedSeconds"] == 0
    assert restarted["state"]["revealedCells"] == []


def test_api_presets_and_new_game_validation():
    client = TestClient(app)

    r_presets = client.get("/api/presets")
    assert r_presets.status_code == 200
    body = r_presets.json()
    diffs = {p["difficulty"]: (p["width"], p["height"], p["mineCount"]) for p in body["presets"]}
    assert diffs == {
        "beginner": (9, 9, 10),
        "intermediate": (16, 16, 40),
        "expert": (30, 16, 99),
    }
    assert body["defaults"]["firstClickMode"] == FirstClickMode.SAFE_ZERO_REGION.value
    assert body["defaults"]["questionMarkEnabled"] is False

    # Valid Expert + Custom creation
    r_exp = client.post("/api/play/new", json={"difficulty": "expert"})
    assert r_exp.status_code == 200
    assert r_exp.json()["state"]["boardWidth"] == 30
    assert r_exp.json()["state"]["boardHeight"] == 16

    r_cust = client.post(
        "/api/play/new",
        json={"difficulty": "custom", "width": 8, "height": 6, "mineCount": 10},
    )
    assert r_cust.status_code == 200
    assert r_cust.json()["state"]["boardWidth"] == 8
    assert r_cust.json()["state"]["mineCount"] == 10

    # Invalid custom board (mineCount == total cells) returns HTTP 400
    r_bad = client.post(
        "/api/play/new",
        json={"difficulty": "custom", "width": 3, "height": 3, "mineCount": 9},
    )
    assert r_bad.status_code == 400

    # Unknown session returns HTTP 404
    assert client.get("/api/play/nonexistent").status_code == 404


def test_api_full_gameplay_flow_ground_truth_isolation_question_mark_and_pause():
    client = TestClient(app)

    # Start seeded Beginner game
    r_new = client.post(
        "/api/play/new",
        json={
            "difficulty": "beginner",
            "seed": 12,
            "firstClickMode": "SAFE_ZERO_REGION",
            "questionMarkEnabled": False,
        },
    )
    assert r_new.status_code == 200
    sid = r_new.json()["sessionId"]
    st0 = r_new.json()["state"]
    assert st0["gameStatus"] == "READY"
    assert "minePositions" not in st0
    assert all(cell is None for row in st0["adjacentMineCounts"] for cell in row)

    # First click guarantees zero-valued region and hides unrevealed numbers/mines
    r_rev = client.post(f"/api/play/{sid}/reveal", json={"row": 4, "col": 4})
    assert r_rev.status_code == 200
    st1 = r_rev.json()["state"]
    assert st1["gameStatus"] in ("PLAYING", "WON")
    assert st1["adjacentMineCounts"][4][4] == 0
    if st1["gameStatus"] == "PLAYING":
        assert "minePositions" not in st1
        revealed_set = {tuple(p) for p in st1["revealedCells"]}
        for r in range(9):
            for c in range(9):
                if (r, c) not in revealed_set:
                    assert st1["adjacentMineCounts"][r][c] is None

    # Find an unrevealed cell for flag / question mark tests
    revealed_set = {tuple(p) for p in st1["revealedCells"]}
    target = next((r, c) for r in range(9) for c in range(9) if (r, c) not in revealed_set)

    # With questionMarkEnabled=False, direct "question" mark is rejected and cycle is Unmarked <-> Flagged
    r_q_rejected = client.post(
        f"/api/play/{sid}/mark",
        json={"row": target[0], "col": target[1], "mode": "question"},
    )
    assert r_q_rejected.status_code == 400

    r_flag = client.post(
        f"/api/play/{sid}/mark",
        json={"row": target[0], "col": target[1], "mode": "cycle"},
    )
    assert r_flag.status_code == 200
    assert r_flag.json()["state"]["remainingMineCounter"] == 9
    assert r_flag.json()["state"]["flaggedCells"] == [[target[0], target[1]]]

    r_unflag = client.post(
        f"/api/play/{sid}/mark",
        json={"row": target[0], "col": target[1], "mode": "cycle"},
    )
    assert r_unflag.json()["state"]["remainingMineCounter"] == 10

    # Enable Question Mark mode mid-game via /settings -> Unmarked -> Flagged -> Question -> Unmarked
    r_set = client.post(f"/api/play/{sid}/settings", json={"questionMarkEnabled": True})
    assert r_set.status_code == 200
    assert r_set.json()["settings"]["questionMarkEnabled"] is True

    client.post(f"/api/play/{sid}/mark", json={"row": target[0], "col": target[1], "mode": "cycle"})
    r_q = client.post(f"/api/play/{sid}/mark", json={"row": target[0], "col": target[1], "mode": "cycle"})
    assert r_q.status_code == 200
    st_q = r_q.json()["state"]
    assert st_q["questionCells"] == [[target[0], target[1]]]
    assert st_q["flaggedCells"] == []
    assert st_q["remainingMineCounter"] == 10  # Question does NOT decrease mine counter

    # Pause & Resume flow
    r_pause = client.post(f"/api/play/{sid}/pause")
    assert r_pause.status_code == 200
    assert r_pause.json()["state"]["gameStatus"] == "PAUSED"
    assert (
        client.post(f"/api/play/{sid}/reveal", json={"row": target[0], "col": target[1]}).status_code
        == 400
    )

    r_resume = client.post(f"/api/play/{sid}/resume")
    assert r_resume.status_code == 200
    assert r_resume.json()["state"]["gameStatus"] == "PLAYING"

    # Restart resets cleanly
    r_restart = client.post(f"/api/play/{sid}/restart", json={})
    assert r_restart.status_code == 200
    st_reset = r_restart.json()["state"]
    assert st_reset["gameStatus"] == "READY"
    assert st_reset["revealedCells"] == []
    assert st_reset["flaggedCells"] == []
    assert st_reset["questionCells"] == []
    assert "minePositions" not in st_reset


def test_api_chording_win_and_lose_states():
    client = TestClient(app)

    # Immediate WIN when mineCount == 0
    r_zero = client.post(
        "/api/play/new",
        json={"difficulty": "custom", "width": 4, "height": 4, "mineCount": 0, "seed": 1},
    )
    sid_win = r_zero.json()["sessionId"]
    r_win = client.post(f"/api/play/{sid_win}/reveal", json={"row": 1, "col": 1})
    assert r_win.status_code == 200
    st_win = r_win.json()["state"]
    assert st_win["gameStatus"] == "WON"
    assert len(st_win["revealedCells"]) == 16
    assert st_win["minePositions"] == []

    # Trigger LOST on dense 4x4 board (14 mines, SAFE_CELL fallback)
    r_dense = client.post(
        "/api/play/new",
        json={"difficulty": "custom", "width": 4, "height": 4, "mineCount": 14, "seed": 5},
    )
    sid_lose = r_dense.json()["sessionId"]
    r_first = client.post(f"/api/play/{sid_lose}/reveal", json={"row": 0, "col": 0})
    assert r_first.status_code == 200

    # Place a wrong flag on the remaining safe cell OR lose by opening remaining unrevealed cells
    # (Try opening unrevealed cells until hitting a mine)
    st_cur = r_first.json()["state"]
    if st_cur["gameStatus"] == "PLAYING":
        # Check chording error when flag count doesn't match number
        r_chord_err = client.post(f"/api/play/{sid_lose}/chord", json={"row": 0, "col": 0})
        if st_cur["adjacentMineCounts"][0][0] > 0:
            assert r_chord_err.status_code == 400

        revealed = {tuple(p) for p in st_cur["revealedCells"]}
        for rr in range(4):
            for cc in range(4):
                if (rr, cc) not in revealed:
                    r_step = client.post(
                        f"/api/play/{sid_lose}/reveal",
                        json={"row": rr, "col": cc},
                    )
                    assert r_step.status_code == 200
                    st_step = r_step.json()["state"]
                    if st_step["gameStatus"] == "LOST":
                        assert st_step["explodedCell"] == [rr, cc]
                        assert len(st_step["minePositions"]) == 14
                        assert st_step["adjacentMineCounts"][rr][cc] is None
                        # Further mutations blocked after LOST
                        assert (
                            client.post(
                                f"/api/play/{sid_lose}/mark",
                                json={"row": 0, "col": 1, "mode": "cycle"},
                            ).status_code
                            == 400
                        )
                        return


def test_phase3_frontend_ui_elements_present():
    client = TestClient(app)
    html = client.get("/").text
    js = client.get("/static/app.js").text
    css = client.get("/static/styles.css").text

    for elem_id in (
        'id="hub-back-link"',
        'id="hud-mines"',
        'id="hud-timer"',
        'id="hud-status"',
        'id="tool-reveal"',
        'id="tool-flag"',
        'id="tool-question"',
        'id="toggle-question-mark"',
        'id="toggle-chording"',
        'id="btn-new-game"',
        'id="btn-restart-game"',
        'id="btn-pause-resume"',
        'id="pause-overlay"',
        'id="result-banner"',
        'id="board-scroll-frame"',
        'id="minesweeper-grid"',
    ):
        assert elem_id in html

    assert "/api/play/new" in js
    assert "contextmenu" in js
    assert "pan-x pan-y" in css
