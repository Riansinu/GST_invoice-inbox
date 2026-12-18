"""Inbox filtering and bulk upload behavior."""

from app.db.documents import Document
from app.db.enums import DocumentStatus


def test_inbox_filters_documents_to_member_client(upload_context):
    with upload_context.factory() as session:
        session.add(Document(client_id=upload_context.client_id, fy_id=upload_context.fy_id,
                             original_name="filter-me.pdf", stored_path="missing", sha256="b" * 64,
                             mime="application/pdf", size=5, status=DocumentStatus.QUEUED))
        session.commit()
    response = upload_context.client.get(f"/clients/{upload_context.client_id}/inbox?status=queued")
    assert response.status_code == 200
    assert "filter-me.pdf" in response.text
    assert "private.pdf" not in response.text


def test_bulk_upload_reports_each_file(upload_context):
    response = upload_context.client.post(
        f"/clients/{upload_context.client_id}/upload/bulk",
        data={"fy_id": str(upload_context.fy_id), "csrf_token": upload_context.csrf_token},
        files=[("uploads", ("ok.pdf", b"%PDF-1.4 sample", "application/pdf")),
               ("uploads", ("bad.txt", b"not a document", "text/plain"))],
    )
    assert response.status_code == 200
    assert "Accepted" in response.text and "Rejected" in response.text
    assert "bad.txt" in response.text and "ok.pdf" in response.text


def test_inbox_shows_client_scoped_export_navigation_and_month(upload_context):
    response = upload_context.client.get(
        f"/clients/{upload_context.client_id}/inbox?month=2026-08"
    )
    assert response.status_code == 200
    assert f"/clients/{upload_context.client_id}/exports/csv" in response.text
    assert f"/clients/{upload_context.client_id}/exports/tally.xml" in response.text
    assert f"/clients/{upload_context.client_id}/register" in response.text
    assert 'name="month" value="2026-08"' in response.text
    assert "approved invoices only" in response.text.lower()
