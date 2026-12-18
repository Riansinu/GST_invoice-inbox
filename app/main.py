"""FastAPI application factory and foundation endpoints."""

import json
import logging
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from contextvars import ContextVar
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from starlette.templating import Jinja2Templates

from app.audit.routes import router as audit_router
from app.auth.middleware import csrf_and_security_headers
from app.auth.passwords import dummy_password_hash
from app.auth.routes import router as auth_router
from app.auth.sessions import load_session_cookie
from app.config import Settings, get_settings
from app.dashboard.routes import router as dashboard_router
from app.db.session import make_engine, make_session_factory
from app.db.users import User
from app.exports.routes import router as export_router
from app.extraction.ocr import check_tesseract
from app.inbox.routes import router as inbox_router
from app.ingest.pipeline import BackgroundWorker
from app.ingest.routes import router as ingest_router
from app.ingest.watcher import FolderWatcher
from app.review.routes import router as review_router
from app.web.routes import router as web_router
from app.web.upload_limit import UploadBodySizeLimitMiddleware

request_id_context: ContextVar[str] = ContextVar("request_id", default="-")


class JsonFormatter(logging.Formatter):
    """Format log records as compact JSON objects."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": getattr(record, "request_id", request_id_context.get()),
        }
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        for name in ("page_number", "duration_ms", "word_confidence", "source", "error_type"):
            if hasattr(record, name):
                payload[name] = getattr(record, name)
        return json.dumps(payload, ensure_ascii=False)


def configure_logging() -> None:
    """Install a JSON stream handler for application logs."""
    root = logging.getLogger()
    if not any(getattr(handler, "_gst_json_handler", False) for handler in root.handlers):
        handler = logging.StreamHandler()
        handler.setFormatter(JsonFormatter())
        handler._gst_json_handler = True  # type: ignore[attr-defined]
        root.addHandler(handler)
    root.setLevel(logging.INFO)


def create_app(
    settings: Settings | None = None,
    session_factory: sessionmaker[Session] | None = None,
    *,
    start_worker: bool = True,
) -> FastAPI:
    """Build the FastAPI app, authentication pages, and health endpoint."""
    configure_logging()
    runtime_settings = settings or get_settings()
    tesseract_status = check_tesseract(runtime_settings.tesseract_cmd)
    if tesseract_status.available:
        logging.getLogger("gst_inbox.ocr").info("%s", tesseract_status.message)
    else:
        logging.getLogger("gst_inbox.ocr").warning("%s", tesseract_status.message)
    # Do the dummy Argon2 work at startup so unknown-user requests pay only verify cost.
    dummy_password_hash()
    engine: Engine | None = None
    if session_factory is None:
        engine = make_engine(runtime_settings.database_url)
        session_factory = make_session_factory(engine)
    worker = BackgroundWorker(session_factory, runtime_settings) if start_worker else None
    watcher = FolderWatcher(
        runtime_settings.watch_dir, session_factory,
        runtime_settings.max_upload_mb * 1024 * 1024, runtime_settings.data_dir,
    ) if start_worker else None

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        """Start/stop the background worker and dispose owned resources."""
        if worker is not None:
            worker.start()
        if watcher is not None:
            watcher.start()
        try:
            yield
        finally:
            if worker is not None:
                worker.stop()
            if watcher is not None:
                watcher.stop()
            if engine is not None:
                engine.dispose()

    app = FastAPI(title="GST Invoice Inbox", lifespan=lifespan)
    app.state.settings = runtime_settings
    app.state.engine = engine
    app.state.session_factory = session_factory
    app.state.tesseract_status = tesseract_status
    app.state.worker = worker
    app.state.watcher = watcher
    app.add_middleware(
        UploadBodySizeLimitMiddleware,
        max_bytes=runtime_settings.max_upload_mb * 1024 * 1024,
    )
    web_dir = Path(__file__).resolve().parent / "web"

    def template_context(request: Request) -> dict[str, Any]:
        payload = load_session_cookie(
            request.cookies.get("gst_session"), runtime_settings
        ) or {}
        user = None
        if payload.get("user_id") is not None:
            with session_factory() as session:
                user = session.get(User, payload["user_id"])
        return {"user": user}

    app.state.templates = Jinja2Templates(
        directory=str(web_dir / "templates"), context_processors=[template_context]
    )
    app.mount("/static", StaticFiles(directory=web_dir / "static"), name="static")
    app.include_router(auth_router)
    app.include_router(audit_router)
    app.include_router(web_router)
    app.include_router(ingest_router)
    app.include_router(inbox_router)
    app.include_router(review_router)
    app.include_router(export_router)
    app.include_router(dashboard_router)
    app.middleware("http")(csrf_and_security_headers)

    @app.middleware("http")
    async def enforce_upload_request_limit(request: Request, call_next: Any) -> Any:
        """Reject oversized upload requests before multipart parsing reads the body."""
        if (
            request.method == "POST"
            and request.url.path.startswith("/clients/")
            and "/upload" in request.url.path
        ):
            content_length = request.headers.get("content-length")
            if content_length and content_length.isdigit():
                limit = runtime_settings.max_upload_mb * 1024 * 1024 + 64 * 1024
                if int(content_length) > limit:
                    response = HTMLResponse(
                        "<!doctype html><title>Upload too large</title>"
                        "<h1>Upload too large</h1><p>The upload exceeds the configured size limit.</p>",
                        status_code=413,
                    )
                    response.headers["X-Content-Type-Options"] = "nosniff"
                    response.headers["Content-Security-Policy"] = "default-src 'self'; frame-ancestors 'none'"
                    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
                    response.headers["X-Frame-Options"] = "DENY"
                    return response
        return await call_next(request)

    logger = logging.getLogger("gst_inbox.request")

    @app.middleware("http")
    async def add_request_id(request: Request, call_next: Any) -> Any:
        request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        token = request_id_context.set(request_id)
        started = time.perf_counter()
        try:
            response = await call_next(request)
            response.headers["X-Request-ID"] = request_id
            logger.info(
                "request completed",
                extra={"request_id": request_id, "method": request.method,
                       "path": request.url.path, "status_code": response.status_code,
                       "duration_ms": round((time.perf_counter() - started) * 1000, 2)},
            )
            return response
        finally:
            request_id_context.reset(token)

    @app.get("/health")
    async def health() -> JSONResponse:
        database_ok = False
        try:
            with app.state.session_factory() as session:
                session.execute(text("SELECT 1"))
            database_ok = True
        except Exception:
            logging.getLogger("gst_inbox.health").exception("database health check failed")
        status = app.state.tesseract_status
        worker_state = app.state.worker
        worker_ok = bool(
            worker_state is not None and worker_state.alive and worker_state.heartbeat_at is not None
        )
        extractor_config = {
            "mode": runtime_settings.extractor,
            "provider": runtime_settings.llm_provider if runtime_settings.extractor != "regex" else None,
            "model_configured": bool(
                runtime_settings.ollama_model if runtime_settings.llm_provider == "ollama"
                else runtime_settings.anthropic_model
            ) if runtime_settings.extractor != "regex" else False,
        }
        healthy = database_ok and worker_ok and status.available
        return JSONResponse({
            "status": "ok" if healthy else "unhealthy",
            "database": {"available": database_ok},
            "tesseract": {
                "available": status.available,
                "version": status.version,
                "message": status.message,
            },
            "extractor": extractor_config,
            "worker": {
                "running": worker_ok,
                "heartbeat_at": (
                    worker_state.heartbeat_at.isoformat()
                    if worker_state is not None and worker_state.heartbeat_at else None
                ),
            },
        }, status_code=200 if healthy else 503)

    return app
