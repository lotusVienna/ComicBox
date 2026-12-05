import pytest
from fastapi.testclient import TestClient

from app import main
from app.config import settings


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("COMICBOX_ADMIN_PASSWORD", "test-admin-password")
    monkeypatch.setenv("COMICBOX_ADMIN_SECRET", "test-session-secret")
    monkeypatch.setattr(settings, "library_root", tmp_path)
    monkeypatch.setattr(settings, "database_path", tmp_path / "db.sqlite3")
    # Reset process-level scan flags so each test starts from a deterministic state.
    monkeypatch.setattr(main, "_scan_state", {"running": False, "last_scan": 0.0, "error": None})
    with TestClient(main.app) as test_client:
        yield test_client


def test_admin_status_requires_login(client):
    response = client.get("/api/admin/status")
    assert response.status_code == 200
    assert response.json()["configured"] is True
    assert response.json()["authenticated"] is False


def test_admin_login_and_overview(client):
    response = client.post("/api/admin/login", json={"password": "test-admin-password"})
    assert response.status_code == 200
    overview = client.get("/api/admin/overview")
    assert overview.status_code == 200
    data = overview.json()
    assert data["service"] == "comicbox-server"
    assert data["library"]["available"] is True
    assert data["database"]["available"] is True


def test_admin_overview_rejects_anonymous(client):
    assert client.get("/api/admin/overview").status_code == 401


def test_admin_login_rejects_wrong_password(client):
    response = client.post("/api/admin/login", json={"password": "wrong"})
    assert response.status_code == 401


def test_admin_logout_clears_session(client):
    client.post("/api/admin/login", json={"password": "test-admin-password"})
    response = client.post("/api/admin/logout")
    assert response.status_code == 200
    assert client.get("/api/admin/overview").status_code == 401


def test_admin_page_is_served(client):
    response = client.get("/admin")
    assert response.status_code == 200
    assert "ComicBox Admin" in response.text
