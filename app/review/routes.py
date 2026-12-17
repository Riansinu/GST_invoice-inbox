"""Client-scoped invoice review, editing, and decisions."""

from datetime import UTC, date, datetime
from decimal import Decimal, InvalidOperation
from typing import Annotated

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.audit.writer import write_audit
from app.auth.dependencies import get_db
from app.auth.sessions import load_session_cookie
from app.clients.scoped import ScopedData, get_scoped_data
from app.db.enums import InvoiceStatus, ValidationSeverity, WorkflowStatus
from app.db.invoices import Invoice, LineItem
from app.db.validation import ValidationResult
from app.ingest.status import transition_status
from app.validation.engine import validate_invoice

router = APIRouter()
EDITABLE = ("supplier_name", "supplier_gstin", "buyer_gstin", "invoice_no", "invoice_date",
            "place_of_supply_code", "taxable_total", "cgst", "sgst", "igst", "cess", "round_off", "grand_total")
MONEY = {"taxable_total", "cgst", "sgst", "igst", "cess", "round_off", "grand_total"}


def _csrf(request: Request) -> str:
    payload = load_session_cookie(request.cookies.get("gst_session"), request.app.state.settings)
    return payload["csrf_token"] if payload else ""


def _load(scoped: ScopedData, client_id: int, invoice_id: int) -> Invoice:
    invoice = scoped.invoice(client_id, invoice_id)
    return scoped.session.scalar(
        select(Invoice).where(Invoice.id == invoice.id).options(selectinload(Invoice.line_items), selectinload(Invoice.document))
    )


@router.get("/clients/{client_id}/documents/{document_id}/review", response_class=HTMLResponse)
async def review_document(client_id: int, document_id: int, request: Request,
                          scoped: Annotated[ScopedData, Depends(get_scoped_data)]) -> HTMLResponse:
    doc = scoped.document(client_id, document_id)
    invoice = scoped.session.scalar(select(Invoice).where(Invoice.document_id == doc.id)
                                    .options(selectinload(Invoice.line_items), selectinload(Invoice.document)))
    if invoice is None:
        raise HTTPException(status_code=404, detail="Invoice details are not available yet.")
    results = list(scoped.session.scalars(select(ValidationResult).where(
        ValidationResult.invoice_id == invoice.id, ValidationResult.resolved.is_(False)
    ).order_by(ValidationResult.severity, ValidationResult.rule_code)))
    errors = [r for r in results if r.severity is ValidationSeverity.ERROR]
    warnings = [r for r in results if r.severity is ValidationSeverity.WARNING]
    info = [r for r in results if r.severity is ValidationSeverity.INFO]
    return request.app.state.templates.TemplateResponse(request=request, name="review.html", context={
        "request": request, "client": scoped.client(client_id), "invoice": invoice, "doc": doc,
        "errors": errors, "warnings": warnings, "info": info, "csrf_token": _csrf(request),
    })


