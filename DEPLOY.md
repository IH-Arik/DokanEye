# Deploy DokanEye

v0.1 runs on one computer in the shop: the app (Python) and MongoDB (Docker).

## Requirements

| Item | Minimum |
|---|---|
| OS | Windows 10/11 or Ubuntu 22.04+ |
| CPU / RAM | 4-core x86-64, 8 GB RAM (about 25 FPS on CPU with `yolo11n-pose`) |
| GPU | Optional NVIDIA (about 39 FPS on an RTX 2060 SUPER) |
| Software | Python 3.11+, Docker with Compose |
| Camera | USB webcam, IP camera / phone stream URL, or video file |

## Environment variables (`.env`)

| Name | Required | Example | Notes |
|---|---|---|---|
| `APP_HOST` | no | `127.0.0.1` | Use `0.0.0.0` only behind a firewall or reverse proxy |
| `APP_PORT` | no | `5000` | |
| `SECRET_KEY` | **yes** | 32+ random chars | Signs the login session |
| `OWNER_USERNAME` | **yes** | `owner` | Created/updated at startup |
| `OWNER_PASSWORD` | **yes** | 10+ chars | Stored only as a hash in MongoDB |
| `MONGO_USER`, `MONGO_PASSWORD` | **yes** | | Used by `docker compose` to create the DB user |
| `MONGO_URI` | **yes** | `mongodb://${MONGO_USER}:${MONGO_PASSWORD}@127.0.0.1:27017/dokaneye?authSource=admin` | |
| `CAMERA_SOURCE` | no | `0` | Index, stream URL or file path |
| `CAMERA_NAME`, `SHELF_NAME` | no | `Cam 1`, `Shelf B` | Shown in alerts |
| `POSE_MODEL` | no | `yolo11n-pose.pt` | Downloaded on first start (6 MB) |
| `DEVICE` | no | `auto` | `auto`, `cpu` or `cuda:0` |
| `PROCESS_EVERY_N` | no | `1` | Use `2`–`3` on slow CPUs |
| `SHELF_AREA`, `BASKET_ZONE` | **yes** | `0.60,0.05,1.00,0.70` | Fractions of the frame `x1,y1,x2,y2` |
| `SNAPSHOT_DIR`, `LOG_DIR`, `QUEUE_FILE` | no | `snapshots`, `logs`, `data/queue.jsonl` | |

The app refuses to start if a required value is missing or too short.

## Ports

| Port | Service | Exposed |
|---|---|---|
| 5000 | DokanEye web (waitress) | `127.0.0.1` by default |
| 27017 | MongoDB | `127.0.0.1` only (see `docker-compose.yml`) |

## Install and run

```bash
git clone https://github.com/IH-Arik/DokanEye.git && cd DokanEye
git config core.hooksPath scripts/hooks
cp .env.example .env     # fill in the required values
docker compose up -d
python -m venv .venv
.venv/Scripts/activate   # Linux: source .venv/bin/activate
# NVIDIA GPU only:
pip install torch==2.6.0 torchvision==0.21.0 --index-url https://download.pytorch.org/whl/cu124
pip install -r requirements.txt && pip install -e .
python -m dokaneye
```

Health check: `curl http://127.0.0.1:5000/healthz` → `200` with `{"ok": true, ...}` when the camera and MongoDB are fine, `503` otherwise.

## Database

- MongoDB 7.0 in Docker, data in the `mongo-data` volume.
- Collections: `users` (owner, password hash), `events` (indexes on `ts`, `type`).
- If MongoDB is down, events are appended to `QUEUE_FILE` and replayed automatically within 30 s of it coming back.
- Backup: `docker compose exec mongo mongodump --username "$MONGO_USER" --password "$MONGO_PASSWORD" --authenticationDatabase admin --archive > backup.archive`

## Start on boot

**Windows** (with [NSSM](https://nssm.cc/)):

```powershell
nssm install DokanEye "C:\DokanEye\.venv\Scripts\python.exe" "-m dokaneye"
nssm set DokanEye AppDirectory "C:\DokanEye"
nssm set DokanEye AppRestartDelay 5000
nssm start DokanEye
```

Docker Desktop: enable "Start Docker Desktop when you sign in"; the MongoDB container has `restart: unless-stopped`.

**Linux** (`/etc/systemd/system/dokaneye.service`):

```ini
[Unit]
Description=DokanEye
After=docker.service network-online.target

[Service]
WorkingDirectory=/opt/dokaneye
ExecStart=/opt/dokaneye/.venv/bin/python -m dokaneye
Restart=always
RestartSec=5
User=dokaneye

[Install]
WantedBy=multi-user.target
```

`sudo systemctl enable --now dokaneye`

## Logs

`logs/dokaneye.log`, rotated at 2 MB, 5 files kept.

## Security checklist

- [ ] `.env` filled with random secrets and never committed
- [ ] `APP_HOST` stays `127.0.0.1` unless behind HTTPS (reverse proxy)
- [ ] MongoDB port not exposed beyond `127.0.0.1`
- [ ] Hooks enabled (`git config core.hooksPath scripts/hooks`); branch protection on `main`
- [ ] Shop door notice: "CCTV and AI monitoring in use"

## Later: multi-shop on AWS (v1, planned)

Each shop keeps an edge PC for detection (live video stays local). A central server on AWS `ap-south-1` (Mumbai) receives only alerts, snapshots and short clips:

| Service | Role |
|---|---|
| EC2 | Web app + API for all shops of an owner |
| MongoDB | Events, shops, cameras, users |
| S3 | Snapshots and clips (private, short-lived links, 30-day expiry) |
| Email service (SES or Resend) | Alert emails with snapshot and clip |

Not built in v0.1. Rough cost for a 5-shop pilot: $15–30 / month (estimate, check AWS pricing).
