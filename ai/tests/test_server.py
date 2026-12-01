import json
import urllib.error
import urllib.request
from pathlib import Path
from threading import Thread
from types import SimpleNamespace

import pytest

cv2 = pytest.importorskip("cv2")
np = pytest.importorskip("numpy")

from dokaneye_ai.server import make_server  # noqa: E402

TOKEN = "t" * 40


class FakeDetector:
    def __init__(self, data_dir: Path) -> None:
        self.s = SimpleNamespace(data_dir=data_dir)
        self.switched = []

    def switch_source(self, source=None, name=None):
        self.switched.append((source, name))


@pytest.fixture
def server(tmp_path):
    det = FakeDetector(tmp_path)
    srv = make_server(det, "127.0.0.1", 0, TOKEN)
    Thread(target=srv.serve_forever, daemon=True).start()
    yield det, f"http://127.0.0.1:{srv.server_address[1]}/source"
    srv.shutdown()


def call(url, method, body=b"", token=TOKEN, name="clip.avi"):
    req = urllib.request.Request(
        url, body or None, method=method, headers={"Authorization": f"Bearer {token}", "X-Filename": name}
    )
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def video_bytes(tmp_path: Path) -> bytes:
    path = tmp_path / "src.avi"
    out = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), 10, (32, 32))
    for _ in range(5):
        out.write(np.zeros((32, 32, 3), np.uint8))
    out.release()
    return path.read_bytes()


def test_upload_switches_to_the_video(server, tmp_path):
    det, url = server
    assert call(url, "POST", video_bytes(tmp_path)) == (200, {"video": "clip.avi"})
    source, name = det.switched[-1]
    assert name == "clip.avi" and Path(source).parent == tmp_path / "uploads"


def test_back_to_camera(server):
    det, url = server
    assert call(url, "DELETE")[0] == 200
    assert det.switched == [(None, None)]


def test_rejects_bad_token_bad_type_and_unreadable_video(server, tmp_path):
    det, url = server
    assert call(url, "POST", b"x", token="wrong")[0] == 401
    assert call(url, "POST", b"x", name="evil.exe")[0] == 400
    assert call(url, "POST", b"not a video")[0] == 400
    assert det.switched == []
    assert list((tmp_path / "uploads").glob("*")) == []  # the bad upload was deleted
