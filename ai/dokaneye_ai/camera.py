"""Camera source that reconnects with backoff instead of crashing."""

from __future__ import annotations

import logging
import time

import cv2
import numpy as np

log = logging.getLogger(__name__)


class Camera:
    def __init__(self, source: int | str, max_backoff: float = 10.0) -> None:
        self.source = source
        self.max_backoff = max_backoff
        self.is_file = isinstance(source, str)
        self._cap: cv2.VideoCapture | None = None
        self._backoff = 0.5
        self._start = 0.0  # files: wall time of frame 0 and frame count, to play at real speed
        self._frames = 0

    def _open(self) -> bool:
        # DirectShow opens Windows webcams much faster than the default backend
        backend = cv2.CAP_DSHOW if isinstance(self.source, int) and hasattr(cv2, "CAP_DSHOW") else cv2.CAP_ANY
        self._cap = cv2.VideoCapture(self.source, backend)
        ok = self._cap.isOpened()
        if ok:
            log.info("camera %s opened", self.source)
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
        if self.is_file:  # loop test videos so the demo keeps running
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
