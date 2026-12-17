"""Authenticated review route checks."""

from decimal import Decimal

from sqlalchemy import select

from app.db.audit import AuditLog
from app.db.documents import Document
from app.db.enums import DocumentStatus, InvoiceStatus, ValidationSeverity
from app.db.invoices import Invoice, LineItem
from app.db.validation import ValidationResult


def _invoice(context):
    with context.factory() as session:
        doc = Document(client_id=context.client_id, fy_id=context.fy_id, original_name="invoice.pdf",
                       stored_path="missing.pdf", sha256="c" * 64, mime="application/pdf", size=12,
                       status=DocumentStatus.NEEDS_REVIEW)
        session.add(doc)
        session.flush()
        invoice = Invoice(document_id=doc.id, client_id=context.client_id, fy_id=context.fy_id,
                          supplier_name="Old supplier", invoice_no="INV-1", invoice_no_norm="INV1",
                          taxable_total=Decimal("100.00"), cgst=Decimal("9.00"), sgst=Decimal("9.00"),
                          igst=Decimal("0.00"), grand_total=Decimal("118.00"), status=InvoiceStatus.NEEDS_REVIEW)
        session.add(invoice)
        session.commit()
        return invoice.id, doc.id


def test_review_edit_writes_field_audit(upload_context):
    invoice_id, doc_id = _invoice(upload_context)
    response = upload_context.client.post(
        f"/clients/{upload_context.client_id}/invoices/{invoice_id}/save",
        data={"csrf_token": upload_context.csrf_token, "supplier_name": "New supplier",
              "invoice_no": "INV-1", "taxable_total": "100.00", "cgst": "9.00",
              "sgst": "9.00", "igst": "0.00", "grand_total": "118.00"},
    )
    assert response.status_code == 303
    with upload_context.factory() as session:
        audit = session.scalar(select(AuditLog).where(AuditLog.entity_id == str(invoice_id),
                                                       AuditLog.action == "field_edit"))
        assert audit is not None and audit.field == "supplier_name"
    assert upload_context.client.get(f"/clients/{upload_context.client_id}/documents/{doc_id}/review").status_code == 200


def test_review_cross_client_is_not_found(upload_context):
    response = upload_context.client.get(
        f"/clients/{upload_context.outsider_client_id}/documents/{upload_context.outsider_document_id}/review"
    )
    assert response.status_code == 404


def test_reject_requires_reason(upload_context):
    invoice_id, _ = _invoice(upload_context)
    response = upload_context.client.post(
        f"/clients/{upload_context.client_id}/invoices/{invoice_id}/reject",
        data={"csrf_token": upload_context.csrf_token, "reason": " "},
    )
    assert response.status_code == 400


def test_reject_with_reason_changes_invoice_and_audits(upload_context):
    invoice_id, doc_id = _invoice(upload_context)
    response = upload_context.client.post(
        f"/clients/{upload_context.client_id}/invoices/{invoice_id}/reject",
        data={"csrf_token": upload_context.csrf_token, "reason": "Supplier mismatch"},
    )
    assert response.status_code == 303
    with upload_context.factory() as session:
        invoice = session.get(Invoice, invoice_id)
        document = session.get(Document, doc_id)
        assert invoice.status is InvoiceStatus.REJECTED and invoice.rejection_reason == "Supplier mismatch"
        assert document.status is DocumentStatus.REJECTED
        assert session.scalar(select(AuditLog.id).where(
            AuditLog.entity_id == str(invoice_id), AuditLog.action == "status_change",
            AuditLog.new_value == "rejected")) is not None


def test_approval_is_blocked_by_unresolved_error(upload_context):
    invoice_id, _ = _invoice(upload_context)
    with upload_context.factory() as session:
        session.add(ValidationResult(invoice_id=invoice_id, rule_code="TEST_ERROR",
                                     severity=ValidationSeverity.ERROR, message="Fix this first."))
        session.commit()
    response = upload_context.client.post(
        f"/clients/{upload_context.client_id}/invoices/{invoice_id}/approve",
        data={"csrf_token": upload_context.csrf_token},
    )
    assert response.status_code == 409


