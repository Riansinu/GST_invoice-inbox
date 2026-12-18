"""The shared page chrome and list empty states are consistent."""

from sqlalchemy import select

from app.auth.sessions import sign_session
from app.db.enums import UserRole
from app.db.users import User


def test_authenticated_pages_share_home_clients_and_logout_navigation(upload_context) -> None:
    context = upload_context
    paths = [
        "/", "/clients", f"/clients/{context.client_id}",
        f"/clients/{context.client_id}/inbox", f"/clients/{context.client_id}/dashboard",
        f"/clients/{context.client_id}/audit", f"/clients/{context.client_id}/register?month=2026-05",
    ]
    for path in paths:
        response = context.client.get(path)
        assert response.status_code == 200, f"{path}: {response.status_code}"
        assert 'href="/">Home</a>' in response.text
        assert 'href="/clients">Clients</a>' in response.text
        assert 'action="/logout"' in response.text


def test_admin_pages_share_admin_navigation_and_clients_is_styled(upload_context) -> None:
    context = upload_context
    with context.factory.begin() as session:
        user = session.get(User, context.user_id)
        user.role = UserRole.ADMIN
    context.client.cookies.set(
        "gst_session",
        sign_session(context.settings, {"user_id": context.user_id,
                                        "csrf_token": context.csrf_token}),
    )
    for path in ("/admin", "/admin/dashboard", "/admin/system"):
        response = context.client.get(path)
        assert response.status_code == 200
        assert 'href="/admin">Admin</a>' in response.text
        assert 'href="/clients">Clients</a>' in response.text
    clients = context.client.get("/clients")
    assert "card" in clients.text and "client-list" in clients.text


def test_empty_client_and_inbox_lists_have_plain_messages(upload_context) -> None:
    context = upload_context
    inbox = context.client.get(f"/clients/{context.client_id}/inbox")
    assert "Your inbox is empty." in inbox.text
    with context.factory.begin() as session:
        session.add(User(username="unassigned", password_hash="test-hash", role=UserRole.STAFF))
        session.flush()
        unassigned_id = session.scalar(select(User.id).where(User.username == "unassigned"))
    context.client.cookies.set(
        "gst_session",
        sign_session(context.settings, {"user_id": unassigned_id,
                                        "csrf_token": context.csrf_token}),
    )
    response = context.client.get("/clients")
    assert "No client workspaces are assigned" in response.text
