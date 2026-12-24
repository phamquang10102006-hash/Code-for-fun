"""Phase 1 Tests: MinesweeperStudio Standalone Shell & Foundation Verification."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app


def test_standalone_home_assets_and_health():
    client = TestClient(app)

    r_home = client.get("/")
    assert r_home.status_code == 200
    html = r_home.text
    assert "Minesweeper Studio" in html
    assert 'href="static/styles.css"' in html
    assert 'src="static/app.js"' in html
    assert 'id="hub-back-link"' in html

    r_css = client.get("/static/styles.css")
    assert r_css.status_code == 200
    r_js = client.get("/static/app.js")
    assert r_js.status_code == 200
    assert "/games/minesweeper" in r_js.text

    r_health = client.get("/api/health")
    assert r_health.status_code == 200
    assert r_health.json() == {
        "status": "ok",
        "app": "Minesweeper Studio",
        "phase": 10,
    }
