"""AI service settings from ai/.env, checked once at startup so a bad config fails fast and clearly."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

from dokaneye_ai.rules import Box, RuleConfig

ROOT = Path(__file__).resolve().parents[1]  # the ai/ folder
# YOLO-World is text-prompted: these phrases found the demo basket at 0.86 (a plain "plastic basket" did not)
# "green shopping basket" was dropped: it matched green plastic shopping bags and turned a theft into "normal"
DEFAULT_PROMPTS = "shopping basket,red shopping basket,blue shopping basket,shopping cart"
DEFAULT_SHELF_PROMPTS = "supermarket shelf,store shelf with products,refrigerator,drinks fridge"


class ConfigError(RuntimeError):
    pass


@dataclass(frozen=True)
class Settings:
    camera_source: int | str
    camera_name: str
    shelf_name: str
    pose_model: str
    object_model: str
    device: str
    process_every_n: int
    hand_check: bool
    basket_detect: bool
    shelf_detect: bool
    scene_model: str
    basket_prompts: tuple[str, ...]
    shelf_prompts: tuple[str, ...]
    scene_every_n: int
    rule: RuleConfig
    ai_host: str
    ai_port: int
    backend_url: str  # empty = write events to local files only
    service_token: str
    data_dir: Path
    log_dir: Path


def _list(text: str) -> tuple[str, ...]:
    return tuple(s.strip() for s in text.split(",") if s.strip())


def _path(name: str, default: str) -> Path:
    p = Path(os.environ.get(name, default))
    return p if p.is_absolute() else ROOT / p


def _box(name: str) -> Box | None:
    text = os.environ.get(name, "").strip()
    return Box.parse(text) if text else None


def load_settings(env_file: Path | None = None) -> Settings:
    load_dotenv(env_file or ROOT / ".env")
    env = os.environ.get
    source = env("CAMERA_SOURCE", "0").strip()
    backend_url = env("BACKEND_URL", "").strip().rstrip("/")
    token = env("AI_SERVICE_TOKEN", "").strip()
    if backend_url and len(token) < 32:
        raise ConfigError("AI_SERVICE_TOKEN must be set (32+ chars) when BACKEND_URL is set")
    try:
        rule = RuleConfig(
            shelf=_box("SHELF_AREA"),
            basket=_box("BASKET_ZONE"),
            carry_seconds=float(env("CARRY_SECONDS", "4")),
            pocket_frames=int(env("POCKET_FRAMES", "5")),
        )
        port = int(env("AI_PORT", "8100"))
        every_n = int(env("PROCESS_EVERY_N", "1"))
        scene_every_n = max(1, int(env("SCENE_EVERY_N", "5")))
    except ValueError as exc:
        raise ConfigError(str(exc)) from exc
    basket_detect = env("BASKET_DETECT", "1") == "1"
    shelf_detect = env("SHELF_DETECT", "1") == "1"
    if rule.shelf is None and not shelf_detect:
        raise ConfigError("Set SHELF_AREA or SHELF_DETECT=1: without a shelf the rule can never fire")
    if every_n < 1 or rule.pocket_frames < 1 or rule.carry_seconds <= 0:
        raise ConfigError("PROCESS_EVERY_N and POCKET_FRAMES must be 1+, CARRY_SECONDS above 0")
    return Settings(
        camera_source=int(source) if source.isdigit() else source,
        camera_name=env("CAMERA_NAME", "Cam 1"),
        shelf_name=env("SHELF_NAME", "Shelf"),
        pose_model=env("POSE_MODEL", "yolo11n-pose.pt"),
        object_model=env("OBJECT_MODEL", "yolo11n.pt"),
        device=env("DEVICE", "auto"),
        process_every_n=every_n,
        hand_check=env("HAND_CHECK", "1") == "1",
        basket_detect=basket_detect,
        shelf_detect=shelf_detect,
        scene_model=env("SCENE_MODEL", "yolov8s-worldv2.pt"),
        basket_prompts=_list(env("BASKET_PROMPTS", DEFAULT_PROMPTS)),
        shelf_prompts=_list(env("SHELF_PROMPTS", DEFAULT_SHELF_PROMPTS)),
        scene_every_n=scene_every_n,
        rule=rule,
        ai_host=env("AI_HOST", "127.0.0.1"),
        ai_port=port,
        backend_url=backend_url,
        service_token=token,
        data_dir=_path("DATA_DIR", "data"),
        log_dir=_path("LOG_DIR", "logs"),
    )
