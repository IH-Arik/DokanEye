"""Latest AI status + WebSocket fan-out to every open browser."""

from __future__ import annotations

import asyncio
import contextlib
import time
from typing import Any

from fastapi import WebSocket

AI_TIMEOUT = 5.0  # seconds without a status from the AI → "ai_offline"


class LiveHub:
    def __init__(self, camera: str = "Cam 1", shelf: str = "Shelf") -> None:
        self._status: dict[str, Any] = {
            "state": "ai_offline",
            "message": "AI service not connected",
            "event_id": None,
            "at": None,
            "fps": 0.0,
            "people": 0,
            "camera": camera,
            "shelf": shelf,
            "source": "camera",
            "video": None,
        }
        self._updated = 0.0
        self._offline_sent = True
        self.sockets: set[WebSocket] = set()

    def status(self) -> dict[str, Any]:
        if time.time() - self._updated > AI_TIMEOUT:
            return {
                **self._status,
                "state": "ai_offline",
                "message": "AI service offline",
                "fps": 0.0,
                "people": 0,
            }
        return self._status

    async def set_status(self, status: dict[str, Any]) -> None:
        self._status, self._updated, self._offline_sent = status, time.time(), False
        await self.broadcast({"type": "status", "data": status})

    async def broadcast(self, message: dict[str, Any]) -> None:
        dead = []
        for ws in list(self.sockets):
            try:
                await ws.send_json(message)
            except Exception:  # browser gone mid-send
                dead.append(ws)
        for ws in dead:
            self.sockets.discard(ws)

    async def watch_ai(self) -> None:
        """Tell open browsers once when the AI stops sending status."""
        while True:
            await asyncio.sleep(1)
            if not self._offline_sent and time.time() - self._updated > AI_TIMEOUT:
                self._offline_sent = True
                with contextlib.suppress(Exception):
                    await self.broadcast({"type": "status", "data": self.status()})
