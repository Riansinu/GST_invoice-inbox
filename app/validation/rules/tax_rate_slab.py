"""Line-level or invoice-level effective GST rate validation."""

from decimal import Decimal

from app.db.enums import ValidationSeverity
from app.validation.results import RuleResult, decimal_value, format_money, make_result


def _allowed(rate: Decimal, slabs: tuple[Decimal, ...], tolerance: Decimal) -> bool:
    return any(abs(rate - slab) <= tolerance for slab in slabs)


def check_tax_rate_slab(invoice: object, context: object) -> list[RuleResult]:
    """Check each line separately, or invoice totals only when there are no lines."""
    settings = context.settings
    slabs = tuple(Decimal(value.strip()) for value in settings.gst_slabs.split(",") if value.strip())
    tolerance = Decimal(settings.tax_rate_tolerance)
    line_items = getattr(invoice, "line_items", ()) or ()
    results: list[RuleResult] = []
    if line_items:
        for index, line in enumerate(line_items):
            taxable = decimal_value(getattr(line, "taxable_value", None))
            field_name = f"line_items[{index}].taxable_value"
            if taxable == 0:
                results.append(make_result(
                    "ZERO_TAXABLE_LINE", ValidationSeverity.INFO, field_name,
                    f"Line {index + 1} has zero taxable value; its tax rate was not checked.",
                    "taxable value greater than ₹0.00", format_money(taxable),
                ))
                continue
            tax = sum((decimal_value(getattr(line, name, None)) for name in ("cgst", "sgst", "igst")), Decimal(0))
            rate = tax * Decimal(100) / taxable
            if not _allowed(rate, slabs, tolerance):
                allowed = ", ".join(f"{slab:g}%" for slab in slabs)
                results.append(make_result(
                    "TAX_RATE_SLAB", ValidationSeverity.WARNING, f"line_items[{index}].tax_rate",
                    f"Line {index + 1} has effective tax rate {rate:.2f}%; expected a configured slab ({allowed}) within {tolerance} percentage points.",
                    f"one of {allowed}% ± {tolerance} points", f"{rate:.2f}%",
                ))
        return results

    taxable_total = getattr(invoice, "taxable_total", None)
    if taxable_total is None:
        return results
    taxable = decimal_value(taxable_total)
    if taxable <= 0:
        return results
    tax = sum((decimal_value(getattr(invoice, name, None)) for name in ("cgst", "sgst", "igst")), Decimal(0))
    rate = tax * Decimal(100) / taxable
    if not _allowed(rate, slabs, tolerance):
        allowed = ", ".join(f"{slab:g}%" for slab in slabs)
        results.append(make_result(
            "TAX_RATE_SLAB", ValidationSeverity.WARNING, "taxable_total",
            f"Invoice effective tax rate is {rate:.2f}%; expected a configured slab ({allowed}) within {tolerance} percentage points.",
            f"one of {allowed}% ± {tolerance} points", f"{rate:.2f}%",
        ))
    return results
