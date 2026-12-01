"""DokanEye backend: auth, events, live status/WebSocket/stream, and the internal API for the AI service.

Contract: docs/API.md. Run: `uvicorn --factory dokaneye_api.main:build --host 127.0.0.1 --port 8000`.
"""

from __future__ import annotations

import helpers.date_helper
import helpers.file_helper
import helpers.string_helper
import helpers.validation_helper

import asyncio
import base64
import binascii
import hmac
import logging
import re
import secrets
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta, timezone
from typing import Annotated, Any, Literal

import httpx
from bson import ObjectId
from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request, Response, WebSocket, status
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel, Field
from starlette.websockets import WebSocketDisconnect

from dokaneye_api.config import Settings
from dokaneye_api.live import LiveHub
from dokaneye_api.repo import FILTERS, Repo
from dokaneye_api.security import LoginLimiter, hash_password, read_session, sign_session, verify_password

log = logging.getLogger("dokaneye_api")

SESSION_COOKIE, CSRF_COOKIE = "session", "csrf_token"
SNAPSHOT_NAME = re.compile(r"^[a-f0-9]{24}\.jpg$")
MAX_SNAPSHOT_BYTES = 5 * 1024 * 1024
MAX_VIDEO_BYTES = 300 * 1024 * 1024  # same limit as the AI service


# request bodies
class LoginBody(BaseModel):
    username: str = Field(max_length=64)
    password: str = Field(max_length=256)


class ReviewBody(BaseModel):
    status: Literal["checking", "confirmed", "false_alarm"]


