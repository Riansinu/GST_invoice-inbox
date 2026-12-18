"""Claim queued uploads and turn them into validated invoices."""

import logging
import threading
from datetime import UTC, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings
from app.db.documents import Document
from app.db.enums import DocumentStatus, InvoiceStatus
from app.db.invoices import Invoice, LineItem
from app.extraction.ocr import extract_document_text
from app.extraction.parser_regex import parse_invoice_text
from app.ingest.status import transition_status
from app.validation.duplicates import normalize_invoice_number
from app.validation.engine import validate_invoice
from app.validation.states import state_code_for_name

logger = logging.getLogger("gst_inbox.worker")


def _aware(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value


def claim_next_document(session: Session, requested_id: int | None = None) -> int | None:
    """Atomically move the oldest queued document, or a requested row, to processing."""
    statement = select(Document.id).where(Document.status == DocumentStatus.QUEUED)
    if requested_id is not None:
        statement = statement.where(Document.id == requested_id)
    document_id = session.scalar(
        statement
        .order_by(Document.created_at, Document.id)
        .limit(1)
    )
    if document_id is None:
        return None
    document = session.get(Document, document_id)
    transition_status(session, document, DocumentStatus.PROCESSING)
    session.flush()
    logger.info("claimed document", extra={"document_id": document_id})
    return document_id


def _place_of_supply_code(value: str | None) -> str | None:
    if not value:
        return None
    cleaned = " ".join(value.split())
    if len(cleaned) == 2 and cleaned.isdigit():
        return cleaned
    return state_code_for_name(cleaned)


def _derived_line_taxes(
    taxable_value: Decimal,
    tax_rate: Decimal | None,
    supplier_gstin: str | None,
    place_of_supply: str | None,
    buyer_gstin: str | None,
) -> tuple[Decimal, Decimal, Decimal]:
    """Calculate line GST from its printed rate and split by known supply states."""
    zero = Decimal("0.00")
    if tax_rate is None:
        return zero, zero, zero
    rate_tax = (taxable_value * tax_rate / Decimal(100)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    supplier_state = supplier_gstin[:2] if supplier_gstin and len(supplier_gstin) >= 2 else None
    pos_state = place_of_supply or (buyer_gstin[:2] if buyer_gstin and len(buyer_gstin) >= 2 else None)
    if supplier_state and pos_state and supplier_state == pos_state:
        half = (taxable_value * tax_rate / Decimal(200)).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        return half, half, zero
    if supplier_state and pos_state:
        return zero, zero, rate_tax
    return zero, zero, zero


def _persist_parsed_invoice(
    session: Session,
    document: Document,
    settings: Settings,
) -> Invoice:
    content = Path(document.stored_path).read_bytes()
    extracted = extract_document_text(content, document.mime, settings)
    if not extracted.text.strip():
        raise RuntimeError(extracted.error or "No readable text was found in this document.")
    is_ocr = bool(extracted.method and ("tesseract" in extracted.method or "ocr" in extracted.method))
    parsed_result = parse_invoice_text(extracted.text, is_ocr=is_ocr)
    parsed = parsed_result.invoice
    invoice = Invoice(
        document_id=document.id,
        client_id=document.client_id,
        fy_id=document.fy_id,
        supplier_name=parsed.supplier_name,
        supplier_gstin=parsed.supplier_gstin,
        buyer_gstin=parsed.buyer_gstin,
        invoice_no=parsed.invoice_no,
        invoice_no_norm=normalize_invoice_number(parsed.invoice_no),
        invoice_date=parsed.invoice_date,
        place_of_supply_code=_place_of_supply_code(parsed.place_of_supply),
        taxable_total=parsed.taxable_total,
        cgst=parsed.cgst or Decimal("0.00"),
        sgst=parsed.sgst or Decimal("0.00"),
        igst=parsed.igst or Decimal("0.00"),
        grand_total=parsed.grand_total,
        status=InvoiceStatus.PROCESSING,
    )
    session.add(invoice)
    session.flush()
    for position, line in enumerate(parsed.line_items, start=1):
        if line.taxable_value is None:
            continue
        printed = any(value is not None for value in (line.cgst, line.sgst, line.igst, line.cess))
        if printed:
            line_cgst = line.cgst or Decimal("0.00")
            line_sgst = line.sgst or Decimal("0.00")
            line_igst = line.igst or Decimal("0.00")
            line_cess = line.cess or Decimal("0.00")
            tax_source = "printed"
        else:
            line_cgst, line_sgst, line_igst = _derived_line_taxes(
                line.taxable_value,
                line.tax_rate,
                parsed.supplier_gstin,
                invoice.place_of_supply_code,
                parsed.buyer_gstin,
            )
            line_cess = Decimal("0.00")
            tax_source = "derived"
        session.add(LineItem(
            invoice_id=invoice.id,
            position=position,
            description=line.description,
            hsn=line.hsn,
            qty=line.quantity,
            unit=line.unit,
            rate=line.unit_price,
            discount=line.discount or Decimal("0.00"),
            taxable_value=line.taxable_value,
            tax_rate=line.tax_rate,
            cgst=line_cgst,
            sgst=line_sgst,
            igst=line_igst,
            cess=line_cess,
            tax_source=tax_source,
        ))
    document.ocr_text = extracted.text
    document.extraction_method = extracted.method
    if parsed_result.ocr_corrected_fields:
        document.extraction_method = f"{extracted.method}+ocr_corrected"
    document.confidence = extracted.mean_word_confidence
    document.error = None
    session.flush()
    validate_invoice(session, invoice, settings=settings)
    if (
        extracted.mean_word_confidence is not None
        and extracted.mean_word_confidence < settings.low_ocr_confidence
        and invoice.status is InvoiceStatus.READY
    ):
        transition_status(session, invoice, InvoiceStatus.NEEDS_REVIEW)
        document.error = (
            f"OCR confidence {extracted.mean_word_confidence:.1f} is below the "
            f"{settings.low_ocr_confidence:.1f} review threshold; check the extracted fields."
        )
    final_status = DocumentStatus(invoice.status.value)
    transition_status(session, document, final_status)
    return invoice


def process_document(
    factory: sessionmaker[Session], document_id: int, settings: Settings
) -> None:
    """Process a previously claimed document, recording readable failures."""
    logger.info("processing document", extra={"document_id": document_id})
    try:
        with factory.begin() as session:
            document = session.get(Document, document_id)
            if document is None or document.status is not DocumentStatus.PROCESSING:
                return
            _persist_parsed_invoice(session, document, settings)
    except Exception as exc:
        message = f"Could not process this invoice: {exc}"[:1000]
        with factory.begin() as session:
            document = session.get(Document, document_id)
            if document is not None and document.status is DocumentStatus.PROCESSING:
                document.error = message
                transition_status(session, document, DocumentStatus.FAILED)
        logger.exception("document processing failed", extra={"document_id": document_id})


def recover_stuck_documents(
    factory: sessionmaker[Session], timeout_seconds: int
) -> int:
    """Requeue stale processing rows after a crash, with a recovery audit event."""
    cutoff = datetime.now(UTC) - timedelta(seconds=timeout_seconds)
    recovered = 0
    with factory.begin() as session:
        rows = list(session.scalars(select(Document).where(
            Document.status == DocumentStatus.PROCESSING,
            Document.processing_started_at.is_not(None),
        )))
        for document in rows:
            started_at = _aware(document.processing_started_at)
            if started_at >= cutoff:
                continue
            transition_status(session, document, DocumentStatus.QUEUED, recovery=True)
            document.error = "Processing was interrupted; the document was returned to the queue."
            recovered += 1
    return recovered


class BackgroundWorker:
    """One stoppable polling thread with a health-readable heartbeat."""

    def __init__(self, factory: sessionmaker[Session], settings: Settings) -> None:
        self.factory = factory
        self.settings = settings
        self.stop_event = threading.Event()
        self.thread: threading.Thread | None = None
        self.heartbeat_at: datetime | None = None

    @property
    def alive(self) -> bool:
        return self.thread is not None and self.thread.is_alive()

    def start(self) -> None:
        if self.alive:
            return
        recover_stuck_documents(self.factory, self.settings.processing_timeout_seconds)
        self.stop_event.clear()
        self.thread = threading.Thread(
            target=self._run, name="gst-invoice-worker", daemon=True
        )
        self.thread.start()

    def stop(self) -> None:
        self.stop_event.set()
        if self.thread is not None:
            self.thread.join(timeout=10)

    def _run(self) -> None:
        while not self.stop_event.is_set():
            self.heartbeat_at = datetime.now(UTC)
            try:
                with self.factory.begin() as session:
                    claimed = claim_next_document(session)
                    document_id = claimed
            except Exception:
                logger.exception("worker could not claim a document")
                document_id = None
            if document_id is not None:
                process_document(self.factory, document_id, self.settings)
            else:
                self.stop_event.wait(self.settings.worker_poll_seconds)
