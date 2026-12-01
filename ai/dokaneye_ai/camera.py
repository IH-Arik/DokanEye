"""Camera source: webcam, IP stream, single video file, or a folder of videos played in random order."""

from __future__ import annotations

import logging
import random
import time
from pathlib import Path

import cv2
import numpy as np

log = logging.getLogger(__name__)
VIDEO_EXTS = {".mp4", ".avi", ".mkv", ".mov"}
STREAM_PREFIXES = ("http://", "https://", "rtsp://")


class Camera:
    # short max backoff: the detector loop must keep sending status (backend marks the AI offline after 5 s)
    def __init__(self, source: int | str, max_backoff: float = 3.0) -> None:
        self.source = source
        self.max_backoff = max_backoff
        is_stream = isinstance(source, str) and source.lower().startswith(STREAM_PREFIXES)
        path = Path(source) if isinstance(source, str) and not is_stream else None
        self._playlist = (
            sorted(p for p in path.rglob("*") if p.is_file() and p.suffix.lower() in VIDEO_EXTS)
            if path and path.is_dir()
            else []
        )
        self._queue: list[Path] = []
        self.is_file = isinstance(source, str) and not is_stream
        self.current_clip: str | None = None
        self._clip_changed = False
        self._cap: cv2.VideoCapture | None = None
        self._backoff = 0.5
        self._start = 0.0  # files: wall time of frame 0 and frame count, to play at real speed
        self._frames = 0

    def pop_clip_changed(self) -> bool:
        """True once right after switching to a new clip in a folder playlist."""
        changed, self._clip_changed = self._clip_changed, False
        return changed

    def _next_source(self) -> int | str:
        if not self._playlist:
            return self.source
        if not self._queue:
            self._queue = list(self._playlist)
            random.shuffle(self._queue)
        nxt = self._queue.pop()
        self.current_clip = nxt.name
        self._clip_changed = True
        return str(nxt)

    def _open(self) -> bool:
        target = self._next_source()
        # DirectShow opens Windows webcams much faster than the default backend
        backend = cv2.CAP_DSHOW if isinstance(target, int) and hasattr(cv2, "CAP_DSHOW") else cv2.CAP_ANY
        self._cap = cv2.VideoCapture(target, backend)
        ok = self._cap.isOpened()
        if ok:
            log.info("camera %s opened", target)
            self._backoff = 0.5
            self._start, self._frames = time.time(), 0
        return ok

    def _pace(self) -> None:
        """Play a file like a live camera: wait when ahead, drop frames when processing falls behind."""
        fps = self._cap.get(cv2.CAP_PROP_FPS) or 25.0
        lag = time.time() - (self._start + self._frames / fps)
        if lag < 0:
            time.sleep(-lag)
        for _ in range(int(lag * fps)):
            self._cap.grab()
            self._frames += 1
        self._frames += 1

    def read(self) -> np.ndarray | None:
        """Next frame, or None while the camera is unavailable (caller keeps looping)."""
        if (self._cap is None or not self._cap.isOpened()) and not self._open():
            log.warning("camera %s unavailable, retry in %.1fs", self.source, self._backoff)
            time.sleep(self._backoff)
            self._backoff = min(self._backoff * 2, self.max_backoff)
            return None
        if self.is_file:
            self._pace()
        ok, frame = self._cap.read()
        if ok:
            return frame
        if self._playlist:  # advance to next random video in the folder
            self.release()
            return None
        if self.is_file:  # loop single test videos so the demo keeps running
            self._cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            self._start, self._frames = time.time(), 0
            return None
        log.warning("camera %s stopped sending frames, reconnecting", self.source)
        self.release()
        return None

    def release(self) -> None:
        if self._cap is not None:
            self._cap.release()
            self._cap = None
