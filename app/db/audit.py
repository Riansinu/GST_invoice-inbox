"""Append-only audit records."""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text, event, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class AuditLog(Base):
    """Audit event retained when its actor or client is removed."""

    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(primary_key=True)
    ts: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.current_timestamp()
    )
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    client_id: Mapped[int | None] = mapped_column(ForeignKey("clients.id", ondelete="SET NULL"))
    entity: Mapped[str] = mapped_column(String(50), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(100), nullable=False)
    action: Mapped[str] = mapped_column(String(50), nullable=False)
    field: Mapped[str | None] = mapped_column(String(100))
    old_value: Mapped[str | None] = mapped_column(Text)
    new_value: Mapped[str | None] = mapped_column(Text)


@event.listens_for(AuditLog, "before_update")
def prevent_audit_update(mapper: object, connection: object, target: AuditLog) -> None:
    """Keep audit history append-only by rejecting ORM updates."""
    raise ValueError("audit_log rows are append-only")


@event.listens_for(AuditLog, "before_delete")
def prevent_audit_delete(mapper: object, connection: object, target: AuditLog) -> None:
    """Keep audit history append-only by rejecting ORM deletes."""
    raise ValueError("audit_log rows are append-only")
