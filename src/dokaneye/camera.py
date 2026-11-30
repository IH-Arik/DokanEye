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

    def _open(self) -> bool:
        # DirectShow opens Windows webcams much faster than the default backend
        backend = cv2.CAP_DSHOW if isinstance(self.source, int) and hasattr(cv2, "CAP_DSHOW") else cv2.CAP_ANY
        self._cap = cv2.VideoCapture(self.source, backend)
        ok = self._cap.isOpened()
        if ok:
            log.info("camera %s opened", self.source)
            self._backoff = 0.5
        return ok

    def read(self) -> np.ndarray | None:
        """Next frame, or None while the camera is unavailable (caller keeps looping)."""
        if (self._cap is None or not self._cap.isOpened()) and not self._open():
            log.warning("camera %s unavailable, retry in %.1fs", self.source, self._backoff)
            time.sleep(self._backoff)
            self._backoff = min(self._backoff * 2, self.max_backoff)
            return None
        ok, frame = self._cap.read()
        if ok:
            return frame
        if self.is_file:  # loop test videos so the demo keeps running
            self._cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            return None
        log.warning("camera %s stopped sending frames, reconnecting", self.source)
        self.release()
        return None

    def release(self) -> None:
        if self._cap is not None:
            self._cap.release()
            self._cap = None
