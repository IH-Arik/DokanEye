"""Where decisions go: local files (no backend yet) or the backend API, with a queue so nothing is lost."""

from __future__ import annotations

import base64
import contextlib
import json
import logging
import secrets
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

log = logging.getLogger(__name__)


class Sink:
    """`backend_url` empty → events.jsonl + snapshots/ in data_dir; else POST to the backend (docs/API.md)."""

    def __init__(self, data_dir: Path, backend_url: str = "", token: str = "", timeout: float = 3.0) -> None:
        self.data_dir = data_dir
        self.backend_url = backend_url
        self.token = token
        self.timeout = timeout
        self.queue_file = data_dir / "queue.jsonl"
        data_dir.mkdir(parents=True, exist_ok=True)

    # events
    def event(self, event: dict[str, Any], jpeg: bytes | None) -> str:
        """Record one decision; returns its id. Never raises because of the network."""
        if not self.backend_url:
            return self._to_file(event, jpeg)
        body = {**event, "snapshot_b64": base64.b64encode(jpeg).decode() if jpeg else None}
        try:
            return self._post("/api/internal/events", body)["id"]
        except (OSError, ValueError, KeyError) as exc:
            log.error("backend unreachable, queued event: %s", exc)
            with self.queue_file.open("a", encoding="utf-8") as f:
                f.write(json.dumps(body) + "\n")
            return "queued-" + secrets.token_hex(8)

    def replay(self) -> int:
        """Send queued events once the backend is back; keeps the ones that still fail."""
        if not self.backend_url or not self.queue_file.exists():
            return 0
        pending, sent = [], 0
        for line in self.queue_file.read_text(encoding="utf-8").splitlines():
            try:
                self._post("/api/internal/events", json.loads(line))
                sent += 1
            except (OSError, ValueError, KeyError):
                pending.append(line)
        if pending:
            self.queue_file.write_text("\n".join(pending) + "\n", encoding="utf-8")
        else:
            self.queue_file.unlink()
        if sent:
            log.info("replayed %d queued events", sent)
        return sent

    # status
    def status(self, status: dict[str, Any]) -> None:
        """Best effort: a missed status update is replaced by the next one a second later."""
        if not self.backend_url:
            return
        with contextlib.suppress(OSError, ValueError, KeyError):
            self._post("/api/internal/status", status)

    # helpers
    def _to_file(self, event: dict[str, Any], jpeg: bytes | None) -> str:
        event_id = secrets.token_hex(12)  # 24 hex, same shape as the backend ids
        snapshot = None
        if jpeg:
            snaps = self.data_dir / "snapshots"
            snaps.mkdir(exist_ok=True)
            snapshot = f"{event_id}.jpg"
            (snaps / snapshot).write_bytes(jpeg)
        with (self.data_dir / "events.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps({"id": event_id, **event, "snapshot": snapshot}) + "\n")
        return event_id

    def _post(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        req = urllib.request.Request(
            self.backend_url + path,
            data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {self.token}"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=self.timeout) as res:  # noqa: S310 (URL comes from our config)
            raw = res.read()
        return json.loads(raw) if raw else {}
