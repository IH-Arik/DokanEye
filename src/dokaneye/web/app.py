"""Flask web app: login, live monitor, event log, event detail, health check."""

from __future__ import annotations

import hmac
import re
import secrets
import time
from collections.abc import Callable, Iterator
from datetime import datetime, timedelta
from functools import wraps
from typing import Any

from flask import (
    Flask,
    Response,
    abort,
    jsonify,
    redirect,
    render_template,
    request,
    send_from_directory,
    session,
    url_for,
)

from dokaneye.config import Settings
from dokaneye.store import Store

SNAPSHOT_NAME = re.compile(r"^[a-f0-9]{24}\.jpg$")
FILTERS = ("all", "theft", "normal", "false_alarm")
MAX_FAILS, LOCK_SECONDS = 5, 300
REVIEWABLE = ("checking", "confirmed", "false_alarm")


class LoginLimiter:
    """5 wrong passwords from one address → locked for 5 minutes."""

    def __init__(self) -> None:
        self._fails: dict[str, tuple[int, float]] = {}

    def locked_for(self, key: str) -> int:
        fails, until = self._fails.get(key, (0, 0.0))
        return max(0, int(until - time.time())) if fails >= MAX_FAILS else 0

    def fail(self, key: str) -> int:
        fails, _ = self._fails.get(key, (0, 0.0))
        fails += 1
        self._fails[key] = (fails, time.time() + LOCK_SECONDS)
        return MAX_FAILS - fails

    def reset(self, key: str) -> None:
        self._fails.pop(key, None)


def create_app(settings: Settings, store: Store, detector: Any | None = None) -> Flask:
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=settings.secret_key,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        PERMANENT_SESSION_LIFETIME=timedelta(minutes=30),
        MAX_CONTENT_LENGTH=64 * 1024,
    )
    limiter = LoginLimiter()

    def csrf_token() -> str:
        if "csrf" not in session:
            session["csrf"] = secrets.token_urlsafe(32)
        return session["csrf"]

    def check_csrf() -> None:
        sent, expected = request.form.get("csrf", ""), session.get("csrf", "")
        if not expected or not hmac.compare_digest(sent, expected):  # empty == empty must not pass
            abort(400, "Invalid form token, reload the page.")

    def login_required(view: Callable) -> Callable:
        @wraps(view)
        def wrapped(*args: Any, **kwargs: Any) -> Any:
            if not session.get("user"):
                return redirect(url_for("login", next=request.path))
            session.permanent = True  # refresh the 30-minute timeout on activity
            return view(*args, **kwargs)

        return wrapped

    @app.context_processor
    def inject() -> dict[str, Any]:
        return {"csrf_token": csrf_token, "user": session.get("user"), "settings": settings}

    @app.template_filter("local")
    def local_time(value: datetime | None, fmt: str = "%H:%M:%S") -> str:
        return value.astimezone().strftime(fmt) if value else ""

    @app.after_request
    def security_headers(resp: Response) -> Response:
        resp.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; "
            "frame-ancestors 'none'"
        )
        resp.headers["X-Frame-Options"] = "DENY"
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["Referrer-Policy"] = "same-origin"
        return resp

    # auth
    @app.route("/login", methods=["GET", "POST"])
    def login() -> Any:
        error = None
        key = request.remote_addr or "?"
        if request.method == "POST":
            check_csrf()
            wait = limiter.locked_for(key)
            if wait:
                error = f"Too many wrong tries. Try again in {wait // 60 + 1} minutes."
            elif store.check_login(request.form.get("username", ""), request.form.get("password", "")):
                limiter.reset(key)
                session.clear()
                session["user"] = request.form["username"]
                session.permanent = True
                nxt = request.args.get("next", "")
                return redirect(nxt if nxt.startswith("/") and not nxt.startswith("//") else url_for("live"))
            else:
                left = limiter.fail(key)
                error = (
                    f"Username or password is wrong. {left} tries left before a 5-minute lock."
                    if left > 0
                    else "Too many wrong tries. Try again in 5 minutes."
                )
        return render_template("login.html", error=error), (401 if error else 200)

    @app.post("/logout")
    def logout() -> Any:
        check_csrf()
        session.clear()
        return redirect(url_for("login"))

    # pages
    @app.get("/")
    @login_required
    def live() -> Any:
        today = datetime.now().astimezone().replace(hour=0, minute=0, second=0, microsecond=0)
        recent = [e for e in store.events("theft", limit=5)]
        return render_template("live.html", counts=store.counts_since(today), recent=recent)

    @app.get("/events")
    @login_required
    def events() -> Any:
        f = request.args.get("filter", "all")
        if f not in FILTERS:
            f = "all"
        rows = store.events(None if f == "all" else f)
        return render_template("events.html", rows=rows, current=f, filters=FILTERS)

    @app.get("/events/<event_id>")
    @login_required
    def event(event_id: str) -> Any:
        e = store.event(event_id)
        if not e:
            abort(404)
        return render_template("event.html", e=e)

    @app.post("/events/<event_id>/review")
    @login_required
    def review(event_id: str) -> Any:
        check_csrf()
        status = request.form.get("status", "")
        if status not in REVIEWABLE or not store.set_status(event_id, status, session["user"]):
            abort(400)
        back = request.form.get("back", "")
        return redirect(
            back
            if back.startswith("/") and not back.startswith("//")
            else url_for("event", event_id=event_id)
        )

    @app.get("/snapshots/<name>")
    @login_required
    def snapshot(name: str) -> Any:
        if not SNAPSHOT_NAME.match(name):
            abort(404)
        return send_from_directory(settings.snapshot_dir, name, max_age=0)

    # live data
    @app.get("/video_feed")
    @login_required
    def video_feed() -> Response:
        def frames() -> Iterator[bytes]:
            last = None
            while True:
                jpg = detector.latest_jpeg() if detector else None
                if jpg and jpg is not last:
                    last = jpg
                    yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + jpg + b"\r\n"
                time.sleep(1 / 20)

        return Response(frames(), mimetype="multipart/x-mixed-replace; boundary=frame")

    @app.get("/api/status")
    @login_required
    def api_status() -> Any:
        st = detector.status if detector else None
        if not st:
            return jsonify(state="no_detector", message="Detector not running")
        return jsonify(
            state=st.state, message=st.message, event_id=st.event_id, at=st.at, fps=st.fps, people=st.people
        )

    @app.get("/healthz")
    def healthz() -> Any:
        st = detector.status if detector else None
        frame_age = round(time.time() - st.last_frame_at, 1) if st and st.last_frame_at else None
        camera_ok = frame_age is not None and frame_age < 5
        mongo_ok = store.healthy()
        body = {
            "ok": camera_ok and mongo_ok,
            "camera": camera_ok,
            "mongo": mongo_ok,
            "fps": st.fps if st else 0,
            "frame_age_s": frame_age,
        }
        return jsonify(body), (200 if body["ok"] else 503)

    @app.errorhandler(404)
    def not_found(_: Exception) -> Any:
        return render_template("error.html", code=404, message="Page not found."), 404

    @app.errorhandler(400)
    def bad_request(err: Exception) -> Any:
        return render_template(
            "error.html", code=400, message=getattr(err, "description", "Bad request.")
        ), 400

    return app
