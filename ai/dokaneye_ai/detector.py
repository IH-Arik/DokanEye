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
from dokaneye_ai.overlay import render_overlay
from dokaneye_ai.rules import Box, Decision, Person, TheftRule, confidence_level
from dokaneye_ai.sink import Sink

log = logging.getLogger(__name__)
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
    source: str = "camera"  # camera | video (an uploaded test video is playing)
    video: str | None = None  # file name of that video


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
        self._next_source: tuple[int | str, str | None] | None = None  # set by switch_source()
        self.thread = threading.Thread(target=self._run_forever, name="detector", daemon=True)

    # public
    def start(self) -> None:
        self.thread.start()

    def stop(self) -> None:
        self._stop.set()

    def switch_source(self, source: int | str | None = None, video_name: str | None = None) -> None:
        """Play a video file instead of the camera (None = back to the configured camera)."""
        self._next_source = (self.s.camera_source if source is None else source, video_name)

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
                if self._next_source is not None:
                    source, video = self._next_source
                    self._next_source = None
                    camera.release()
                    camera = Camera(source)
                    self.rule, self.hand = TheftRule(self.s.rule), HandCheck(self.s.rule.carry_seconds + 2)
                    self._trails.clear()
                    self._baskets, self._shelves, frame_no = [], [], 0
                    self._set(
                        state="starting",
                        message="Switching source…",
                        source="video" if video else "camera",
                        video=video,
                    )
                    log.info("source -> %s", video or source)
                frame = camera.read()
                now = time.time()
                if frame is None:
                    if now - self.last_frame_at > 3 and self.status.state != "camera_offline":
                        self._set(state="camera_offline", message="Camera offline — check the cable")
                    if now - last_push >= 1:  # keep the backend's heartbeat alive while offline
                        self.sink.status(self.status_dict())
                        last_push = now
                    continue
                if camera.pop_clip_changed():
                    self.rule = TheftRule(self.s.rule)
                    self.hand = HandCheck(window_seconds=self.s.rule.carry_seconds + 2)
                    self._trails.clear()
                    self._baskets, self._shelves = [], []
                    frame_no = 0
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
        finally:
            camera.release()

    def _set(self, **fields) -> None:
        fields.setdefault("source", self.status.source)
        fields.setdefault("video", self.status.video)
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
        out = render_overlay(
            frame, people, self.s.rule, self._shelves, self._baskets, self._trails, self.status.state
        )
        ok, jpg = cv2.imencode(".jpg", out, [cv2.IMWRITE_JPEG_QUALITY, 80])
        if ok:
            with self._lock:
                self._jpeg = jpg.tobytes()
        self.last_frame_at = now
        if self.status.state in ("theft", "normal") and now < self._alert_until:
            self.status.people = len(people)
        else:
            self._set(state="watching", message="Watching", people=len(people))
