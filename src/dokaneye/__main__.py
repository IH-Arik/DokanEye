"""Start DokanEye: `python -m dokaneye` (add `--no-detector` to run only the web app)."""

from __future__ import annotations

import logging
import sys
from logging.handlers import RotatingFileHandler

from dokaneye.config import ConfigError, Settings, load_settings


def setup_logging(settings: Settings) -> None:
    settings.log_dir.mkdir(parents=True, exist_ok=True)
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    file_handler = RotatingFileHandler(settings.log_dir / "dokaneye.log", maxBytes=2_000_000, backupCount=5)
    console = logging.StreamHandler()
    for h in (file_handler, console):
        h.setFormatter(fmt)
    logging.basicConfig(level=logging.INFO, handlers=[file_handler, console])


def main(argv: list[str]) -> int:
    try:
        settings = load_settings()
    except ConfigError as exc:
        print(f"Config error: {exc}\nCopy .env.example to .env and fill it in.", file=sys.stderr)
        return 2
    setup_logging(settings)
    log = logging.getLogger("dokaneye")

    from waitress import serve

    from dokaneye.store import Store
    from dokaneye.web.app import create_app

    store = Store(settings.mongo_uri, settings.queue_file)
    if not store.healthy():
        log.error("MongoDB is not reachable at the configured MONGO_URI. Run: docker compose up -d")
        return 3
    store.setup()
    store.ensure_owner(settings.owner_username, settings.owner_password)

    detector = None
    if "--no-detector" not in argv:
        from dokaneye.detector import Detector

        detector = Detector(settings, store)
        detector.start()

    app = create_app(settings, store, detector)
    log.info("DokanEye on http://%s:%d", settings.app_host, settings.app_port)
    serve(app, host=settings.app_host, port=settings.app_port, threads=8)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
