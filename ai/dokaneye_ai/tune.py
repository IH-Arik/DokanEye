"""Measure accuracy and search rule thresholds on cached data (no models run here, so it is fast).

Usage: `python -m dokaneye_ai.tune ../datasets` (needs `datasets/cache/` from `dokaneye_ai.extract`).

- Video clips (cache): 70 % pick the thresholds, 30 % report them (split fixed by file name).
- Real-store pose sets (RetailS / PoseLift, keypoints only, no shelf or object info): reported with the
  reach fallback, as an independent check.
A clip counts as "flagged" when the rule raises at least one theft for anyone in it.
"""

from __future__ import annotations

import hashlib
import itertools
import json
import sys
from dataclasses import dataclass, replace
from multiprocessing import Pool
from pathlib import Path

import numpy as np

from dokaneye_ai.hand_check import DetectedObject, HandCheck
from dokaneye_ai.rules import Box, Keypoint, Person, RuleConfig, TheftRule

COCO = {"l_shoulder": 5, "r_shoulder": 6, "l_wrist": 9, "r_wrist": 10, "l_hip": 11, "r_hip": 12}
POSE_FPS = 30.0  # assumed frame rate of the RetailS / PoseLift recordings


@dataclass
class Clip:
    name: str
    source: str  # dataset folder
    label: str  # theft | normal
    frames: list  # (t, people, objects, baskets, shelves)
    mask: np.ndarray | None = None  # pose sets: 1 per frame where theft happens


def _boxes(rows) -> list[Box]:
    return [Box(*r) for r in rows]


def load_video_cache(cache: Path) -> list[Clip]:
    clips = []
    for f in sorted(cache.rglob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        frames = []
        for fr in d["frames"]:
            people = [Person(p["id"], {k: Keypoint(*v) for k, v in p["kp"].items()}) for p in fr["people"]]
            objects = [DetectedObject(o[0], Box(*o[1:]), 1.0) for o in fr["objects"]]
            frames.append((fr["t"], people, objects, _boxes(fr["baskets"]), _boxes(fr["shelves"])))
        clips.append(Clip(f.stem, f.parent.parent.name, d["label"], frames))
    return clips


def load_pose_set(pose_dir: Path, gt_dir: Path, source: str) -> list[Clip]:
    """RetailS / PoseLift JSON: {person: {frame: {"keypoints": [x, y, c] * 17}}} in pixels."""
    clips = []
    for f in sorted(pose_dir.glob("*.json")):
        gt = gt_dir / (f.stem.replace("_alphapose_tracked_person", "") + ".npy")
        if not gt.exists():
            continue
        labels = np.load(gt, allow_pickle=False)
        d = json.loads(f.read_text(encoding="utf-8"))
        by_frame: dict[int, list[Person]] = {}
        scale = 1.0
        for person in d.values():
            for fr in person.values():
                scale = max(scale, *fr["keypoints"][0::3], *fr["keypoints"][1::3])
        for pid, person in d.items():
            for fno, fr in person.items():
                k = fr["keypoints"]
                kp = {
                    n: Keypoint(k[3 * i] / scale, k[3 * i + 1] / scale, k[3 * i + 2]) for n, i in COCO.items()
                }
                by_frame.setdefault(int(fno), []).append(Person(int(pid), kp))
        frames = [(f_ / POSE_FPS, by_frame[f_], [], [], []) for f_ in sorted(by_frame)]
        clips.append(Clip(f.stem, source, "theft" if labels.any() else "normal", frames, labels))
    return clips


def alerts(clip: Clip, cfg: RuleConfig, use_hand: bool, first_only: bool = False) -> list[float]:
    """Times at which the rule raises a theft alert."""
    rule = TheftRule(cfg)
    hand = HandCheck(cfg.carry_seconds + 2)
    out = []
    for t, people, objects, baskets, shelves in clip.frames:
        if use_hand and people:
            hand.observe(t, people, objects)
        for d in rule.update(t, people, baskets, shelves):
            if d.kind == "theft" and (not use_hand or hand.adjust(d)):
                out.append(t)
                if first_only:
                    return out
    return out


def flagged(clip: Clip, cfg: RuleConfig, use_hand: bool) -> bool:
    return bool(alerts(clip, cfg, use_hand, first_only=True))


def segments(mask: np.ndarray) -> list[tuple[float, float]]:
    """Runs of 1s in a frame mask, as (start, end) seconds."""
    edges = np.diff(np.concatenate(([0], (mask > 0).astype(int), [0])))
    return [
        (a / POSE_FPS, b / POSE_FPS)
        for a, b in zip(np.where(edges == 1)[0], np.where(edges == -1)[0], strict=True)
    ]


def score_events(clips: list[Clip], cfg: RuleConfig) -> dict:
    """Pose sets: a theft segment is caught when an alert falls inside it (or within carry + 2 s after)."""
    caught = total = good = bad = 0
    hours = sum(len(c.mask) for c in clips) / POSE_FPS / 3600
    for c in clips:
        segs = segments(c.mask)
        times = alerts(c, cfg, False)
        late = cfg.carry_seconds + 2
        total += len(segs)
        caught += sum(any(a <= t <= b + late for t in times) for a, b in segs)
        for t in times:
            if any(a <= t <= b + late for a, b in segs):
                good += 1
            else:
                bad += 1
    return {
        "segments": total,
        "caught": caught / total if total else 0.0,
        "alert_precision": good / (good + bad) if good + bad else 0.0,
        "false_per_hour": bad / hours if hours else 0.0,
    }


def fmt_events(s: dict) -> str:
    return (
        f"theft events {s['segments']:4d}  caught {s['caught']:6.1%}  "
        f"alerts correct {s['alert_precision']:6.1%}  false alerts/hour {s['false_per_hour']:.1f}"
    )


def score(clips: list[Clip], cfg: RuleConfig, use_hand: bool) -> dict:
    tp = fp = fn = tn = 0
    for c in clips:
        hit = flagged(c, cfg, use_hand)
        if c.label == "theft":
            tp, fn = tp + hit, fn + (not hit)
        else:
            fp, tn = fp + hit, tn + (not hit)
    recall = tp / (tp + fn) if tp + fn else 0.0
    precision = tp / (tp + fp) if tp + fp else 0.0
    false_alarm = fp / (fp + tn) if fp + tn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"n": len(clips), "recall": recall, "false_alarm": false_alarm, "precision": precision, "f1": f1}


