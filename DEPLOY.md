# Deploy DokanEye

v0.1 runs on one computer in the shop. Three parts:

| Part | Folder | Runs | Port |
|---|---|---|---|
| AI service (camera → pose → rule → events, live MJPEG) | `ai/` | on the host (needs the camera, GPU optional) | `127.0.0.1:8100` |
| Backend API (login, events, live WebSocket, stream proxy) | `backend/` | Docker (`prod` profile) or from source | `127.0.0.1:8000` |
| Web app (Vue, served by Nginx, proxies `/api`) | `frontend/` | Docker (`prod` profile) or `npm run dev` | `WEB_PORT` (8080) |
| MongoDB 7.0 | — | Docker | `127.0.0.1:27017` |

```
camera ─► ai (host) ──POST /api/internal/* (Bearer token)──► backend ─► MongoDB
                    ◄──────────── GET /stream ─────────────┘    │
browser ─► Nginx (web) ─► /api, /api/ws (WebSocket), /api/stream ┘
```

## Requirements

| Item | Minimum |
|---|---|
| OS | Windows 10/11 or Ubuntu 22.04+ |
| CPU / RAM | 4-core x86-64, 8 GB RAM (about 9 FPS for the full pipeline on CPU at 1280×720) |
| GPU | Optional NVIDIA (about 20 FPS full pipeline on an RTX 2060 SUPER) |
| Software | Python 3.11+, Docker with Compose; Node 22 only for frontend development |
| Camera | USB webcam, IP camera / phone stream URL, or a video file |

## Production run (Docker for backend + web, AI on the host)

```bash
git clone https://github.com/IH-Arik/DokanEye.git && cd DokanEye
git config core.hooksPath scripts/hooks
cp .env.example .env            # fill in SECRET_KEY, OWNER_PASSWORD, MONGO_PASSWORD, AI_SERVICE_TOKEN
cp ai/.env.example ai/.env      # CAMERA_SOURCE, BACKEND_URL=http://127.0.0.1:8000, same AI_SERVICE_TOKEN
docker compose --profile prod up -d --build

python -m venv .venv
.venv/Scripts/activate          # Linux: source .venv/bin/activate
# NVIDIA GPU only:
pip install torch==2.6.0 torchvision==0.21.0 --index-url https://download.pytorch.org/whl/cu124
pip install -r ai/requirements.txt && pip install -e ai
cd ai && python -m dokaneye_ai
```

Open `http://<shop-pc>:8080` and sign in as the owner. Model weights download on first start (pose 6 MB, objects 6 MB, YOLO-World 25 MB).

Random secrets: `python -c "import secrets; print(secrets.token_urlsafe(48))"`.

**Linux note:** the backend container reaches the AI stream at `host.docker.internal:8100`. On Docker Desktop this reaches the host's `127.0.0.1`. On Linux, set `AI_HOST=172.17.0.1` in `ai/.env` (the Docker bridge, not the public network) or set `AI_STREAM_URL_DOCKER` in `.env`.

## Cloud demo (free tiers): Vercel + Render + Hugging Face + MongoDB Atlas

For a public demo without the shop PC. The AI has no camera here: play a video from the Live page.

| Part | Host | Config |
|---|---|---|
| Web app | Vercel | `frontend/vercel.json` (`/api` rewritten to the backend, so cookies stay same-origin) |
| Backend | Render free, Docker | `render.yaml` (Blueprint) |
| Database | MongoDB Atlas free M0 | `MONGO_URI` |
| AI service | Hugging Face Docker Space (2 vCPU, 16 GB) | `ai/Dockerfile`, `ai/README.md` header |

Measured: the AI needs about 0.6 GB RAM for pose only and 1.8 GB for the full pipeline, so it does not fit
Render's free 512 MB. On 2 CPUs it runs at about 6–7 FPS and caught the theft in the test video.

1. **Token:** `python -c "import secrets; print(secrets.token_urlsafe(48))"` → the same `AI_SERVICE_TOKEN` for Render and the Space.
2. **Atlas:** create a free M0 cluster and a database user; Network Access → allow `0.0.0.0/0` (Render free has no
   fixed IP); copy the `mongodb+srv://…` URI and put `/dokaneye` before the `?`.
3. **Render:** New → Blueprint → this repo. Fill `OWNER_PASSWORD`, `MONGO_URI`, `AI_SERVICE_TOKEN` and `AI_STREAM_URL`
   (`https://<hf-user>-dokaneye-ai.hf.space/stream`, known after step 4). Check `https://<service>.onrender.com/api/healthz`.
4. **Hugging Face:** New Space `dokaneye-ai`, SDK **Docker**, public. Settings → Secrets: `BACKEND_URL=https://<service>.onrender.com`
   and `AI_SERVICE_TOKEN`. Push the `ai/` folder as the Space repo (HF access token with write rights as the password):

   ```bash
   git remote add hf https://huggingface.co/spaces/<hf-user>/dokaneye-ai
   git push hf $(git subtree split --prefix ai main):main --force   # the new Space only has a placeholder commit
   ```

   The build takes about 10 minutes (CPU torch + models). Then `https://<hf-user>-dokaneye-ai.hf.space/healthz`.
