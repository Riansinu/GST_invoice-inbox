"""Approved-only CSV invoice export checks."""

from datetime import date
from decimal import Decimal
from types import SimpleNamespace

from sqlalchemy import select

from app.db.audit import AuditLog
from app.db.documents import Document
from app.db.enums import InvoiceStatus
from app.db.invoices import Invoice
from app.exports.csv_export import invoice_csv


def test_invoice_csv_has_bom_iso_dates_and_escaped_values():
    invoice = SimpleNamespace(
        supplier_name='Acme, "North"', supplier_gstin="27AAPFU0939F1ZV", buyer_gstin=None,
        invoice_no="INV-1", invoice_date=date(2026, 5, 2), place_of_supply_code="27",
        reverse_charge=False, taxable_total=Decimal("0.30"), cgst=Decimal("0.02"),
        sgst=Decimal("0.02"), igst=Decimal("0.00"), cess=Decimal("0.00"),
        round_off=Decimal("0.00"), grand_total=Decimal("0.34"), status="approved",
    )
    value = invoice_csv([invoice])
    assert value.startswith("\ufeff")
    assert '"Acme, ""North"""' in value
    assert "2026-05-02" in value and "0.30" in value


def test_export_contains_approved_and_excludes_rejected(upload_context):
    with upload_context.factory() as session:
        for index, status in enumerate((InvoiceStatus.APPROVED, InvoiceStatus.REJECTED)):
            doc = Document(client_id=upload_context.client_id, fy_id=upload_context.fy_id,
                           original_name=f"{index}.pdf", stored_path="unused", sha256=str(index) * 64,
                           mime="application/pdf", size=5, status=status,
                           uploaded_by=upload_context.user_id)
            session.add(doc)
            session.flush()
            invoice = Invoice(document_id=doc.id, client_id=upload_context.client_id, fy_id=upload_context.fy_id,
                              supplier_name=f"Supplier {index}", invoice_no=f"INV-{index}",
                              invoice_date=date(2026, 5, 1), taxable_total=Decimal("100.00"),
                              cgst=Decimal("9.00"), sgst=Decimal("9.00"), igst=Decimal("0.00"),
                              grand_total=Decimal("118.00"), status=status,
                              rejection_reason="Not valid" if status is InvoiceStatus.REJECTED else None)
            session.add(invoice)
        session.commit()
    response = upload_context.client.get(f"/clients/{upload_context.client_id}/exports/csv?month=2026-05")
    assert response.status_code == 200
    assert response.content.startswith(b"\xef\xbb\xbf")
    assert b"Supplier 0" in response.content and b"Supplier 1" not in response.content
    with upload_context.factory() as session:
        exported = session.scalar(select(Invoice).where(Invoice.invoice_no == "INV-0"))
        assert exported.status is InvoiceStatus.EXPORTED
        assert session.scalar(select(AuditLog.id).where(
            AuditLog.entity_id == str(exported.id), AuditLog.action == "status_change",
            AuditLog.new_value == "exported")) is not None