def in_test_split(name: str) -> bool:
    return int(hashlib.md5(name.encode()).hexdigest(), 16) % 10 < 3  # 30 %, same every run


GRID = {
    "carry_seconds": [2.0, 3.0, 4.0, 6.0],
    "pocket_frames": [2, 3, 5],
    "reach_margin": [0.3, 0.5, 0.8],
    "max_body_move": [0.35, 0.7, 99.0],
    "use_hand": [True, False],
}

_TRAIN: list[Clip] = []


def _init(train: list[Clip]) -> None:
    global _TRAIN
    _TRAIN = train


def _eval(params: tuple) -> tuple:
    carry, pocket, reach, move, use_hand = params
    cfg = RuleConfig(carry_seconds=carry, pocket_frames=pocket, reach_margin=reach, max_body_move=move)
    return params, score(_TRAIN, cfg, use_hand)


def fmt(s: dict) -> str:
    return (
        f"n={s['n']:4d}  recall {s['recall']:6.1%}  false alarm {s['false_alarm']:6.1%}  "
        f"precision {s['precision']:6.1%}  F1 {s['f1']:.3f}"
    )


def main(argv: list[str]) -> int:
    root = Path(argv[0] if argv else "../datasets")
    videos = load_video_cache(root / "cache")
    train = [c for c in videos if not in_test_split(c.name)]
    test = [c for c in videos if in_test_split(c.name)]
    rs = root / "pose" / "retails" / "RetailS"
    pose_sets = {
        "real store (RetailS/PoseLift test, 47)": load_pose_set(
            rs / "RetailS_test_realworld" / "pose" / "test",
            rs / "RetailS_test_realworld" / "gt" / "test_frame_mask",
            "realworld",
        ),
        "staged store (RetailS staged test)": load_pose_set(
            rs / "RetailS_test_staged" / "pose" / "test",
            rs / "RetailS_test_staged" / "gt" / "test_frame_mask",
            "staged",
        ),
    }
    print(f"video clips: {len(videos)} (train {len(train)}, test {len(test)})")
    for name, clips in pose_sets.items():
        print(f"{name}: {len(clips)} clips, {sum(c.label == 'theft' for c in clips)} with theft")

    current = RuleConfig()
    print("\n== current defaults")
    print("video test  ", fmt(score(test, current, True)))

    combos = list(itertools.product(*GRID.values()))
    with Pool(initializer=_init, initargs=(train,)) as pool:
        results = pool.map(_eval, combos)
    results.sort(key=lambda r: (r[1]["f1"], -r[1]["false_alarm"]), reverse=True)
    print(f"\n== top 5 of {len(combos)} combinations on the train split")
    for params, s in results[:5]:
        print(dict(zip(GRID, params, strict=True)), fmt(s))

    (carry, pocket, reach, move, use_hand), _ = results[0]
    best = replace(current, carry_seconds=carry, pocket_frames=pocket, reach_margin=reach, max_body_move=move)
    print("\n== best thresholds, held-out data")
    print("video test  ", fmt(score(test, best, use_hand)))
    for c in sorted({c.source for c in test}):
        print(f"  {c:16s}", fmt(score([x for x in test if x.source == c], best, use_hand)))
    for name, clips in pose_sets.items():
        print(f"{name}:\n  current     ", fmt_events(score_events(clips, current)))
        print("  best        ", fmt_events(score_events(clips, best)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
