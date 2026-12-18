"""Scoped invoice inbox pages and bulk upload."""

import hashlib
import uuid
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from fastapi.responses import HTMLResponse
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.audit.writer import write_audit
from app.auth.dependencies import get_db
from app.auth.sessions import load_session_cookie
from app.clients.scoped import ScopedData, get_scoped_data
from app.db.documents import Document
from app.db.enums import DocumentStatus, WorkflowStatus
from app.ingest.routes import _detect_mime, _safe_original_name

router = APIRouter()


@router.get("/clients/{client_id}/inbox", response_class=HTMLResponse)
async def inbox(
    client_id: int,
    request: Request,
    scoped: Annotated[ScopedData, Depends(get_scoped_data)],
    status: str = "",
    supplier: str = "",
    date_from: str = "",
    date_to: str = "",
    rule_code: str = "",
    sort: str = "created_at",
    page: int = 1,
) -> HTMLResponse:
    """Show filtered, paginated documents for a member client."""
    from datetime import date

    try:
        parsed_status = WorkflowStatus(status) if status else None
        start = date.fromisoformat(date_from) if date_from else None
        end = date.fromisoformat(date_to) if date_to else None
    except ValueError:
        return request.app.state.templates.TemplateResponse(
            request=request, name="inbox.html",
            context={"request": request, "client": scoped.client(client_id), "documents": [],
                     "total": 0, "page": page, "pages": 1, "error": "Check the filter values and try again.",
                     "filters": request.query_params,
                     "export_month": request.query_params.get("month") or date.today().strftime("%Y-%m")},
            status_code=400,
        )
    client = scoped.client(client_id)
    documents, total = scoped.inbox_documents(
        client_id, status=parsed_status, supplier=supplier or None, date_from=start,
        date_to=end, rule_code=rule_code or None, sort=sort,
        page=max(1, page), page_size=25,
    )
    query = dict(request.query_params)
    previous_query = {**query, "page": max(1, page - 1)}
    next_query = {**query, "page": page + 1}
    context = {"request": request, "client": client, "documents": documents, "total": total,
               "page": max(1, page), "pages": max(1, (total + 24) // 25), "error": None,
               "filters": request.query_params, "csrf_token": _csrf(request),
               "export_month": request.query_params.get("month") or date.today().strftime("%Y-%m"),
               "previous_query": previous_query, "next_query": next_query}
    template = "inbox_rows.html" if request.headers.get("HX-Request") else "inbox.html"
    return request.app.state.templates.TemplateResponse(request=request, name=template, context=context)


def _csrf(request: Request) -> str:
    session = load_session_cookie(request.cookies.get("gst_session"), request.app.state.settings)
    return session["csrf_token"] if session else ""


@router.post("/clients/{client_id}/upload/bulk", response_class=HTMLResponse)
async def bulk_upload(
    client_id: int,
    request: Request,
    scoped: Annotated[ScopedData, Depends(get_scoped_data)],
    session: Annotated[Session, Depends(get_db)],
    fy_id: Annotated[int, Form()],
    uploads: Annotated[list[UploadFile], File()],
) -> HTMLResponse:
    """Accept valid files independently and report each rejected file."""
    client = scoped.client(client_id)
    fy = scoped.financial_year(client_id, fy_id)
    max_bytes = request.app.state.settings.max_upload_mb * 1024 * 1024
    outcomes: list[dict[str, str]] = []
    paths: list[Path] = []
    for upload in uploads:
        name = _safe_original_name(upload.filename)
        content = await upload.read(max_bytes + 1)
        mime = _detect_mime(content)
        reason = ""
        if not content:
            reason = "The file is empty."
        elif len(content) > max_bytes:
            reason = "The file exceeds the configured size limit."
        elif mime is None:
            reason = "Unsupported file type. Use PDF, JPEG, PNG, or TIFF."
        if reason:
            outcomes.append({"name": name, "status": "Rejected", "reason": reason})
            continue
        ext = {"application/pdf": ".pdf", "image/jpeg": ".jpg", "image/png": ".png", "image/tiff": ".tiff"}[mime]
        target_dir = request.app.state.settings.data_dir / "uploads"
        target_dir.mkdir(parents=True, exist_ok=True)
        path = target_dir / f"{uuid.uuid4().hex}{ext}"
        path.write_bytes(content)
        paths.append(path)
        document = Document(client_id=client.id, fy_id=fy.id, original_name=name,
                            stored_path=str(path), sha256=hashlib.sha256(content).hexdigest(),
                            mime=mime, size=len(content), status=DocumentStatus.QUEUED,
                            uploaded_by=scoped.user.id)
        session.add(document)
        session.flush()
        write_audit(session, user_id=scoped.user.id, client_id=client.id, entity="document",
                    entity_id=str(document.id), action="upload", new={"filename": name, "source": "bulk"})
        outcomes.append({"name": name, "status": "Accepted", "reason": "Queued for processing."})
    try:
        session.commit()
    except SQLAlchemyError:
        session.rollback()
        for path in paths:
            path.unlink(missing_ok=True)
        return request.app.state.templates.TemplateResponse(
            request=request, name="upload_error.html",
            context={"request": request, "client_id": client_id,
                     "message": "The files could not be queued. Please try again.", "csrf_token": _csrf(request)},
            status_code=500,
        )
    return request.app.state.templates.TemplateResponse(
        request=request, name="bulk_upload_result.html",
        context={"request": request, "client": client, "outcomes": outcomes, "csrf_token": _csrf(request)},
    )
