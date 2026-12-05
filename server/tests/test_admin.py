import hashlib
import time
import pytest
from fastapi.testclient import TestClient
from app import main
from app.config import settings
import app.admin as admin

@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("COMICBOX_ADMIN_EMAIL", "owner@example.com")
    monkeypatch.setenv("RESEND_API_KEY", "re_test_key")
    monkeypatch.setenv("RESEND_FROM_EMAIL", "noreply@example.com")
    monkeypatch.setenv("COMICBOX_DEVICE_TOKEN_DAYS", "30")
    monkeypatch.setattr(settings, "library_root", tmp_path)
    monkeypatch.setattr(settings, "database_path", tmp_path / "db.sqlite3")
    monkeypatch.setattr(main, "_scan_state", {"running": False, "last_scan": 0.0, "error": None})
    with TestClient(main.app) as c:
        yield c

def test_status_reports_email_auth_configuration(client):
    r=client.get('/api/admin/status')
    assert r.status_code==200 and r.json()['configured'] is True
    assert r.json()['authenticated'] is False

def test_wrong_email_does_not_disclose_admin_address(client, monkeypatch):
    monkeypatch.setattr(admin, '_send_email', lambda *_: pytest.fail('must not send'))
    r=client.post('/api/admin/request-link',json={'email':'other@example.com'})
    assert r.status_code==200 and r.json()['ok'] is True

def test_magic_link_creates_persistent_device_session(client, monkeypatch):
    sent={}
    monkeypatch.setattr(admin, '_send_email', lambda email, link: sent.update(email=email,link=link))
    r=client.post('/api/admin/request-link',json={'email':'owner@example.com'})
    assert r.status_code==200 and sent['email']=='owner@example.com'
    token=sent['link'].split('token=',1)[1]
    verified=client.post('/api/admin/verify',json={'token':token})
    assert verified.status_code==200
    assert client.get('/api/admin/overview').status_code==200
    assert client.get('/api/admin/devices').json()['devices'][0]['revoked_at'] is None

def test_magic_link_is_one_time(client, monkeypatch):
    sent={}; monkeypatch.setattr(admin, '_send_email', lambda email, link: sent.update(link=link))
    client.post('/api/admin/request-link',json={'email':'owner@example.com'})
    token=sent['link'].split('token=',1)[1]
    assert client.post('/api/admin/verify',json={'token':token}).status_code==200
    second=TestClient(main.app)
    assert second.post('/api/admin/verify',json={'token':token}).status_code==400
    second.close()

def test_device_revocation_invalidates_session(client, monkeypatch):
    sent={}; monkeypatch.setattr(admin, '_send_email', lambda email, link: sent.update(link=link))
    client.post('/api/admin/request-link',json={'email':'owner@example.com'})
    token=sent['link'].split('token=',1)[1]
    client.post('/api/admin/verify',json={'token':token})
    device=client.get('/api/admin/devices').json()['devices'][0]['device_id']
    assert client.delete(f'/api/admin/devices/{device}').status_code==200
    assert client.get('/api/admin/overview').status_code==401

def test_admin_page_is_served(client):
    r=client.get('/admin'); assert r.status_code==200
    assert '发送验证邮件' in r.text


def test_magic_link_confirmation_page_is_served(client):
    response = client.get('/admin/verify?token=sample-token')
    assert response.status_code == 200
    assert '验证并登录' in response.text
