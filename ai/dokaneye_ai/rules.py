"""Theft rule: follow each wrist from the shelf to the basket (normal) or a pocket (theft).

Pure logic: no OpenCV, no database. Coordinates are fractions of the frame (0..1).
See docs/IMPLEMENTATION.md section 4.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from statistics import mean

WRISTS = ("left", "right")


@dataclass(frozen=True)
class Box:
    x1: float
    y1: float
    x2: float
    y2: float

    def contains(self, x: float, y: float) -> bool:
        return self.x1 <= x <= self.x2 and self.y1 <= y <= self.y2

    @classmethod
    def parse(cls, text: str) -> Box:
        x1, y1, x2, y2 = (float(v) for v in text.split(","))
        if not (0 <= x1 < x2 <= 1 and 0 <= y1 < y2 <= 1):
            raise ValueError(f"area must be x1,y1,x2,y2 fractions with x1<x2 and y1<y2, got {text!r}")
        return cls(x1, y1, x2, y2)


@dataclass(frozen=True)
class Keypoint:
    x: float
    y: float
    conf: float


@dataclass(frozen=True)
class Person:
    track_id: int
    # keys: l_shoulder, r_shoulder, l_wrist, r_wrist, l_hip, r_hip
    keypoints: dict[str, Keypoint]


@dataclass(frozen=True)
class RuleConfig:
    shelf: Box
    basket: Box
    carry_seconds: float = 4.0
    pocket_frames: int = 5
    cooldown_seconds: float = 10.0
    min_conf: float = 0.4
    lost_frames: int = 5
    forget_seconds: float = 10.0


@dataclass(frozen=True)
class Decision:
    kind: str  # "theft" | "normal"
    track_id: int
    wrist: str  # "left" | "right"
    ts: float
    confidence: float


class Phase(Enum):
    IDLE = "idle"
    REACHED = "reached"
    POCKET = "pocket"


@dataclass
class _WristState:
    phase: Phase = Phase.IDLE
    reached_at: float = 0.0
    pocket_confs: list[float] = field(default_factory=list)
    missing: int = 0

    def reset(self) -> None:
        self.phase = Phase.IDLE
        self.pocket_confs = []


def confidence_level(score: float) -> str:
    if score < 0.5:
        return "low"
    return "medium" if score < 0.75 else "high"


def pocket_areas(kp: dict[str, Keypoint], min_conf: float) -> list[Box]:
    """A box around each visible hip, scaled to body size so it moves with the person."""
    hips = [kp[k] for k in ("l_hip", "r_hip") if k in kp and kp[k].conf >= min_conf]
    if not hips:
        return []
    shoulders = [kp[k] for k in ("l_shoulder", "r_shoulder") if k in kp and kp[k].conf >= min_conf]
    scale = 0.08  # fallback when shoulders are hidden
    if shoulders:
        width = abs(shoulders[0].x - shoulders[-1].x)
        torso = abs(mean(s.y for s in shoulders) - mean(h.y for h in hips))
        scale = max(width, 0.5 * torso)  # side-on: shoulders overlap, torso still gives size
    # The wrist keypoint sits above the palm, so a hand going into a front pocket shows the wrist at or just
    # above the hip; an arm hanging by the side puts it well below, so the box reaches up more than down.
    return [Box(h.x - 0.45 * scale, h.y - 0.7 * scale, h.x + 0.45 * scale, h.y + 0.35 * scale) for h in hips]


class TheftRule:
    """Feed one frame of people at a time; returns the decisions that frame completes."""

    def __init__(self, config: RuleConfig) -> None:
        self.config = config
        self._wrists: dict[tuple[int, str], _WristState] = {}
        self._cooldown_until: dict[int, float] = {}
        self._last_seen: dict[int, float] = {}

    def update(self, ts: float, people: list[Person]) -> list[Decision]:
        decisions: list[Decision] = []
        for person in people:
            self._last_seen[person.track_id] = ts
            pockets = pocket_areas(person.keypoints, self.config.min_conf)
            for side in WRISTS:
                decision = self._step(ts, person, side, pockets)
                if decision:
                    decisions.append(decision)
                    self._cooldown_until[person.track_id] = ts + self.config.cooldown_seconds
                    for s in WRISTS:
                        self._state(person.track_id, s).reset()
                    break
        self._forget(ts)
        return decisions

    def _state(self, track_id: int, side: str) -> _WristState:
        return self._wrists.setdefault((track_id, side), _WristState())

    def _step(self, ts: float, person: Person, side: str, pockets: list[Box]) -> Decision | None:
        cfg = self.config
        st = self._state(person.track_id, side)
        wrist = person.keypoints.get(f"{side[0]}_wrist")
        if wrist is None or wrist.conf < cfg.min_conf:
            st.missing += 1
            if st.missing > cfg.lost_frames:
                st.reset()
            return None
        st.missing = 0
        if ts < self._cooldown_until.get(person.track_id, float("-inf")):
            return None

        in_shelf = cfg.shelf.contains(wrist.x, wrist.y)
        in_basket = cfg.basket.contains(wrist.x, wrist.y)
        in_pocket = any(p.contains(wrist.x, wrist.y) for p in pockets)

        if st.phase is Phase.IDLE:
            if in_shelf:
                st.phase, st.reached_at = Phase.REACHED, ts
            return None

        if in_shelf:  # still at the shelf: keep waiting, refresh the timer
            st.phase, st.reached_at, st.pocket_confs = Phase.REACHED, ts, []
            return None
        if in_basket:  # basket wins over pocket: benefit of the doubt
            return Decision("normal", person.track_id, side, ts, round(wrist.conf, 2))
        if ts - st.reached_at > cfg.carry_seconds:
            st.reset()
            return None
        if in_pocket:
            st.phase = Phase.POCKET
            st.pocket_confs.append(wrist.conf)
            if len(st.pocket_confs) >= cfg.pocket_frames:
                return Decision("theft", person.track_id, side, ts, round(mean(st.pocket_confs), 2))
            return None
        st.phase, st.pocket_confs = Phase.REACHED, []  # left the pocket area early
        return None

    def _forget(self, ts: float) -> None:
        gone = [t for t, seen in self._last_seen.items() if ts - seen > self.config.forget_seconds]
        for t in gone:
            self._last_seen.pop(t, None)
            self._cooldown_until.pop(t, None)
            for s in WRISTS:
                self._wrists.pop((t, s), None)
