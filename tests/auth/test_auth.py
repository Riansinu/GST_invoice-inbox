"""Authentication, cookie, CSRF, role, and audit behavior tests."""

import re

import pytest
from sqlalchemy import func, select
from starlette.responses import Response

from app.audit import write_audit
from app.auth.rate_limit import LoginRateLimiter, login_rate_limiter
from app.auth.sessions import new_session, set_session_cookie
from app.config import Settings
from app.db.audit import AuditLog
from app.db.users import User
from tests.auth.conftest import AuthContext

TEST_PASSWORD = "staff-test-password"


def csrf_from_login(client: object) -> str:
    """Fetch a guest CSRF token from the login form."""
    response = client.get("/login")
    match = re.search(r'name="csrf_token" value="([^"]+)"', response.text)
    assert match is not None
    return match.group(1)


def login(client: object, username: str, password: str, csrf_token: str):
    """Post login credentials with the cookie-bound form token."""
    return client.post(
        "/login",
        data={"username": username, "password": password, "csrf_token": csrf_token},
    )


def audit_actions(factory: object) -> list[str]:
    """Read audit actions for auth-route assertions."""
    with factory() as session:
        return list(session.scalars(select(AuditLog.action).order_by(AuditLog.id)))


def test_login_success_stores_only_password_hash_and_audits(auth_context: AuthContext) -> None:
    token = csrf_from_login(auth_context.client)
    response = login(auth_context.client, "staff@example.invalid", TEST_PASSWORD, token)

    assert response.status_code == 303
    assert response.headers["location"] == "/"
    cookie_header = response.headers["set-cookie"]
    assert "HttpOnly" in cookie_header
    assert "SameSite=lax" in cookie_header
    assert "Max-Age=1800" in cookie_header
    with auth_context.session_factory() as session:
        user = session.get(User, auth_context.staff_id)
        assert user is not None
        assert user.password_hash != TEST_PASSWORD
        assert user.password_hash.startswith("$argon2id$")
        assert session.scalar(select(AuditLog.action)) == "login_success"


def test_unknown_user_and_wrong_password_have_identical_message(
    auth_context: AuthContext,
) -> None:
    token = csrf_from_login(auth_context.client)
    unknown = login(auth_context.client, "missing@example.invalid", "guess", token)
    wrong = login(auth_context.client, "staff@example.invalid", "wrong-password", token)

    assert unknown.status_code == wrong.status_code == 401
    assert "Username or password is incorrect" in unknown.text
    assert unknown.text == wrong.text
    assert audit_actions(auth_context.session_factory).count("login_failure") == 2


def test_inactive_user_cannot_log_in(auth_context: AuthContext) -> None:
    token = csrf_from_login(auth_context.client)
    response = login(
        auth_context.client,
        "inactive@example.invalid",
        "inactive-test-password",
        token,
    )

    assert response.status_code == 401
    assert "Username or password is incorrect" in response.text


def test_logout_clears_session_and_audits(auth_context: AuthContext) -> None:
    token = csrf_from_login(auth_context.client)
    login(auth_context.client, "staff@example.invalid", TEST_PASSWORD, token)
    home = auth_context.client.get("/")
    logout_match = re.search(r'name="csrf_token" value="([^"]+)"', home.text)
    assert logout_match is not None

    response = auth_context.client.post(
        "/logout", data={"csrf_token": logout_match.group(1)}
    )

    assert response.status_code == 303
    assert "Max-Age=0" in response.headers["set-cookie"]
    assert auth_context.client.get("/").status_code == 303
    logged_out = auth_context.client.get(response.headers["location"])
    assert "You have been logged out." in logged_out.text
    assert audit_actions(auth_context.session_factory)[-1] == "logout"


def test_unauthenticated_requests_redirect_and_tampered_cookie_is_rejected(
    auth_context: AuthContext,
) -> None:
    response = auth_context.client.get("/")
    assert response.status_code == 303
    assert response.headers["location"] == "/login"

    auth_context.client.cookies.set("gst_session", "tampered-cookie")
    tampered = auth_context.client.get("/")
    assert tampered.status_code == 303
    assert tampered.headers["location"] == "/login"


