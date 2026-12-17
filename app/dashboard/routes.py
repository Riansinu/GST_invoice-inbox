"""Client and administrator dashboard pages."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse

from app.auth.sessions import load_session_cookie
from app.clients.scoped import ScopedData, get_scoped_data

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
        "failures": failures, "month": month, "bar_max": maximum,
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
