"""Invoice tax-head reconciliation against line items."""

from decimal import Decimal

from app.db.enums import ValidationSeverity
from app.validation.results import RuleResult, decimal_value, format_money, make_result


def check_tax_sum(invoice: object, context: object) -> list[RuleResult]:
    """Compare each summed line tax head with its corresponding invoice total."""
    tolerance = Decimal(context.settings.amount_tolerance)
    lines = getattr(invoice, "line_items", ()) or ()
    if not lines:
        return []
    results: list[RuleResult] = []
    for name in ("cgst", "sgst", "igst", "cess"):
        line_sum = sum((decimal_value(getattr(line, name, None)) for line in lines), Decimal(0))
        invoice_total = decimal_value(getattr(invoice, name, None))
        difference = abs(line_sum - invoice_total)
        if difference > tolerance:
            results.append(make_result(
                "TAX_SUM", ValidationSeverity.ERROR, name,
                f"Line {name.upper()} totals {format_money(line_sum)}; invoice {name.upper()} is {format_money(invoice_total)}, a difference of {format_money(difference)}.",
                format_money(line_sum), format_money(invoice_total),
            ))
    return results
