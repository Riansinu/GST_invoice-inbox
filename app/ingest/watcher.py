"""Stable-file watcher for client-code subfolders."""

import hashlib
import logging
import time
import uuid
from pathlib import Path
from threading import Event, Thread

from sqlalchemy.orm import Session, sessionmaker

from app.audit.writer import write_audit
from app.db.documents import Document
from app.db.enums import DocumentStatus
from app.ingest.routes import _detect_mime, _safe_original_name

logger = logging.getLogger("gst_inbox.watcher")


class FolderWatcher:
    """Poll WATCH_DIR and ingest files after their size is stable for two seconds."""

    def __init__(self, root: Path, factory: sessionmaker[Session], max_bytes: int, data_dir: Path, interval: float = 1.0):
        self.root, self.factory, self.max_bytes, self.data_dir, self.interval = root, factory, max_bytes, data_dir, interval
        self._seen: dict[Path, tuple[int, float]] = {}
        self._stop = Event()
        self._thread: Thread | None = None

    def scan_once(self, now: float | None = None) -> None:
        """Inspect immediate client folders and enqueue stable supported files."""
        self.root.mkdir(parents=True, exist_ok=True)
        moment = time.monotonic() if now is None else now
        with self.factory() as session:
            clients = {}
            from app.db.clients import Client, FinancialYear
            for client in session.query(Client).all():
                fy = session.query(FinancialYear).filter_by(client_id=client.id).order_by(FinancialYear.start_date.desc()).first()
                if fy:
                    clients[client.code] = (client, fy)
            for folder in self.root.iterdir():
                if not folder.is_dir() or folder.name == "processed":
                    continue
                target = clients.get(folder.name)
                if target is None:
                    logger.warning("ignored unknown watched folder", extra={"source": str(folder)})
                    continue
                client, fy = target
                for path in folder.iterdir():
                    if not path.is_file() or path.name == "processed":
                        continue
                    try:
                        size = path.stat().st_size
                    except OSError:
                        continue
                    previous = self._seen.get(path)
                    if previous is None or previous[0] != size:
                        self._seen[path] = (size, moment)
                        continue
                    if moment - previous[1] < 2:
                        continue
                    self._ingest(session, client.id, fy.id, path)
                    self._seen.pop(path, None)

    def _ingest(self, session: Session, client_id: int, fy_id: int, source: Path) -> None:
        """Store, audit, and move one stable file after the DB transaction succeeds."""
        content = source.read_bytes()
        mime = _detect_mime(content)
        processed = source.parent / "processed"
        processed.mkdir(exist_ok=True)
        if not content or len(content) > self.max_bytes or mime is None:
            logger.warning("watched file rejected", extra={"source": str(source), "error_type": "unsupported_file"})
            source.replace(processed / source.name)
            return
        ext = {"application/pdf": ".pdf", "image/jpeg": ".jpg", "image/png": ".png", "image/tiff": ".tiff"}[mime]
        upload_dir = self.data_dir / "uploads"
        upload_dir.mkdir(parents=True, exist_ok=True)
        stored = upload_dir / f"{uuid.uuid4().hex}{ext}"
        stored.write_bytes(content)
        try:
            document = Document(client_id=client_id, fy_id=fy_id, original_name=_safe_original_name(source.name),
                                stored_path=str(stored), sha256=hashlib.sha256(content).hexdigest(),
                                mime=mime, size=len(content), status=DocumentStatus.QUEUED)
            session.add(document)
            session.flush()
            write_audit(session, user_id=None, client_id=client_id, entity="document", entity_id=str(document.id),
                        action="watch_upload", new={"filename": document.original_name, "sha256": document.sha256})
            session.commit()
        except Exception:
            session.rollback()
            stored.unlink(missing_ok=True)
            raise
        source.replace(processed / source.name)
        logger.info("watched file queued", extra={"source": str(source), "document_id": document.id})

    def start(self) -> None:
        """Start the polling thread once."""
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = Thread(target=self._run, name="gst-folder-watcher", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        """Stop and join the polling thread."""
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=5)
            self._thread = None

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                self.scan_once()
            except Exception:
                logger.exception("watch folder scan failed")
            self._stop.wait(self.interval)
