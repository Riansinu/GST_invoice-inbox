"""Line arithmetic validation."""

from decimal import Decimal

from app.db.enums import ValidationSeverity
from app.validation.results import RuleResult, decimal_value, format_money, make_result


def check_line_total(invoice: object, context: object) -> list[RuleResult]:
    """Check quantity times unit price minus discount against taxable value."""
    tolerance = Decimal(context.settings.line_amount_tolerance)
    results: list[RuleResult] = []
    for index, line in enumerate(getattr(invoice, "line_items", ()) or ()):
        raw_quantity = getattr(line, "qty", getattr(line, "quantity", None))
        raw_rate = getattr(line, "rate", getattr(line, "unit_price", None))
        raw_taxable = getattr(line, "taxable_value", None)
        if raw_quantity is None or raw_rate is None or raw_taxable is None:
            continue
        quantity = decimal_value(raw_quantity)
        rate = decimal_value(raw_rate)
        taxable = decimal_value(raw_taxable)
        discount = decimal_value(getattr(line, "discount", None))
        expected = quantity * rate - discount
        difference = abs(expected - taxable)
        if difference > tolerance:
            results.append(make_result(
                "LINE_TOTAL", ValidationSeverity.ERROR, f"line_items[{index}].taxable_value",
                f"Line {index + 1} calculates to {format_money(expected)} ({quantity} × {format_money(rate)} − {format_money(discount)}); taxable value is {format_money(taxable)}, a difference of {format_money(difference)}.",
                format_money(expected), format_money(taxable),
            ))
    return results
