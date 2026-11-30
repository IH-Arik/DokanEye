"""Check detection on recorded clips: `python -m dokaneye_ai.evaluate ../data/clips`.

File name says the expected result: pocket_*.mp4 → theft, basket_*.mp4 → normal, other_*.mp4 → nothing.
"""

from __future__ import annotations

import sys
import time
from dataclasses import dataclass
from pathlib import Path

import cv2

from dokaneye_ai.config import load_settings
from dokaneye_ai.hand_check import HandCheck
from dokaneye_ai.pose import ObjectDetector, PoseEstimator, SceneDetector
from dokaneye_ai.rules import RuleConfig, TheftRule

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


def run_clip(
    path: Path,
    pose: PoseEstimator,
    rule_config: RuleConfig,
    objects: ObjectDetector | None = None,
    scene: SceneDetector | None = None,
    scene_every_n: int = 5,
) -> ClipResult:
    rule = TheftRule(rule_config)
    hand = HandCheck(window_seconds=rule_config.carry_seconds + 2)
    cap = cv2.VideoCapture(str(path))
    clip_fps = cap.get(cv2.CAP_PROP_FPS) or 30
    first: tuple[str, float] | None = None
    seen_baskets: list = []
    seen_shelves: list = []
    frames, start = 0, time.perf_counter()
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        ts = frames / clip_fps  # clip time, so results do not depend on machine speed
        frames += 1
        people = pose.people(frame)
        if scene and frames % scene_every_n == 1:
            seen_baskets, seen_shelves = scene.detect(frame)
        if objects and people:
            hand.observe(ts, people, objects.objects(frame, people))
        for d in rule.update(ts, people, seen_baskets, seen_shelves):
            checked = hand.adjust(d) if objects else d
            if checked:
                first = first or (checked.kind, checked.confidence)
    cap.release()
    took = time.perf_counter() - start
    got, conf = first or ("none", 0.0)
    return ClipResult(path.name, expected_for(path) or "?", got, conf, round(frames / took, 1) if took else 0)


def evaluate(folder: Path) -> list[ClipResult]:
    settings = load_settings()
    pose = PoseEstimator(settings.pose_model, settings.device)
    objects = ObjectDetector(settings.object_model, settings.device) if settings.hand_check else None
    scene = (
        SceneDetector(
            settings.scene_model,
            settings.basket_prompts if settings.basket_detect else (),
            settings.shelf_prompts if settings.shelf_detect else (),
            settings.device,
        )
        if settings.basket_detect or settings.shelf_detect
        else None
    )
    clips = sorted(
        p for p in folder.glob("*") if p.suffix.lower() in (".mp4", ".avi", ".mov") and expected_for(p)
    )
    return [run_clip(p, pose, settings.rule, objects, scene, settings.scene_every_n) for p in clips]


def main(argv: list[str]) -> int:
    folder = Path(argv[0] if argv else "../data/clips")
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
