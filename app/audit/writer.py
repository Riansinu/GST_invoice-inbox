"""Append audit records to a caller-owned transaction."""

from sqlalchemy.orm import Session

from app.db.audit import AuditLog


def write_audit(
    session: Session,
    user_id: int | None,
    client_id: int | None,
    entity: str,
    entity_id: str,
    action: str,
    field: str | None = None,
    old: object | None = None,
    new: object | None = None,
) -> AuditLog:
    """Add an audit row without flushing, committing, or opening a transaction."""
    row = AuditLog(
        user_id=user_id,
        client_id=client_id,
        entity=entity,
        entity_id=entity_id,
        action=action,
        field=field,
        old_value=None if old is None else str(old),
        new_value=None if new is None else str(new),
    )
    session.add(row)
    return row
