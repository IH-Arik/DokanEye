"""Load 20 realistic demo events so the event log looks alive.

Usage: python scripts/seed_demo.py        (replaces earlier demo events, keeps real ones)
"""

from __future__ import annotations

import shutil
import sys
from datetime import datetime, timedelta

from dokaneye.config import ROOT, ConfigError, load_settings
from dokaneye.rules import confidence_level
from dokaneye.store import Store

DEMO_IMAGE = "data/demo/demo-snapshot.jpg"

# minutes ago, type, status, confidence, wrist, camera, shelf, product note
EVENTS = [
    (12, "theft", "new", 0.87, "right", "Cam 1", "Shelf B", "water bottle"),
    (19, "normal", "ok", 0.94, "right", "Cam 1", "Shelf B", "water bottle"),
    (47, "normal", "ok", 0.91, "left", "Cam 1", "Shelf B", "toothpaste"),
    (63, "theft", "checking", 0.71, "left", "Cam 1", "Shelf B", "soap bar"),
    (88, "normal", "ok", 0.89, "right", "Cam 1", "Shelf B", "shampoo sachet"),
    (124, "theft", "confirmed", 0.81, "right", "Cam 1", "Shelf B", "chips packet"),
    (151, "normal", "ok", 0.93, "right", "Cam 1", "Shelf B", "noodles"),
    (176, "theft", "false_alarm", 0.48, "right", "Cam 1", "Shelf B", "hand in pocket, no item"),
    (203, "normal", "ok", 0.88, "left", "Cam 1", "Shelf B", "biscuits"),
    (245, "normal", "ok", 0.96, "right", "Cam 1", "Shelf B", "juice"),
    (290, "theft", "confirmed", 0.84, "right", "Cam 1", "Shelf B", "chocolate"),
    (331, "normal", "ok", 0.90, "right", "Cam 1", "Shelf B", "milk powder"),
    (372, "normal", "ok", 0.55, "left", "Cam 1", "Shelf B", "dim light"),
    (418, "theft", "false_alarm", 0.52, "left", "Cam 1", "Shelf B", "took out a phone"),
    (466, "normal", "ok", 0.92, "right", "Cam 1", "Shelf B", "soft drink"),
    (1380, "normal", "ok", 0.90, "right", "Cam 1", "Shelf B", "rice pack"),
    (1425, "theft", "confirmed", 0.79, "left", "Cam 1", "Shelf B", "battery pack"),
    (1470, "normal", "ok", 0.87, "right", "Cam 1", "Shelf B", "detergent"),
    (1512, "theft", "new", 0.66, "right", "Cam 1", "Shelf B", "lipstick"),
    (1560, "normal", "ok", 0.93, "left", "Cam 1", "Shelf B", "tea pack"),
]


def main() -> int:
    try:
        settings = load_settings()
    except ConfigError as exc:
        print(f"Config error: {exc}", file=sys.stderr)
        return 2
    store = Store(settings.mongo_uri, settings.queue_file)
    if not store.healthy():
        print("MongoDB is not reachable. Run: docker compose up -d", file=sys.stderr)
        return 3
    store.setup()
    removed = store.db.events.delete_many({"demo": True}).deleted_count
    settings.snapshot_dir.mkdir(parents=True, exist_ok=True)
    now = datetime.now().astimezone()
    docs = []
    for minutes, kind, status, conf, wrist, cam, shelf, note in EVENTS:
        event_id = store.new_event_id()
        snapshot = None
        if kind == "theft":
            snapshot = f"{event_id}.jpg"
            shutil.copyfile(ROOT / DEMO_IMAGE, settings.snapshot_dir / snapshot)
        docs.append(
            {
                "_id": event_id,
                "ts": now - timedelta(minutes=minutes),
                "camera": cam,
                "shelf": shelf,
                "type": kind,
                "status": status,
                "confidence": conf,
                "level": confidence_level(conf),
                "wrist": wrist,
                "where": "near hip (pocket)" if kind == "theft" else "basket zone",
                "note": note,
                "snapshot": snapshot,
                "reviewed_by": "owner" if status in ("confirmed", "false_alarm", "checking") else None,
                "demo": True,
            }
        )
    store.db.events.insert_many(docs)
    print(f"Removed {removed} old demo events, added {len(docs)}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
