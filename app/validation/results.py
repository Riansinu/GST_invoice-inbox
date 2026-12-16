"""Shared immutable validation result and rule context types."""

from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal

from app.config import Settings
from app.db.enums import ValidationSeverity


@dataclass(frozen=True)
class RuleResult:
    """One stable validation finding with explicit expected and actual values."""

    code: str
    severity: ValidationSeverity
    field: str | None
    message: str
    expected: str | None = None
    actual: str | None = None


@dataclass(frozen=True)
class DuplicateTarget:
    """Earlier invoice details used by the pure duplicate rule functions."""

    invoice_id: int
    supplier: str | None
    invoice_no: str | None
    invoice_date: date | None
    uploaded_at: datetime | None

    def description(self) -> str:
        """Format the earlier record's identifying information for a finding."""
        supplier = self.supplier or "unknown supplier"
        number = self.invoice_no or "unknown invoice number"
        invoice_date = self.invoice_date.isoformat() if self.invoice_date else "unknown date"
        uploaded = self.uploaded_at.isoformat(sep=" ", timespec="seconds") if self.uploaded_at else "unknown upload time"
        return (
            f"invoice #{self.invoice_id} from {supplier}, number {number}, "
            f"dated {invoice_date}, uploaded {uploaded}"
        )


@dataclass(frozen=True)
class ValidationContext:
    """Explicit settings and related records required by pure validation rules."""

    settings: Settings
    client_gstin: str | None = None
    financial_year_start: date | None = None
    financial_year_end: date | None = None
    today: date = field(default_factory=date.today)
    duplicate_hash: DuplicateTarget | None = None
    duplicate_invoice: DuplicateTarget | None = None
    duplicate_soft: DuplicateTarget | None = None


def make_result(
    code: str,
    severity: ValidationSeverity,
    field_name: str | None,
    message: str,
    expected: str | None = None,
    actual: str | None = None,
) -> RuleResult:
    """Construct a result using the shared stable result shape."""
    return RuleResult(code, severity, field_name, message, expected, actual)


def decimal_value(value: Decimal | None) -> Decimal:
    """Return an absent amount as exact zero while rejecting float inputs."""
    if value is None:
        return Decimal(0)
    if not isinstance(value, Decimal):
        raise TypeError("validation amounts must be Decimal values")
    return value


def format_money(value: Decimal) -> str:
    """Format an exact Decimal amount with two fractional digits."""
    return f"₹{value:,.2f}"


def buyer_pos_mismatch(invoice: object) -> tuple[str, str] | None:
    """Return buyer and POS codes only when both are present and differ."""
    buyer_gstin = getattr(invoice, "buyer_gstin", None)
    place_of_supply = getattr(invoice, "place_of_supply_code", None)
    if not buyer_gstin or not place_of_supply or len(buyer_gstin) < 2:
        return None
    buyer_state = buyer_gstin[:2]
    return (buyer_state, place_of_supply) if buyer_state != place_of_supply else None


def separate_pos_note(invoice: object) -> str:
    """Explain that a concurrent buyer/POS warning is distinct from tax heads."""
    mismatch = buyer_pos_mismatch(invoice)
    if mismatch is None:
        return ""
    from app.validation.states import state_name_for_code

    buyer_code, pos_code = mismatch
    buyer_name = state_name_for_code(buyer_code) or f"unknown state {buyer_code}"
    pos_name = state_name_for_code(pos_code) or f"unknown state {pos_code}"
    return (
        f" Separately, buyer GSTIN state {buyer_name} differs from place of supply "
        f"{pos_name}."
    )
