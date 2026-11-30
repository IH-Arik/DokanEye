import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from dokaneye_ai.sink import Sink

EVENT = {"ts": "2026-12-01T10:00:00+06:00", "type": "theft", "confidence": 0.8}
TOKEN = "t" * 40


class FakeBackend(BaseHTTPRequestHandler):
    received: list = []

    def do_POST(self):  # noqa: N802
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        ok = self.headers["Authorization"] == f"Bearer {TOKEN}"
        FakeBackend.received.append((self.path, body, ok))
        self.send_response(201 if ok else 401)
        self.end_headers()
        self.wfile.write(json.dumps({"id": "a" * 24}).encode())

    def log_message(self, *args):
        pass


@pytest.fixture
def backend():
    FakeBackend.received = []
    server = ThreadingHTTPServer(("127.0.0.1", 0), FakeBackend)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()


def test_file_mode_writes_event_and_snapshot(tmp_path):
    sink = Sink(tmp_path)
    event_id = sink.event(EVENT, b"\xff\xd8jpg")
    line = json.loads((tmp_path / "events.jsonl").read_text())
    assert line["id"] == event_id and len(event_id) == 24
    assert (tmp_path / "snapshots" / f"{event_id}.jpg").read_bytes() == b"\xff\xd8jpg"


def test_http_mode_posts_with_token(tmp_path, backend):
    sink = Sink(tmp_path, backend, TOKEN)
    assert sink.event(EVENT, b"jpg") == "a" * 24
    path, body, ok = FakeBackend.received[0]
    assert path == "/api/internal/events" and ok and body["snapshot_b64"] == "anBn"


def test_backend_down_queues_then_replays(tmp_path, backend):
    down = Sink(tmp_path, "http://127.0.0.1:9", TOKEN, timeout=0.5)  # nothing listens on port 9
    assert down.event(EVENT, None).startswith("queued-")
    assert down.queue_file.exists()
    up = Sink(tmp_path, backend, TOKEN)
    assert up.replay() == 1
    assert not up.queue_file.exists()
    assert FakeBackend.received[0][1]["type"] == "theft"


def test_status_never_raises_when_backend_down(tmp_path):
    Sink(tmp_path, "http://127.0.0.1:9", TOKEN, timeout=0.5).status({"state": "watching"})
