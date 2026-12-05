from fastapi.testclient import TestClient
from app.main import app
from app import main
from pathlib import Path
import re
import zipfile
from io import BytesIO
from PIL import Image

import pytest

@pytest.fixture(autouse=True)
def _isolate_auth_database(tmp_path, monkeypatch):
    monkeypatch.setattr(main.settings, "database_path", tmp_path / "test-server.sqlite3")


def _authenticated_client():
    client = TestClient(app)
    status = client.get("/api/auth/status").json()
    if not status["initialized"]:
        client.post("/api/auth/setup", json={"username": "comicadmin", "password": "StrongPass!234"})
    else:
        client.post("/api/auth/login", json={"username": "comicadmin", "password": "StrongPass!234"})
    return client


def test_health():
    client = _authenticated_client()
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"

def test_library_and_page_endpoint(tmp_path, monkeypatch):
    image = BytesIO()
    Image.new("RGB", (8, 8), "blue").save(image, "PNG")
    with zipfile.ZipFile(tmp_path / "demo.cbz", "w") as archive:
        archive.writestr("1.png", image.getvalue())
    monkeypatch.setattr(main.settings, "library_root", tmp_path)
    # The UUID index must use a writable test-local database, not the server default /data path.
    monkeypatch.setattr(main.settings, "database_path", tmp_path / "comicbox-test.sqlite3")
    monkeypatch.setattr(main.settings, "database_path", tmp_path / "comicbox-test.sqlite3")
    client = _authenticated_client()
    import time
    response = client.get("/api/library")
    assert response.status_code == 200
    for _ in range(50):
        if response.json().get("count") == 1:
            break
        time.sleep(0.05)
        response = client.get("/api/library")
    assert response.json()["count"] == 1
    item = response.json()["items"][0]
    assert item["id"] == "demo.cbz"
    assert item["comic_id"]
    page = client.get("/api/comics/demo.cbz/pages/1")
    assert page.status_code == 200
    assert page.headers["content-type"] == "image/png"


def test_web_homepage():
    client = _authenticated_client()
    response = client.get("/")
    assert response.status_code == 200
    assert "ComicBox" in response.text
    # Cache-busting versions change with frontend releases; verify the script is present
    # without coupling the test to a specific version string.
    assert re.search(r'<script src="/app\.js\?v=[^"]+" defer></script>', response.text)
    assert 'id="global-back"' in response.text
    assert 'id="folder-menu"' in response.text
    assert 'id="mobile-folder-drawer"' in response.text
    assert 'class="brand-mark"' in response.text
    assert 'src="/comicbox-logo.png?v=' in response.text
    assert "按主程序 A 模式浏览" not in response.text
    assert 'id="category-nav"' in response.text
    assert '开始阅读' in (client.get('/app.js').text)


def test_web_assets():
    client = _authenticated_client()
    response = client.get("/app.js")
    assert response.status_code == 200
    logo = client.get("/comicbox-logo.png")
    assert logo.status_code == 200
    assert logo.headers["content-type"] == "image/png"
    assert "loadLibrary" in response.text
    assert "CACHE_KEY" in response.text
    assert "全部漫画库" in response.text
    assert "后台检查 NAS" in response.text
    assert "reader-page" in response.text
    assert "checkHealth" in response.text
    assert "function folderTree()" in response.text
    assert "function folderCover(folder)" in response.text
    assert "function scrollReader(direction)" in response.text
    assert "switchComic(1)" in response.text


def test_reading_progress_roundtrip(tmp_path, monkeypatch):
    image = BytesIO()
    Image.new("RGB", (8, 8), "blue").save(image, "PNG")
    with zipfile.ZipFile(tmp_path / "demo.cbz", "w") as archive:
        archive.writestr("1.png", image.getvalue())
    monkeypatch.setattr(main.settings, "library_root", tmp_path)
    monkeypatch.setattr(main.settings, "database_path", tmp_path / "comicbox-test.sqlite3")
    client = _authenticated_client()
    saved = client.put("/api/comics/demo.cbz/progress", json={"page": 3})
    assert saved.status_code == 200
    assert saved.json()["page"] == 3
    import time
    payload = client.get("/api/library").json()
    for _ in range(50):
        if payload.get("items"):
            break
        time.sleep(0.05)
        payload = client.get("/api/library").json()
    item = payload["items"][0]
    assert item["last_page"] == 3


def test_folder_cover_priority_and_endpoint(tmp_path, monkeypatch):
    folder = tmp_path / "series"
    folder.mkdir()
    # Deliberately create a lower-priority numbered cover first.
    Image.new("RGB", (8, 8), "red").save(folder / "cover2.png")
    Image.new("RGB", (8, 8), "green").save(folder / "cover1.webp")
    Image.new("RGB", (8, 8), "blue").save(folder / "cover.jpg")
    monkeypatch.setattr(main.settings, "library_root", tmp_path)
    from app.library import find_folder_cover
    assert find_folder_cover(tmp_path, "series").name == "cover.jpg"
    (folder / "cover.jpg").unlink()
    assert find_folder_cover(tmp_path, "series").name == "cover1.webp"
    client = _authenticated_client()
    response = client.get("/api/folders/series/cover")
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/webp"
    assert client.get("/api/folders/../cover").status_code in (404, 422)


def test_reader_scroll_setting_and_metadata_sorting():
    client = _authenticated_client()
    page = client.get("/")
    assert 'id="scroll-step"' in page.text
    script = client.get("/app.js").text
    assert "SCROLL_KEY" in script
    assert "getScrollStep()" in script
    assert "compareComic" in script
    assert "/api/folders/" in script


def test_mobile_library_controls():
    client = _authenticated_client()
    response = client.get("/")
    assert response.status_code == 200
    html = response.text
    assert 'id="folder-menu"' in html
    assert 'id="drawer-backdrop"' in html
    assert 'id="mobile-sort-menu"' in html
    assert 'data-sort="recent"' in html
    assert 'data-sort="reading"' in html
    assert 'id="format"' not in html