5. **Vercel:** set the Render URL in `frontend/vercel.json`, push; Vercel redeploys.

Limits of the free demo: Vercel does not proxy WebSockets, so the page polls `/api/status` every second;
snapshots live on Render's temporary disk and are lost on redeploy; the Space is public, so its `/stream` and
`/status` are viewable by anyone (play only demo videos there); `/source` needs the token.

## Development run (everything from source)

```bash
docker compose up -d                                   # MongoDB only
uvicorn --factory dokaneye_api.main:build --port 8000  # from the repo root, venv active, pip install -e backend
cd frontend && npm ci && npm run dev                   # http://127.0.0.1:5173, /api proxied to :8000
cd ai && python -m dokaneye_ai --source path/to/video.mp4
```

The frontend also runs without a backend: `VITE_API_MODE=mock npm run dev`.

## Environment variables

Root `.env` (backend + compose): see [.env.example](.env.example). Required: `SECRET_KEY` (32+), `OWNER_USERNAME`, `OWNER_PASSWORD` (10+), `MONGO_USER`, `MONGO_PASSWORD`, `MONGO_URI` (source runs only), `AI_SERVICE_TOKEN` (32+).

`ai/.env`: see [ai/.env.example](ai/.env.example). Shelves and baskets are found automatically (`SHELF_DETECT=1`, `BASKET_DETECT=1`); `SHELF_AREA` / `BASKET_ZONE` are optional fixed areas. Rule thresholds (`CARRY_SECONDS`, `POCKET_FRAMES`) come from [docs/detection-results.md](docs/detection-results.md).

Both services refuse to start when a required value is missing or too short.

## Health checks

| Check | Expect |
|---|---|
| `curl http://127.0.0.1:8080/api/healthz` | `{"ok": true, "mongo": true, "ai": true}` |
| `curl http://127.0.0.1:8100/healthz` | AI service up, camera frames arriving |
| `docker compose ps` | `backend` healthy, `web` and `mongo` up |

## Database

- MongoDB 7.0 in Docker, data in the `mongo-data` volume; snapshots in the `snapshots` volume (Docker) or `backend/data/snapshots` (source).
- If the backend is down, the AI service appends events to `ai/data/queue.jsonl` and replays them when it is back.
- Backup: `docker compose exec mongo mongodump --username "$MONGO_USER" --password "$MONGO_PASSWORD" --authenticationDatabase admin --archive > backup.archive`

## Start on boot

Docker services have `restart: unless-stopped` (on Windows, enable "Start Docker Desktop when you sign in"). The AI service:

**Windows** ([NSSM](https://nssm.cc/)):

```powershell
nssm install DokanEyeAI "C:\DokanEye\.venv\Scripts\python.exe" "-m dokaneye_ai"
nssm set DokanEyeAI AppDirectory "C:\DokanEye\ai"
nssm set DokanEyeAI AppRestartDelay 5000
nssm start DokanEyeAI
```

**Linux** (`/etc/systemd/system/dokaneye-ai.service`, then `sudo systemctl enable --now dokaneye-ai`):

```ini
[Unit]
Description=DokanEye AI service
After=docker.service network-online.target

[Service]
WorkingDirectory=/opt/dokaneye/ai
ExecStart=/opt/dokaneye/.venv/bin/python -m dokaneye_ai
Restart=always
RestartSec=5
User=dokaneye

[Install]
WantedBy=multi-user.target
```

## Logs

- AI: `ai/logs/ai.log` (rotated at 2 MB, 5 files).
- Backend and web: `docker compose logs backend web`.

## Security checklist

- [ ] `.env` and `ai/.env` filled with random secrets, never committed
- [ ] HTTPS in front of port 8080 before the web app leaves the shop network (Caddy or certbot), then `COOKIE_SECURE=1`
- [ ] MongoDB, backend (8000) and AI (8100) ports bound to `127.0.0.1` only
- [ ] Hooks enabled (`git config core.hooksPath scripts/hooks`); branch protection on `main`
- [ ] Shop door notice: "CCTV and AI monitoring in use"

## Later: multi-shop on AWS (v1, planned)

Each shop keeps an edge PC for detection (live video stays local). A central server on AWS `ap-south-1` (Mumbai) receives only alerts, snapshots and short clips:

| Service | Role |
|---|---|
| EC2 | Backend + web for all shops of an owner (same Docker images) |
| MongoDB | Events, shops, cameras, users |
| S3 | Snapshots and clips (private, short-lived links, 30-day expiry) |
| Email service (SES or Resend) | Alert emails with snapshot and clip |

Not built in v0.1. Rough cost for a 5-shop pilot: $15–30 / month (estimate, check AWS pricing).