def test_approval_override_is_audited(upload_context):
    invoice_id, doc_id = _invoice(upload_context)
    with upload_context.factory() as session:
        session.add(ValidationResult(invoice_id=invoice_id, rule_code="TEST_ERROR",
                                     severity=ValidationSeverity.ERROR, message="Fix this first."))
        session.commit()
    response = upload_context.client.post(
        f"/clients/{upload_context.client_id}/invoices/{invoice_id}/approve",
        data={"csrf_token": upload_context.csrf_token, "override_reason": "Reviewed source document"},
    )
    assert response.status_code == 303
    with upload_context.factory() as session:
        assert session.scalar(select(AuditLog).where(
            AuditLog.entity_id == str(invoice_id), AuditLog.action == "approval_override")) is not None
        assert session.scalar(select(AuditLog).where(
            AuditLog.entity_id == str(invoice_id), AuditLog.action == "approve")) is not None
        invoice = session.get(Invoice, invoice_id)
        document = session.get(Document, doc_id)
        assert invoice.status is InvoiceStatus.APPROVED and document.status is DocumentStatus.APPROVED


def test_editing_approved_invoice_reopens_review(upload_context):
    invoice_id, doc_id = _invoice(upload_context)
    with upload_context.factory() as session:
        invoice = session.get(Invoice, invoice_id)
        document = session.get(Document, doc_id)
        invoice.status = InvoiceStatus.APPROVED
        document.status = DocumentStatus.APPROVED
        session.commit()
    response = upload_context.client.post(
        f"/clients/{upload_context.client_id}/invoices/{invoice_id}/save",
        data={"csrf_token": upload_context.csrf_token, "supplier_name": "Edited supplier",
              "invoice_no": "INV-1", "taxable_total": "100.00", "cgst": "9.00",
              "sgst": "9.00", "igst": "0.00", "grand_total": "118.00"},
    )
    assert response.status_code == 303
    with upload_context.factory() as session:
        assert session.get(Invoice, invoice_id).status is InvoiceStatus.NEEDS_REVIEW
        assert session.get(Document, doc_id).status is DocumentStatus.NEEDS_REVIEW


def test_zero_rate_is_stored_as_decimal_and_rendered(upload_context):
    invoice_id, _ = _invoice(upload_context)
    with upload_context.factory() as session:
        session.add(LineItem(invoice_id=invoice_id, position=0, taxable_value=Decimal("100.00"),
                             tax_rate=Decimal(0), qty=Decimal(1), description="Zero rated item"))
        session.commit()
    response = upload_context.client.get(
        f"/clients/{upload_context.client_id}/documents/{_invoice_document_id(upload_context, invoice_id)}/review"
    )
    assert response.status_code == 200
    assert 'name="line_rate_0" value="0.000000"' in response.text
    assert 'name="cgst" value="0.00"' not in response.text
    with upload_context.factory() as session:
        value = session.scalar(select(LineItem.tax_rate).where(LineItem.invoice_id == invoice_id))
        assert isinstance(value, Decimal) and value == Decimal("0.000000")


def test_review_table_shows_and_saves_hsn_quantity_and_unit(upload_context):
    invoice_id, doc_id = _invoice(upload_context)
    with upload_context.factory() as session:
        session.add(LineItem(invoice_id=invoice_id, position=1, taxable_value=Decimal("100.00"),
                             tax_rate=Decimal(18), qty=Decimal(2), unit="pcs",
                             hsn="7318", description="Washer"))
        session.commit()
    page = upload_context.client.get(
        f"/clients/{upload_context.client_id}/documents/{doc_id}/review"
    )
    assert page.status_code == 200
    assert all(header in page.text for header in ("HSN", "Quantity", "Unit"))
    response = upload_context.client.post(
        f"/clients/{upload_context.client_id}/invoices/{invoice_id}/save",
        data={"csrf_token": upload_context.csrf_token, "supplier_name": "Old supplier",
              "invoice_no": "INV-1", "taxable_total": "100.00", "cgst": "9.00",
              "sgst": "9.00", "igst": "0.00", "grand_total": "118.00", "line_count": "1",
              "line_description_0": "Washer", "line_hsn_0": "7318", "line_quantity_0": "3",
              "line_unit_0": "pcs", "line_taxable_0": "100.00", "line_rate_0": "18"},
    )
    assert response.status_code == 303
    with upload_context.factory() as session:
        line = session.scalar(select(LineItem).where(LineItem.invoice_id == invoice_id))
        assert line is not None and line.position == 0
        assert line.hsn == "7318" and line.qty == Decimal("3.000000") and line.unit == "pcs"
        audit = list(session.scalars(select(AuditLog).where(
            AuditLog.entity_id == str(line.id), AuditLog.action == "field_edit"
        )))
        assert {row.field for row in audit} >= {"qty", "position"}


def _invoice_document_id(context, invoice_id):
    with context.factory() as session:
        return session.get(Invoice, invoice_id).document_id