@router.post("/clients/{client_id}/invoices/{invoice_id}/save")
async def save_review(client_id: int, invoice_id: int, request: Request,
                      scoped: Annotated[ScopedData, Depends(get_scoped_data)],
                      session: Annotated[Session, Depends(get_db)],
                      csrf_token: Annotated[str, Form()],
                      supplier_name: Annotated[str, Form()] = "",
                      supplier_gstin: Annotated[str, Form()] = "",
                      buyer_gstin: Annotated[str, Form()] = "",
                      invoice_no: Annotated[str, Form()] = "",
                      invoice_date: Annotated[str, Form()] = "",
                      place_of_supply_code: Annotated[str, Form()] = "",
                      taxable_total: Annotated[str, Form()] = "",
                      cgst: Annotated[str, Form()] = "0",
                      sgst: Annotated[str, Form()] = "0",
                      igst: Annotated[str, Form()] = "0",
                      cess: Annotated[str, Form()] = "0",
                      round_off: Annotated[str, Form()] = "0",
                      grand_total: Annotated[str, Form()] = "",
                      ) -> RedirectResponse:
    del csrf_token
    scoped.client(client_id)
    invoice = _load(scoped, client_id, invoice_id)
    was_approved = invoice.status in {InvoiceStatus.APPROVED, InvoiceStatus.EXPORTED}
    data = locals()
    changed = False
    for field in EDITABLE:
        raw = data[field].strip()
        try:
            value = Decimal(raw) if field in MONEY and raw else (
                date.fromisoformat(raw) if field == "invoice_date" and raw else (raw or None)
            )
        except (InvalidOperation, ValueError):
            raise HTTPException(status_code=400, detail=f"Invalid value for {field.replace('_', ' ')}.")
        old = getattr(invoice, field)
        if old != value:
            write_audit(session, scoped.user.id, client_id, "invoice", str(invoice.id), "field_edit",
                        field=field, old=old, new=value)
            setattr(invoice, field, value)
            changed = True
    if changed:
        invoice.invoice_no_norm = (invoice.invoice_no or "").upper()
    form = await request.form()
    existing = sorted(invoice.line_items, key=lambda line: line.position)
    try:
        submitted_count = min(max(int(form.get("line_count", len(existing))), 0), 100)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid line item count.") from exc
    by_position = {index: line for index, line in enumerate(existing)}
    for position in range(submitted_count):
        description = str(form.get(f"line_description_{position}", "")).strip() or None
        hsn = str(form.get(f"line_hsn_{position}", "")).strip() or None
        unit = str(form.get(f"line_unit_{position}", "")).strip() or None
        taxable_raw = str(form.get(f"line_taxable_{position}", "")).strip()
        rate_raw = str(form.get(f"line_rate_{position}", "")).strip()
        quantity_raw = str(form.get(f"line_quantity_{position}", "")).strip()
        if not description and not hsn and not unit and not taxable_raw and not rate_raw and not quantity_raw:
            continue
        try:
            taxable = Decimal(taxable_raw) if taxable_raw else Decimal("0.00")
            rate = Decimal(rate_raw) if rate_raw else None
            quantity = Decimal(quantity_raw) if quantity_raw else None
        except InvalidOperation as exc:
            raise HTTPException(status_code=400, detail=f"Invalid amount on line {position + 1}.") from exc
        line = by_position.pop(position, None)
        if line is None:
            line = LineItem(invoice_id=invoice.id, position=position, taxable_value=taxable,
                            tax_rate=rate, description=description, hsn=hsn, qty=quantity, unit=unit)
            session.add(line)
            write_audit(session, scoped.user.id, client_id, "line_item", f"{invoice.id}:{position}",
                        "line_add", new=description)
        else:
            if line.position != position:
                write_audit(session, scoped.user.id, client_id, "line_item", str(line.id), "field_edit",
                            field="position", old=line.position, new=position)
                line.position = position
            for field, value in (("description", description), ("hsn", hsn), ("unit", unit),
                                 ("qty", quantity), ("taxable_value", taxable), ("tax_rate", rate)):
                old = getattr(line, field)
                if old != value:
                    write_audit(session, scoped.user.id, client_id, "line_item", str(line.id), "field_edit",
                                field=field, old=old, new=value)
                    setattr(line, field, value)
    for line in by_position.values():
        write_audit(session, scoped.user.id, client_id, "line_item", str(line.id), "line_remove",
                    old=line.description)
        session.delete(line)
    if changed or existing or submitted_count:
        validate_invoice(session, invoice, settings=request.app.state.settings)
        doc = invoice.document
        if was_approved and invoice.status is InvoiceStatus.READY:
            transition_status(session, invoice, InvoiceStatus.NEEDS_REVIEW, user_id=scoped.user.id)
        desired = WorkflowStatus.NEEDS_REVIEW if was_approved or invoice.status is InvoiceStatus.NEEDS_REVIEW else WorkflowStatus.READY
        if doc.status != desired:
            transition_status(session, doc, desired, user_id=scoped.user.id)
    session.commit()
    return RedirectResponse(f"/clients/{client_id}/documents/{invoice.document_id}/review", status_code=303)


