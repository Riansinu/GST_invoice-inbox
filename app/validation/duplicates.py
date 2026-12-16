"""Indexed, client-scoped lookup for duplicate validation context."""

import re

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.db.documents import Document
from app.db.enums import InvoiceStatus
from app.db.invoices import Invoice
from app.validation.results import DuplicateTarget


def normalize_invoice_number(value: str | None) -> str | None:
    """Uppercase and remove separators, retaining every letter and digit."""
    if value is None:
        return None
    normalized = re.sub(r"[^A-Z0-9]", "", value.upper())
    return normalized or None


def _earlier_than_current(invoice: Invoice, document: Document):
    """Build SQL ordering predicate matching created_at then invoice ID."""
    current_document = invoice.document
    created_at = current_document.created_at
    return or_(
        Document.created_at < created_at,
        and_(Document.created_at == created_at, Invoice.id < invoice.id),
    )


def _find_first(
    session: Session,
    invoice: Invoice,
    *conditions: object,
) -> DuplicateTarget | None:
    query = (
        select(Invoice, Document)
        .join(Document, Invoice.document_id == Document.id)
        .where(
            Invoice.client_id == invoice.client_id,
            Invoice.id != invoice.id,
            Invoice.status != InvoiceStatus.REJECTED,
            _earlier_than_current(invoice, invoice.document),
            *conditions,
        )
        .order_by(Document.created_at, Invoice.id)
        .limit(1)
    )
    match = session.execute(query).first()
    if match is None:
        return None
    earlier, document = match
    return DuplicateTarget(
        invoice_id=earlier.id,
        supplier=earlier.supplier_name or earlier.supplier_gstin,
        invoice_no=earlier.invoice_no,
        invoice_date=earlier.invoice_date,
        uploaded_at=document.created_at,
    )


def duplicate_targets(session: Session, invoice: Invoice) -> dict[str, DuplicateTarget | None]:
    """Find first-seen duplicate targets using the schema's lookup indexes."""
    normalized = normalize_invoice_number(invoice.invoice_no)
    invoice.invoice_no_norm = normalized
    document = invoice.document
    hash_target = None
    if document is not None and document.sha256:
        hash_target = _find_first(
            session, invoice, Document.sha256 == document.sha256
        )

    invoice_target = None
    if normalized and invoice.supplier_gstin:
        invoice_target = _find_first(
            session,
            invoice,
            Invoice.fy_id == invoice.fy_id,
            Invoice.supplier_gstin == invoice.supplier_gstin,
            Invoice.invoice_no_norm == normalized,
        )

    soft_target = None
    if invoice.supplier_gstin and invoice.invoice_date and invoice.grand_total is not None:
        soft_target = _find_first(
            session,
            invoice,
            Invoice.supplier_gstin == invoice.supplier_gstin,
            Invoice.invoice_date == invoice.invoice_date,
            Invoice.grand_total == invoice.grand_total,
            Invoice.invoice_no_norm != normalized,
        )
    return {
        "duplicate_hash": hash_target,
        "duplicate_invoice": invoice_target,
        "duplicate_soft": soft_target,
    }
