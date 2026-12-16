"""Invoice grand-total arithmetic validation."""

from decimal import Decimal

from app.db.enums import ValidationSeverity
from app.validation.results import RuleResult, decimal_value, format_money, make_result


def check_grand_total(invoice: object, context: object) -> list[RuleResult]:
    """Reconcile taxable amount, all taxes, cess, and round-off to grand total."""
    taxable = getattr(invoice, "taxable_total", None)
    actual = getattr(invoice, "grand_total", None)
    if taxable is None or actual is None:
        return []
    expected = sum((
        decimal_value(taxable),
        decimal_value(getattr(invoice, "cgst", None)),
        decimal_value(getattr(invoice, "sgst", None)),
        decimal_value(getattr(invoice, "igst", None)),
        decimal_value(getattr(invoice, "cess", None)),
        decimal_value(getattr(invoice, "round_off", None)),
    ), Decimal(0))
    actual_total = decimal_value(actual)
    difference = abs(expected - actual_total)
    tolerance = Decimal(context.settings.amount_tolerance)
    if difference <= tolerance:
        return []
    return [make_result(
        "GRAND_TOTAL", ValidationSeverity.ERROR, "grand_total",
        f"Expected grand total {format_money(expected)} from taxable value, taxes, cess and round-off; found {format_money(actual_total)}, a difference of {format_money(difference)}.",
        format_money(expected), format_money(actual_total),
    )]
