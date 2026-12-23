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
    assert ids == ["number_match", "nonogram", "sudoku"]

    for g in games:
        thumb_res = client.get(g["thumbnail"])
        assert thumb_res.status_code == 200
        assert "<svg" in thumb_res.text

    avail = client.get("/api/games?status=available").json()["games"]
    assert [g["id"] for g in avail] == ["number_match"]

    in_prog = client.get("/api/games?status=in_progress").json()["games"]
    assert [g["id"] for g in in_prog] == ["nonogram", "sudoku"]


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

    # Nonogram & Sudoku open dedicated coming-soon preview pages
    for slug, expected_name in (("nonogram", "Nonogram"), ("sudoku", "Sudoku")):
        r_g = client.get(f"/games/{slug}/")
        assert r_g.status_code == 200
        assert expected_name in r_g.text
        assert "Đang triển khai" in r_g.text

    assert client.get("/games/unknown-game/").status_code == 404
