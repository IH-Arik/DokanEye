"""Backend settings from the environment (repo-root .env locally, compose env in Docker). Fails fast."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

REPO = Path(__file__).resolve().parents[2]


class ConfigError(RuntimeError):
    pass


@dataclass(frozen=True)
class Settings:
    secret_key: str
    owner_username: str
    owner_password: str
    mongo_uri: str
    ai_service_token: str
    ai_stream_url: str
    snapshot_dir: Path
    cookie_secure: bool
    session_minutes: int
    tz_offset_hours: float  # Bangladesh: +6, no daylight saving


def _required(name: str, min_len: int = 1) -> str:
    value = os.environ.get(name, "").strip()
    if len(value) < min_len:
        raise ConfigError(f"{name} is missing or shorter than {min_len} characters")
    return value


def load_settings() -> Settings:
    load_dotenv(REPO / ".env")
    snap = Path(os.environ.get("BACKEND_SNAPSHOT_DIR", "backend/data/snapshots"))
    try:
        minutes = int(os.environ.get("SESSION_MINUTES", "30"))
        float(os.environ.get("TZ_OFFSET_HOURS", "6"))
    except ValueError as exc:
        raise ConfigError("SESSION_MINUTES and TZ_OFFSET_HOURS must be numbers") from exc
    return Settings(
        secret_key=_required("SECRET_KEY", 32),
        owner_username=_required("OWNER_USERNAME"),
        owner_password=_required("OWNER_PASSWORD", 10),
        mongo_uri=_required("MONGO_URI"),
        ai_service_token=_required("AI_SERVICE_TOKEN", 32),
        ai_stream_url=os.environ.get("AI_STREAM_URL", "http://127.0.0.1:8100/stream"),
        snapshot_dir=snap if snap.is_absolute() else REPO / snap,
        cookie_secure=os.environ.get("COOKIE_SECURE", "0") == "1",
        session_minutes=minutes,
        tz_offset_hours=float(os.environ.get("TZ_OFFSET_HOURS", "6")),
    )
