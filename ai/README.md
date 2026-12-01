---
title: DokanEye AI
emoji: 👁
colorFrom: blue
colorTo: indigo
sdk: docker
app_port: 7860
pinned: false
---

# DokanEye AI service

Camera → YOLO11 pose (wrists, hips) → theft rule (shelf → pocket vs basket) → events + MJPEG stream.
Part of [DokanEye](https://github.com/IH-Arik/DokanEye); this folder runs on its own.

| Endpoint | |
|---|---|
| `GET /stream` | MJPEG with the overlay |
| `GET /status`, `GET /healthz` | live status, health |
| `POST /source`, `DELETE /source` | play an uploaded video / back to the camera (Bearer `AI_SERVICE_TOKEN`) |

Run locally: `pip install -r requirements.txt && python -m dokaneye_ai` (settings in `.env`, see `.env.example`).

In the cloud (Docker, CPU): set `BACKEND_URL` and `AI_SERVICE_TOKEN` as secrets. There is no camera, so play a
video from the web app's Live page.
