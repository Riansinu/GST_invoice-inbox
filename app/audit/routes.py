"""Client-scoped audit history page."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse

from app.auth.sessions import load_session_cookie
from app.clients.scoped import ScopedData, get_scoped_data

router = APIRouter()


@router.get("/clients/{client_id}/audit", response_class=HTMLResponse, name="client_audit")
async def client_audit(client_id: int, request: Request,
                       scoped: Annotated[ScopedData, Depends(get_scoped_data)]) -> HTMLResponse:
    """Display recent audit records for one member client."""
    client = scoped.client(client_id)
    entries = scoped.audit_entries(client_id)
    payload = load_session_cookie(request.cookies.get("gst_session"), request.app.state.settings)
    return request.app.state.templates.TemplateResponse(request=request, name="audit.html", context={
        "request": request, "client": client, "entries": entries,
        "csrf_token": payload["csrf_token"] if payload else "",
    })
