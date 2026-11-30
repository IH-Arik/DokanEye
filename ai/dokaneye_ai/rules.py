"""Theft rule: follow each wrist from the shelf to the basket (normal) or a pocket (theft).

Pure logic: no OpenCV, no database. Coordinates are fractions of the frame (0..1).
See docs/IMPLEMENTATION.md section 4.
"""

from __future__ import annotations

from collections.abc import Sequence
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
    shelf: Box | None = None  # fixed shelf area (optional when shelves are detected)
    basket: Box | None = None  # fixed basket zone (optional when baskets are detected)
    carry_seconds: float = 4.0
    pocket_frames: int = 5
    cooldown_seconds: float = 10.0
    min_conf: float = 0.4
    lost_frames: int = 5
    forget_seconds: float = 10.0
    reach_margin: float = (
        0.5  # a detected shelf counts only when the wrist is this far (× body size) off the torso
    )
    reach_fallback: bool = (
        True  # no shelf known in the frame → a hand reaching off the body counts as the shelf
    )
    max_body_move: float = 0.35  # hips may move this much (× body size) while the hand is at the pocket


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
    pocket_hip: tuple[float, float] | None = None
    missing: int = 0

    def reset(self) -> None:
        self.phase = Phase.IDLE
        self.pocket_confs = []
        self.pocket_hip = None


def iou(a: Box, b: Box) -> float:
    ix = max(0.0, min(a.x2, b.x2) - max(a.x1, b.x1))
    iy = max(0.0, min(a.y2, b.y2) - max(a.y1, b.y1))
    inter = ix * iy
    union = (a.x2 - a.x1) * (a.y2 - a.y1) + (b.x2 - b.x1) * (b.y2 - b.y1) - inter
    return inter / union if union > 0 else 0.0


def confidence_level(score: float) -> str:
    if score < 0.5:
        return "low"
    return "medium" if score < 0.75 else "high"


def body_frame(kp: dict[str, Keypoint], min_conf: float) -> tuple[list[Keypoint], float]:
    """Visible hips and the body size (frame fraction) used to scale pocket areas and movement."""
    hips = [kp[k] for k in ("l_hip", "r_hip") if k in kp and kp[k].conf >= min_conf]
    shoulders = [kp[k] for k in ("l_shoulder", "r_shoulder") if k in kp and kp[k].conf >= min_conf]
    scale = 0.08  # fallback when shoulders are hidden
    if hips and shoulders:
        width = abs(shoulders[0].x - shoulders[-1].x)
        torso = abs(mean(s.y for s in shoulders) - mean(h.y for h in hips))
        scale = max(width, 0.5 * torso)  # side-on: shoulders overlap, torso still gives size
    return hips, scale


def torso_box(kp: dict[str, Keypoint], min_conf: float, margin: float) -> Box | None:
    """Shoulders + hips, grown by `margin`. A wrist outside it is reaching away from the body."""
    pts = [
        kp[k] for k in ("l_shoulder", "r_shoulder", "l_hip", "r_hip") if k in kp and kp[k].conf >= min_conf
    ]
    if len(pts) < 2:
        return None
    xs, ys = [q.x for q in pts], [q.y for q in pts]
    return Box(min(xs) - margin, min(ys) - margin, max(xs) + margin, max(ys) + margin)


def pocket_areas(kp: dict[str, Keypoint], min_conf: float) -> list[Box]:
    """A box around each visible hip, scaled to body size so it moves with the person."""
    hips, scale = body_frame(kp, min_conf)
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
        self._baskets: list[Box] = []
        self._shelves: list[Box] = []
        self._torso: Box | None = None

    def update(
        self, ts: float, people: list[Person], baskets: Sequence[Box] = (), shelves: Sequence[Box] = ()
    ) -> list[Decision]:
        """`baskets` / `shelves`: boxes found in this frame (frame fractions), added to the fixed areas."""
        self._shelves = list(shelves)
        # A hand dropping an item reaches the rim, so allow a little above the box (0.15 × height). Not more:
        # with 0.5 a crate on the floor (detected as a basket) reached up to the hip and hid a real theft.
        self._baskets = [Box(b.x1, b.y1 - 0.15 * (b.y2 - b.y1), b.x2, b.y2) for b in baskets]
        decisions: list[Decision] = []
        for person in people:
            self._last_seen[person.track_id] = ts
            pockets = pocket_areas(person.keypoints, self.config.min_conf)
            hips, scale = body_frame(person.keypoints, self.config.min_conf)
            hip = (mean(h.x for h in hips), mean(h.y for h in hips)) if hips else None
            self._torso = torso_box(person.keypoints, self.config.min_conf, self.config.reach_margin * scale)
            for side in WRISTS:
                decision = self._step(ts, person, side, pockets, hip, scale)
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

    def _step(
        self,
        ts: float,
        person: Person,
        side: str,
        pockets: list[Box],
        hip: tuple[float, float] | None,
        scale: float,
    ) -> Decision | None:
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

        # A detected shelf box often covers the shopper too: it only counts for a hand reaching off the body
        reaching = self._torso is not None and not self._torso.contains(wrist.x, wrist.y)
        if cfg.shelf is None and not self._shelves:  # tables, counters: nothing shelf-like was detected
            in_shelf = cfg.reach_fallback and reaching
        else:
            in_shelf = bool(cfg.shelf and cfg.shelf.contains(wrist.x, wrist.y)) or (
                reaching and any(s.contains(wrist.x, wrist.y) for s in self._shelves)
            )
        in_basket = bool(cfg.basket and cfg.basket.contains(wrist.x, wrist.y)) or any(
            b.contains(wrist.x, wrist.y) for b in self._baskets
        )
        in_pocket = any(p.contains(wrist.x, wrist.y) for p in pockets)

        if st.phase is Phase.IDLE:
            if in_shelf:
                st.phase, st.reached_at = Phase.REACHED, ts
            return None

        if in_shelf:  # still at the shelf: keep waiting, refresh the timer
            st.phase, st.reached_at, st.pocket_confs, st.pocket_hip = Phase.REACHED, ts, [], None
            return None
        if in_basket:  # basket wins over pocket: benefit of the doubt
            return Decision("normal", person.track_id, side, ts, round(wrist.conf, 2))
        if ts - st.reached_at > cfg.carry_seconds:
            st.reset()
            return None
        if in_pocket:
            st.phase = Phase.POCKET
            st.pocket_confs.append(wrist.conf)
            st.pocket_hip = st.pocket_hip or hip
            if len(st.pocket_confs) < cfg.pocket_frames:
                return None
            if hip and st.pocket_hip and _moved(st.pocket_hip, hip) > cfg.max_body_move * scale:
                # walking: an arm swinging past the hip, not a hand held at the pocket
                st.pocket_confs, st.pocket_hip = [], hip
                return None
            return Decision("theft", person.track_id, side, ts, round(mean(st.pocket_confs), 2))
        st.phase, st.pocket_confs, st.pocket_hip = Phase.REACHED, [], None  # left the pocket area early
        return None

    def _forget(self, ts: float) -> None:
        gone = [t for t, seen in self._last_seen.items() if ts - seen > self.config.forget_seconds]
        for t in gone:
            self._last_seen.pop(t, None)
            self._cooldown_until.pop(t, None)
            for s in WRISTS:
                self._wrists.pop((t, s), None)


def _moved(a: tuple[float, float], b: tuple[float, float]) -> float:
    return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5
