"""Integration tests for Puzzle_Game Hub Portal."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app


def test_hub_home_and_game_alias():
    client = TestClient(app)
    for route in ("/", "/game"):
        res = client.get(route)
        assert res.status_code == 200
        assert "Game" in res.text
        assert "games-grid" in res.text

    r_health = client.get("/api/health")
    assert r_health.status_code == 200
    assert r_health.json()["portal"] == "Puzzle_Game"


def test_hub_games_registry_and_thumbnails():
    client = TestClient(app)
    res = client.get("/api/games")
    assert res.status_code == 200
    games = res.json()["games"]
    ids = [g["id"] for g in games]
    assert ids == ["number_match", "nonogram", "sudoku", "minesweeper"]

    for g in games:
        thumb_res = client.get(g["thumbnail"])
        assert thumb_res.status_code == 200
        assert "<svg" in thumb_res.text

    avail = client.get("/api/games?status=available").json()["games"]
    assert [g["id"] for g in avail] == ["number_match", "nonogram", "sudoku"]

    in_prog = client.get("/api/games?status=in_progress").json()["games"]
    assert [g["id"] for g in in_prog] == ["minesweeper"]


def test_clicking_each_game_opens_target_page():
    client = TestClient(app)

    # Number_Match mounts full Number Match Studio live
    r_nm = client.get("/games/number-match/")
    assert r_nm.status_code == 200
    assert "Number Match Studio" in r_nm.text
    assert 'href="static/styles.css"' in r_nm.text

    r_nm_levels = client.get("/games/number-match/api/levels")
    assert r_nm_levels.status_code == 200
    assert len(r_nm_levels.json()["levels"]) >= 4

    # Nonogram mounts full Nonogram Studio live
    r_ng = client.get("/games/nonogram/")
    assert r_ng.status_code == 200
    assert "Nonogram Studio" in r_ng.text
    assert 'href="static/styles.css"' in r_ng.text

    r_ng_levels = client.get("/games/nonogram/api/levels")
    assert r_ng_levels.status_code == 200
    assert len(r_ng_levels.json()["levels"]) >= 3

    # Sudoku mounts full Sudoku Studio live
    r_sk = client.get("/games/sudoku/")
    assert r_sk.status_code == 200
    assert "Sudoku Studio" in r_sk.text
    assert 'href="static/styles.css"' in r_sk.text

    r_sk_levels = client.get("/games/sudoku/api/levels")
    assert r_sk_levels.status_code == 200
    assert len(r_sk_levels.json()["levels"]) >= 3

    # Minesweeper mounts Phase 1 foundation sub-app live before catch-all /games/{slug}
    r_ms = client.get("/games/minesweeper/")
    assert r_ms.status_code == 200
    assert "Minesweeper Studio" in r_ms.text
    assert 'href="static/styles.css"' in r_ms.text

    r_ms_health = client.get("/games/minesweeper/api/health")
    assert r_ms_health.status_code == 200
    assert r_ms_health.json()["app"] == "Minesweeper Studio"
    assert r_ms_health.json()["phase"] == 1

    assert client.get("/games/unknown-game/").status_code == 404
