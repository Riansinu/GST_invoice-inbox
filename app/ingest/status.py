"""Central workflow transition graph with same-transaction auditing."""

from datetime import UTC, datetime

from sqlalchemy import update
from sqlalchemy.orm import Session

from app.audit.writer import write_audit
from app.db.enums import WorkflowStatus

ALLOWED_TRANSITIONS: dict[WorkflowStatus, frozenset[WorkflowStatus]] = {
    WorkflowStatus.QUEUED: frozenset({WorkflowStatus.PROCESSING}),
    WorkflowStatus.PROCESSING: frozenset({
        WorkflowStatus.FAILED, WorkflowStatus.NEEDS_REVIEW, WorkflowStatus.READY,
    }),
    WorkflowStatus.FAILED: frozenset({WorkflowStatus.QUEUED}),
    WorkflowStatus.NEEDS_REVIEW: frozenset({
        WorkflowStatus.NEEDS_REVIEW, WorkflowStatus.READY, WorkflowStatus.APPROVED,
        WorkflowStatus.REJECTED,
    }),
    WorkflowStatus.READY: frozenset({
        WorkflowStatus.NEEDS_REVIEW, WorkflowStatus.APPROVED, WorkflowStatus.REJECTED,
    }),
    WorkflowStatus.APPROVED: frozenset({WorkflowStatus.NEEDS_REVIEW, WorkflowStatus.EXPORTED}),
    WorkflowStatus.REJECTED: frozenset({WorkflowStatus.NEEDS_REVIEW}),
    WorkflowStatus.EXPORTED: frozenset({WorkflowStatus.NEEDS_REVIEW}),
}


def transition_status(
    session: Session,
    record: object,
    new_status: WorkflowStatus,
    *,
    user_id: int | None = None,
    reason: str | None = None,
    recovery: bool = False,
) -> None:
    """Change workflow state only across declared edges and append audit event."""
    old_status = record.status
    if old_status == new_status:
        return
    allowed = ALLOWED_TRANSITIONS.get(old_status, frozenset())
    if recovery and old_status is WorkflowStatus.PROCESSING:
        allowed = allowed | {WorkflowStatus.QUEUED}
    if new_status not in allowed:
        raise ValueError(f"Illegal status transition: {old_status.value} -> {new_status.value}")
    if new_status is WorkflowStatus.REJECTED and not (reason and reason.strip()):
        raise ValueError("A rejection reason is required.")

    values: dict[str, object] = {"status": new_status}
    if hasattr(record, "processing_started_at"):
        values["processing_started_at"] = (
            datetime.now(UTC) if new_status is WorkflowStatus.PROCESSING else None
        )
    if hasattr(record, "rejection_reason") and new_status is WorkflowStatus.REJECTED:
        values.update(
            rejection_reason=reason.strip(),
            rejected_by=user_id,
            rejected_at=datetime.now(UTC),
        )
    elif hasattr(record, "rejection_reason") and old_status is WorkflowStatus.REJECTED:
        values.update(rejection_reason=None, rejected_by=None, rejected_at=None)
    changed = session.execute(
        update(type(record))
        .where(type(record).id == record.id, type(record).status == old_status)
        .values(**values)
    )
    if changed.rowcount != 1:
        raise ValueError("Status changed concurrently; reload before retrying.")
    record.status = new_status
    if hasattr(record, "processing_started_at"):
        record.processing_started_at = values["processing_started_at"]
    if hasattr(record, "rejection_reason") and new_status is WorkflowStatus.REJECTED:
        record.rejection_reason = reason.strip()
        record.rejected_by = user_id
        record.rejected_at = values["rejected_at"]
    elif old_status is WorkflowStatus.REJECTED and new_status is WorkflowStatus.NEEDS_REVIEW:
        record.rejection_reason = None
        record.rejected_by = None
        record.rejected_at = None
    write_audit(
        session, user_id=user_id, client_id=record.client_id,
        entity="invoice" if hasattr(record, "invoice_no") else "document",
        entity_id=str(record.id), action="status_change", field="status",
        old=old_status.value, new=new_status.value,
    )
