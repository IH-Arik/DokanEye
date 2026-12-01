# CLAUDE.md — DokanEye

AI assistant instructions for this repo. Read this before every task.

## Project

DokanEye watches a shop camera and tells the owner when a customer pockets a product instead of putting it in the basket.
Spec: `REQUIREMENTS.md`. Plan: `PLAN.md`.

## Stack

- Python 3.11+ (`ai/` service + FastAPI `backend/`)
- `ultralytics` YOLO-pose (wrists and hips), YOLO (wrist-crop objects), YOLO-World (shelves and baskets), OpenCV
- FastAPI + MongoDB via async `pymongo` (`backend/`; local Docker in v0.1, same code on AWS later)
- Vue 3 + TypeScript + Vite (`frontend/`, served by Nginx in Docker)
- `pytest` + `node --test` (tests), `ruff` (lint + format)

## Folders

```
ai/             Python detection service (camera → YOLO → theft rule → events + MJPEG stream)
backend/        FastAPI API (auth, events, WebSocket, stream proxy, MongoDB)
frontend/       Vue 3 + TypeScript web app (counter monitor, event log, review flow)
tests/          root repo-safety tests (plus ai/tests/, backend/tests/, frontend/tests/)
data/demo/      demo events (seed data)
prompts/        prompts the developer reuses
slides/         pitch and demo slides
docs/           screenshots, API contract, detection results and extra docs
```

## How to run

See `DEPLOY.md` (filled in during the build).

## Coding rules

1. Follow PEP 8; `ruff check .` and `ruff format .` must pass before every commit.
2. Small functions (≤ 40 lines), type hints on public functions, clear names.
3. Keep detection, theft rule, storage and web code in separate modules.
4. The theft rule must be a pure function with unit tests.
5. Config from environment / `.env` only. No secrets, keys or absolute paths in code.
6. Validate all user input on the web side (file paths, IDs).

## How to work

1. Give a short plan first and wait for approval before writing code.
2. Build one small piece at a time: build → run → test → commit.
3. After each roadblock, add a 3-line entry to `DEVLOG.md` (Roadblock / I tried / I fixed it by).

## Git rules

- Small commits, Conventional Commits: `feat:`, `fix:`, `docs:`, `test:`, `refactor:`, `chore:`.
- **Do not add `Co-Authored-By` or any AI attribution line to commits.**
- Never commit `.env`, model weights (`*.pt`), snapshots or database dumps.
- Never commit `.vscode/` or any editor task that runs on folder open. `scripts/check_repo_safety.py` blocks this in the git hooks and in CI; do not bypass it with `--no-verify`.
- After cloning, enable the hooks once: `git config core.hooksPath scripts/hooks`.

## What AI must not do

- Do not write code before the plan is approved.
- Do not add features listed as out of scope in `REQUIREMENTS.md`.
- Do not add new dependencies without asking.
- Do not edit files in `prompts/` (the developer writes those).
- Do not push, force-push or rewrite history without asking.
