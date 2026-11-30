# DokanEye v0.1 — Implementation plan (1 December)

Build target: the v0.1 rows of `REQUIREMENTS.md`, shown live on Demo Day.
Rule from `CLAUDE.md`: this plan is approved before any code is written.

## 1. What "done" means

1. `docker compose up -d` starts MongoDB; `python -m dokaneye` starts the app on `localhost:5000`.
2. Login is required; wrong password is refused; snapshots need login.
3. Bottle from the shelf into the basket zone → **NORMAL** within 2 s, logged.
4. Bottle from the shelf into a trouser pocket → **THEFT** within 2 s, snapshot saved, logged.
5. Event log shows 20 demo events + live ones; filter and "mark false alarm" work.
6. `ruff check .`, `ruff format --check .` and `pytest` pass; repo safety check passes.
7. Detection check (section 6) passes: at least 5 of 6 recorded test clips decided correctly, at least 5 FPS on this laptop's CPU.

## 2. Architecture

One Python process, two threads:

```
Camera thread ─► frame ─► YOLO-pose ─► keypoints ─► theft rule (pure) ─► decision
                                                                         │
                         MongoDB (events, users) ◄── save event + snapshot ◄┘
Flask (main thread) ─► /video_feed (MJPEG with overlay) · /api/status · pages
```

- Camera source from `.env` (`CAMERA_SOURCE=0` webcam, or a video file path for testing).
- The detector keeps only the latest frame; the web page never blocks detection.

## 3. Code layout

```
src/dokaneye/
  __main__.py      start detector thread + Flask
  config.py        read .env (port, camera, Mongo URI, zones, thresholds)
  camera.py        open source, read frames, reconnect on failure
  pose.py          YOLO-pose wrapper → wrists, hips, shoulders (+ confidence) per person
  rules.py         theft rule state machine — pure, no I/O
  detector.py      loop: frame → pose → rule → overlay → event
  store.py         MongoDB: events, users (one small class)
  web/app.py       Flask routes, login, CSRF, rate limit
  web/templates/   login, live, events, event detail (from the Claude Design screens)
  web/static/      css
scripts/seed_demo.py   20 demo events + an owner account (password from env)
tests/                 rules, store fake, web auth
docker-compose.yml     MongoDB only
```

## 4. The theft rule (pose only)

Keypoints are COCO-17 from YOLO-pose: shoulders 5/6, wrists 9/10, hips 11/12.

Per person, per wrist, a small state machine:

| State | Enter when | Leave to |
|---|---|---|
| IDLE | start | REACHED when the wrist is inside the **shelf area** |
| REACHED | wrist was on the shelf | BASKET if the wrist enters the **basket zone** within `T_CARRY` (4 s) · POCKET_WAIT if the wrist enters the **pocket area** within `T_CARRY` · IDLE after `T_CARRY` |
| POCKET_WAIT | wrist in pocket area | THEFT if it stays `N_POCKET` frames (5) · REACHED if it leaves early |
| BASKET → NORMAL event, THEFT → THEFT event, then a `COOLDOWN` (10 s) for that person |

- **Shelf area** and **basket zone**: fixed rectangles in `.env` (fractions of the frame), drawn on the live view.
- **Pocket area**: a box around each hip keypoint, size scaled by shoulder width, so it moves with the person.
- Keypoints with confidence < 0.4 are ignored; a missing wrist does not reset the state for up to 5 frames.
- **Confidence** of an event = mean keypoint confidence over the decisive frames × how clearly the wrist was inside the area; shown as low (<0.5) / medium (<0.75) / high + the score.
- All thresholds live in `config.py` so they can be tuned without code changes.

`rules.py` takes `(timestamp, keypoints)` and returns zero or more decisions. No OpenCV, no Mongo, so it is unit-tested with hand-made keypoint sequences.

## 5. Data (MongoDB `dokaneye` database)

```
users   { _id, username, password_hash, role: "owner", created_at }
events  { _id, ts, camera: "Cam 1", shelf: "Shelf B", type: "theft"|"normal",
          status: "new"|"checking"|"confirmed"|"false_alarm",
          confidence, level, wrist: "left"|"right", snapshot: "snapshots/<id>.jpg",
          reviewed_by, reviewed_at, demo: bool }
```

Indexes: `events.ts` (desc), `events.type`, `users.username` (unique).

## 6. Detection check — "does the AI really work?"

Done first, before any web work, so the risk shows up early.

