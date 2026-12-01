# Changelog

## v0.2.0 — 2 December 2026

- Monorepo: `ai/` (detection service), `backend/` (FastAPI + MongoDB), `frontend/` (Vue 3 + TypeScript).
- AI: shelves and baskets found automatically (YOLO-World, no zones to draw), hand-object check (a phone in the
  hand cancels the alert), reach fallback when no shelf is visible, videos play on the video clock.
- Web app: play a video file instead of the camera; alert sound; live status over WebSocket with polling fallback.
- Docker: `docker compose --profile prod` runs MongoDB, backend and Nginx web; `ai/Dockerfile` for CPU hosts.
- Cloud demo: Vercel (web), Render (backend), MongoDB Atlas, AI on the shop PC through a Cloudflare tunnel.
- Dataset tools: `extract.py` caches model output per clip, `tune.py` scores the rule and searches thresholds.
- Fixed: "AI offline" shown while only the camera was missing (status heartbeat while offline).

## v0.1.0 — 1 December 2026

First working version for Demo Day.

- Theft rule: wrist from shelf → basket zone = normal, → pocket area = theft (YOLO-pose, any product).
- Live monitor with overlay (shelf area, basket zone, pocket areas, hand path) and alert banner.
- Event log with filters, event detail with snapshot, review: checking / confirmed / false alarm.
- Owner login: hashed password, 5-try lock, CSRF, 30-minute session, security headers.
- MongoDB storage with a local queue when the database is down; `/healthz`; rotating logs.
- Camera reconnect and detector watchdog; GPU if available, CPU otherwise.
- 20 demo events; clip evaluation tool (`python -m dokaneye.evaluate`).
- Repo safety guard (hooks + CI) after a malware injection; CI runs lint and tests.
