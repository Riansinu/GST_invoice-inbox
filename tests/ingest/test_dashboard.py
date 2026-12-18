"""Dashboard status totals and client isolation."""

from app.db.documents import Document
from app.db.enums import DocumentStatus, UserRole
from app.db.users import User


def test_dashboard_counts_statuses_for_member_client(upload_context):
    with upload_context.factory() as session:
        session.add_all([
            Document(client_id=upload_context.client_id, fy_id=upload_context.fy_id,
                     original_name="failed.pdf", stored_path="missing", sha256="d" * 64,
                     mime="application/pdf", size=1, status=DocumentStatus.FAILED, error="Unreadable"),
            Document(client_id=upload_context.client_id, fy_id=upload_context.fy_id,
                     original_name="queued.pdf", stored_path="missing", sha256="e" * 64,
                     mime="application/pdf", size=1, status=DocumentStatus.QUEUED),
        ])
        session.commit()
    response = upload_context.client.get(f"/clients/{upload_context.client_id}/dashboard")
    assert response.status_code == 200
    assert "failed.pdf" in response.text
    assert "queued" in response.text and "failed" in response.text
    assert "private.pdf" not in response.text


def test_dashboard_cannot_access_another_client(upload_context):
    response = upload_context.client.get(f"/clients/{upload_context.outsider_client_id}/dashboard")
    assert response.status_code == 404


def test_admin_overview_requires_admin_role(upload_context):
    denied = upload_context.client.get("/admin/dashboard")
    assert denied.status_code == 403
    with upload_context.factory() as session:
        user = session.get(User, upload_context.user_id)
        user.role = UserRole.ADMIN
        session.commit()
    allowed = upload_context.client.get("/admin/dashboard")
    assert allowed.status_code == 200
    assert "North Client" in allowed.text and "South Client" in allowed.text


def test_dashboard_shows_client_scoped_export_navigation_and_month(upload_context):
    response = upload_context.client.get(
        f"/clients/{upload_context.client_id}/dashboard?month=2026-08"
    )
    assert response.status_code == 200
    assert f"/clients/{upload_context.client_id}/exports/csv" in response.text
    assert f"/clients/{upload_context.client_id}/exports/tally.xml" in response.text
    assert f"/clients/{upload_context.client_id}/register" in response.text
    assert 'name="month" value="2026-08"' in response.text
    assert "approved invoices only" in response.text.lower()
