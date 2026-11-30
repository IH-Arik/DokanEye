"""Accuracy regression on recorded clips (pocket_*, basket_*, other_* in ../data/clips).

Skipped when there are no clips or no ultralytics (CI): clips show real people and stay out of the repo.
Run locally after changing thresholds: `pytest tests/test_clips.py -s`.
"""

from pathlib import Path

import pytest

CLIPS = Path(__file__).resolve().parents[2] / "data" / "clips"
MIN_SCORE = 5 / 6  # pass mark from docs/IMPLEMENTATION.md


def named_clips() -> list[Path]:
    if not CLIPS.exists():
        return []
    return [p for p in CLIPS.iterdir() if p.stem.split("_", 1)[0] in ("pocket", "basket", "other")]


@pytest.mark.skipif(not named_clips(), reason="no pocket_/basket_/other_ clips in data/clips")
def test_clip_accuracy():
    pytest.importorskip("ultralytics")
    from dokaneye_ai.evaluate import evaluate

    results = evaluate(CLIPS)
    for r in results:
        print(f"{r.name}: expected {r.expected}, got {r.got} ({r.confidence:.2f})")
    score = sum(r.ok for r in results) / len(results)
    assert score >= MIN_SCORE, f"only {score:.0%} of clips correct"
