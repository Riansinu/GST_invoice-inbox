"""Authenticated client upload, extraction result, and file routes."""

import hashlib
import re
import uuid
from pathlib import Path, PureWindowsPath
from typing import Annotated
from urllib.parse import unquote

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session
from starlette.responses import Response

from app.audit.writer import write_audit
from app.auth.dependencies import get_db
from app.auth.sessions import load_session_cookie
from app.clients.scoped import ScopedData, get_scoped_data
from app.db.documents import Document
from app.db.enums import DocumentStatus
from app.ingest.status import transition_status

router = APIRouter()
MAX_MULTIPART_OVERHEAD = 64 * 1024
SIGNATURES: tuple[tuple[str, bytes], ...] = (
    ("application/pdf", b"%PDF-"),
    ("image/jpeg", b"\xff\xd8\xff"),
    ("image/png", b"\x89PNG\r\n\x1a\n"),
)


def _detect_mime(content: bytes) -> str | None:
    """Determine accepted upload type from its magic bytes."""
    for mime, signature in SIGNATURES:
        if content.startswith(signature):
            return mime
    if content.startswith((b"II*\x00", b"MM\x00*")):
        return "image/tiff"
    return None


def _safe_original_name(filename: str | None) -> str:
    """Strip path components and controls from a client-supplied filename."""
    decoded = unquote(filename or "invoice")
    candidate = PureWindowsPath(Path(decoded).name).name
    cleaned = re.sub(r"[\x00-\x1f\x7f]", "", candidate).strip(" .")
    return (cleaned or "invoice")[:255]


def _csrf_token(request: Request) -> str:
    session = load_session_cookie(request.cookies.get("gst_session"), request.app.state.settings)
    return session["csrf_token"] if session else ""


def _upload_error(request: Request, client_id: int, message: str, status_code: int) -> HTMLResponse:
    """Render a plain upload error page and preserve the selected client context."""
    return request.app.state.templates.TemplateResponse(
        request=request,
        name="upload_error.html",
        context={"request": request, "client_id": client_id, "message": message,
                 "csrf_token": _csrf_token(request)},
        status_code=status_code,
    )


@router.get("/clients", response_class=HTMLResponse, name="client_list")
async def client_list(
    request: Request, scoped: Annotated[ScopedData, Depends(get_scoped_data)]
) -> HTMLResponse:
    """Show only clients the signed-in user belongs to."""
    return request.app.state.templates.TemplateResponse(
        request=request,
        name="clients.html",
        context={"request": request, "clients": scoped.clients(), "csrf_token": _csrf_token(request)},
    )


@router.get("/clients/{client_id}", response_class=HTMLResponse, name="client_detail")
async def client_detail(
    client_id: int,
    request: Request,
    scoped: Annotated[ScopedData, Depends(get_scoped_data)],
) -> HTMLResponse:
    """Show a member client and its upload form."""
    client = scoped.client(client_id)
    years = sorted(client.financial_years, key=lambda fy: fy.start_date, reverse=True)
    return request.app.state.templates.TemplateResponse(
        request=request,
        name="client.html",
        context={"request": request, "client": client, "financial_years": years,
                 "csrf_token": _csrf_token(request)},
    )


@router.post("/clients/{client_id}/upload", response_class=HTMLResponse, name="upload_document")
async def upload_document(
    client_id: int,
    request: Request,
    scoped: Annotated[ScopedData, Depends(get_scoped_data)],
    session: Annotated[Session, Depends(get_db)],
    fy_id: Annotated[int, Form()],
    upload: Annotated[UploadFile, File()],
) -> HTMLResponse:
    """Validate, persist, and enqueue one uploaded invoice document."""
    client = scoped.client(client_id)
    financial_year = scoped.financial_year(client_id, fy_id)
    max_bytes = request.app.state.settings.max_upload_mb * 1024 * 1024
    content_length = request.headers.get("content-length")
    if content_length and content_length.isdigit() and int(content_length) > max_bytes + MAX_MULTIPART_OVERHEAD:
        return _upload_error(request, client_id, "The upload exceeds the configured size limit.", 413)

    content = await upload.read(max_bytes + 1)
    if len(content) > max_bytes:
        return _upload_error(request, client_id, "The upload exceeds the configured size limit.", 413)
    mime = _detect_mime(content)
    if mime is None:
        return _upload_error(
            request,
            client_id,
            "This file type is not supported. Upload a PDF, JPEG, PNG, or TIFF file.",
            415,
        )

    suffix = {"application/pdf": ".pdf", "image/jpeg": ".jpg", "image/png": ".png",
              "image/tiff": ".tiff"}[mime]
    stored_name = f"{uuid.uuid4().hex}{suffix}"
    upload_dir = request.app.state.settings.data_dir / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)
    stored_path = upload_dir / stored_name
    stored_path.write_bytes(content)
    document = Document(
        client_id=client.id,
        fy_id=financial_year.id,
        original_name=_safe_original_name(upload.filename),
        stored_path=str(stored_path),
        sha256=hashlib.sha256(content).hexdigest(),
        mime=mime,
        size=len(content),
        status=DocumentStatus.QUEUED,
        uploaded_by=scoped.user.id,
    )
    session.add(document)
    session.flush()
    write_audit(
        session,
        user_id=scoped.user.id,
        client_id=client.id,
        entity="document",
        entity_id=str(document.id),
        action="upload",
        new={"filename": document.original_name, "sha256": document.sha256, "size": document.size},
    )
    try:
        session.commit()
    except Exception:
        session.rollback()
        stored_path.unlink(missing_ok=True)
        raise
    return request.app.state.templates.TemplateResponse(
        request=request,
        name="upload_result.html",
        context={"request": request, "client": client, "document": document,
                 "csrf_token": _csrf_token(request)},
        status_code=200,
    )


@router.post(
    "/clients/{client_id}/documents/{document_id}/retry",
    name="retry_document",
)
async def retry_document(
    client_id: int,
    document_id: int,
    request: Request,
    scoped: Annotated[ScopedData, Depends(get_scoped_data)],
    session: Annotated[Session, Depends(get_db)],
    csrf_token: Annotated[str, Form()],
) -> RedirectResponse:
    """Requeue a failed document for another background processing attempt."""
    del csrf_token
    document = scoped.document(client_id, document_id)
    if document.status is not DocumentStatus.FAILED:
        raise HTTPException(status_code=409, detail="Only failed documents can be retried.")
    document.error = None
    transition_status(session, document, DocumentStatus.QUEUED, user_id=scoped.user.id)
    session.commit()
    return RedirectResponse(f"/clients/{client_id}", status_code=303)


@router.get(
    "/clients/{client_id}/documents/{document_id}/file",
    name="document_file",
)
async def document_file(
    client_id: int,
    document_id: int,
    scoped: Annotated[ScopedData, Depends(get_scoped_data)],
) -> Response:
    """Serve a stored document only after checking client membership."""
    document = scoped.document(client_id, document_id)
    path = Path(document.stored_path)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Document file not found.")
    return FileResponse(path, media_type=document.mime, filename=document.original_name)