1. **Spike (≈45 min):** run YOLO-pose on the shop image and on the webcam; confirm wrists and hips are found; print FPS on CPU with `yolov8n-pose` / `yolo11n-pose`.
2. **Test clips:** record 6 short webcam clips (≈5 s each): 3 × shelf → basket, 3 × shelf → pocket (left and right hand, standing side-on and three-quarter).
3. **Offline run:** `python -m dokaneye.evaluate data/clips/` prints the decision per clip and a score.
4. **Pass:** ≥ 5/6 correct and ≥ 5 FPS. If not: tune thresholds, then camera angle; record the result in `DEVLOG.md` either way.

Clips stay out of Git (they show a person); only the score table goes in `docs/`.

## 7. Web (from the Claude Design screens, v0.1 page)

| Route | What |
|---|---|
| `GET/POST /login`, `POST /logout` | Owner login, hashed password, 5 tries then 5-minute lock |
| `GET /` | Live monitor: MJPEG feed with overlay, alert banner, today's counts, recent alerts |
| `GET /video_feed` | MJPEG stream (login required) |
| `GET /api/status` | Latest decision for the banner (polled every second) |
| `GET /events` | Event log with filter |
| `GET /events/<id>` | Event detail with snapshot |
| `POST /events/<id>/review` | Confirmed theft / false alarm (CSRF token) |
| `GET /snapshots/<name>` | Snapshot file, login required, name validated |

Security: `SECRET_KEY` and the owner password from `.env`; session cookie `HttpOnly` and `SameSite=Lax`; CSRF token on every POST; snapshot names matched against `^[a-f0-9]{24}\.jpg$`.

## 8. Dependencies (need approval)

`ultralytics` (pulls in torch, CPU build), `opencv-python`, `flask`, `pymongo`, `python-dotenv`; dev: `pytest`, `ruff`. Pinned in `requirements.txt` / `requirements-dev.txt`.

## 9. Order of work today (≈ 6.5 h)

| # | Step | Time | Done when |
|---|---|---|---|
| 1 | Setup: venv, deps, Docker MongoDB, `.env` | 20 min | `pytest` runs, Mongo answers |
| 2 | Detection spike (section 6.1) | 45 min | keypoints + FPS printed |
| 3 | `rules.py` + tests | 60 min | state machine tests pass |
| 4 | Detector loop, overlay, snapshot, store | 60 min | THEFT/NORMAL saved from webcam |
| 5 | Test clips + evaluate (6.2–6.4) | 40 min | score table in `docs/` |
| 6 | Web: login, live, events, detail | 90 min | acceptance 1–5 pass |
| 7 | Demo data (20 events) | 20 min | log looks alive |
| 8 | Lint, AI review, fix top issues | 30 min | ruff + pytest + safety pass |
| 9 | README, DEPLOY.md, DEVLOG, FEEDBACK | 40 min | docs complete |
| 10 | Demo Day slides + rehearsal | 45 min | 7-minute run-through |

Each step ends with a small commit. Roadblocks go into `DEVLOG.md` as they happen.

## 10. Not today

Multi-camera, RTSP/DVR, phone app, push/email/SMS, hand-holding check, action model, EC2/S3 deployment (described in `PLAN.md` and `DEPLOY.md` only).

## 11. Production readiness (added after review)

| Area | What v0.1 does |
|---|---|
| Server | `waitress` WSGI server, not the Flask dev server |
| Config | `.env` validated at startup; missing `SECRET_KEY` / owner password / Mongo URI stops the app with a clear message; no defaults for secrets |
| Reliability | Camera reconnect with backoff; detector thread watchdog restarts the loop; if MongoDB is down, events go to `data/queue.jsonl` and are replayed when it is back |
| Security | MongoDB with a user and password, bound to `127.0.0.1` only; security headers (CSP, `X-Frame-Options: DENY`, `X-Content-Type-Options`); 30-minute session timeout |
| Observability | Rotating log file `logs/dokaneye.log`; `GET /healthz` (camera, MongoDB, FPS, age of last frame); "camera offline" banner in the UI |
| Accuracy | Clip regression test: recorded clips with expected decisions run in `pytest` (skipped in CI when clips are absent) |
| CI | GitHub Actions runs the safety check, `ruff check`, `ruff format --check` and `pytest` |
| Performance | Process every Nth frame (configurable), warm the model up at start, GPU if available else CPU, frame queue of size 1 |
| Release | Pinned `requirements.txt`, `CHANGELOG.md`, git tag `v0.1.0` |
| Deploy | `DEPLOY.md`: run commands, env vars, ports, MongoDB, auto-start (NSSM on Windows, systemd on Linux), EC2 plan |

Later (v1): app Docker image, snapshot retention job, service install script, metrics dashboard, face blur.
