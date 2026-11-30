# Changelog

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
