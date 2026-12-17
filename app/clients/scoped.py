"""Client membership scoped query helpers."""

from datetime import date
from typing import Annotated

from fastapi import Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.dependencies import current_user, get_db
from app.db.audit import AuditLog
from app.db.clients import Client, FinancialYear
from app.db.documents import Document
from app.db.enums import DocumentStatus, UserRole, WorkflowStatus
from app.db.invoices import Invoice
from app.db.users import User, UserClient
from app.db.validation import ValidationResult


class ScopedData:
    """Queries that restrict every client record to the current user's memberships."""

    def __init__(self, session: Session, user: User) -> None:
        self.session = session
        self.user = user

    def clients(self) -> list[Client]:
        """List only workspaces where the current user has membership."""
        statement = (
            select(Client)
            .join(UserClient, UserClient.client_id == Client.id)
            .where(UserClient.user_id == self.user.id)
            .order_by(Client.name)
        )
        return list(self.session.scalars(statement))

    def client(self, client_id: int) -> Client:
        """Load a member workspace or conceal its existence with a 404."""
        statement = (
            select(Client)
            .join(UserClient, UserClient.client_id == Client.id)
            .where(Client.id == client_id, UserClient.user_id == self.user.id)
        )
        client = self.session.scalar(statement)
        if client is None:
            raise HTTPException(status_code=404, detail="Client not found.")
        return client

    def financial_year(self, client_id: int, fy_id: int) -> FinancialYear:
        """Load a financial year through the user's client membership."""
        statement = (
            select(FinancialYear)
            .join(Client, Client.id == FinancialYear.client_id)
            .join(UserClient, UserClient.client_id == Client.id)
            .where(
                FinancialYear.id == fy_id,
                FinancialYear.client_id == client_id,
                UserClient.user_id == self.user.id,
            )
        )
        financial_year = self.session.scalar(statement)
        if financial_year is None:
            raise HTTPException(status_code=404, detail="Financial year not found.")
        return financial_year

    def document(self, client_id: int, document_id: int) -> Document:
        """Load a client document only through an active membership join."""
        statement = (
            select(Document)
            .join(Client, Client.id == Document.client_id)
            .join(UserClient, UserClient.client_id == Client.id)
            .where(
                Document.id == document_id,
                Document.client_id == client_id,
                UserClient.user_id == self.user.id,
            )
        )
        document = self.session.scalar(statement)
        if document is None:
            raise HTTPException(status_code=404, detail="Document not found.")
        return document

    def invoice(self, client_id: int, invoice_id: int) -> Invoice:
        """Load an invoice through the user's client membership join."""
        statement = (
            select(Invoice)
            .join(Client, Client.id == Invoice.client_id)
            .join(UserClient, UserClient.client_id == Client.id)
            .where(
                Invoice.id == invoice_id,
                Invoice.client_id == client_id,
                UserClient.user_id == self.user.id,
            )
        )
        invoice = self.session.scalar(statement)
        if invoice is None:
            raise HTTPException(status_code=404, detail="Invoice not found.")
        return invoice

    def audit_entries(self, client_id: int, *, limit: int = 100) -> list[AuditLog]:
        """List audit rows only for a client the current user belongs to."""
        self.client(client_id)
        statement = (
            select(AuditLog)
            .join(Client, Client.id == AuditLog.client_id)
            .join(UserClient, UserClient.client_id == Client.id)
            .where(AuditLog.client_id == client_id, UserClient.user_id == self.user.id)
            .order_by(AuditLog.ts.desc(), AuditLog.id.desc())
            .limit(min(max(limit, 1), 500))
        )
        return list(self.session.scalars(statement))

    def inbox_documents(
        self,
        client_id: int,
        *,
        status: WorkflowStatus | None = None,
        supplier: str | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
        rule_code: str | None = None,
        sort: str = "created_at",
        descending: bool = True,
        page: int = 1,
        page_size: int = 25,
    ) -> tuple[list[Document], int]:
        """List a client's documents with filters, stable ordering, and a page window."""
        self.client(client_id)
        statement = (
            select(Document)
            .join(Client, Client.id == Document.client_id)
            .join(UserClient, UserClient.client_id == Client.id)
            .outerjoin(Invoice, Invoice.document_id == Document.id)
            .where(UserClient.user_id == self.user.id, Document.client_id == client_id)
        )
        if status is not None:
            statement = statement.where(Document.status == status)
        if supplier:
            pattern = f"%{supplier.strip()}%"
            statement = statement.where(
                (Invoice.supplier_name.ilike(pattern)) | (Invoice.supplier_gstin.ilike(pattern))
            )
        if date_from:
            statement = statement.where(Invoice.invoice_date >= date_from)
        if date_to:
            statement = statement.where(Invoice.invoice_date <= date_to)
        if rule_code:
            statement = statement.join(
                ValidationResult,
                (ValidationResult.invoice_id == Invoice.id)
                & ValidationResult.resolved.is_(False),
            ).where(ValidationResult.rule_code == rule_code)
        filtered_ids = statement.with_only_columns(Document.id).order_by(None).distinct().subquery()
        count_statement = select(func.count()).select_from(filtered_ids)
        total = int(self.session.scalar(count_statement) or 0)
        sort_columns = {
            "created_at": Document.created_at,
            "status": Document.status,
            "supplier": Invoice.supplier_name,
            "invoice_date": Invoice.invoice_date,
        }
        sort_column = sort_columns.get(sort, Document.created_at)
        order = sort_column.desc() if descending else sort_column.asc()
        rows = list(
            self.session.scalars(
                statement.distinct()
                .order_by(order, Document.id)
                .offset((page - 1) * page_size)
                .limit(page_size)
            ).unique()
        )
        return rows, total

    def invoices(
        self,
        client_id: int,
        *,
        statuses: set[WorkflowStatus] | None = None,
        month_start: date | None = None,
        month_end: date | None = None,
        fy_id: int | None = None,
    ) -> list[Invoice]:
        """List invoices for a member client using optional status/date/FY scopes."""
        self.client(client_id)
        statement = (
            select(Invoice)
            .join(Client, Client.id == Invoice.client_id)
            .join(UserClient, UserClient.client_id == Client.id)
            .where(UserClient.user_id == self.user.id, Invoice.client_id == client_id)
        )
        if statuses:
            statement = statement.where(Invoice.status.in_(statuses))
        if month_start:
            statement = statement.where(Invoice.invoice_date >= month_start)
        if month_end:
            statement = statement.where(Invoice.invoice_date <= month_end)
        if fy_id:
            statement = statement.where(Invoice.fy_id == fy_id)
        return list(self.session.scalars(statement.order_by(Invoice.invoice_date, Invoice.id)))

    def status_counts(
        self, client_id: int, *, month_start: date | None = None, month_end: date | None = None
    ) -> dict[WorkflowStatus, int]:
        """Count each document status in one member client."""
        self.client(client_id)
        statement = (
            select(Document.status, func.count(Document.id))
            .join(Client, Client.id == Document.client_id)
            .join(UserClient, UserClient.client_id == Client.id)
            .where(UserClient.user_id == self.user.id, Document.client_id == client_id)
        )
        if month_start or month_end:
            statement = statement.outerjoin(Invoice, Invoice.document_id == Document.id)
        if month_start:
            statement = statement.where(Invoice.invoice_date >= month_start)
        if month_end:
            statement = statement.where(Invoice.invoice_date <= month_end)
        statement = statement.group_by(Document.status)
        values = {status: count for status, count in self.session.execute(statement)}
        return {status: int(values.get(status, 0)) for status in WorkflowStatus}

    def top_rule_codes(
        self, client_id: int, *, limit: int = 10, month_start: date | None = None, month_end: date | None = None
    ) -> list[tuple[str, int]]:
        """Count unresolved rule codes for one member client."""
        self.client(client_id)
        statement = (
            select(ValidationResult.rule_code, func.count(ValidationResult.id))
            .join(Invoice, Invoice.id == ValidationResult.invoice_id)
            .join(Client, Client.id == Invoice.client_id)
            .join(UserClient, UserClient.client_id == Client.id)
            .where(
                UserClient.user_id == self.user.id,
                Invoice.client_id == client_id,
                ValidationResult.resolved.is_(False),
            )
        )
        if month_start:
            statement = statement.where(Invoice.invoice_date >= month_start)
        if month_end:
            statement = statement.where(Invoice.invoice_date <= month_end)
        statement = statement.group_by(ValidationResult.rule_code).order_by(
            func.count(ValidationResult.id).desc(), ValidationResult.rule_code
        ).limit(limit)
        return [(code, int(count)) for code, count in self.session.execute(statement)]

    def recent_failures(
        self, client_id: int, *, limit: int = 10, month_start: date | None = None,
        month_end: date | None = None,
    ) -> list[Document]:
        """List failed documents for one member client."""
        self.client(client_id)
        statement = (
            select(Document)
            .join(Client, Client.id == Document.client_id)
            .join(UserClient, UserClient.client_id == Client.id)
            .where(
                UserClient.user_id == self.user.id,
                Document.client_id == client_id,
                Document.status == DocumentStatus.FAILED,
            )
            .order_by(Document.created_at.desc(), Document.id.desc())
            .limit(limit)
        )
        if month_start or month_end:
            statement = statement.outerjoin(Invoice, Invoice.document_id == Document.id)
        if month_start:
            statement = statement.where(Invoice.invoice_date >= month_start)
        if month_end:
            statement = statement.where(Invoice.invoice_date <= month_end)
        return list(self.session.scalars(statement))

    def watch_target(self, client_code: str) -> tuple[Client, FinancialYear] | None:
        """Resolve a system watched-folder name to exactly one client and latest FY."""
        client = self.session.scalar(select(Client).where(Client.code == client_code))
        if client is None:
            return None
        financial_year = self.session.scalar(
            select(FinancialYear)
            .where(FinancialYear.client_id == client.id)
            .order_by(FinancialYear.start_date.desc(), FinancialYear.id.desc())
            .limit(1)
        )
        return (client, financial_year) if financial_year is not None else None

    def admin_client_status_counts(
        self, *, month_start: date | None = None, month_end: date | None = None
    ) -> list[tuple[Client, dict[WorkflowStatus, int]]]:
        """Return status totals across clients only to an administrator."""
        if self.user.role is not UserRole.ADMIN:
            raise HTTPException(status_code=403, detail="Administrator access is required.")
        clients = list(self.session.scalars(select(Client).order_by(Client.name)))
        return [(client, self.status_counts_for_system_client(
            client.id, month_start=month_start, month_end=month_end
        )) for client in clients]

    def status_counts_for_system_client(
        self, client_id: int, *, month_start: date | None = None, month_end: date | None = None
    ) -> dict[WorkflowStatus, int]:
        """Count statuses for a single client inside an administrator-only report."""
        statement = select(Document.status, func.count(Document.id)).where(Document.client_id == client_id)
        if month_start or month_end:
            statement = statement.outerjoin(Invoice, Invoice.document_id == Document.id)
        if month_start:
            statement = statement.where(Invoice.invoice_date >= month_start)
        if month_end:
            statement = statement.where(Invoice.invoice_date <= month_end)
        values = dict(self.session.execute(statement.group_by(Document.status)).all())
        return {status: int(values.get(status, 0)) for status in WorkflowStatus}


def get_scoped_data(
    session: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(current_user)],
) -> ScopedData:
    """Provide route handlers with membership-scoped access to client records."""
    return ScopedData(session, user)