def test_staff_is_denied_admin_page(auth_context: AuthContext) -> None:
    token = csrf_from_login(auth_context.client)
    login(auth_context.client, "staff@example.invalid", TEST_PASSWORD, token)

    response = auth_context.client.get("/admin")

    assert response.status_code == 403


def test_csrf_requires_form_or_header_token(auth_context: AuthContext) -> None:
    token = csrf_from_login(auth_context.client)
    rejected = auth_context.client.post(
        "/login",
        data={"username": "staff@example.invalid", "password": TEST_PASSWORD},
    )
    accepted = auth_context.client.post(
        "/login",
        data={"username": "staff@example.invalid", "password": TEST_PASSWORD},
        headers={"X-CSRF-Token": token},
    )

    assert rejected.status_code == 403
    assert "Request could not be verified" in rejected.text
    assert accepted.status_code == 303


@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE"])
def test_csrf_covers_every_state_changing_method(
    auth_context: AuthContext, method: str
) -> None:
    csrf_from_login(auth_context.client)

    response = auth_context.client.request(method, "/login")

    assert response.status_code == 403


def test_login_rate_limit_blocks_and_success_clears_state(
    auth_context: AuthContext, monkeypatch: pytest.MonkeyPatch
) -> None:
    now = [1_000.0]
    monkeypatch.setattr(login_rate_limiter, "_clock", lambda: now[0])
    token = csrf_from_login(auth_context.client)

    for attempt in range(4):
        failed = login(auth_context.client, "staff@example.invalid", "bad", token)
        assert failed.status_code == 401, attempt
    fifth = login(auth_context.client, "staff@example.invalid", "bad", token)
    assert fifth.status_code == 429
    assert "Too many login attempts" in fifth.text
    assert "login_rate_limit_blocked" in audit_actions(auth_context.session_factory)

    now[0] += 601
    success = login(auth_context.client, "staff@example.invalid", TEST_PASSWORD, token)
    assert success.status_code == 303
    assert not login_rate_limiter.is_blocked("staff@example.invalid", "testclient")


def test_rate_limiter_expires_failures_outside_the_window() -> None:
    now = [0.0]
    limiter = LoginRateLimiter(clock=lambda: now[0])
    for _ in range(4):
        assert not limiter.record_failure("person", "192.0.2.10")
    assert not limiter.is_blocked("PERSON", "192.0.2.11")
    now[0] = 601.0
    assert not limiter.is_blocked("person", "192.0.2.10")


def test_audit_writer_uses_caller_transaction(auth_context: AuthContext) -> None:
    with auth_context.session_factory() as session:
        write_audit(session, auth_context.staff_id, None, "user", "7", "test_event")
        session.rollback()

    with auth_context.session_factory() as session:
        assert session.scalar(select(func.count()).select_from(AuditLog)) == 0


def test_audit_rows_cannot_be_updated_or_deleted(auth_context: AuthContext) -> None:
    with auth_context.session_factory() as session:
        row = AuditLog(entity="user", entity_id="7", action="created")
        session.add(row)
        session.commit()
        row.action = "changed"
        with pytest.raises(ValueError, match="append-only"):
            session.flush()
        session.rollback()

    with auth_context.session_factory() as session:
        row = session.scalar(select(AuditLog))
        assert row is not None
        with pytest.raises(ValueError, match="append-only"):
            session.delete(row)
            session.flush()
        session.rollback()


def test_security_headers_and_pinned_htmx_are_local(auth_context: AuthContext) -> None:
    response = auth_context.client.get("/login")
    asset = auth_context.client.get("/static/htmx.min.js")

    assert response.headers["x-content-type-options"] == "nosniff"
    assert "frame-ancestors 'none'" in response.headers["content-security-policy"]
    assert "default-src 'self'" in response.headers["content-security-policy"]
    assert response.headers["referrer-policy"] == "strict-origin-when-cross-origin"
    assert asset.status_code == 200


def test_session_cookie_secure_flag_comes_from_settings() -> None:
    settings = Settings(
        _env_file=None,
        app_env="test",
        secret_key="test-only-auth-signing-key",
        cookie_secure=True,
    )
    response = Response()

    set_session_cookie(response, new_session(settings), settings)

    assert "Secure" in response.headers["set-cookie"]
