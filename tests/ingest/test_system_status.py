"""Operational endpoint health and administrator-only system status page."""

import time

from fastapi.testclient import TestClient

from app.auth.sessions import sign_session
from app.db.enums import UserRole
from app.db.users import User
from app.main import create_app


def test_healthy_status_includes_database_worker_tesseract_and_extractor(upload_context) -> None:
    context = upload_context
    app = create_app(settings=context.settings,
                     session_factory=context.factory, start_worker=True)
    with TestClient(app) as client:
        deadline = time.monotonic() + 2
        while app.state.worker.heartbeat_at is None and time.monotonic() < deadline:
            time.sleep(0.01)
        response = client.get("/health")
        status = response.json()
        assert status["database"]["available"] is True
        assert status["worker"]["running"] is True
        assert status["extractor"]["mode"] == "regex"
        assert response.status_code == (200 if status["tesseract"]["available"] else 503)


def test_system_status_is_admin_only_and_shows_operational_counts(upload_context) -> None:
    staff_response = upload_context.client.get("/admin/system")
    assert staff_response.status_code == 403
    with upload_context.factory.begin() as session:
        staff = session.get(User, upload_context.user_id)
        staff.role = UserRole.ADMIN
    upload_context.client.cookies.set(
        "gst_session",
        sign_session(upload_context.settings,
                     {"user_id": upload_context.user_id,
                      "csrf_token": upload_context.csrf_token}),
    )
    response = upload_context.client.get("/admin/system")
    assert response.status_code == 200
    assert "Queue depth" in response.text
    assert "queued" in response.text
    assert "Version: 0.1.0" in response.text
    assert "No recent processing errors" in response.text
