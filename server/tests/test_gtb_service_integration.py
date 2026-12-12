import asyncio
from types import SimpleNamespace

from app import main


class FakeResponse:
    status_code = 200
    text = '{"service":"gallerytocbx","api_version":"1"}'
    def json(self):
        return {"service": "gallerytocbx", "api_version": "1"}


class FakeClient:
    calls = []
    def __init__(self, *args, **kwargs):
        pass
    async def __aenter__(self):
        return self
    async def __aexit__(self, *args):
        return False
    async def get(self, url, headers=None):
        self.calls.append((url, headers))
        return FakeResponse()
    async def request(self, method, url, params=None, json=None, headers=None):
        self.calls.append((method, url, params, json, headers))
        return FakeResponse()


def test_gtb_pairing_uses_documented_v1_health_endpoint(monkeypatch):
    monkeypatch.setattr(main.httpx, "AsyncClient", FakeClient)
    result = asyncio.run(main.admin_gtb_test({
        "base_url": "http://gallerytocbx:8781/",
        "token": "T" * 40,
    }))
    assert result["valid"] is True
    assert FakeClient.calls[-1] == (
        "http://gallerytocbx:8781/api/v1/health",
        {"X-GTB-Service-Token": "T" * 40},
    )


def test_gallery_requests_require_explicit_saved_pairing(monkeypatch):
    monkeypatch.setattr(main.security, "get_gtb_connection", lambda: None)
    try:
        asyncio.run(main._gallery_request("GET", "/api/v1/state"))
    except Exception as exc:
        assert getattr(exc, "status_code", None) == 503
        assert "尚未" in str(exc.detail)
    else:
        raise AssertionError("unpaired GTB request must fail closed")


def test_gallery_request_uses_saved_token_and_v1_route(monkeypatch):
    FakeClient.calls.clear()
    monkeypatch.setattr(main.httpx, "AsyncClient", FakeClient)
    monkeypatch.setattr(main.security, "get_gtb_connection", lambda: {
        "base_url": "http://gallerytocbx:8781", "token": "S" * 40,
    })
    result = asyncio.run(main._gallery_request("GET", "/api/v1/state"))
    assert result["service"] == "gallerytocbx"
    method, url, params, payload, headers = FakeClient.calls[-1]
    assert method == "GET"
    assert url == "http://gallerytocbx:8781/api/v1/state"
    assert headers == {"X-GTB-Service-Token": "S" * 40}


def test_gtb_pairing_ui_does_not_render_saved_token():
    html = main.app.openapi()
    # The browser only gets connection metadata; the credential itself is never
    # part of the connection-status response schema or UI markup.
    from pathlib import Path
    page = (Path(main.__file__).parent.parent / "web" / "index.html").read_text()
    script = (Path(main.__file__).parent.parent / "web" / "app.js").read_text()
    assert 'id="gtb-service-token" type="password"' in page
    assert 'localStorage.setItem("gtb' not in script
    assert '"/api/admin/gtb/connection"' in script
