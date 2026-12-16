"""Authenticated home and administrator pages."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse

from app.auth.dependencies import current_user, require_admin
from app.auth.sessions import load_session_cookie
from app.db.users import User

router = APIRouter()


@router.get("/", response_class=HTMLResponse, name="home")
async def home(request: Request, user: Annotated[User, Depends(current_user)]) -> HTMLResponse:
    """Show the signed-in user's simple home page."""
    session_payload = load_session_cookie(
        request.cookies.get("gst_session"), request.app.state.settings
    )
    csrf_token = session_payload["csrf_token"] if session_payload else ""
    return request.app.state.templates.TemplateResponse(
        request=request,
        name="home.html",
        context={
            "request": request,
            "user": user,
            "csrf_token": csrf_token,
            "flash_message": request.query_params.get("message"),
        },
    )


@router.get("/admin", response_class=HTMLResponse, name="admin_home")
async def admin_home(
    request: Request, user: Annotated[User, Depends(require_admin)]
) -> HTMLResponse:
    """Show the administrator-only page shell."""
    session_payload = load_session_cookie(
        request.cookies.get("gst_session"), request.app.state.settings
    )
    csrf_token = session_payload["csrf_token"] if session_payload else ""
    return request.app.state.templates.TemplateResponse(
        request=request,
        name="admin.html",
        context={"request": request, "user": user, "csrf_token": csrf_token},
    )
