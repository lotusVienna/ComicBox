import pytest
from fastapi.testclient import TestClient
@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("COMICBOX_ADMIN_PASSWORD", "test-admin-password")
    monkeypatch.setenv("COMICBOX_ADMIN_SECRET", "test-session-secret")
    monkeypatch.setenv("COMICBOX_LIBRARY_ROOT", str(tmp_path))
    monkeypatch.setenv("COMICBOX_DATABASE_PATH", str(tmp_path / "db.sqlite3"))
    from app.main import app
    with TestClient(app) as c: yield c
def test_admin_status_requires_login(client):
    r=client.get("/api/admin/status"); assert r.status_code==200 and r.json()["configured"] and not r.json()["authenticated"]
def test_admin_login_and_overview(client):
    assert client.post("/api/admin/login",json={"password":"test-admin-password"}).status_code==200
    r=client.get("/api/admin/overview"); assert r.status_code==200 and r.json()["database"]["available"]
def test_admin_overview_rejects_anonymous(client): assert client.get("/api/admin/overview").status_code==401
def test_admin_login_rejects_wrong_password(client): assert client.post("/api/admin/login",json={"password":"wrong"}).status_code==401
def test_admin_logout_clears_session(client):
    client.post("/api/admin/login",json={"password":"test-admin-password"}); client.post("/api/admin/logout"); assert client.get("/api/admin/overview").status_code==401
def test_admin_page_is_served(client): assert "ComicBox Admin" in client.get("/admin").text
