"""Detection loop in a background thread: camera → pose (+ objects) → rule → hand check → sink + overlay."""

from __future__ import annotations

import logging
import threading
import time
from collections import deque
from dataclasses import asdict, dataclass
from datetime import UTC, datetime

import cv2
import numpy as np

from dokaneye_ai.camera import Camera
from dokaneye_ai.config import Settings
from dokaneye_ai.hand_check import HandCheck
from dokaneye_ai.rules import Box, Decision, Person, TheftRule, confidence_level, pocket_areas
from dokaneye_ai.sink import Sink

log = logging.getLogger(__name__)

AMBER, BLUE, RED, GREEN, WHITE, GREY = (
    (17, 163, 252),
    (255, 178, 127),
    (90, 77, 255),
    (160, 208, 63),
    (255, 255, 255),
    (200, 200, 200),
)
ALERT_SECONDS = 8


@dataclass
class Status:
    """LiveStatus from docs/API.md; replaced as a whole so readers never see half an update."""

    state: str = "starting"  # starting | watching | theft | normal | camera_offline
    message: str = "Starting camera…"
    event_id: str | None = None
    at: str | None = None
    fps: float = 0.0
    people: int = 0
    camera: str = ""
    shelf: str = ""


class Detector:
    def __init__(self, settings: Settings, sink: Sink) -> None:
        self.s = settings
        self.sink = sink
        self.rule = TheftRule(settings.rule)
        self.hand = HandCheck(window_seconds=settings.rule.carry_seconds + 2)
        self.status = Status(camera=settings.camera_name, shelf=settings.shelf_name)
        self.last_frame_at = 0.0
        self._jpeg: bytes | None = None
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._trails: dict[tuple[int, str], deque] = {}
        self._alert_until = 0.0
        self._baskets: list[Box] = []
        self._shelves: list[Box] = []
        self.thread = threading.Thread(target=self._run_forever, name="detector", daemon=True)

    # public
    def start(self) -> None:
        self.thread.start()

    def stop(self) -> None:
        self._stop.set()

    def latest_jpeg(self) -> bytes | None:
        with self._lock:
            return self._jpeg

    def status_dict(self) -> dict:
        return asdict(self.status)

    # loop
    def _run_forever(self) -> None:
        """Watchdog: if the loop crashes, log it and start again instead of dying silently."""
        while not self._stop.is_set():
            try:
                self._loop()
            except Exception:
                log.exception("detector crashed, restarting in 2 s")
                self._set(state="starting", message="Restarting detector…")
                time.sleep(2)

    def _loop(self) -> None:
        from dokaneye_ai.pose import ObjectDetector, PoseEstimator, SceneDetector

        pose = PoseEstimator(self.s.pose_model, self.s.device)
        objects = ObjectDetector(self.s.object_model, self.s.device) if self.s.hand_check else None
        scene = (
            SceneDetector(
                self.s.scene_model,
                self.s.basket_prompts if self.s.basket_detect else (),
                self.s.shelf_prompts if self.s.shelf_detect else (),
                self.s.device,
            )
            if self.s.basket_detect or self.s.shelf_detect
            else None
        )
        camera = Camera(self.s.camera_source)
        frame_no, fps_t, fps_n, last_push, last_replay = 0, time.time(), 0, 0.0, 0.0
        try:
            while not self._stop.is_set():
                frame = camera.read()
                now = time.time()
                if frame is None:
                    if now - self.last_frame_at > 3 and self.status.state != "camera_offline":
                        self._set(state="camera_offline", message="Camera offline — check the cable")
                        self.sink.status(self.status_dict())
                    continue
                frame_no += 1
                if frame_no % self.s.process_every_n:
                    continue
                people = pose.people(frame)
                if scene and (frame_no // self.s.process_every_n) % self.s.scene_every_n == 1:
                    # shelves never move and baskets move slowly: every Nth frame is enough
                    self._baskets, self._shelves = scene.detect(frame)
                if objects and people:
                    self.hand.observe(now, people, objects.objects(frame, people))
                for d in self.rule.update(now, people, self._baskets, self._shelves):
                    checked = self.hand.adjust(d) if objects else d
                    if checked is None:
                        log.info("theft vetoed: phone in the %s hand", d.wrist)
                    else:
                        self._record(checked, frame)
                self._publish(frame, people, now)
                fps_n += 1
                if now - fps_t >= 1:
                    self.status.fps, fps_t, fps_n = round(fps_n / (now - fps_t), 1), now, 0
                if now - last_push >= 1:
                    self.sink.status(self.status_dict())
                    last_push = now
                if now - last_replay > 30:
                    self.sink.replay()
                    last_replay = now
                if camera.is_file:
                    time.sleep(1 / 30)  # play test videos at real speed
        finally:
            camera.release()

    def _set(self, **fields) -> None:
        self.status = Status(
            camera=self.s.camera_name, shelf=self.s.shelf_name, fps=self.status.fps, **fields
        )

    def _record(self, d: Decision, frame: np.ndarray) -> None:
        ts = datetime.fromtimestamp(d.ts, UTC).astimezone()
        jpeg = None
        if d.kind == "theft":
            ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
            jpeg = buf.tobytes() if ok else None
        event = {
            "ts": ts.isoformat(),
            "camera": self.s.camera_name,
            "shelf": self.s.shelf_name,
            "type": d.kind,
            "status": "new" if d.kind == "theft" else "ok",
            "confidence": d.confidence,
            "level": confidence_level(d.confidence),
            "wrist": d.wrist,
            "where": "near hip (pocket)" if d.kind == "theft" else "basket zone",
            "note": None,
        }
        event_id = self.sink.event(event, jpeg)
        self._alert_until = time.time() + ALERT_SECONDS
        message = "Product went into a pocket" if d.kind == "theft" else "Product placed in the basket"
        log.info("%s event %s (%s wrist, confidence %.2f)", d.kind.upper(), event_id, d.wrist, d.confidence)
        self._set(
            state=d.kind, message=message, event_id=event_id, at=ts.isoformat(), people=self.status.people
        )
        self.sink.status(self.status_dict())

    def _publish(self, frame: np.ndarray, people: list[Person], now: float) -> None:
        out = self._overlay(frame, people)
        ok, jpg = cv2.imencode(".jpg", out, [cv2.IMWRITE_JPEG_QUALITY, 80])
        if ok:
            with self._lock:
                self._jpeg = jpg.tobytes()
        self.last_frame_at = now
        if self.status.state in ("theft", "normal") and now < self._alert_until:
            self.status.people = len(people)
        else:
            self._set(state="watching", message="Watching", people=len(people))

    def _overlay(self, frame: np.ndarray, people: list[Person]) -> np.ndarray:
        out = frame.copy()
        h, w = out.shape[:2]
        live_ids = {p.track_id for p in people}
        for key in [k for k in self._trails if k[0] not in live_ids]:
            del self._trails[key]  # people who left the view

        def px(x: float, y: float) -> tuple[int, int]:
            return int(x * w), int(y * h)

        def rect(box: Box, color: tuple[int, int, int], label: str) -> None:
            cv2.rectangle(out, px(box.x1, box.y1), px(box.x2, box.y2), color, 2)
            x, y = px(box.x1, box.y1)
            cv2.putText(out, label, (x + 6, y + 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)

        if self.s.rule.shelf:
            rect(self.s.rule.shelf, BLUE, "SHELF AREA")
        for s in self._shelves:
            rect(s, BLUE, "SHELF")
        if self.s.rule.basket:
            rect(self.s.rule.basket, AMBER, "BASKET ZONE")
        for b in self._baskets:
            rect(b, AMBER, "BASKET")
        for p in people:
            for area in pocket_areas(p.keypoints, self.s.rule.min_conf):
                cv2.rectangle(out, px(area.x1, area.y1), px(area.x2, area.y2), GREY, 1)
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
        banner = {"theft": (RED, "THEFT ALERT - check the customer"), "normal": (GREEN, "NORMAL - in basket")}
        if self.status.state in banner:
            color, text = banner[self.status.state]
            cv2.rectangle(out, (0, 0), (w, 40), color, -1)
            cv2.putText(out, text, (12, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.8, WHITE, 2)
        return out
