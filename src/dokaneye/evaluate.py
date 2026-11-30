"""Check detection on recorded clips: `python -m dokaneye.evaluate data/clips`.

File name says the expected result: pocket_*.mp4 → theft, basket_*.mp4 → normal, other_*.mp4 → nothing.
"""

from __future__ import annotations

import sys
import time
from dataclasses import dataclass
from pathlib import Path

import cv2

from dokaneye.config import load_settings
from dokaneye.pose import PoseEstimator
from dokaneye.rules import RuleConfig, TheftRule

EXPECTED = {"pocket": "theft", "basket": "normal", "other": "none"}


@dataclass
class ClipResult:
    name: str
    expected: str
    got: str
    confidence: float
    fps: float

    @property
    def ok(self) -> bool:
        return self.expected == self.got


def expected_for(path: Path) -> str | None:
    return EXPECTED.get(path.stem.split("_", 1)[0])


def run_clip(path: Path, pose: PoseEstimator, rule_config: RuleConfig) -> ClipResult:
    rule = TheftRule(rule_config)
    cap = cv2.VideoCapture(str(path))
    clip_fps = cap.get(cv2.CAP_PROP_FPS) or 30
    first: tuple[str, float] | None = None
    frames, start = 0, time.perf_counter()
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        ts = frames / clip_fps  # clip time, so results do not depend on machine speed
        frames += 1
        for d in rule.update(ts, pose.people(frame)):
            first = first or (d.kind, d.confidence)
    cap.release()
    took = time.perf_counter() - start
    got, conf = first or ("none", 0.0)
    return ClipResult(path.name, expected_for(path) or "?", got, conf, round(frames / took, 1) if took else 0)


def evaluate(folder: Path) -> list[ClipResult]:
    settings = load_settings()
    pose = PoseEstimator(settings.pose_model, settings.device)
    clips = sorted(
        p for p in folder.glob("*") if p.suffix.lower() in (".mp4", ".avi", ".mov") and expected_for(p)
    )
    return [run_clip(p, pose, settings.rule) for p in clips]


def main(argv: list[str]) -> int:
    folder = Path(argv[0] if argv else "data/clips")
    results = evaluate(folder)
    if not results:
        print(f"No clips named pocket_*/basket_*/other_* in {folder}")
        return 1
    print("| Clip | Expected | Got | Confidence | FPS |\n|---|---|---|---|---|")
    for r in results:
        mark = "✅" if r.ok else "❌"
        print(f"| {r.name} | {r.expected} | {r.got} {mark} | {r.confidence:.2f} | {r.fps} |")
    correct = sum(r.ok for r in results)
    mean_fps = sum(r.fps for r in results) / len(results)
    print(f"\nScore: {correct}/{len(results)} correct · mean FPS {mean_fps:.1f}")
    return 0 if correct == len(results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
