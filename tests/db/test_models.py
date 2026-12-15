"""Database model behavior and exact numeric storage tests."""

from collections.abc import Callable
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import String, select
from sqlalchemy.dialects.sqlite import dialect as sqlite_dialect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.audit import AuditLog
from app.db.clients import Client, FinancialYear
from app.db.documents import Document
from app.db.enums import (
    DocumentStatus,
    InvoiceStatus,
    UserRole,
    ValidationSeverity,
    WorkflowStatus,
)
from app.db.invoices import Invoice, LineItem
from app.db.types import Money, RateOrQuantity
from app.db.users import User, UserClient
from app.db.validation import ValidationResult


def add_workspace(session: Session) -> tuple[User, Client, FinancialYear, Document, Invoice]:
    """Create the parent rows needed for invoice-related model tests."""
    user = User(username="staff@example.invalid", password_hash="argon2$hash", role=UserRole.STAFF)
    client = Client(code="client-1", name="Example Client", gstin="27AAAAA0000A1Z5", state_code="27")
    year = FinancialYear(
        client=client,
        label="2026-27",
        start_date=date(2026, 4, 1),
        end_date=date(2027, 3, 31),
    )
    session.add_all([user, client, year])
    session.flush()
    session.add(UserClient(user=user, client=client))
    document = Document(
        client_id=client.id,
        fy_id=year.id,
        original_name="invoice.pdf",
        stored_path=str(Path("stored") / "one.pdf"),
        sha256="a" * 64,
        mime="application/pdf",
        size=100,
        uploaded_by=user.id,
        status=WorkflowStatus.QUEUED,
    )
    session.add(document)
    session.flush()
    invoice = Invoice(
        document_id=document.id,
        client_id=client.id,
        fy_id=year.id,
        invoice_no="INV-1",
        invoice_no_norm="INV-1",
        taxable_total=Decimal("0.30"),
        cgst=Decimal("0.00"),
        sgst=Decimal("0.00"),
        igst=Decimal("0.00"),
        cess=Decimal("0.00"),
        round_off=Decimal("0.00"),
        grand_total=Decimal("0.30"),
        status=InvoiceStatus.NEEDS_REVIEW,
    )
    session.add(invoice)
    session.flush()
    return user, client, year, document, invoice


def test_each_model_can_be_saved_and_read_back(db_session: Session) -> None:
    user, client, _year, document, invoice = add_workspace(db_session)
    document.status = DocumentStatus.REJECTED
    line = LineItem(
        invoice_id=invoice.id,
        position=1,
        description="Item",
        qty=Decimal("1.000000"),
        rate=Decimal("0.300000"),
        taxable_value=Decimal("0.30"),
    )
    result = ValidationResult(
        invoice_id=invoice.id,
        rule_code="ZERO_TAXABLE_LINE",
        severity=ValidationSeverity.INFO,
        message="The line has no taxable value.",
        resolved=False,
    )
    audit = AuditLog(
        user_id=user.id,
        client_id=client.id,
        entity="invoice",
        entity_id=str(invoice.id),
        action="created",
    )
    db_session.add_all([line, result, audit])
    db_session.commit()

    for model in (User, Client, FinancialYear, UserClient, Document, Invoice, LineItem, ValidationResult, AuditLog):
        assert db_session.scalar(select(model).limit(1)) is not None

    assert db_session.get(Document, document.id).status is WorkflowStatus.REJECTED
    assert db_session.get(Invoice, invoice.id).status is WorkflowStatus.NEEDS_REVIEW
    assert db_session.get(ValidationResult, result.id).severity is ValidationSeverity.INFO


def test_money_and_rate_values_round_trip_exactly(db_session: Session) -> None:
    _, _, _, _, invoice = add_workspace(db_session)
    invoice.taxable_total = Decimal("0.10") + Decimal("0.20")
    invoice.grand_total = Decimal("1234567.89")
    line = LineItem(
        invoice_id=invoice.id,
        position=1,
        qty=Decimal("0.123456"),
        rate=Decimal("7.654321"),
        tax_rate=Decimal("18.000000"),
        taxable_value=Decimal("0.30"),
    )
    db_session.add(line)
    db_session.commit()
    invoice_id = invoice.id
    line_id = line.id
    raw_storage = db_session.connection().exec_driver_sql(
        "SELECT typeof(grand_total), grand_total FROM invoices WHERE id = ?",
        (invoice_id,),
    ).one()
    assert raw_storage == ("text", "1234567.89")
    db_session.expire_all()

    reloaded_invoice = db_session.get(Invoice, invoice_id)
    reloaded_line = db_session.get(LineItem, line_id)
    assert reloaded_invoice.taxable_total == Decimal("0.30")
    assert reloaded_invoice.grand_total == Decimal("1234567.89")
    assert reloaded_line.qty == Decimal("0.123456")
    assert reloaded_line.rate == Decimal("7.654321")
    assert reloaded_line.tax_rate == Decimal("18.000000")


