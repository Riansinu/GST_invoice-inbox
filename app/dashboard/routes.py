"""Client and administrator dashboard pages."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.dependencies import get_db, require_admin
from app.auth.sessions import load_session_cookie
from app.clients.scoped import ScopedData, get_scoped_data
from app.db.documents import Document
from app.db.enums import WorkflowStatus
from app.db.users import User

router = APIRouter()


def _month(value: str) -> tuple[date | None, date | None]:
    if not value:
        return None, None
    try:
        start = date.fromisoformat(f"{value}-01")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Month must use YYYY-MM format.") from exc
    if start.strftime("%Y-%m") != value:
        raise HTTPException(status_code=400, detail="Month must use YYYY-MM format.")
    from calendar import monthrange
    return start, date(start.year, start.month, monthrange(start.year, start.month)[1])


@router.get("/clients/{client_id}/dashboard", response_class=HTMLResponse)
async def client_dashboard(client_id: int, request: Request,
                           scoped: Annotated[ScopedData, Depends(get_scoped_data)],
                           month: str = "") -> HTMLResponse:
    start, end = _month(month)
    client = scoped.client(client_id)
    counts = scoped.status_counts(client_id, month_start=start, month_end=end)
    rules = scoped.top_rule_codes(client_id, month_start=start, month_end=end)
    failures = scoped.recent_failures(client_id, month_start=start, month_end=end)
    maximum = max((count for _, count in rules), default=1)
    return request.app.state.templates.TemplateResponse(request=request, name="dashboard.html", context={
        "request": request, "client": client, "counts": counts, "rules": rules,
        "failures": failures, "month": month, "export_month": month or date.today().strftime("%Y-%m"),
        "bar_max": maximum,
        "csrf_token": (load_session_cookie(request.cookies.get("gst_session"), request.app.state.settings) or {}).get("csrf_token", ""),
    })


@router.get("/admin/dashboard", response_class=HTMLResponse)
async def admin_dashboard(request: Request,
                          scoped: Annotated[ScopedData, Depends(get_scoped_data)],
                          month: str = "") -> HTMLResponse:
    start, end = _month(month)
    clients = scoped.admin_client_status_counts(month_start=start, month_end=end)
    return request.app.state.templates.TemplateResponse(request=request, name="admin_dashboard.html", context={
        "request": request, "clients": clients, "month": month, "csrf_token": "",
    })


@router.get("/admin/system", response_class=HTMLResponse, name="system_status")
async def system_status(request: Request,
                        user: Annotated[User, Depends(require_admin)],
                        session: Annotated[Session, Depends(get_db)]) -> HTMLResponse:
    """Show operational status to administrators without exposing secret values."""
    grouped = dict(session.execute(
        select(Document.status, func.count()).group_by(Document.status)
    ).all())
    counts = {status.value: int(grouped.get(status, 0)) for status in WorkflowStatus}
    errors = list(session.scalars(select(Document).where(
        Document.error.is_not(None)
    ).order_by(Document.created_at.desc(), Document.id.desc()).limit(20)))
    worker = request.app.state.worker
    heartbeat = worker.heartbeat_at.isoformat() if worker and worker.heartbeat_at else "Not available"
    csrf = load_session_cookie(
        request.cookies.get("gst_session"), request.app.state.settings
    ) or {}
    return request.app.state.templates.TemplateResponse(
        request=request, name="system_status.html",
        context={"request": request, "user": user, "counts": counts,
                 "queue_depth": counts["queued"] + counts["processing"],
                 "errors": errors, "heartbeat": heartbeat,
                 "worker_running": bool(worker and worker.alive),
                 "version": getattr(__import__("app"), "__version__", "unknown"),
                 "csrf_token": csrf.get("csrf_token", "")},
    )
