"""Tests for background document processing and workflow transitions."""

import time
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from reportlab.pdfgen import canvas
from sqlalchemy import select

from app.db.audit import AuditLog
from app.db.documents import Document
from app.db.enums import DocumentStatus, InvoiceStatus
from app.db.invoices import Invoice
from app.extraction.ocr import OCRPage, OCRResult
from app.ingest.pipeline import (
    BackgroundWorker,
    _derived_line_taxes,
    claim_next_document,
    process_document,
    recover_stuck_documents,
)
from app.ingest.status import transition_status
from app.main import create_app
from tests.ingest.conftest import UploadContext

_INVOICE_TEXT = """Tax Invoice
Supplier: Acme Tools
Supplier GSTIN: 27AAPFU0939F1ZV
Buyer GSTIN: 27AAPFU0939F1ZV
Invoice No: SI-2026-1234
Invoice Date: 01/05/2026
Place of Supply: 27
Item 1 Description: Steel washer HSN: 7318
Qty: 1 Unit: pcs Unit Price: 100.00 Discount: 0.00 Rate: 18% Taxable: 100.00
Taxable Value: 100.00
CGST: 9.00
SGST: 9.00
IGST: 0.00
Grand Total: 118.00
"""


def _queue_document(context: UploadContext) -> int:
    path = context.settings.data_dir / "queued.pdf"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"synthetic pipeline document")
    with context.factory.begin() as session:
        document = Document(
            client_id=context.client_id,
            fy_id=context.fy_id,
            original_name="pipeline.pdf",
            stored_path=str(path),
            sha256="f" * 64,
            mime="application/pdf",
            size=26,
            status=DocumentStatus.QUEUED,
            uploaded_by=context.user_id,
        )
        session.add(document)
        session.flush()
        return document.id


def _ocr_result(text: str = _INVOICE_TEXT, confidence: float | None = None) -> OCRResult:
    page = OCRPage(1, text, "text_layer", confidence, 1.0)
    return OCRResult(text, confidence, "text_layer", (page,))


def _pdf_bytes() -> bytes:
    buffer = BytesIO()
    page = canvas.Canvas(buffer)
    page.drawString(72, 720, "Synthetic invoice content for background extraction")
    page.save()
    return buffer.getvalue()


def test_line_tax_derivation_splits_by_supply_and_rounds_half_up() -> None:
    assert _derived_line_taxes(
        Decimal("100.00"), Decimal(18), "27AAPFU0939F1ZV", "27", None
    ) == (Decimal("9.00"), Decimal("9.00"), Decimal("0.00"))
    assert _derived_line_taxes(
        Decimal("100.00"), Decimal(18), "27AAPFU0939F1ZV", "29", None
    ) == (Decimal("0.00"), Decimal("0.00"), Decimal("18.00"))
    assert _derived_line_taxes(
        Decimal("1.00"), Decimal(1), "27AAPFU0939F1ZV", "27", None
    ) == (Decimal("0.01"), Decimal("0.01"), Decimal("0.00"))


def _run_queued(context: UploadContext, requested_id: int) -> None:
    with context.factory.begin() as session:
        document_id = claim_next_document(session, requested_id)
    assert document_id == requested_id
    process_document(context.factory, document_id, context.settings)


