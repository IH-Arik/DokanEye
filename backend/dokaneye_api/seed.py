"""Load 20 realistic demo events: `python -m dokaneye_api.seed` (keeps real events, replaces demo ones)."""

from __future__ import annotations

import asyncio
import shutil
import sys
from datetime import UTC, datetime, timedelta

from bson import ObjectId

from dokaneye_api.config import REPO, ConfigError, load_settings
from dokaneye_api.repo import MongoRepo

DEMO_IMAGE = REPO / "data" / "demo" / "demo-snapshot.jpg"

# minutes ago, type, status, confidence, wrist, product note
EVENTS = [
    (12, "theft", "new", 0.87, "right", "Water bottle"),
    (19, "normal", "ok", 0.94, "right", "Water bottle"),
    (47, "normal", "ok", 0.91, "left", "Toothpaste"),
    (63, "theft", "checking", 0.71, "left", "Soap bar"),
    (88, "normal", "ok", 0.89, "right", "Shampoo sachet"),
    (124, "theft", "confirmed", 0.81, "right", "Chips packet"),
    (151, "normal", "ok", 0.93, "right", "Noodles"),
    (176, "theft", "false_alarm", 0.48, "right", "Hand in pocket, no item"),
    (203, "normal", "ok", 0.88, "left", "Biscuits"),
    (245, "normal", "ok", 0.96, "right", "Juice"),
    (290, "theft", "confirmed", 0.84, "right", "Chocolate"),
    (331, "normal", "ok", 0.90, "right", "Milk powder"),
    (372, "normal", "ok", 0.55, "left", "Dim light"),
    (418, "theft", "false_alarm", 0.52, "left", "Took out a phone"),
    (466, "normal", "ok", 0.92, "right", "Soft drink"),
    (1380, "normal", "ok", 0.90, "right", "Rice pack"),
    (1425, "theft", "confirmed", 0.79, "left", "Battery pack"),
    (1470, "normal", "ok", 0.87, "right", "Detergent"),
    (1512, "theft", "new", 0.66, "right", "Lipstick"),
    (1560, "normal", "ok", 0.93, "left", "Tea pack"),
]


def level(c: float) -> str:
    return "low" if c < 0.5 else "medium" if c < 0.75 else "high"


def demo_events(snapshot_dir, now: datetime | None = None) -> list[dict]:
    """Build the demo events and copy the demo snapshot for each theft."""
    now = now or datetime.now(UTC)
    snapshot_dir.mkdir(parents=True, exist_ok=True)
    out = []
    for minutes, kind, status, conf, wrist, note in EVENTS:
        event_id = str(ObjectId())
        snapshot = None
        if kind == "theft" and DEMO_IMAGE.exists():
            snapshot = f"{event_id}.jpg"
            shutil.copyfile(DEMO_IMAGE, snapshot_dir / snapshot)
        reviewed = status in ("checking", "confirmed", "false_alarm")
        out.append(
            {
                "id": event_id,
                "ts": now - timedelta(minutes=minutes),
                "camera": "Cam 1",
                "shelf": "Shelf B",
                "type": kind,
                "status": status,
                "confidence": conf,
                "level": level(conf),
                "wrist": wrist,
                "where": "near hip (pocket)" if kind == "theft" else "basket zone",
                "note": note,
                "snapshot": snapshot,
                "reviewed_by": "owner" if reviewed else None,
                "reviewed_at": now if reviewed else None,
            }
        )
    return out


async def main() -> int:
    try:
        settings = load_settings()
    except ConfigError as exc:
        print(f"Config error: {exc}", file=sys.stderr)
        return 2
    repo = MongoRepo(settings.mongo_uri)
    if not await repo.healthy():
        print("MongoDB is not reachable. Run: docker compose up -d mongo", file=sys.stderr)
        return 3
    await repo.setup()
    n = await repo.replace_demo(demo_events(settings.snapshot_dir))
    print(f"Loaded {n} demo events.")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
