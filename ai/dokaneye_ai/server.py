"""Tiny local HTTP server (stdlib). Only the backend should call it.

GET /stream (MJPEG), /status, /healthz. POST /source (body = video file, Bearer token) plays that video
instead of the camera; DELETE /source goes back to the camera.
"""

from __future__ import annotations

import contextlib
import hmac
import json
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import cv2

FRAME_INTERVAL = 1 / 20
MAX_VIDEO_BYTES = 300 * 1024 * 1024
VIDEO_TYPES = {".mp4", ".avi", ".mov", ".mkv", ".webm"}


def is_playable(path: Path) -> bool:
    cap = cv2.VideoCapture(str(path))
    try:
        return cap.isOpened() and cap.read()[0]
    finally:
        cap.release()


def make_server(detector: Any, host: str, port: int, token: str = "") -> ThreadingHTTPServer:
    uploads = Path(detector.s.data_dir) / "uploads"

    class Handler(BaseHTTPRequestHandler):
        def _authorized(self) -> bool:
            sent = self.headers.get("Authorization", "")
            if token and hmac.compare_digest(sent, f"Bearer {token}"):
                return True
            self._json(401, {"detail": "bad service token"})
            return False

        def do_POST(self) -> None:  # noqa: N802
            if self.path != "/source":
                return self._json(404, {"detail": "not found"})
            if not self._authorized():
                return None
            name = Path(self.headers.get("X-Filename", "video.mp4")).name[:80]
            size = int(self.headers.get("Content-Length") or 0)
            if Path(name).suffix.lower() not in VIDEO_TYPES:
                return self._json(400, {"detail": "Use an .mp4, .avi, .mov, .mkv or .webm video"})
            if not 0 < size <= MAX_VIDEO_BYTES:
                return self._json(413, {"detail": "Video must be under 300 MB"})
            uploads.mkdir(parents=True, exist_ok=True)
            path = uploads / f"video-{time.time_ns()}{Path(name).suffix.lower()}"
            with path.open("wb") as f:
                left = size
                while left:
                    chunk = self.rfile.read(min(left, 1 << 20))
                    if not chunk:
                        break
                    f.write(chunk)
                    left -= len(chunk)
            if left or not is_playable(path):
                path.unlink(missing_ok=True)
                return self._json(400, {"detail": "Could not read this video"})
            for old in uploads.glob("video-*"):
                if old != path:
                    with contextlib.suppress(OSError):  # still open on Windows: removed next time
                        old.unlink()
            detector.switch_source(str(path), name)
            return self._json(200, {"video": name})

        def do_DELETE(self) -> None:  # noqa: N802
            if self.path != "/source":
                return self._json(404, {"detail": "not found"})
            if self._authorized():
                detector.switch_source(None)
                self._json(200, {"video": None})

        def do_GET(self) -> None:  # noqa: N802
            if self.path == "/stream":
                return self._stream()
            if self.path == "/status":
                return self._json(200, detector.status_dict())
            if self.path == "/healthz":
                age = time.time() - detector.last_frame_at if detector.last_frame_at else None
                ok = age is not None and age < 5
                body = {
                    "ok": ok,
                    "camera": ok,
                    "fps": detector.status.fps,
                    "frame_age_s": age and round(age, 1),
                }
                return self._json(200 if ok else 503, body)
            self._json(404, {"detail": "not found"})

        def _json(self, code: int, body: dict) -> None:
            data = json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _stream(self) -> None:
            self.send_response(200)
            self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            last = None
            try:
                while True:
                    jpg = detector.latest_jpeg()
                    if jpg is not None and jpg is not last:
                        last = jpg
                        self.wfile.write(b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + jpg + b"\r\n")
                    time.sleep(FRAME_INTERVAL)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                pass  # viewer closed the page

        def log_message(self, *args: Any) -> None:
            pass  # one line per MJPEG frame would flood the log

    server = ThreadingHTTPServer((host, port), Handler)
    server.daemon_threads = True
    return server
