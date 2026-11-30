"""Storage: MongoDB in production, an in-memory twin for tests. Events are plain dicts with a str `id`."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Protocol

from bson import ObjectId
from bson.errors import InvalidId
from pymongo import ASCENDING, DESCENDING, AsyncMongoClient
from pymongo.errors import PyMongoError

FILTERS = ("all", "theft", "normal", "false_alarm")


def filter_query(f: str) -> dict[str, Any]:
    if f in ("theft", "normal"):
        return {"type": f}
    if f == "false_alarm":
        return {"status": "false_alarm"}
    return {}


def matches(e: dict[str, Any], f: str) -> bool:
    return all(e.get(k) == v for k, v in filter_query(f).items())


class Repo(Protocol):
    async def setup(self) -> None: ...
    async def healthy(self) -> bool: ...
    async def get_user(self, username: str) -> dict | None: ...
    async def upsert_owner(self, username: str, password_hash: str) -> None: ...
    async def add_event(self, event: dict[str, Any]) -> str: ...
    async def list_events(self, f: str, limit: int) -> list[dict]: ...
    async def counts(self) -> dict[str, int]: ...
    async def get_event(self, event_id: str) -> dict | None: ...
    async def review(self, event_id: str, status: str, by: str) -> dict | None: ...
    async def today_counts(self, since: datetime) -> dict[str, int]: ...
    async def replace_demo(self, events: list[dict]) -> int: ...


def _oid(event_id: str) -> ObjectId | None:
    try:
        return ObjectId(event_id)
    except (InvalidId, TypeError):
        return None


def _out(doc: dict | None) -> dict | None:
    if doc is None:
        return None
    doc = dict(doc)
    doc["id"] = str(doc.pop("_id"))
    return doc


class MongoRepo:
    def __init__(self, uri: str, timeout_ms: int = 2000) -> None:
        self.client: AsyncMongoClient = AsyncMongoClient(
            uri, serverSelectionTimeoutMS=timeout_ms, tz_aware=True
        )
        self.db = self.client.get_default_database()

    async def setup(self) -> None:
        await self.db.events.create_index([("ts", DESCENDING)])
        await self.db.events.create_index([("type", ASCENDING)])
        await self.db.users.create_index("username", unique=True)

    async def healthy(self) -> bool:
        try:
            await self.client.admin.command("ping")
            return True
        except PyMongoError:
            return False

    async def get_user(self, username: str) -> dict | None:
        return await self.db.users.find_one({"username": username})

    async def upsert_owner(self, username: str, password_hash: str) -> None:
        await self.db.users.update_one(
            {"username": username},
            {
                "$set": {"password_hash": password_hash, "role": "owner"},
                "$setOnInsert": {"created_at": datetime.now(UTC)},
            },
            upsert=True,
        )

    async def add_event(self, event: dict[str, Any]) -> str:
        doc = {k: v for k, v in event.items() if k != "id"}
        doc["_id"] = _oid(event["id"]) if event.get("id") else ObjectId()
        await self.db.events.insert_one(doc)
        return str(doc["_id"])

    async def list_events(self, f: str, limit: int) -> list[dict]:
        cursor = self.db.events.find(filter_query(f)).sort("ts", DESCENDING).limit(limit)
        return [_out(d) async for d in cursor]

    async def counts(self) -> dict[str, int]:
        return {f: await self.db.events.count_documents(filter_query(f)) for f in FILTERS}

    async def get_event(self, event_id: str) -> dict | None:
        oid = _oid(event_id)
        return _out(await self.db.events.find_one({"_id": oid})) if oid else None

    async def review(self, event_id: str, status: str, by: str) -> dict | None:
        oid = _oid(event_id)
        if not oid:
            return None
        doc = await self.db.events.find_one_and_update(
            {"_id": oid},
            {"$set": {"status": status, "reviewed_by": by, "reviewed_at": datetime.now(UTC)}},
            return_document=True,
        )
        return _out(doc)

    async def today_counts(self, since: datetime) -> dict[str, int]:
        q = {"ts": {"$gte": since}}
        return {
            "normal": await self.db.events.count_documents({**q, "type": "normal"}),
            "theft": await self.db.events.count_documents(
                {**q, "type": "theft", "status": {"$ne": "false_alarm"}}
            ),
            "false_alarm": await self.db.events.count_documents({**q, "status": "false_alarm"}),
        }

    async def replace_demo(self, events: list[dict]) -> int:
        await self.db.events.delete_many({"demo": True})
        for e in events:
            await self.add_event({**e, "demo": True})
        return len(events)


class MemoryRepo:
    """Same behaviour as MongoRepo, kept in a list. Used by the tests."""

    def __init__(self) -> None:
        self.users: dict[str, dict] = {}
        self.events: list[dict] = []
        self.up = True

    async def setup(self) -> None:
        pass

    async def healthy(self) -> bool:
        return self.up

    async def get_user(self, username: str) -> dict | None:
        return self.users.get(username)

    async def upsert_owner(self, username: str, password_hash: str) -> None:
        self.users[username] = {"username": username, "password_hash": password_hash, "role": "owner"}

    async def add_event(self, event: dict[str, Any]) -> str:
        e = {**event, "id": event.get("id") or str(ObjectId())}
        self.events.append(e)
        return e["id"]

    def _sorted(self) -> list[dict]:
        return sorted(self.events, key=lambda e: e["ts"], reverse=True)

    async def list_events(self, f: str, limit: int) -> list[dict]:
        return [dict(e) for e in self._sorted() if matches(e, f)][:limit]

    async def counts(self) -> dict[str, int]:
        return {f: sum(matches(e, f) for e in self.events) for f in FILTERS}

    async def get_event(self, event_id: str) -> dict | None:
        return next((dict(e) for e in self.events if e["id"] == event_id), None)

    async def review(self, event_id: str, status: str, by: str) -> dict | None:
        for e in self.events:
            if e["id"] == event_id:
                e.update(status=status, reviewed_by=by, reviewed_at=datetime.now(UTC))
                return dict(e)
        return None

    async def today_counts(self, since: datetime) -> dict[str, int]:
        t = [e for e in self.events if e["ts"] >= since]
        return {
            "normal": sum(e["type"] == "normal" for e in t),
            "theft": sum(e["type"] == "theft" and e["status"] != "false_alarm" for e in t),
            "false_alarm": sum(e["status"] == "false_alarm" for e in t),
        }

    async def replace_demo(self, events: list[dict]) -> int:
        self.events = [e for e in self.events if not e.get("demo")]
        for e in events:
            await self.add_event({**e, "demo": True})
        return len(events)
