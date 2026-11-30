"""Run the slow models once per video and cache what the rule needs, so thresholds can be searched fast.

Usage: `python -m dokaneye_ai.extract SRC DST [stride] [max_per_class]` → one JSON per clip:
{"fps", "label", "frames": [{"t", "people": [{"id", "kp"}], "objects", "baskets", "shelves"}]}
Labels come from the class folder (theft/ or normal/). Already-cached clips are skipped, so it can resume.
"""

from __future__ import annotations

import json
import random
import sys
import time
from pathlib import Path

import cv2

from dokaneye_ai.config import load_settings
from dokaneye_ai.pose import ObjectDetector, PoseEstimator, SceneDetector


def box(b) -> list[float]:
    return [round(b.x1, 4), round(b.y1, 4), round(b.x2, 4), round(b.y2, 4)]


def extract_clip(
    path: Path, pose: PoseEstimator, objects: ObjectDetector, scene: SceneDetector, every_n: int, stride: int
) -> dict:
    pose.model.predictor = None  # fresh tracker per clip, so ids do not leak between clips
    cap = cv2.VideoCapture(str(path))
    fps = cap.get(cv2.CAP_PROP_FPS) or 25
    frames, i, baskets, shelves = [], 0, [], []
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if i % stride:  # every `stride`-th frame is enough for the rule
            i += 1
            continue
        people = pose.people(frame)
        if (i // stride) % every_n == 0:
            baskets, shelves = scene.detect(frame)
        objs = objects.objects(frame, people) if people else []
        frames.append(
            {
                "t": round(i / fps, 3),
                "people": [
                    {
                        "id": p.track_id,
                        "kp": {
                            k: [round(v.x, 4), round(v.y, 4), round(v.conf, 3)]
                            for k, v in p.keypoints.items()
                        },
                    }
                    for p in people
                ],
                "objects": [[o.label, *box(o.box)] for o in objs],
                "baskets": [box(b) for b in baskets],
                "shelves": [box(s) for s in shelves],
            }
        )
        i += 1
    cap.release()
    return {"fps": fps, "frames": frames}


def main(argv: list[str]) -> int:
    src, dst = Path(argv[0]), Path(argv[1])
    s = load_settings()
    pose = PoseEstimator(s.pose_model, s.device)
    objects = ObjectDetector(s.object_model, s.device)
    scene = SceneDetector(s.scene_model, s.basket_prompts, s.shelf_prompts, s.device)
    stride = int(argv[2]) if len(argv) > 2 else 1
    cap = int(argv[3]) if len(argv) > 3 else 0
    clips = []
    for cls_dir in sorted(d for d in src.glob("*/*") if d.name in ("theft", "normal")):
        files = sorted(cls_dir.glob("*.mp4"))
        if cap and len(files) > cap:
            files = sorted(random.Random(7).sample(files, cap))  # fixed seed: same sample every run
        clips += files
    start = time.time()
    for n, clip in enumerate(clips, 1):
        out = dst / clip.relative_to(src).with_suffix(".json")
        if out.exists():
            continue
        out.parent.mkdir(parents=True, exist_ok=True)
        data = extract_clip(clip, pose, objects, scene, s.scene_every_n, stride)
        data["label"] = clip.parent.name
        out.write_text(json.dumps(data), encoding="utf-8")
        if n % 20 == 0:
            print(f"{n}/{len(clips)} clips, {time.time() - start:.0f} s", flush=True)
    print(f"done: {len(clips)} clips in {time.time() - start:.0f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