class InternalEvent(BaseModel):
    ts: datetime
    camera: str = Field(max_length=40)
    shelf: str = Field(max_length=40)
    type: Literal["theft", "normal"]
    status: Literal["new", "ok"]
    confidence: float = Field(ge=0, le=1)
    level: Literal["low", "medium", "high"]
    wrist: Literal["left", "right"]
    where: str = Field(max_length=60)
    note: str | None = Field(default=None, max_length=120)
    snapshot_b64: str | None = Field(default=None, max_length=MAX_SNAPSHOT_BYTES * 4 // 3 + 4)


class LiveStatus(BaseModel):
    state: Literal["starting", "watching", "theft", "normal", "camera_offline"]
    message: str = Field(max_length=120)
    event_id: str | None = Field(default=None, max_length=40)
    at: str | None = Field(default=None, max_length=40)
    fps: float = Field(ge=0, le=1000)
    people: int = Field(ge=0, le=1000)
    camera: str = Field(max_length=40)
    shelf: str = Field(max_length=40)
    source: Literal["camera", "video"] = "camera"
    video: str | None = Field(default=None, max_length=80)


def iso(v: Any) -> str | None:
    if isinstance(v, datetime):
        return (v if v.tzinfo else v.replace(tzinfo=UTC)).isoformat()
    return v


def to_api(e: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": e["id"],
        "ts": iso(e["ts"]),
        "camera": e.get("camera", ""),
        "shelf": e.get("shelf", ""),
        "type": e["type"],
        "status": e["status"],
        "confidence": e.get("confidence", 0.0),
        "level": e.get("level", "low"),
        "wrist": e.get("wrist", "right"),
        "where": e.get("where", ""),
        "note": e.get("note"),
        "snapshot_url": f"/api/snapshots/{e['snapshot']}" if e.get("snapshot") else None,
        "reviewed_by": e.get("reviewed_by"),
        "reviewed_at": iso(e.get("reviewed_at")),
    }


def current_user(request: Request) -> str:
    """Signed-in username from the session cookie, else 401. Module level so FastAPI can resolve `User`."""
    data = read_session(request.cookies.get(SESSION_COOKIE), request.app.state.settings.secret_key)
    if not data:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not signed in")
    return data["u"]


User = Annotated[str, Depends(current_user)]


def create_app(settings: Settings, repo: Repo, hub: LiveHub | None = None) -> FastAPI:
    hub = hub or LiveHub()
    limiter = LoginLimiter()
    tz = timezone(timedelta(hours=settings.tz_offset_hours))

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        await repo.setup()
        await repo.upsert_owner(settings.owner_username, hash_password(settings.owner_password))
        settings.snapshot_dir.mkdir(parents=True, exist_ok=True)
        watcher = asyncio.create_task(hub.watch_ai())
        yield
        watcher.cancel()

    app = FastAPI(
        title="DokanEye API",
        version="0.1.0",
        lifespan=lifespan,
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
        redoc_url=None,
    )
    app.state.settings = settings

    @app.middleware("http")
    async def security_headers(request: Request, call_next: Any) -> Response:
        resp = await call_next(request)
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["X-Frame-Options"] = "DENY"
        resp.headers["Referrer-Policy"] = "same-origin"
        if request.url.path.startswith("/api/") and "cache-control" not in resp.headers:
            resp.headers["Cache-Control"] = "no-store"
        return resp

    # auth helpers
    def set_cookies(resp: Response, username: str) -> None:
        max_age = settings.session_minutes * 60
        resp.set_cookie(
            SESSION_COOKIE,
            sign_session(username, settings.secret_key, settings.session_minutes),
            max_age=max_age,
            httponly=True,
            samesite="lax",
            secure=settings.cookie_secure,
            path="/",
        )
        resp.set_cookie(
            CSRF_COOKIE,
            secrets.token_urlsafe(32),
            max_age=max_age,
            httponly=False,
            samesite="lax",
            secure=settings.cookie_secure,
            path="/",
        )

    def csrf(request: Request, x_csrf_token: Annotated[str, Header()] = "") -> None:
        cookie = request.cookies.get(CSRF_COOKIE, "")
        if not cookie or not hmac.compare_digest(cookie, x_csrf_token):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Invalid CSRF token, reload the page")

    def ai_token(authorization: Annotated[str, Header()] = "") -> None:
        expected = f"Bearer {settings.ai_service_token}"
        if not hmac.compare_digest(authorization, expected):
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Bad service token")

    # auth
    @app.post("/api/auth/login")
    async def login(body: LoginBody, request: Request, response: Response) -> Any:
        key = request.client.host if request.client else "?"
        wait = limiter.locked_for(key)
        if wait:
            return JSONResponse(
                {
                    "detail": f"Too many wrong tries. Try again in {wait // 60 + 1} minutes.",
                    "retry_after_s": wait,
                },
                status_code=429,
            )
        user = await repo.get_user(body.username)
        if not user or not verify_password(body.password, user["password_hash"]):
            left = limiter.fail(key)
            msg = (
                "Username or password is wrong." if left else "Too many wrong tries. Try again in 5 minutes."
            )
            return JSONResponse({"detail": msg, "tries_left": left}, status_code=401 if left else 429)
        limiter.reset(key)
        set_cookies(response, user["username"])
        return {"username": user["username"], "role": user.get("role", "owner")}

    @app.post("/api/auth/logout", status_code=204, dependencies=[Depends(csrf)])
    async def logout(response: Response) -> Response:
        response.delete_cookie(SESSION_COOKIE, path="/")
        response.delete_cookie(CSRF_COOKIE, path="/")
        response.status_code = 204
        return response

    @app.get("/api/auth/me")
    async def me(user: User) -> dict[str, str]:
        u = await repo.get_user(user)
        return {"username": user, "role": (u or {}).get("role", "owner")}

    # events
    @app.get("/api/events")
    async def events(_: User, filter: str = "all", limit: int = Query(200, ge=1, le=500)) -> dict[str, Any]:  # noqa: A002
        if filter not in FILTERS:
            raise HTTPException(400, "Unknown filter")
        items = await repo.list_events(filter, limit)
        return {"items": [to_api(e) for e in items], "counts": await repo.counts()}

    @app.get("/api/events/{event_id}")
    async def event(event_id: str, _: User) -> dict[str, Any]:
        e = await repo.get_event(event_id)
        if not e:
            raise HTTPException(404, "Event not found")
        return to_api(e)

    @app.post("/api/events/{event_id}/review", dependencies=[Depends(csrf)])
    async def review(event_id: str, body: ReviewBody, user: User) -> dict[str, Any]:
        e = await repo.review(event_id, body.status, user)
        if not e:
            raise HTTPException(404, "Event not found")
        out = to_api(e)
        await hub.broadcast({"type": "event", "data": out})
        return out

    @app.get("/api/stats/today")
    async def today(_: User) -> dict[str, int]:
        start = datetime.now(tz).replace(hour=0, minute=0, second=0, microsecond=0)
        return await repo.today_counts(start)

    @app.get("/api/snapshots/{name}")
    async def snapshot(name: str, _: User) -> FileResponse:
        path = settings.snapshot_dir / name
        if not SNAPSHOT_NAME.match(name) or not path.is_file():
            raise HTTPException(404, "Snapshot not found")
        return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=3600"})

    # live
    @app.get("/api/status")
    async def live_status(_: User) -> dict[str, Any]:
        return hub.status()

    @app.websocket("/api/ws")
    async def ws(websocket: WebSocket) -> None:
        if not read_session(websocket.cookies.get(SESSION_COOKIE), settings.secret_key):
            await websocket.close(code=4401)
            return
        await websocket.accept()
        hub.sockets.add(websocket)
        try:
            await websocket.send_json({"type": "status", "data": hub.status()})
            while True:
                await websocket.receive_text()  # keep-alive; the browser never needs to send anything
        except WebSocketDisconnect:
            pass
        finally:
            hub.sockets.discard(websocket)

    @app.get("/api/stream")
    async def stream(_: User) -> StreamingResponse:
        client = httpx.AsyncClient(timeout=httpx.Timeout(5.0, read=None))
        try:
            resp = await client.send(client.build_request("GET", settings.ai_stream_url), stream=True)
        except httpx.HTTPError:
            await client.aclose()
            raise HTTPException(503, "AI stream unavailable") from None
        if resp.status_code != 200:
            await resp.aclose()
            await client.aclose()
            raise HTTPException(503, "AI stream unavailable")

        async def relay() -> AsyncIterator[bytes]:
            try:
                async for chunk in resp.aiter_raw():
                    yield chunk
            finally:
                await resp.aclose()
                await client.aclose()

        return StreamingResponse(
            relay(), media_type=resp.headers.get("content-type", "multipart/x-mixed-replace")
        )

    # test video: the owner uploads a file, the AI plays it instead of the camera
    ai_base = settings.ai_stream_url.rsplit("/stream", 1)[0]
    ai_auth = {"Authorization": f"Bearer {settings.ai_service_token}"}

    async def ai_source(method: str, **kwargs: Any) -> JSONResponse:
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(10.0, write=300.0)) as client:
                resp = await client.request(method, f"{ai_base}/source", **kwargs)
        except httpx.HTTPError:
            raise HTTPException(503, "AI service unavailable") from None
        return JSONResponse(resp.json(), status_code=resp.status_code)

    @app.post("/api/source/video", dependencies=[Depends(csrf)])
    async def play_video(
        request: Request, _: User, x_filename: Annotated[str, Header(max_length=200)] = "video.mp4"
    ) -> JSONResponse:
        size = int(request.headers.get("content-length") or 0)
        if not 0 < size <= MAX_VIDEO_BYTES:
            raise HTTPException(413, "Video must be under 300 MB")
        headers = {**ai_auth, "Content-Length": str(size), "X-Filename": x_filename}
        return await ai_source("POST", content=request.stream(), headers=headers)

    @app.delete("/api/source/video", dependencies=[Depends(csrf)])
    async def stop_video(_: User) -> JSONResponse:
        return await ai_source("DELETE", headers=ai_auth)

    # internal (AI service)
    @app.post("/api/internal/events", status_code=201, dependencies=[Depends(ai_token)])
    async def internal_event(body: InternalEvent) -> dict[str, str]:
        event_id = str(ObjectId())
        snapshot = None
        if body.snapshot_b64:
            try:
                jpeg = base64.b64decode(body.snapshot_b64, validate=True)
            except (binascii.Error, ValueError):
                raise HTTPException(422, "snapshot_b64 is not valid base64") from None
            if not jpeg.startswith(b"\xff\xd8") or len(jpeg) > MAX_SNAPSHOT_BYTES:
                raise HTTPException(422, "snapshot must be a JPEG under 5 MB")
            snapshot = f"{event_id}.jpg"
            (settings.snapshot_dir / snapshot).write_bytes(jpeg)
        doc = body.model_dump(exclude={"snapshot_b64"})
        doc.update(id=event_id, snapshot=snapshot, reviewed_by=None, reviewed_at=None, demo=False)
        await repo.add_event(doc)
        await hub.broadcast({"type": "event", "data": to_api(doc)})
        log.info("%s event %s from AI (%.2f)", body.type, event_id, body.confidence)
        return {"id": event_id}

    @app.post("/api/internal/status", status_code=204, dependencies=[Depends(ai_token)])
    async def internal_status(body: LiveStatus) -> Response:
        await hub.set_status(body.model_dump())
        return Response(status_code=204)

    @app.get("/api/healthz")
    async def healthz() -> JSONResponse:
        mongo = await repo.healthy()
        ai = hub.status()["state"] != "ai_offline"
        return JSONResponse({"ok": mongo, "mongo": mongo, "ai": ai}, status_code=200 if mongo else 503)

    return app


def build() -> FastAPI:
    """Production entry point: real settings and MongoDB."""
    from dokaneye_api.config import load_settings
    from dokaneye_api.repo import MongoRepo

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    settings = load_settings()
    return create_app(settings, MongoRepo(settings.mongo_uri))
