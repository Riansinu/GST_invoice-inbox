"""Client-scoped invoice export routes."""

from calendar import monthrange
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.auth.dependencies import get_db
from app.clients.scoped import ScopedData, get_scoped_data
from app.db.enums import InvoiceStatus, WorkflowStatus
from app.exports.register import build_register, register_csv
from app.exports.tally_xml import export_tally_xml
from app.ingest.status import transition_status

router = APIRouter()


def _month_bounds(month: str) -> tuple[date, date]:
    try:
        start = date.fromisoformat(f"{month}-01")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Month must use YYYY-MM format.") from exc
    return start, date(start.year, start.month, monthrange(start.year, start.month)[1])


def _date_filter(month: str | None, fy_id: int | None, scoped: ScopedData, client_id: int) -> tuple[date | None, date | None]:
    if bool(month) == bool(fy_id):
        raise HTTPException(status_code=400, detail="Choose one month or financial year for export.")
    if month:
        try:
            start = date.fromisoformat(f"{month}-01")
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="Month must use YYYY-MM format.") from exc
        end = date(start.year, start.month, monthrange(start.year, start.month)[1])
        return start, end
    fy = scoped.financial_year(client_id, fy_id)
    return fy.start_date, fy.end_date


@router.get("/clients/{client_id}/exports/csv")
async def export_csv(client_id: int, request: Request,
                     scoped: Annotated[ScopedData, Depends(get_scoped_data)],
                     session: Annotated[Session, Depends(get_db)], month: str | None = None,
                     fy_id: int | None = None, include_lines: bool = False) -> Response:
    start, end = _date_filter(month, fy_id, scoped, client_id)
    invoices = scoped.invoices(client_id, statuses={InvoiceStatus.APPROVED, InvoiceStatus.EXPORTED},
                               month_start=start, month_end=end)
    for invoice in invoices:
        if invoice.status is InvoiceStatus.APPROVED:
            transition_status(session, invoice, InvoiceStatus.EXPORTED, user_id=scoped.user.id)
            if invoice.document.status is not WorkflowStatus.EXPORTED:
                transition_status(session, invoice.document, WorkflowStatus.EXPORTED, user_id=scoped.user.id)
    session.commit()
    from app.exports.csv_export import csv_bundle, invoice_csv
    if include_lines:
        return Response(csv_bundle(invoices), media_type="application/zip",
                        headers={"Content-Disposition": "attachment; filename=purchase-invoices.zip"})
    return Response(invoice_csv(invoices).encode("utf-8"), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": "attachment; filename=purchase-invoices.csv"})


@router.get("/clients/{client_id}/exports/tally.xml")
async def export_tally(client_id: int, request: Request,
                       scoped: Annotated[ScopedData, Depends(get_scoped_data)],
                       session: Annotated[Session, Depends(get_db)], month: str | None = None,
                       fy_id: int | None = None) -> Response:
    start, end = _date_filter(month, fy_id, scoped, client_id)
    invoices = scoped.invoices(client_id, statuses={InvoiceStatus.APPROVED, InvoiceStatus.EXPORTED},
                               month_start=start, month_end=end)
    try:
        content = export_tally_xml(invoices, request.app.state.settings)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    for invoice in invoices:
        if invoice.status is InvoiceStatus.APPROVED:
            transition_status(session, invoice, InvoiceStatus.EXPORTED, user_id=scoped.user.id)
            if invoice.document.status is not WorkflowStatus.EXPORTED:
                transition_status(session, invoice.document, WorkflowStatus.EXPORTED, user_id=scoped.user.id)
    session.commit()
    return Response(content, media_type="application/xml",
                    headers={"Content-Disposition": "attachment; filename=purchase-vouchers.xml"})


@router.get("/clients/{client_id}/register")
async def monthly_register(client_id: int, request: Request,
                           scoped: Annotated[ScopedData, Depends(get_scoped_data)],
                           month: str = "") -> Response:
    scoped.client(client_id)
    if not month:
        raise HTTPException(status_code=400, detail="Choose a month in YYYY-MM format.")
    start, end = _month_bounds(month)
    invoices = scoped.invoices(client_id, statuses={InvoiceStatus.APPROVED, InvoiceStatus.EXPORTED},
                               month_start=start, month_end=end)
    report = build_register(invoices)
    if request.query_params.get("format") == "csv":
        return Response(register_csv(report).encode("utf-8"), media_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition": f"attachment; filename=purchase-register-{month}.csv"})
    return request.app.state.templates.TemplateResponse(request=request, name="register.html", context={
        "request": request, "client": scoped.client(client_id), "month": month, "report": report,
        "csrf_token": "",
    })
