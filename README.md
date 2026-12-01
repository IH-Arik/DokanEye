# DokanEye — the shop's extra eye

DokanEye watches a shop camera and alerts the owner the moment a customer's hand goes from the shelf into a **pocket** instead of the **basket** — with a snapshot to check.

It follows the **hand**, not the product, so it works for any item on the shelf without training a model for each one.

> Built for the RSL Spark2Ship challenge (30 Nov – 1 Dec 2026). Plan: [PLAN.md](PLAN.md) · Requirements: [REQUIREMENTS.md](REQUIREMENTS.md) · Build plan: [docs/IMPLEMENTATION.md](docs/IMPLEMENTATION.md)

![Live monitor](docs/screenshots/web-live-monitor.jpg)

## Who it is for

Owners of small and mid-size shops in Bangladesh — super shops, pharmacies, cosmetics and mobile-accessory shops — who already have a camera but nobody watching it all day.

## How it works

```
Camera ─► YOLO-pose (wrists, hips) ─► theft rule ─► alert + snapshot ─► MongoDB ─► web page
```

1. The owner marks a **shelf area** and a **basket zone** on the camera view.
2. When a wrist reaches the shelf and then, within 4 seconds:
   - enters the basket zone → **NORMAL**
   - stays in the **pocket area** next to the hip for 5 frames → **THEFT** alert with a snapshot
3. A hand in a pocket without first touching the shelf (phone, wallet) is ignored.
4. An alert means **"please check"** — DokanEye never labels anyone a thief.

Live video never leaves the shop computer.

## Live demo

- Web app: https://dokan-eye.vercel.app (owner login in the submission email)
- Live AI testing needs the AI running on the developer's laptop: ask the developer to start it.
- Backend health: https://dokaneye-api.onrender.com/api/healthz
- The AI runs on the shop PC (here: the developer's laptop) and reaches the cloud backend through a Cloudflare
  tunnel, so live video stays local. How it is deployed: [DEPLOY.md](DEPLOY.md#cloud-demo-what-is-deployed-now).

## Repo layout

| Folder | What | Status |
|---|---|---|
| `ai/` | Python service: camera → YOLO-pose → theft rule → events, MJPEG stream on `127.0.0.1:8100` | ✅ |
| `backend/` | FastAPI: login, events API, WebSocket, stream proxy, MongoDB ([docs/API.md](docs/API.md)) | ✅ |
| `frontend/` | Vue 3 + TypeScript web app (connects to backend, or mock mode via `VITE_API_MODE=mock`) | ✅ |

## Run the AI service

Needs Python 3.11+ and a camera (webcam index, stream URL or video file).

```bash
python -m venv .venv && .venv/Scripts/activate      # Linux/macOS: source .venv/bin/activate
pip install -r ai/requirements.txt && pip install -e ai
cp ai/.env.example ai/.env        # works as is: shelves and baskets are detected automatically
cd ai
python -m dokaneye_ai --source path/to/video.mp4    # or omit --source to use CAMERA_SOURCE
```

- Live view with the overlay: http://127.0.0.1:8100/stream · status: `/status` · health: `/healthz`
- Without a backend (`BACKEND_URL` empty) events go to `ai/data/events.jsonl` and snapshots to `ai/data/snapshots/`.

## Run everything with Docker

```bash
cp .env.example .env              # fill in the secrets
docker compose --profile prod up -d --build     # MongoDB + backend + web on http://127.0.0.1:8080
cd ai && python -m dokaneye_ai    # AI on the host (camera, GPU); BACKEND_URL=http://127.0.0.1:8000 in ai/.env
```

## Run the frontend (demo data)

```bash
cd frontend && npm install && npm run dev     # http://127.0.0.1:5173 — demo login: owner / demo-password
```

Full deployment notes (env vars, ports, auto-start, cloud plan): [DEPLOY.md](DEPLOY.md).

### Camera source

| `CAMERA_SOURCE` | Use |
|---|---|
| `0` | First USB webcam |
| `http://<phone-ip>:8080/video` | Android phone with an IP-camera app on the same Wi-Fi |
| `data/clips/pocket_1.mp4` | A recorded clip (loops) |

Shelves and shopping baskets are found automatically (YOLO-World), so no zones are needed. `SHELF_AREA` / `BASKET_ZONE` in `ai/.env` (fractions of the frame, `x1,y1,x2,y2`) are optional extras for a fixed camera.

## Check the detection

Record short clips named by what happens — `pocket_*.mp4`, `basket_*.mp4`, `other_*.mp4` — into `data/clips/`, then:

```bash
cd ai && python -m dokaneye_ai.evaluate ../data/clips     # or: pytest tests/test_clips.py -s
```

It prints each clip's expected and detected result, confidence and FPS; the pytest version fails below 5/6 correct. Results: [docs/detection-results.md](docs/detection-results.md).

## Develop

```bash
pip install -r requirements-dev.txt
git config core.hooksPath scripts/hooks   # safety check before every commit and push
ruff check . && ruff format --check .
pytest                                   # repo scripts
cd ai && pytest                          # AI service
cd backend && pytest                     # FastAPI backend
cd frontend && npm test && npm run build # frontend tests + type-check + build
```

| Path | What |
|---|---|
| `ai/dokaneye_ai/rules.py` | Layers 1–2: theft rule state machine (shelf → pocket / basket, stand-still check) |
| `ai/dokaneye_ai/hand_check.py` | Layer 3: phone in hand vetoes, empty hand lowers confidence |
| `ai/dokaneye_ai/pose.py` | YOLO-pose (wrists, hips) and wrist-crop object detector |
| `ai/dokaneye_ai/detector.py` | Camera → pose → rule → hand check → events + overlay, with a watchdog |
| `ai/dokaneye_ai/sink.py` | Events to local files or the backend; queue when the backend is down |
| `ai/dokaneye_ai/server.py` | `/stream`, `/status`, `/healthz` on 127.0.0.1:8100 |
| `frontend/src/` | Vue views, API client (`api/http.ts`) and mock (`api/mock.ts`) |
| `scripts/check_repo_safety.py` | Blocks auto-run editor tasks, hidden code and committed secrets |

## Design

All screens (web, mobile, alert flow) were designed first in Claude Design: [DokanEye UI](https://claude.ai/artifact/NbbmjPXS2Ww2rYzxxgmdo2).

| Web — counter screen | Phone — Bangla alert (v1 design) |
|---|---|
| ![Web](docs/screenshots/web-live-monitor.jpg) | ![Phone](docs/screenshots/mobile-theft-alert.png) |

## Built with AI

Claude Code planned, wrote, reviewed and tested the code under the rules in [CLAUDE.md](CLAUDE.md); every plan was approved and every change read before commit. Claude Design produced the UI. Prompts used are in [prompts/](prompts/). The development story, including roadblocks, is in [DEVLOG.md](DEVLOG.md).

## Limits (v0.1)

One camera, one person at a time, fixed shelf and basket areas. A hand that rests by the hip right after touching the shelf can raise a false alarm; v1 adds a "was something in the hand" check and a second-opinion action model. See [REQUIREMENTS.md](REQUIREMENTS.md) for the roadmap.
