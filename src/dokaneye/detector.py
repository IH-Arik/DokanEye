"""Detection loop in a background thread: camera → pose → rule → overlay → events."""

from __future__ import annotations

import logging
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from datetime import UTC, datetime

import cv2
import numpy as np

from dokaneye.camera import Camera
from dokaneye.config import Settings
from dokaneye.rules import Box, Decision, Person, TheftRule, confidence_level, pocket_areas
from dokaneye.store import Store

log = logging.getLogger(__name__)

AMBER, BLUE, RED, GREEN, WHITE = (
    (17, 163, 252),
    (255, 178, 127),
    (90, 77, 255),
    (160, 208, 63),
    (255, 255, 255),
)


@dataclass
class Status:
    """What the web page shows; replaced as a whole so readers never see half an update."""

    state: str = "starting"  # starting | watching | theft | normal | camera_offline
    message: str = "Starting camera…"
    event_id: str | None = None
    at: str | None = None
    fps: float = 0.0
    last_frame_at: float = 0.0
    people: int = 0
    history: list[str] = field(default_factory=list)


class Detector:
    def __init__(self, settings: Settings, store: Store) -> None:
        self.s = settings
        self.store = store
        self.rule = TheftRule(settings.rule)
        self.status = Status()
        self._jpeg: bytes | None = None
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._trails: dict[tuple[int, str], deque] = {}
        self._alert_until = 0.0
        self.thread = threading.Thread(target=self._run_forever, name="detector", daemon=True)

    # public
    def start(self) -> None:
        self.thread.start()

    def stop(self) -> None:
        self._stop.set()

    def latest_jpeg(self) -> bytes | None:
        with self._lock:
            return self._jpeg

    # loop
    def _run_forever(self) -> None:
        """Watchdog: if the loop crashes, log it and start again instead of dying silently."""
        while not self._stop.is_set():
            try:
                self._loop()
            except Exception:
                log.exception("detector crashed, restarting in 2 s")
                self.status = Status(state="starting", message="Restarting detector…")
                time.sleep(2)

    def _loop(self) -> None:
        from dokaneye.pose import PoseEstimator

        pose = PoseEstimator(self.s.pose_model, self.s.device)
        camera = Camera(self.s.camera_source)
        frame_no, fps_t, fps_n, last_replay = 0, time.time(), 0, 0.0
        try:
            while not self._stop.is_set():
                frame = camera.read()
                now = time.time()
                if frame is None:
                    if now - self.status.last_frame_at > 3:
                        self.status = Status(
                            state="camera_offline", message="Camera offline — check the cable"
                        )
                    continue
                frame_no += 1
                if frame_no % self.s.process_every_n:
                    continue
                people = pose.people(frame)
                decisions = self.rule.update(now, people)
                for d in decisions:
                    self._record(d, frame)
                self._publish(frame, people, now)
                fps_n += 1
                if now - fps_t >= 1:
                    self.status.fps, fps_t, fps_n = round(fps_n / (now - fps_t), 1), now, 0
                if now - last_replay > 30:
                    self.store.replay_queue()
                    last_replay = now
                if camera.is_file:
                    time.sleep(1 / 30)  # play test videos at real speed
        finally:
            camera.release()

    def _record(self, d: Decision, frame: np.ndarray) -> None:
        event_id = self.store.new_event_id()
        snapshot = None
        if d.kind == "theft":
            self.s.snapshot_dir.mkdir(parents=True, exist_ok=True)
            snapshot = f"{event_id}.jpg"
            cv2.imwrite(str(self.s.snapshot_dir / snapshot), frame)
        ts = datetime.fromtimestamp(d.ts, UTC)
        self.store.add_event(
            {
                "_id": event_id,
                "ts": ts,
                "camera": self.s.camera_name,
                "shelf": self.s.shelf_name,
                "type": d.kind,
                "status": "new" if d.kind == "theft" else "ok",
                "confidence": d.confidence,
                "level": confidence_level(d.confidence),
                "wrist": d.wrist,
                "where": "near hip (pocket)" if d.kind == "theft" else "basket zone",
                "snapshot": snapshot,
                "demo": False,
            }
        )
        self._alert_until = time.time() + 8
        local = ts.astimezone().strftime("%H:%M:%S")
        message = "Product went into a pocket" if d.kind == "theft" else "Product placed in the basket"
        log.info("%s event %s (%s wrist, confidence %.2f)", d.kind.upper(), event_id, d.wrist, d.confidence)
        self.status = Status(
            state=d.kind,
            message=message,
            event_id=str(event_id),
            at=local,
            fps=self.status.fps,
            last_frame_at=self.status.last_frame_at,
        )

    def _publish(self, frame: np.ndarray, people: list[Person], now: float) -> None:
        out = self._overlay(frame, people)
        ok, jpg = cv2.imencode(".jpg", out, [cv2.IMWRITE_JPEG_QUALITY, 80])
        if ok:
            with self._lock:
                self._jpeg = jpg.tobytes()
        st = self.status
        if st.state in ("theft", "normal") and now < self._alert_until:
            st.last_frame_at, st.people = now, len(people)
        else:
            self.status = Status(
                state="watching", message="Watching", fps=st.fps, last_frame_at=now, people=len(people)
            )

    def _overlay(self, frame: np.ndarray, people: list[Person]) -> np.ndarray:
        out = frame.copy()
        h, w = out.shape[:2]

        def px(x: float, y: float) -> tuple[int, int]:
            return int(x * w), int(y * h)

        def rect(box: Box, color: tuple[int, int, int], label: str) -> None:
            cv2.rectangle(out, px(box.x1, box.y1), px(box.x2, box.y2), color, 2)
            cv2.putText(
                out,
                label,
                (px(box.x1, box.y1)[0] + 6, px(box.x1, box.y1)[1] + 22),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                color,
                2,
            )

        rect(self.s.rule.shelf, BLUE, "SHELF")
        rect(self.s.rule.basket, AMBER, "BASKET ZONE")
        for p in people:
            for area in pocket_areas(p.keypoints, self.s.rule.min_conf):
                cv2.rectangle(out, px(area.x1, area.y1), px(area.x2, area.y2), (200, 200, 200), 1)
            for side in ("left", "right"):
                kp = p.keypoints.get(f"{side[0]}_wrist")
                trail = self._trails.setdefault((p.track_id, side), deque(maxlen=20))
                if kp and kp.conf >= self.s.rule.min_conf:
                    trail.append(px(kp.x, kp.y))
                for a, b in zip(trail, list(trail)[1:], strict=False):
                    cv2.line(out, a, b, AMBER, 2)
                if trail:
                    cv2.circle(out, trail[-1], 7, WHITE, -1)
                    cv2.circle(out, trail[-1], 7, BLUE, 2)
            for name in ("l_hip", "r_hip"):
                kp = p.keypoints[name]
                if kp.conf >= self.s.rule.min_conf:
                    cv2.circle(out, px(kp.x, kp.y), 5, BLUE, -1)
        if self.status.state == "theft":
            cv2.rectangle(out, (0, 0), (w, 40), RED, -1)
            cv2.putText(
                out, "THEFT ALERT - check the customer", (12, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.8, WHITE, 2
            )
        elif self.status.state == "normal":
            cv2.rectangle(out, (0, 0), (w, 40), GREEN, -1)
            cv2.putText(out, "NORMAL - product in basket", (12, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.8, WHITE, 2)
        return out
