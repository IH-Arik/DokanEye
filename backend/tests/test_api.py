import base64
from datetime import UTC, datetime
from pathlib import Path

import pytest
from dokaneye_api.config import Settings
from dokaneye_api.live import LiveHub
from dokaneye_api.main import create_app
from dokaneye_api.repo import MemoryRepo
from dokaneye_api.security import hash_password, read_session, sign_session, verify_password
from fastapi.testclient import TestClient

TOKEN = "s" * 40
PASSWORD = "correct-horse-1"
JPEG = b"\xff\xd8\xff\xe0fake-jpeg"


def settings(tmp_path: Path) -> Settings:
    return Settings(
        secret_key="k" * 40,
        owner_username="owner",
        owner_password=PASSWORD,
        mongo_uri="mongodb://unused",
        ai_service_token=TOKEN,
        ai_stream_url="http://127.0.0.1:9/stream",
        snapshot_dir=tmp_path,
        cookie_secure=False,
        session_minutes=30,
        tz_offset_hours=6,
    )


@pytest.fixture
def client(tmp_path):
    repo = MemoryRepo()
    app = create_app(settings(tmp_path), repo, LiveHub("Cam 1", "Shelf B"))
    with TestClient(app) as c:  # runs the lifespan: owner account is created
        c.repo = repo
        yield c


def login(c, password=PASSWORD):
    return c.post("/api/auth/login", json={"username": "owner", "password": password})


def post(c, path, **kw):
    return c.post(path, headers={"X-CSRF-Token": c.cookies.get("csrf_token", "")}, **kw)


def ai_event(c, kind="theft", jpeg=JPEG, token=TOKEN):
    body = {
        "ts": datetime.now(UTC).isoformat(),
        "camera": "Cam 1",
        "shelf": "Shelf B",
        "type": kind,
        "status": "new" if kind == "theft" else "ok",
        "confidence": 0.87,
        "level": "high",
        "wrist": "right",
        "where": "near hip (pocket)",
        "note": None,
        "snapshot_b64": base64.b64encode(jpeg).decode() if jpeg else None,
    }
    return c.post("/api/internal/events", json=body, headers={"Authorization": f"Bearer {token}"})


# security helpers
def test_password_hash_roundtrip():
    h = hash_password("secret-123")
    assert verify_password("secret-123", h) and not verify_password("wrong", h)


def test_session_rejects_tampering_and_expiry():
    tok = sign_session("owner", "k" * 40, 30)
    assert read_session(tok, "k" * 40)["u"] == "owner"
    assert read_session(tok[:-2] + "xx", "k" * 40) is None
    assert read_session(sign_session("owner", "k" * 40, -1), "k" * 40) is None


# auth
def test_everything_needs_login(client):
    for path in ("/api/auth/me", "/api/events", "/api/status", "/api/stats/today", "/api/stream"):
        assert client.get(path).status_code == 401


def test_login_me_logout(client):
    r = login(client)
    assert r.status_code == 200 and r.json()["username"] == "owner"
    assert client.get("/api/auth/me").json()["role"] == "owner"
    assert post(client, "/api/auth/logout").status_code == 204
    assert client.get("/api/auth/me").status_code == 401


def test_wrong_password_then_lock(client):
    for left in (4, 3, 2, 1):
        r = login(client, "wrong")
        assert r.status_code == 401 and r.json()["tries_left"] == left
    assert login(client, "wrong").status_code == 429
    assert login(client).status_code == 429  # locked even with the right password


def test_post_without_csrf_is_rejected(client):
    login(client)
    assert client.post("/api/auth/logout").status_code == 403


# AI → backend
def test_internal_needs_service_token(client):
    assert ai_event(client, token="wrong-token").status_code == 401


def test_ai_event_flows_to_events_and_snapshot(client):
    r = ai_event(client)
    assert r.status_code == 201
    event_id = r.json()["id"]
    login(client)
    data = client.get("/api/events").json()
    assert data["counts"]["theft"] == 1 and data["items"][0]["id"] == event_id
    snap = client.get(data["items"][0]["snapshot_url"])
    assert snap.status_code == 200 and snap.content == JPEG


def test_ai_event_rejects_non_jpeg(client):
    assert ai_event(client, jpeg=b"<html>not a jpeg").status_code == 422


def test_review_and_today_counts(client):
    event_id = ai_event(client).json()["id"]
    ai_event(client, "normal", jpeg=None)
    login(client)
    assert client.get("/api/stats/today").json() == {"normal": 1, "theft": 1, "false_alarm": 0}
    r = post(client, f"/api/events/{event_id}/review", json={"status": "false_alarm"})
    assert r.status_code == 200 and r.json()["reviewed_by"] == "owner"
    assert client.get("/api/stats/today").json() == {"normal": 1, "theft": 0, "false_alarm": 1}
    assert post(client, f"/api/events/{event_id}/review", json={"status": "deleted"}).status_code == 422
    assert (
        post(client, "/api/events/" + "0" * 24 + "/review", json={"status": "confirmed"}).status_code == 404
    )


def test_snapshot_name_is_validated(client):
    login(client)
    assert client.get("/api/snapshots/..%2F..%2F.env").status_code == 404
    assert client.get("/api/snapshots/abc.jpg").status_code == 404


def test_status_offline_until_ai_reports(client):
    login(client)
    assert client.get("/api/status").json()["state"] == "ai_offline"
    status = {
        "state": "watching",
        "message": "Watching",
        "event_id": None,
        "at": None,
        "fps": 14.2,
        "people": 1,
        "camera": "Cam 1",
        "shelf": "Shelf B",
    }
    r = client.post("/api/internal/status", json=status, headers={"Authorization": f"Bearer {TOKEN}"})
    assert r.status_code == 204
    assert client.get("/api/status").json()["fps"] == 14.2


def test_websocket_needs_login_and_receives_events(client):
    from starlette.websockets import WebSocketDisconnect

    with pytest.raises(WebSocketDisconnect), client.websocket_connect("/api/ws") as ws:
        ws.receive_json()
    login(client)
    with client.websocket_connect("/api/ws") as ws:
        assert ws.receive_json()["type"] == "status"
        ai_event(client)
        msg = ws.receive_json()
        assert msg["type"] == "event" and msg["data"]["type"] == "theft"


def test_stream_unavailable_when_ai_down(client):
    login(client)
    assert client.get("/api/stream").status_code == 503


def test_health(client):
    assert client.get("/api/healthz").json() == {"ok": True, "mongo": True, "ai": False}


def test_play_video_needs_login_csrf_and_size_limit(client):
    assert client.post("/api/source/video", content=b"x").status_code == 403  # anonymous: blocked
    login(client)
    assert client.post("/api/source/video", content=b"x").status_code == 403  # no CSRF header
    assert post(client, "/api/source/video", content=b"").status_code == 413  # empty body


def test_play_video_reports_ai_offline(client):
    login(client)
    r = client.post(
        "/api/source/video",
        content=b"video-bytes",
        headers={"X-CSRF-Token": client.cookies.get("csrf_token"), "X-Filename": "a.mp4"},
    )
    assert r.status_code == 503
    r = client.delete("/api/source/video", headers={"X-CSRF-Token": client.cookies.get("csrf_token")})
    assert r.status_code == 503
