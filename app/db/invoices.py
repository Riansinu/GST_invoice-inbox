"""Extracted invoices and their line items."""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.enums import InvoiceStatus
from app.db.types import Money, RateOrQuantity


class Invoice(Base):
    """Structured invoice fields extracted from a source document."""

    __tablename__ = "invoices"
    __table_args__ = (
        CheckConstraint(
            "status != 'rejected' OR "
            "(rejection_reason IS NOT NULL AND length(trim(rejection_reason)) > 0)",
            name="rejected_invoice_requires_reason",
        ),
        UniqueConstraint("document_id", name="uq_invoices_document_id"),
        Index(
            "ix_invoices_client_fy_supplier_invoice_norm",
            "client_id",
            "fy_id",
            "supplier_gstin",
            "invoice_no_norm",
        ),
        Index("ix_invoices_client_status", "client_id", "status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), nullable=False
    )
    client_id: Mapped[int] = mapped_column(
        ForeignKey("clients.id", ondelete="CASCADE"), nullable=False
    )
    fy_id: Mapped[int] = mapped_column(
        ForeignKey("financial_years.id", ondelete="CASCADE"), nullable=False
    )
    supplier_name: Mapped[str | None] = mapped_column(String(255))
    supplier_gstin: Mapped[str | None] = mapped_column(String(15))
    buyer_gstin: Mapped[str | None] = mapped_column(String(15))
    invoice_no: Mapped[str | None] = mapped_column(String(100))
    invoice_no_norm: Mapped[str | None] = mapped_column(String(100))
    invoice_date: Mapped[date | None] = mapped_column(Date)
    place_of_supply_code: Mapped[str | None] = mapped_column(String(2))
    reverse_charge: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="0")
    taxable_total: Mapped[Decimal | None] = mapped_column(Money())
    cgst: Mapped[Decimal] = mapped_column(Money(), nullable=False, default=Decimal("0.00"), server_default="0.00")
    sgst: Mapped[Decimal] = mapped_column(Money(), nullable=False, default=Decimal("0.00"), server_default="0.00")
    igst: Mapped[Decimal] = mapped_column(Money(), nullable=False, default=Decimal("0.00"), server_default="0.00")
    cess: Mapped[Decimal] = mapped_column(Money(), nullable=False, default=Decimal("0.00"), server_default="0.00")
    round_off: Mapped[Decimal] = mapped_column(Money(), nullable=False, default=Decimal("0.00"), server_default="0.00")
    grand_total: Mapped[Decimal | None] = mapped_column(Money())
    status: Mapped[InvoiceStatus] = mapped_column(
        Enum(
            InvoiceStatus,
            name="workflow_status",
            native_enum=False,
            create_constraint=True,
            values_callable=lambda values: [value.value for value in values],
        ),
        nullable=False,
        default=InvoiceStatus.NEEDS_REVIEW,
        server_default=InvoiceStatus.NEEDS_REVIEW.value,
    )
    approved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    rejection_reason: Mapped[str | None] = mapped_column(Text)
    rejected_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    rejected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    document: Mapped["Document"] = relationship(back_populates="invoice")
    line_items: Mapped[list["LineItem"]] = relationship(
        back_populates="invoice", cascade="all, delete-orphan", passive_deletes=True
    )


class LineItem(Base):
    """A single invoice line with exact amounts and rates."""

    __tablename__ = "line_items"
    __table_args__ = (
        UniqueConstraint("invoice_id", "position", name="uq_line_items_invoice_position"),
        CheckConstraint("tax_source IN ('printed', 'derived')", name="line_tax_source_valid"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    invoice_id: Mapped[int] = mapped_column(
        ForeignKey("invoices.id", ondelete="CASCADE"), nullable=False, index=True
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    description: Mapped[str | None] = mapped_column(String(500))
    hsn: Mapped[str | None] = mapped_column(String(20))
    qty: Mapped[Decimal | None] = mapped_column(RateOrQuantity())
    unit: Mapped[str | None] = mapped_column(String(30))
    rate: Mapped[Decimal | None] = mapped_column(RateOrQuantity())
    discount: Mapped[Decimal] = mapped_column(Money(), nullable=False, default=Decimal("0.00"), server_default="0.00")
    taxable_value: Mapped[Decimal] = mapped_column(Money(), nullable=False)
    tax_rate: Mapped[Decimal | None] = mapped_column(RateOrQuantity())
    cgst: Mapped[Decimal] = mapped_column(Money(), nullable=False, default=Decimal("0.00"), server_default="0.00")
    sgst: Mapped[Decimal] = mapped_column(Money(), nullable=False, default=Decimal("0.00"), server_default="0.00")
    igst: Mapped[Decimal] = mapped_column(Money(), nullable=False, default=Decimal("0.00"), server_default="0.00")
    cess: Mapped[Decimal] = mapped_column(Money(), nullable=False, default=Decimal("0.00"), server_default="0.00")
    tax_source: Mapped[str] = mapped_column(String(10), nullable=False, default="derived", server_default="derived")

    invoice: Mapped[Invoice] = relationship(back_populates="line_items")


from app.db.documents import Document
