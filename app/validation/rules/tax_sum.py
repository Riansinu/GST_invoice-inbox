"""Invoice tax-head reconciliation against line items."""

from decimal import Decimal

from app.db.enums import ValidationSeverity
from app.validation.results import RuleResult, decimal_value, format_money, make_result


def check_tax_sum(invoice: object, context: object) -> list[RuleResult]:
    """Reconcile printed tax heads or derived line GST totals with invoice totals."""
    lines = getattr(invoice, "line_items", ()) or ()
    if not lines:
        return []
    if any(getattr(line, "tax_source", "printed") == "derived" for line in lines):
        line_tax = sum(
            (
                decimal_value(getattr(line, "cgst", None))
                + decimal_value(getattr(line, "sgst", None))
                + decimal_value(getattr(line, "igst", None))
                for line in lines
            ),
            Decimal(0),
        )
        invoice_tax = sum(
            (decimal_value(getattr(invoice, name, None)) for name in ("cgst", "sgst", "igst")),
            Decimal(0),
        )
        tolerance = Decimal(context.settings.line_amount_tolerance) * len(lines)
        difference = abs(line_tax - invoice_tax)
        if difference <= tolerance:
            return []
        return [make_result(
            "TAX_SUM", ValidationSeverity.ERROR, "tax_total",
            f"Derived line GST totals {format_money(line_tax)} from {len(lines)} lines; invoice GST total is {format_money(invoice_tax)}, a difference of {format_money(difference)} (tolerance {format_money(tolerance)} for derived line taxes).",
            format_money(invoice_tax), format_money(line_tax),
        )]

    tolerance = Decimal(context.settings.amount_tolerance)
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