def test_pipeline_happy_path_persists_invoice_validates_and_audits(
    upload_context: UploadContext, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.ingest import pipeline

    response = upload_context.client.post(
        f"/clients/{upload_context.client_id}/upload",
        data={"csrf_token": upload_context.csrf_token, "fy_id": str(upload_context.fy_id)},
        files={"upload": ("invoice.pdf", _pdf_bytes(), "application/pdf")},
    )
    assert response.status_code == 200 and "queued" in response.text
    with upload_context.factory() as session:
        document_id = session.scalar(select(Document.id).where(
            Document.client_id == upload_context.client_id
        ).order_by(Document.id.desc()))
    assert document_id is not None
    monkeypatch.setattr(pipeline, "extract_document_text", lambda *args: _ocr_result())
    _run_queued(upload_context, document_id)
    with upload_context.factory() as session:
        document = session.get(Document, document_id)
        invoice = session.scalar(select(Invoice).where(Invoice.document_id == document_id))
        assert invoice is not None
        actions = list(session.scalars(select(AuditLog.action).where(
            AuditLog.entity_id.in_([str(document_id), str(invoice.id)])
        )))
        assert document is not None and document.status is DocumentStatus.READY
        assert invoice.status is InvoiceStatus.READY
        assert invoice.grand_total == 118
        assert invoice.supplier_name == "Acme Tools"
        assert invoice.buyer_gstin == "27AAPFU0939F1ZV"
        line = invoice.line_items[0]
        assert line.description == "Steel washer"
        assert line.hsn == "7318"
        assert line.unit == "pcs"
        assert line.tax_source == "derived"
        assert line.cgst == line.sgst == 9
        assert "status_change" in actions


def test_pipeline_marks_unique_checksum_gated_ocr_gstin_repair(
    upload_context: UploadContext, monkeypatch: pytest.MonkeyPatch, caplog
) -> None:
    from app.ingest import pipeline

    document_id = _queue_document(upload_context)
    misread = "27AA8CT1332L1ZE"
    corrected_text = _INVOICE_TEXT.replace("Supplier GSTIN: 27AAPFU0939F1ZV",
                                           f"Supplier GSTIN: {misread}")
    monkeypatch.setattr(
        pipeline, "extract_document_text",
        lambda *args: OCRResult(corrected_text, 90.0, "tesseract",
                                (OCRPage(1, corrected_text, "tesseract", 90.0, 1.0),)),
    )
    _run_queued(upload_context, document_id)
    with upload_context.factory() as session:
        document = session.get(Document, document_id)
        invoice = session.scalar(select(Invoice).where(Invoice.document_id == document_id))
        assert invoice is not None and invoice.supplier_gstin == "27AABCT1332L1ZE"
        assert document is not None and document.extraction_method == "tesseract+ocr_corrected"
        assert "GSTIN OCR correction accepted by checksum" in caplog.text


def test_low_ocr_confidence_forces_needs_review(
    upload_context: UploadContext, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.ingest import pipeline

    document_id = _queue_document(upload_context)
    monkeypatch.setattr(pipeline, "extract_document_text", lambda *args: _ocr_result(confidence=10))
    _run_queued(upload_context, document_id)
    with upload_context.factory() as session:
        document = session.get(Document, document_id)
        invoice = session.scalar(select(Invoice).where(Invoice.document_id == document_id))
        assert document is not None and document.status is DocumentStatus.NEEDS_REVIEW
        assert document.error and "below the 50.0 review threshold" in document.error
        assert invoice is not None and invoice.status is InvoiceStatus.NEEDS_REVIEW


def test_extraction_failure_is_visible_retry_requeues_and_succeeds(
    upload_context: UploadContext, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.ingest import pipeline

    document_id = _queue_document(upload_context)
    monkeypatch.setattr(pipeline, "extract_document_text", lambda *args: (_ for _ in ()).throw(RuntimeError("reader crashed")))
    _run_queued(upload_context, document_id)
    with upload_context.factory() as session:
        failed = session.get(Document, document_id)
        assert failed is not None and failed.status is DocumentStatus.FAILED
        assert "reader crashed" in (failed.error or "")

    response = upload_context.client.post(
        f"/clients/{upload_context.client_id}/documents/{document_id}/retry",
        data={"csrf_token": upload_context.csrf_token},
    )
    assert response.status_code == 303
    with upload_context.factory() as session:
        retry_audit = session.scalar(select(AuditLog).where(
            AuditLog.entity_id == str(document_id), AuditLog.action == "status_change",
            AuditLog.new_value == "queued"))
        assert retry_audit is not None and retry_audit.old_value == "failed"
    monkeypatch.setattr(pipeline, "extract_document_text", lambda *args: _ocr_result())
    _run_queued(upload_context, document_id)
    with upload_context.factory() as session:
        succeeded = session.get(Document, document_id)
        assert succeeded is not None and succeeded.status is DocumentStatus.READY


def test_startup_recovery_requeues_stale_processing_documents(
    upload_context: UploadContext,
) -> None:
    document_id = _queue_document(upload_context)
    with upload_context.factory.begin() as session:
        document = session.get(Document, document_id)
        transition_status(session, document, DocumentStatus.PROCESSING)
        document.processing_started_at = datetime.now(UTC) - timedelta(hours=1)
    assert recover_stuck_documents(upload_context.factory, timeout_seconds=60) == 1
    with upload_context.factory() as session:
        document = session.get(Document, document_id)
        assert document is not None and document.status is DocumentStatus.QUEUED
        assert document.error and "interrupted" in document.error


def test_illegal_status_transition_is_rejected(upload_context: UploadContext) -> None:
    document_id = _queue_document(upload_context)
    with upload_context.factory.begin() as session:
        document = session.get(Document, document_id)
        with pytest.raises(ValueError, match="Illegal status transition"):
            transition_status(session, document, DocumentStatus.READY)


def test_worker_thread_starts_and_stops_without_leaking(upload_context: UploadContext) -> None:
    worker = BackgroundWorker(upload_context.factory, upload_context.settings)
    worker.start()
    deadline = time.monotonic() + 2
    while worker.heartbeat_at is None and time.monotonic() < deadline:
        time.sleep(0.01)
    assert worker.alive
    assert worker.heartbeat_at is not None
    worker.stop()
    assert not worker.alive


def test_app_factory_worker_lifecycle_and_health_heartbeat(
    upload_context: UploadContext,
) -> None:
    app = create_app(
        settings=upload_context.settings,
        session_factory=upload_context.factory,
        start_worker=True,
    )
    with TestClient(app) as client:
        health = client.get("/health").json()
        assert health["worker"]["running"] is True
        assert health["worker"]["heartbeat_at"] is not None
    assert app.state.worker.alive is False


