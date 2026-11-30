"""MongoDB storage for events and users, with a local queue when MongoDB is down."""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from bson import ObjectId
from bson.errors import InvalidId
from pymongo import DESCENDING, MongoClient
from pymongo.errors import PyMongoError
from werkzeug.security import check_password_hash, generate_password_hash

log = logging.getLogger(__name__)

STATUSES = ("new", "checking", "confirmed", "false_alarm")


def _to_id(event_id: str) -> ObjectId | None:
    try:
        return ObjectId(event_id)
    except (InvalidId, TypeError):
        return None


class Store:
    def __init__(self, uri: str, queue_file: Path, timeout_ms: int = 2000) -> None:
        self.client = MongoClient(uri, serverSelectionTimeoutMS=timeout_ms, tz_aware=True)
        self.db = self.client.get_default_database()
        self.queue_file = queue_file

    def setup(self) -> None:
        self.db.events.create_index([("ts", DESCENDING)])
        self.db.events.create_index("type")
        self.db.users.create_index("username", unique=True)

    def healthy(self) -> bool:
        try:
            self.client.admin.command("ping")
            return True
        except PyMongoError:
            return False

    # users
    def ensure_owner(self, username: str, password: str) -> None:
        """Create the owner on first run; keep the password in sync with .env."""
        self.db.users.update_one(
            {"username": username},
            {
                "$set": {"password_hash": generate_password_hash(password), "role": "owner"},
                "$setOnInsert": {"created_at": datetime.now(UTC)},
            },
            upsert=True,
        )

    def check_login(self, username: str, password: str) -> bool:
        user = self.db.users.find_one({"username": username})
        return bool(user) and check_password_hash(user["password_hash"], password)

    # events
    def new_event_id(self) -> ObjectId:
        return ObjectId()

    def add_event(self, event: dict[str, Any]) -> None:
        """Save one event; on failure append it to the local queue so nothing is lost."""
        try:
            self.db.events.insert_one(event)
        except PyMongoError as exc:
            log.error("MongoDB write failed, queued event %s: %s", event.get("_id"), exc)
            self.queue_file.parent.mkdir(parents=True, exist_ok=True)
            with self.queue_file.open("a", encoding="utf-8") as f:
                f.write(json.dumps(event, default=str) + "\n")

    def replay_queue(self) -> int:
        """Move queued events into MongoDB once it is reachable again."""
        if not self.queue_file.exists() or not self.healthy():
            return 0
        lines = self.queue_file.read_text(encoding="utf-8").splitlines()
        done = 0
        for line in lines:
            event = json.loads(line)
            event["_id"] = ObjectId(event["_id"])
            event["ts"] = datetime.fromisoformat(event["ts"])
            self.db.events.update_one({"_id": event["_id"]}, {"$setOnInsert": event}, upsert=True)
            done += 1
        self.queue_file.unlink()
        log.info("replayed %d queued events", done)
        return done

    def events(self, kind: str | None = None, limit: int = 200) -> list[dict[str, Any]]:
        query: dict[str, Any] = {}
        if kind in ("theft", "normal"):
            query["type"] = kind
        elif kind == "false_alarm":
            query["status"] = "false_alarm"
        return list(self.db.events.find(query).sort("ts", DESCENDING).limit(limit))

    def event(self, event_id: str) -> dict[str, Any] | None:
        oid = _to_id(event_id)
        return self.db.events.find_one({"_id": oid}) if oid else None

    def set_status(self, event_id: str, status: str, by: str) -> bool:
        oid = _to_id(event_id)
        if not oid or status not in STATUSES:
            return False
        res = self.db.events.update_one(
            {"_id": oid}, {"$set": {"status": status, "reviewed_by": by, "reviewed_at": datetime.now(UTC)}}
        )
        return res.matched_count == 1

    def counts_since(self, since: datetime) -> dict[str, int]:
        rows = self.db.events.aggregate(
            [
                {"$match": {"ts": {"$gte": since}}},
                {"$group": {"_id": {"type": "$type", "status": "$status"}, "n": {"$sum": 1}}},
            ]
        )
        out = {"normal": 0, "theft": 0, "false_alarm": 0}
        for r in rows:
            if r["_id"].get("status") == "false_alarm":
                out["false_alarm"] += r["n"]
            elif r["_id"].get("type") in out:
                out[r["_id"]["type"]] += r["n"]
        return out
