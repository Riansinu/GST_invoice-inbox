"""Request-level tests for uploads, extraction, and membership boundaries."""

from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image
from reportlab.pdfgen import canvas
from sqlalchemy import select
from starlette.responses import Response

from app.db.audit import AuditLog
from app.db.documents import Document
from app.db.enums import DocumentStatus
from app.ingest.routes import _detect_mime
from tests.ingest.conftest import UploadContext


def _pdf_bytes() -> bytes:
    buffer = BytesIO()
    page = canvas.Canvas(buffer)
    page.drawString(72, 720, "Synthetic invoice text for extraction")
    page.save()
    return buffer.getvalue()


def _upload(
    context: UploadContext,
    content: bytes,
    filename: str = "invoice.pdf",
) -> Response:
    return context.client.post(
        f"/clients/{context.client_id}/upload",
        data={"csrf_token": context.csrf_token, "fy_id": str(context.fy_id)},
        files={"upload": (filename, content, "application/octet-stream")},
    )


def test_allowed_image_magic_signatures() -> None:
    assert _detect_mime(b"%PDF-1.4") == "application/pdf"
    assert _detect_mime(b"\xff\xd8\xff\xe0") == "image/jpeg"
    assert _detect_mime(b"\x89PNG\r\n\x1a\n") == "image/png"
    assert _detect_mime(b"II*\x00") == "image/tiff"
    assert _detect_mime(b"MM\x00*") == "image/tiff"
    assert _detect_mime(b"MZ executable") is None


def test_valid_pdf_is_queued_without_inline_extraction_and_writes_audit(upload_context: UploadContext) -> None:
    response = _upload(upload_context, _pdf_bytes(), "..\\client-invoice.pdf")
    assert response.status_code == 200
    assert "queued" in response.text
    with upload_context.factory() as session:
        document = session.scalar(select(Document).where(Document.client_id == upload_context.client_id))
        audit = session.scalar(select(AuditLog).where(AuditLog.action == "upload"))
        assert document is not None
        assert document.status is DocumentStatus.QUEUED
        assert document.original_name == "client-invoice.pdf"
        assert document.extraction_method is None
        assert document.ocr_text is None
        assert Path(document.stored_path).is_file()
        assert audit is not None and audit.entity_id == str(document.id)
        stored_bytes = Path(document.stored_path).read_bytes()
    file_response = upload_context.client.get(
        f"/clients/{upload_context.client_id}/documents/{document.id}/file"
    )
    assert file_response.content == stored_bytes


def test_image_upload_is_queued_for_background_ocr(
    upload_context: UploadContext,
) -> None:
    image_data = BytesIO()
    Image.new("RGB", (8, 8), "white").save(image_data, format="JPEG")
    response = _upload(upload_context, image_data.getvalue(), "scan.jpg")
    assert response.status_code == 200
    assert "queued" in response.text
    with upload_context.factory() as session:
        document = session.scalar(select(Document).where(Document.client_id == upload_context.client_id))
        assert document is not None
        assert document.mime == "image/jpeg"
        assert document.extraction_method is None
        assert document.status is DocumentStatus.QUEUED
        assert Path(document.stored_path).is_file()


def test_image_upload_does_not_run_ocr_inline(upload_context: UploadContext,
                                             monkeypatch: pytest.MonkeyPatch) -> None:
    image_data = BytesIO()
    Image.new("RGB", (8, 8), "white").save(image_data, format="JPEG")
    monkeypatch.setattr("app.ingest.pipeline.extract_document_text", lambda *args: pytest.fail("OCR must run in the worker"))
    response = _upload(upload_context, image_data.getvalue(), "scan.jpg")
    assert response.status_code == 200
    assert "queued" in response.text
    with upload_context.factory() as session:
        document = session.scalar(select(Document).where(Document.client_id == upload_context.client_id))
        assert document is not None
        assert document.ocr_text is None
        assert document.extraction_method is None


def test_executable_renamed_pdf_is_rejected(upload_context: UploadContext) -> None:
    response = _upload(upload_context, b"MZ this is not a PDF", "invoice.pdf")
    assert response.status_code == 415
    assert "file type is not supported" in response.text
    assert "upload_error" in response.text or "Upload could not be completed" in response.text


def test_oversize_request_is_rejected_before_upload_processing(upload_context: UploadContext) -> None:
    oversized = b"%PDF-" + b"x" * (1024 * 1024 + 70 * 1024)
    response = _upload(upload_context, oversized)
    assert response.status_code == 413
    assert "exceeds the configured size limit" in response.text


def test_original_filename_is_sanitized(upload_context: UploadContext) -> None:
    response = _upload(upload_context, b"%PDF-1.4 synthetic", filename="..\\..\\private\u0000.pdf")
    assert response.status_code == 200
    with upload_context.factory() as session:
        document = session.scalar(select(Document).where(Document.client_id == upload_context.client_id))
        assert document is not None
        assert document.original_name == "private.pdf"
        assert "/" not in document.original_name and "\\" not in document.original_name


def test_request_logs_do_not_include_secret_password_or_api_key(upload_context: UploadContext, caplog) -> None:
    secret = upload_context.settings.secret_key
    password = "password-that-must-not-be-logged"
    api_key = "api-key-that-must-not-be-logged"
    upload_context.settings.anthropic_api_key = api_key
    token = upload_context.csrf_token
    with caplog.at_level("INFO"):
        upload_context.client.post(
            "/login", data={"username": "nobody@example.invalid", "password": password,
                            "csrf_token": token},
        )
    assert secret not in caplog.text
    assert password not in caplog.text
    assert api_key not in caplog.text


def test_corrupt_pdf_is_saved_queued_for_worker_failure_handling(upload_context: UploadContext) -> None:
    response = _upload(upload_context, b"%PDF-1.4\ncorrupt body")
    assert response.status_code == 200
    assert "queued" in response.text
    with upload_context.factory() as session:
        document = session.scalar(select(Document).where(Document.client_id == upload_context.client_id))
        assert document is not None
        assert document.status is DocumentStatus.QUEUED
        assert document.error is None
        assert Path(document.stored_path).is_file()


def test_nonmember_gets_404_for_client_page_and_document_file(upload_context: UploadContext) -> None:
    page_response = upload_context.client.get(f"/clients/{upload_context.outsider_client_id}")
    file_response = upload_context.client.get(
        f"/clients/{upload_context.outsider_client_id}/documents/"
        f"{upload_context.outsider_document_id}/file"
    )
    assert page_response.status_code == 404
    assert file_response.status_code == 404


def test_unauthenticated_client_and_file_pages_redirect(upload_context: UploadContext) -> None:
    upload_context.client.cookies.clear()
    client_response = upload_context.client.get("/clients")
    file_response = upload_context.client.get(
        f"/clients/{upload_context.outsider_client_id}/documents/"
        f"{upload_context.outsider_document_id}/file"
    )
    assert client_response.status_code == 303
    assert client_response.headers["location"] == "/login"
    assert file_response.status_code == 303
    assert file_response.headers["location"] == "/login"
