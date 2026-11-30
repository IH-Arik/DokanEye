"""Layer 3: what was in the hand? Pure logic on detected object boxes (frame fractions).

- A phone near the wrist before the "theft" → veto (the customer took out their phone).
- Nothing at all seen near the wrist → lower the confidence (maybe an empty hand).
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, replace

from dokaneye_ai.rules import Box, Decision, Person

PHONE = "cell phone"
IGNORED = {"person"}
NO_OBJECT_FACTOR = 0.7


@dataclass(frozen=True)
class DetectedObject:
    label: str
    box: Box
    conf: float


def near(box: Box, x: float, y: float, margin: float = 0.06) -> bool:
    # 0.06 = the wrist crop size: a held item sits in the palm, below the wrist point, not on it
    return box.x1 - margin <= x <= box.x2 + margin and box.y1 - margin <= y <= box.y2 + margin


class HandCheck:
    def __init__(self, window_seconds: float = 6.0, min_conf: float = 0.4) -> None:
        self.window = window_seconds
        self.min_conf = min_conf
        self._seen: dict[tuple[int, str], deque[tuple[float, frozenset[str]]]] = {}

    def observe(self, ts: float, people: list[Person], objects: list[DetectedObject]) -> None:
        """Remember which objects were near each wrist in this frame."""
        things = [o for o in objects if o.label not in IGNORED]
        for p in people:
            for side in ("left", "right"):
                kp = p.keypoints.get(f"{side[0]}_wrist")
                if kp is None or kp.conf < self.min_conf:
                    continue
                labels = frozenset(o.label for o in things if near(o.box, kp.x, kp.y))
                hist = self._seen.setdefault((p.track_id, side), deque())
                hist.append((ts, labels))
                while hist and ts - hist[0][0] > self.window:
                    hist.popleft()

    def adjust(self, d: Decision) -> Decision | None:
        """Veto or weaken a theft decision; normal decisions pass through."""
        if d.kind != "theft":
            return d
        labels = set().union(*(lbl for _, lbl in self._seen.get((d.track_id, d.wrist), ())))
        if PHONE in labels:
            return None
        if not labels:
            return replace(d, confidence=round(d.confidence * NO_OBJECT_FACTOR, 2))
        return d
