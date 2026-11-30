"""Tiny local HTTP server (stdlib): /stream (MJPEG), /status, /healthz. Only the backend should call it."""

from __future__ import annotations

import json
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

FRAME_INTERVAL = 1 / 20


def make_server(detector: Any, host: str, port: int) -> ThreadingHTTPServer:
    class Handler(BaseHTTPRequestHandler):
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
