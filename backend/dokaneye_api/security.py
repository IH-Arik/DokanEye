"""Password hashing, signed session tokens and the login limiter. Standard library only."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time

SCRYPT = {"n": 2**14, "r": 8, "p": 1}
MAX_FAILS, LOCK_SECONDS = 5, 300


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, **SCRYPT)
    return f"scrypt${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, salt, digest = stored.split("$")
    except ValueError:
        return False
    check = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), **SCRYPT)
    return hmac.compare_digest(check.hex(), digest)


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def sign_session(username: str, secret: str, minutes: int) -> str:
    payload = _b64(json.dumps({"u": username, "exp": int(time.time()) + minutes * 60}).encode())
    sig = _b64(hmac.new(secret.encode(), payload.encode(), hashlib.sha256).digest())
    return f"{payload}.{sig}"


def read_session(token: str | None, secret: str) -> dict | None:
    """The session payload if the signature is valid and not expired, else None."""
    if not token or "." not in token:
        return None
    payload, sig = token.split(".", 1)
    good = _b64(hmac.new(secret.encode(), payload.encode(), hashlib.sha256).digest())
    if not hmac.compare_digest(sig, good):
        return None
    try:
        data = json.loads(_unb64(payload))
    except (ValueError, json.JSONDecodeError):
        return None
    return data if data.get("exp", 0) > time.time() else None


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
        return max(0, MAX_FAILS - fails)

    def reset(self, key: str) -> None:
        self._fails.pop(key, None)
