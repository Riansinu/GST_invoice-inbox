"""Signed cookie sessions with a CSRF token."""

import secrets
from typing import Any

from itsdangerous import BadSignature, URLSafeTimedSerializer
from starlette.requests import Request
from starlette.responses import Response

from app.config import Settings

SESSION_COOKIE = "gst_session"
_SESSION_SALT = "gst-invoice-inbox.session.v1"


def _serializer(settings: Settings) -> URLSafeTimedSerializer:
    """Build the versioned signer for this app's cookie format."""
    return URLSafeTimedSerializer(settings.secret_key, salt=_SESSION_SALT)


def new_session(settings: Settings, user_id: int | None = None) -> dict[str, Any]:
    """Create a session payload, including a fresh CSRF token."""
    payload: dict[str, Any] = {"csrf_token": secrets.token_urlsafe(32)}
    if user_id is not None:
        payload["user_id"] = user_id
    return payload


def sign_session(settings: Settings, payload: dict[str, Any]) -> str:
    """Sign a session payload for the configured secret key."""
    return _serializer(settings).dumps(payload)


def load_session_cookie(value: str | None, settings: Settings) -> dict[str, Any] | None:
    """Return a valid unexpired session payload or None for invalid cookies."""
    if not value:
        return None
    try:
        payload = _serializer(settings).loads(value, max_age=settings.session_ttl_seconds)
    except BadSignature:
        return None
    if not isinstance(payload, dict) or not isinstance(payload.get("csrf_token"), str):
        return None
    return payload


def session_from_request(request: Request, settings: Settings) -> dict[str, Any] | None:
    """Read and validate the signed session cookie from a request."""
    return load_session_cookie(request.cookies.get(SESSION_COOKIE), settings)


def set_session_cookie(response: Response, payload: dict[str, Any], settings: Settings) -> None:
    """Set an HttpOnly, SameSite=Lax session cookie with configured expiry."""
    response.set_cookie(
        SESSION_COOKIE,
        sign_session(settings, payload),
        max_age=settings.session_ttl_seconds,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/",
    )


def clear_session_cookie(response: Response, settings: Settings) -> None:
    """Expire the session cookie using the same scope and security flags."""
    response.delete_cookie(
        SESSION_COOKIE,
        path="/",
        secure=settings.cookie_secure,
        httponly=True,
        samesite="lax",
    )
