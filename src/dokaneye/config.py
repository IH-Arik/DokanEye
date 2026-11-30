"""Settings from .env, checked once at startup so a bad config fails fast and clearly."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

from dokaneye.rules import Box, RuleConfig

ROOT = Path(__file__).resolve().parents[2]


class ConfigError(RuntimeError):
    pass


@dataclass(frozen=True)
class Settings:
    app_host: str
    app_port: int
    secret_key: str
    owner_username: str
    owner_password: str
    mongo_uri: str
    camera_source: int | str
    camera_name: str
    shelf_name: str
    pose_model: str
    device: str
    process_every_n: int
    rule: RuleConfig
    snapshot_dir: Path
    log_dir: Path
    queue_file: Path


def _required(name: str, min_len: int = 1) -> str:
    value = os.environ.get(name, "").strip()
    if len(value) < min_len:
        raise ConfigError(f"{name} is missing or shorter than {min_len} characters in .env")
    return value


def _path(name: str, default: str) -> Path:
    p = Path(os.environ.get(name, default))
    return p if p.is_absolute() else ROOT / p


def load_settings(env_file: Path | None = None) -> Settings:
    load_dotenv(env_file or ROOT / ".env")
    source = os.environ.get("CAMERA_SOURCE", "0").strip()
    try:
        rule = RuleConfig(
            shelf=Box.parse(_required("SHELF_AREA")),
            basket=Box.parse(_required("BASKET_ZONE")),
        )
        port = int(os.environ.get("APP_PORT", "5000"))
        every_n = int(os.environ.get("PROCESS_EVERY_N", "1"))
    except ValueError as exc:
        raise ConfigError(str(exc)) from exc
    if every_n < 1:
        raise ConfigError("PROCESS_EVERY_N must be 1 or more")
    return Settings(
        app_host=os.environ.get("APP_HOST", "127.0.0.1"),
        app_port=port,
        secret_key=_required("SECRET_KEY", 32),
        owner_username=_required("OWNER_USERNAME"),
        owner_password=_required("OWNER_PASSWORD", 10),
        mongo_uri=_required("MONGO_URI"),
        camera_source=int(source) if source.isdigit() else source,
        camera_name=os.environ.get("CAMERA_NAME", "Cam 1"),
        shelf_name=os.environ.get("SHELF_NAME", "Shelf"),
        pose_model=os.environ.get("POSE_MODEL", "yolo11n-pose.pt"),
        device=os.environ.get("DEVICE", "auto"),
        process_every_n=every_n,
        rule=rule,
        snapshot_dir=_path("SNAPSHOT_DIR", "snapshots"),
        log_dir=_path("LOG_DIR", "logs"),
        queue_file=_path("QUEUE_FILE", "data/queue.jsonl"),
    )
