"""Client workspaces and their financial years."""

from datetime import date

from sqlalchemy import Date, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Client(Base):
    """A GST-registered client served by a CA firm."""

    __tablename__ = "clients"
    __table_args__ = (UniqueConstraint("code", name="uq_clients_code"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(50), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    gstin: Mapped[str] = mapped_column(String(15), nullable=False)
    state_code: Mapped[str] = mapped_column(String(2), nullable=False)

    memberships: Mapped[list["UserClient"]] = relationship(
        back_populates="client", cascade="all, delete-orphan", passive_deletes=True
    )
    financial_years: Mapped[list["FinancialYear"]] = relationship(
        back_populates="client", cascade="all, delete-orphan", passive_deletes=True
    )


class FinancialYear(Base):
    """A client's financial-year range."""

    __tablename__ = "financial_years"
    __table_args__ = (
        UniqueConstraint("client_id", "label", name="uq_financial_years_client_label"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[int] = mapped_column(
        ForeignKey("clients.id", ondelete="CASCADE"), nullable=False, index=True
    )
    label: Mapped[str] = mapped_column(String(7), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)

    client: Mapped[Client] = relationship(back_populates="financial_years")


from app.db.users import UserClient
