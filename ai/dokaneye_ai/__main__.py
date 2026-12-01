"""Start the AI service: `python -m dokaneye_ai [--source PATH_OR_INDEX] [--no-server]`."""

from __future__ import annotations

import argparse
import logging
import os
import sys
from logging.handlers import RotatingFileHandler

from dokaneye_ai.config import ConfigError, Settings, load_settings


def setup_logging(settings: Settings) -> None:
    settings.log_dir.mkdir(parents=True, exist_ok=True)
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    handlers = [
        RotatingFileHandler(settings.log_dir / "ai.log", maxBytes=2_000_000, backupCount=5),
        logging.StreamHandler(),
    ]
    for h in handlers:
        h.setFormatter(fmt)
    logging.basicConfig(level=logging.INFO, handlers=handlers)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="dokaneye_ai")
    parser.add_argument("--source", help="camera index, stream URL or video file (overrides CAMERA_SOURCE)")
    parser.add_argument(
        "--no-server", action="store_true", help="do not start the local stream/status server"
    )
    args = parser.parse_args(argv)
    if args.source:
        os.environ["CAMERA_SOURCE"] = args.source
    try:
        settings = load_settings()
    except ConfigError as exc:
        print(f"Config error: {exc}\nCopy ai/.env.example to ai/.env and fill it in.", file=sys.stderr)
        return 2
    setup_logging(settings)
    log = logging.getLogger("dokaneye_ai")

    from dokaneye_ai.detector import Detector
    from dokaneye_ai.sink import Sink

    sink = Sink(settings.data_dir, settings.backend_url, settings.service_token)
    detector = Detector(settings, sink)
    detector.start()
    log.info("events -> %s", settings.backend_url or settings.data_dir / "events.jsonl")
    if args.no_server:
        detector.thread.join()
        return 0
    from dokaneye_ai.server import make_server

    server = make_server(detector, settings.ai_host, settings.ai_port, settings.service_token)
    log.info("stream on http://%s:%d/stream", settings.ai_host, settings.ai_port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        detector.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
