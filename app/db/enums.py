"""Shared database enum values."""

from enum import StrEnum


class WorkflowStatus(StrEnum):
    """Statuses shared by source documents and extracted invoices."""

    QUEUED = "queued"
    PROCESSING = "processing"
    FAILED = "failed"
    NEEDS_REVIEW = "needs_review"
    READY = "ready"
    APPROVED = "approved"
    REJECTED = "rejected"
    EXPORTED = "exported"


DocumentStatus = WorkflowStatus
InvoiceStatus = WorkflowStatus


class UserRole(StrEnum):
    """Roles defined by the product specification."""

    ADMIN = "admin"
    STAFF = "staff"


class ValidationSeverity(StrEnum):
    """Severity levels emitted by validation rules."""

    ERROR = "error"
    WARNING = "warning"
    INFO = "info"
