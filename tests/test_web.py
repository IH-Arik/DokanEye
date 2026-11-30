import re
from datetime import UTC, datetime
from pathlib import Path

import pytest
from bson import ObjectId

from dokaneye.config import Settings
from dokaneye.rules import Box, RuleConfig
from dokaneye.web.app import create_app

EVENT_ID = ObjectId()


class FakeStore:
    def __init__(self):
        self.status = {}
        self.event_doc = {
            "_id": EVENT_ID,
            "ts": datetime.now(UTC),
            "camera": "Cam 1",
            "shelf": "Shelf B",
            "type": "theft",
            "status": "new",
            "confidence": 0.82,
            "level": "high",
            "wrist": "right",
            "where": "near hip (pocket)",
            "snapshot": f"{EVENT_ID}.jpg",
            "reviewed_by": None,
        }

    def check_login(self, u, p):
        return u == "owner" and p == "correct-horse-1"

    def events(self, kind=None, limit=200):
        return [self.event_doc]

    def event(self, event_id):
        return self.event_doc if event_id == str(EVENT_ID) else None

    def set_status(self, event_id, status, by):
        self.status[event_id] = status
        return event_id == str(EVENT_ID)

    def counts_since(self, since):
        return {"normal": 1, "theft": 1, "false_alarm": 0}

    def healthy(self):
        return True


@pytest.fixture
def client(tmp_path: Path):
    (tmp_path / f"{EVENT_ID}.jpg").write_bytes(b"\xff\xd8fakejpg")
    settings = Settings(
        app_host="127.0.0.1",
        app_port=5000,
        secret_key="x" * 40,
        owner_username="owner",
        owner_password="correct-horse-1",
        mongo_uri="mongodb://unused",
        camera_source=0,
        camera_name="Cam 1",
        shelf_name="Shelf B",
        pose_model="none",
        device="cpu",
        process_every_n=1,
        rule=RuleConfig(shelf=Box(0.6, 0, 1, 0.7), basket=Box(0, 0.5, 0.3, 1)),
        snapshot_dir=tmp_path,
        log_dir=tmp_path,
        queue_file=tmp_path / "q.jsonl",
    )
    store = FakeStore()
    app = create_app(settings, store)
    c = app.test_client()
    c.store = store
    return c


def csrf(client, path="/login"):
    html = client.get(path).get_data(as_text=True)
    return re.search(r'name="csrf" value="([^"]+)"', html).group(1)


def login(client, password="correct-horse-1"):
    return client.post("/login", data={"username": "owner", "password": password, "csrf": csrf(client)})


def test_pages_need_login(client):
    for path in ("/", "/events", f"/events/{EVENT_ID}", f"/snapshots/{EVENT_ID}.jpg", "/api/status"):
        assert client.get(path).status_code == 302


def test_login_and_pages(client):
    assert login(client).status_code == 302
    assert "Live monitor" in client.get("/").get_data(as_text=True)
    assert "near hip" in client.get("/events").get_data(as_text=True)
    assert client.get(f"/events/{EVENT_ID}").status_code == 200
    assert client.get(f"/snapshots/{EVENT_ID}.jpg").status_code == 200


def test_wrong_password_then_lock(client):
    for _ in range(4):
        assert login(client, "wrong").status_code == 401
    assert "Too many wrong tries" in login(client, "wrong").get_data(as_text=True)
    assert "Too many wrong tries" in login(client).get_data(as_text=True)  # locked even with the right one


def test_post_without_csrf_is_rejected(client):
    r = client.post("/login", data={"username": "owner", "password": "correct-horse-1"})
    assert r.status_code == 400


def test_snapshot_name_is_validated(client):
    login(client)
    assert client.get("/snapshots/..%2F.env").status_code == 404
    assert client.get("/snapshots/abc.jpg").status_code == 404


def test_review_marks_false_alarm(client):
    login(client)
    token = csrf(client, f"/events/{EVENT_ID}")
    r = client.post(f"/events/{EVENT_ID}/review", data={"status": "false_alarm", "csrf": token})
    assert r.status_code == 302
    assert client.store.status[str(EVENT_ID)] == "false_alarm"
    bad = client.post(f"/events/{EVENT_ID}/review", data={"status": "deleted", "csrf": token})
    assert bad.status_code == 400


def test_open_redirect_is_blocked(client):
    r = client.post(
        "/login?next=//evil.example",
        data={"username": "owner", "password": "correct-horse-1", "csrf": csrf(client)},
    )
    assert r.headers["Location"].endswith("/")


def test_security_headers(client):
    h = client.get("/login").headers
    assert h["X-Frame-Options"] == "DENY" and "frame-ancestors 'none'" in h["Content-Security-Policy"]