@router.post("/clients/{client_id}/validation/{result_id}/resolve")
async def resolve_warning(client_id: int, result_id: int, request: Request,
                          scoped: Annotated[ScopedData, Depends(get_scoped_data)],
                          session: Annotated[Session, Depends(get_db)],
                          csrf_token: Annotated[str, Form()]) -> RedirectResponse:
    del csrf_token
    result = session.get(ValidationResult, result_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Validation result not found.")
    invoice = scoped.invoice(client_id, result.invoice_id)
    if result.severity is not ValidationSeverity.WARNING:
        raise HTTPException(status_code=409, detail="Only warnings can be marked as reviewed.")
    result.resolved = True
    result.resolved_by = scoped.user.id
    result.resolved_at = datetime.now(UTC)
    write_audit(session, scoped.user.id, client_id, "validation_result", str(result.id), "review_warning",
                field="resolved", old=False, new=True)
    session.commit()
    return RedirectResponse(f"/clients/{client_id}/documents/{invoice.document_id}/review", status_code=303)


@router.post("/clients/{client_id}/invoices/{invoice_id}/approve")
async def approve_invoice(client_id: int, invoice_id: int, request: Request,
                          scoped: Annotated[ScopedData, Depends(get_scoped_data)],
                          session: Annotated[Session, Depends(get_db)],
                          csrf_token: Annotated[str, Form()], override_reason: Annotated[str, Form()] = "") -> RedirectResponse:
    del csrf_token
    invoice = _load(scoped, client_id, invoice_id)
    unresolved_error = session.scalar(select(ValidationResult.id).where(
        ValidationResult.invoice_id == invoice.id, ValidationResult.resolved.is_(False),
        ValidationResult.severity == ValidationSeverity.ERROR).limit(1))
    if unresolved_error and not override_reason.strip():
        raise HTTPException(status_code=409, detail="Resolve errors or provide an override reason before approving.")
    if unresolved_error:
        write_audit(session, scoped.user.id, client_id, "invoice", str(invoice.id), "approval_override",
                    field="reason", new=override_reason.strip())
    transition_status(session, invoice, InvoiceStatus.APPROVED, user_id=scoped.user.id)
    if invoice.document.status != WorkflowStatus.APPROVED:
        transition_status(session, invoice.document, WorkflowStatus.APPROVED, user_id=scoped.user.id)
    invoice.approved_by = scoped.user.id
    invoice.approved_at = datetime.now(UTC)
    write_audit(session, scoped.user.id, client_id, "invoice", str(invoice.id), "approve")
    session.commit()
    return RedirectResponse(f"/clients/{client_id}/documents/{invoice.document_id}/review", status_code=303)


@router.post("/clients/{client_id}/invoices/{invoice_id}/reject")
async def reject_invoice(client_id: int, invoice_id: int, request: Request,
                         scoped: Annotated[ScopedData, Depends(get_scoped_data)],
                         session: Annotated[Session, Depends(get_db)],
                         csrf_token: Annotated[str, Form()], reason: Annotated[str, Form()] = "") -> RedirectResponse:
    del csrf_token
    if not reason.strip():
        raise HTTPException(status_code=400, detail="A rejection reason is required.")
    invoice = _load(scoped, client_id, invoice_id)
    transition_status(session, invoice, InvoiceStatus.REJECTED, user_id=scoped.user.id, reason=reason)
    transition_status(session, invoice.document, WorkflowStatus.REJECTED, user_id=scoped.user.id, reason=reason)
    session.commit()
    return RedirectResponse(f"/clients/{client_id}/inbox", status_code=303)
