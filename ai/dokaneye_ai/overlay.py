"""Standard security-grade video overlay: resolution-scaled markers, smoothed trails, clean corner zones."""

from __future__ import annotations

from collections import deque

import cv2
import numpy as np

from dokaneye_ai.rules import Box, Person, RuleConfig, pocket_areas

# BGR palette matching the DokanEye UI design tokens
AMBER = (17, 163, 252)
BLUE = (255, 178, 127)
RED = (50, 38, 220)
GREEN = (110, 170, 50)
INK = (38, 20, 11)
WHITE = (255, 255, 255)
SLATE = (210, 218, 230)
FONT = cv2.FONT_HERSHEY_SIMPLEX


def _px(box: Box, w: int, h: int) -> tuple[int, int, int, int]:
    return int(box.x1 * w), int(box.y1 * h), int(box.x2 * w), int(box.y2 * h)


def _scale(w: int, h: int) -> float:
    """Scale radii and font sizes cleanly from 360p CCTV up to 1080p."""
    return max(0.55, min(1.3, min(w, h) / 720.0))


def _draw_brackets(
    img: np.ndarray,
    x1: int,
    y1: int,
    x2: int,
    y2: int,
    color: tuple[int, int, int],
    thickness: int = 2,
) -> None:
    """Clean corner brackets without full-height lines slicing across shoppers."""
    arm = max(8, min(22, (x2 - x1) // 5, (y2 - y1) // 5))
    corners = (
        ((x1, y1), (x1 + arm, y1), (x1, y1 + arm)),
        ((x2, y1), (x2 - arm, y1), (x2, y1 + arm)),
        ((x1, y2), (x1 + arm, y2), (x1, y2 - arm)),
        ((x2, y2), (x2 - arm, y2), (x2, y2 - arm)),
    )
    for c, h_end, v_end in corners:
        cv2.line(img, c, h_end, color, thickness, cv2.LINE_AA)
        cv2.line(img, c, v_end, color, thickness, cv2.LINE_AA)


def _draw_pill(
    img: np.ndarray,
    x: int,
    y: int,
    text: str,
    bg: tuple[int, int, int],
    fg: tuple[int, int, int],
    s: float,
) -> None:
    font_scale = max(0.36, 0.48 * s)
    (tw, th), base = cv2.getTextSize(text, FONT, font_scale, 1)
    pad_x, pad_y = max(4, int(6 * s)), max(3, int(4 * s))
    top = max(4, y - th - 2 * pad_y)
    right = min(img.shape[1] - 4, x + tw + 2 * pad_x)
    left = max(4, right - tw - 2 * pad_x)
    cv2.rectangle(img, (left, top), (right, top + th + 2 * pad_y), bg, -1)
    cv2.putText(img, text, (left + pad_x, top + th + pad_y - base // 2), FONT, font_scale, fg, 1, cv2.LINE_AA)


def _draw_zone(
    out: np.ndarray,
    tint: np.ndarray,
    box: Box,
    color: tuple[int, int, int],
    label: str,
    s: float,
) -> None:
    h, w = out.shape[:2]
    x1, y1, x2, y2 = _px(box, w, h)
    cv2.rectangle(tint, (x1, y1), (x2, y2), color, -1)
    _draw_brackets(out, x1, y1, x2, y2, color, max(1, round(2 * s)))
    _draw_pill(out, x1 + 4, y1 + int(22 * s), label, color, INK if color in (AMBER, BLUE) else WHITE, s)


def _merge_boxes(boxes: list[Box]) -> Box | None:
    """Combine overlapping left/right hip boxes into one clean hip-pocket region."""
    if not boxes:
        return None
    return Box(
        min(b.x1 for b in boxes),
        min(b.y1 for b in boxes),
        max(b.x2 for b in boxes),
        max(b.y2 for b in boxes),
    )


def _smooth(pts: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """3-point moving average to remove frame-to-frame pose jitter while keeping endpoints exact."""
    if len(pts) < 3:
        return pts
    out = [pts[0]]
    for i in range(1, len(pts) - 1):
        x = (pts[i - 1][0] + 2 * pts[i][0] + pts[i + 1][0]) // 4
        y = (pts[i - 1][1] + 2 * pts[i][1] + pts[i + 1][1]) // 4
        out.append((x, y))
    out.append(pts[-1])
    return out


def _draw_skeleton(soft: np.ndarray, person: Person, min_conf: float) -> None:
    h, w = soft.shape[:2]
    pairs = (
        ("l_shoulder", "r_shoulder"),
        ("l_shoulder", "l_hip"),
        ("r_shoulder", "r_hip"),
        ("l_hip", "r_hip"),
    )
    for a_name, b_name in pairs:
        a, b = person.keypoints.get(a_name), person.keypoints.get(b_name)
        if a and b and a.conf >= min_conf and b.conf >= min_conf:
            cv2.line(soft, (int(a.x * w), int(a.y * h)), (int(b.x * w), int(b.y * h)), BLUE, 1, cv2.LINE_AA)


def _draw_trail(
    out: np.ndarray, trail: deque[tuple[int, int]], color: tuple[int, int, int], s: float
) -> None:
    """Smoothed, tapered wrist trajectory with a compact resolution-scaled target marker."""
    pts = _smooth(list(trail))
    n = len(pts)
    max_t = max(2.0, 3.5 * s)
    for i in range(1, n):
        ratio = i / n
        thick = max(1, round(1 + (max_t - 1) * ratio))
        faded = tuple(int(c * (0.35 + 0.65 * ratio)) for c in color)
        cv2.line(out, pts[i - 1], pts[i], faded, thick, cv2.LINE_AA)
    if pts:
        tip = pts[-1]
        core = max(3, round(4.5 * s))
        halo = max(6, round(8.5 * s))
        cv2.circle(out, tip, halo, color, 1, cv2.LINE_AA)
        cv2.circle(out, tip, core, WHITE, -1, cv2.LINE_AA)
        cv2.circle(out, tip, core, color, 1, cv2.LINE_AA)


def _draw_hud(out: np.ndarray, state: str, s: float) -> None:
    """Translucent top-right status pill for active theft/normal alerts."""
    banners = {
        "theft": (RED, "THEFT ALERT  |  Check customer"),
        "normal": (GREEN, "NORMAL  |  Placed in basket"),
    }
    if state not in banners:
        return
    accent, text = banners[state]
    font_scale = max(0.45, 0.62 * s)
    thick = 1 if s < 0.75 else 2
    (tw, th), _ = cv2.getTextSize(text, FONT, font_scale, thick)
    pad_x, pad_y = max(8, int(12 * s)), max(6, int(9 * s))
    box_w, box_h = tw + 2 * pad_x + 8, th + 2 * pad_y
    x1, y1 = max(10, out.shape[1] - box_w - 12), 12
    roi = out[y1 : y1 + box_h, x1 : x1 + box_w]
    if roi.size:
        bg = np.full_like(roi, INK)
        cv2.addWeighted(bg, 0.82, roi, 0.18, 0, roi)
    cv2.rectangle(out, (x1, y1), (x1 + 4, y1 + box_h), accent, -1)
    cv2.putText(out, text, (x1 + pad_x + 4, y1 + th + pad_y - 2), FONT, font_scale, WHITE, thick, cv2.LINE_AA)


def render_overlay(
    frame: np.ndarray,
    people: list[Person],
    rule: RuleConfig,
    shelves: list[Box],
    baskets: list[Box],
    trails: dict[tuple[int, str], deque[tuple[int, int]]],
    state: str,
) -> np.ndarray:
    """Render clean, anti-aliased detection overlays onto a copy of `frame`."""
    out = frame.copy()
    tint = out.copy()
    h, w = out.shape[:2]
    s = _scale(w, h)
    live_ids = {p.track_id for p in people}
    for key in [k for k in trails if k[0] not in live_ids]:
        del trails[key]

    if rule.shelf:
        _draw_zone(out, tint, rule.shelf, BLUE, "SHELF AREA", s)
    for shelf in shelves:
        _draw_zone(out, tint, shelf, BLUE, "SHELF", s)
    if rule.basket:
        _draw_zone(out, tint, rule.basket, AMBER, "BASKET ZONE", s)
    for b in baskets:
        _draw_zone(out, tint, b, AMBER, "BASKET", s)
    cv2.addWeighted(tint, 0.08, out, 0.92, 0, out)

    soft = out.copy()
    for p in people:
        _draw_skeleton(soft, p, rule.min_conf)
        merged = _merge_boxes(pocket_areas(p.keypoints, rule.min_conf))
        if merged:
            _draw_brackets(soft, *_px(merged, w, h), SLATE, 1)
    cv2.addWeighted(soft, 0.55, out, 0.45, 0, out)

    trail_color = RED if state == "theft" else AMBER
    hip_r = max(2, round(3.5 * s))
    for p in people:
        for side in ("left", "right"):
            kp = p.keypoints.get(f"{side[0]}_wrist")
            trail = trails.setdefault((p.track_id, side), deque(maxlen=16))
            if kp and kp.conf >= rule.min_conf:
                trail.append((int(kp.x * w), int(kp.y * h)))
            _draw_trail(out, trail, trail_color, s)
        for name in ("l_hip", "r_hip"):
            kp = p.keypoints[name]
            if kp.conf >= rule.min_conf:
                cv2.circle(out, (int(kp.x * w), int(kp.y * h)), hip_r, BLUE, -1, cv2.LINE_AA)
    _draw_hud(out, state, s)
    return out
