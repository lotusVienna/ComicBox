import pytest
from fastapi.testclient import TestClient
from app import main
from app.config import settings


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "library_root", tmp_path)
    monkeypatch.setattr(settings, "database_path", tmp_path / "auth.sqlite3")
    monkeypatch.setattr(main, "_scan_state", {"running": False, "last_scan": 0.0, "error": None})
    with TestClient(main.app) as c:
        yield c


def _setup(client):
    return client.post("/api/auth/setup", json={"username": "comicadmin", "password": "StrongPass!234"})


def test_first_visit_requires_account_setup(client):
    status = client.get("/api/auth/status").json()
    assert status["initialized"] is False
    response = client.get("/")
    assert response.status_code == 200
    assert "首次部署" in response.text


def test_setup_creates_account_and_session(client):
    response = _setup(client)
    assert response.status_code == 200
    assert response.json()["ok"] is True
    assert client.get("/api/auth/status").json()["authenticated"] is True
    assert client.get("/api/admin/overview").status_code == 200


def test_account_cannot_be_initialized_twice(client):
    assert _setup(client).status_code == 200
    again = client.post("/api/auth/setup", json={"username": "another", "password": "AnotherPass!234"})
    assert again.status_code == 409


def test_login_with_wrong_password_fails(client):
    _setup(client)
    client.post("/api/auth/logout")
    response = client.post("/api/auth/login", json={"username": "comicadmin", "password": "wrong-password"})
    assert response.status_code == 401


def test_login_creates_persistent_session(client):
    _setup(client)
    client.post("/api/auth/logout")
    response = client.post("/api/auth/login", json={"username": "comicadmin", "password": "StrongPass!234"})
    assert response.status_code == 200
    assert client.get("/api/admin/overview").status_code == 200
    assert any(s["revoked_at"] is None for s in client.get("/api/auth/sessions").json()["sessions"])


def test_logout_revokes_session(client):
    _setup(client)
    assert client.get("/api/admin/overview").status_code == 200
    client.post("/api/auth/logout")
    assert client.get("/api/admin/overview").status_code == 401


def test_reader_api_requires_login(client):
    assert client.get("/api/library").status_code == 401
    _setup(client)
    assert client.get("/api/library").status_code == 200


def test_admin_page_is_protected(client):
    assert client.get("/admin", follow_redirects=False).status_code == 200
    _setup(client)
    assert "ComicBox Admin" in client.get("/admin").text



def test_setup_accepts_email_address_as_admin_username(client):
    response = client.post(
        "/api/auth/setup",
        json={"username": "ye.kangkang3@gmail.com", "password": "StrongPass!234"},
    )
    assert response.status_code == 200
    assert client.get("/api/auth/status").json()["username"] == "ye.kangkang3@gmail.com"



def test_auth_status_is_not_cacheable_and_reflects_account_created_on_server(client):
    first = client.get("/api/auth/status")
    assert first.json()["initialized"] is False
    assert "no-store" in first.headers.get("cache-control", "")

    setup = _setup(client)
    assert setup.status_code == 200

    # A fresh browser/device has no session cookie, but must see login mode,
    # not first-time setup mode, because the account belongs to the server.
    client.cookies.clear()
    second = client.get("/api/auth/status")
    assert second.json()["initialized"] is True
    assert second.json()["authenticated"] is False
    assert "no-store" in second.headers.get("cache-control", "")
