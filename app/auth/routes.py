"""Login, logout, and signed cookie session routes."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse, Response
from sqlalchemy import select

from app.audit import write_audit
from app.auth.dependencies import current_user
from app.auth.passwords import dummy_password_hash, verify_password
from app.auth.rate_limit import login_rate_limiter
from app.auth.sessions import (
    SESSION_COOKIE,
    clear_session_cookie,
    new_session,
    session_from_request,
    set_session_cookie,
)
from app.db.users import User

router = APIRouter()
GENERIC_LOGIN_FAILURE = "Username or password is incorrect"
RATE_LIMIT_MESSAGE = "Too many login attempts. Try again in 10 minutes."


def _login_template(
    request: Request, csrf_token: str, *, error: str | None = None, status_code: int = 200
) -> Response:
    """Render the shared login form without exposing authentication details."""
    return request.app.state.templates.TemplateResponse(
        request=request,
        name="login.html",
        context={
            "request": request,
            "csrf_token": csrf_token,
            "error": error,
            "flash_message": request.query_params.get("message"),
        },
        status_code=status_code,
    )


@router.get("/login", name="login")
async def login_page(request: Request) -> Response:
    """Show the login form and issue an anonymous signed CSRF session."""
    settings = request.app.state.settings
    payload = session_from_request(request, settings)
    if payload is None:
        payload = new_session(settings)
    response = _login_template(request, payload["csrf_token"])
    if not request.cookies.get(SESSION_COOKIE) or session_from_request(request, settings) is None:
        set_session_cookie(response, payload, settings)
    return response


@router.post("/login", name="login_submit")
async def login_submit(request: Request) -> Response:
    """Authenticate a user, audit the result, and issue a fresh session."""
    settings = request.app.state.settings
    current_payload = session_from_request(request, settings)
    csrf_token = current_payload["csrf_token"] if current_payload else ""
    form = await request.form()
    username = str(form.get("username", "")).strip()
    password = str(form.get("password", ""))
    ip_address = request.client.host if request.client else "unknown"
    entity_id = username[:100] or "(blank)"
    factory = request.app.state.session_factory

    with factory() as session:
        if login_rate_limiter.is_blocked(username, ip_address):
            write_audit(
                session, None, None, "user", entity_id, "login_rate_limit_blocked"
            )
            session.commit()
            return _login_template(
                request, csrf_token, error=RATE_LIMIT_MESSAGE, status_code=429
            )

        user = session.scalar(select(User).where(User.username == username))
        encoded_hash = user.password_hash if user is not None else dummy_password_hash()
        password_matches = verify_password(password, encoded_hash)

        if user is not None and user.is_active and password_matches:
            login_rate_limiter.reset(username, ip_address)
            write_audit(
                session,
                user.id,
                None,
                "user",
                str(user.id),
                "login_success",
            )
            session.commit()
            response = RedirectResponse("/", status_code=303)
            set_session_cookie(response, new_session(settings, user.id), settings)
            return response

        started_block = login_rate_limiter.record_failure(username, ip_address)
        write_audit(
            session,
            user.id if user is not None else None,
            None,
            "user",
            entity_id,
            "login_failure",
        )
        if started_block:
            write_audit(
                session,
                user.id if user is not None else None,
                None,
                "user",
                entity_id,
                "login_rate_limit_blocked",
            )
        session.commit()

    if started_block:
        return _login_template(request, csrf_token, error=RATE_LIMIT_MESSAGE, status_code=429)
    return _login_template(request, csrf_token, error=GENERIC_LOGIN_FAILURE, status_code=401)


@router.post("/logout", name="logout")
async def logout(request: Request, user: Annotated[User, Depends(current_user)]) -> Response:
    """Audit logout and expire the signed session cookie."""
    with request.app.state.session_factory() as session:
        write_audit(session, user.id, None, "user", str(user.id), "logout")
        session.commit()
    response = RedirectResponse("/login?message=You%20have%20been%20logged%20out.", status_code=303)
    clear_session_cookie(response, request.app.state.settings)
    return response