@pytest.mark.parametrize(
    ("insert_first", "insert_duplicate"),
    [
        (
            lambda session: User(username="same", password_hash="hash"),
            lambda session: User(username="same", password_hash="other"),
        ),
        (
            lambda session: Client(code="same", name="A", gstin="27AAAAA0000A1Z5", state_code="27"),
            lambda session: Client(code="same", name="B", gstin="27AAAAA0000A1Z5", state_code="27"),
        ),
    ],
)
def test_user_and_client_unique_constraints(
    db_session: Session,
    insert_first: Callable[[Session], User | Client],
    insert_duplicate: Callable[[Session], User | Client],
) -> None:
    db_session.add(insert_first(db_session))
    db_session.commit()
    db_session.add(insert_duplicate(db_session))
    with pytest.raises(IntegrityError):
        db_session.commit()


def test_financial_year_and_membership_unique_constraints(db_session: Session) -> None:
    user, client, _, _, _ = add_workspace(db_session)
    db_session.commit()

    db_session.add(
        FinancialYear(
            client_id=client.id,
            label="2026-27",
            start_date=date(2026, 4, 1),
            end_date=date(2027, 3, 31),
        )
    )
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    db_session.add(UserClient(user_id=user.id, client_id=client.id))
    with pytest.raises(IntegrityError):
        db_session.commit()


def test_document_and_line_position_constraints(db_session: Session) -> None:
    _, _, _, document, invoice = add_workspace(db_session)
    db_session.commit()

    duplicate_invoice = Invoice(
        document_id=document.id,
        client_id=invoice.client_id,
        fy_id=invoice.fy_id,
        status=InvoiceStatus.NEEDS_REVIEW,
    )
    db_session.add(duplicate_invoice)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    db_session.add_all(
        [
            LineItem(invoice_id=invoice.id, position=1, taxable_value=Decimal("1.00")),
            LineItem(invoice_id=invoice.id, position=1, taxable_value=Decimal("1.00")),
        ]
    )
    with pytest.raises(IntegrityError):
        db_session.commit()


def test_rejected_invoice_requires_a_nonempty_reason(db_session: Session) -> None:
    _, _, _, _, invoice = add_workspace(db_session)
    invoice.status = InvoiceStatus.REJECTED
    invoice.rejection_reason = "   "

    with pytest.raises(IntegrityError):
        db_session.commit()


def test_foreign_keys_reject_missing_parent(db_session: Session) -> None:
    db_session.add(
        Document(
            client_id=9876,
            fy_id=8765,
            original_name="missing.pdf",
            stored_path="missing.pdf",
            sha256="b" * 64,
            mime="application/pdf",
            size=1,
            status=WorkflowStatus.QUEUED,
        )
    )
    with pytest.raises(IntegrityError):
        db_session.commit()


def test_client_delete_preserves_audit_log(db_session: Session) -> None:
    _, client, _, _, _ = add_workspace(db_session)
    audit = AuditLog(
        client_id=client.id,
        entity="client",
        entity_id=str(client.id),
        action="created",
    )
    db_session.add(audit)
    db_session.commit()
    audit_id = audit.id

    db_session.delete(client)
    db_session.commit()
    db_session.expire_all()

    preserved = db_session.get(AuditLog, audit_id)
    assert preserved is not None
    assert preserved.client_id is None


def test_audit_model_has_no_update_or_delete_helper() -> None:
    from app.db import audit as audit_module

    assert not hasattr(AuditLog, "update")
    assert not hasattr(AuditLog, "delete")
    assert not any(
        callable(value) and name.startswith(("update", "delete"))
        for name, value in vars(audit_module).items()
    )


def test_sqlite_decimal_columns_are_text_backed() -> None:
    money_type = Money()
    rate_type = RateOrQuantity()
    assert (money_type.impl.precision, money_type.impl.scale) == (14, 2)
    assert isinstance(money_type.load_dialect_impl(sqlite_dialect()), String)
    assert (rate_type.impl.precision, rate_type.impl.scale) == (18, 6)


def test_exact_decimal_types_reject_float_values() -> None:
    with pytest.raises(TypeError, match="float values are not accepted"):
        Money().process_bind_param(1.25, sqlite_dialect())
