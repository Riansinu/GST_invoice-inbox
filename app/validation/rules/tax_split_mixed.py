"""Mixed inter-state and intra-state tax-head validation."""

from app.db.enums import ValidationSeverity
from app.validation.results import (
    RuleResult,
    decimal_value,
    format_money,
    make_result,
    separate_pos_note,
)


def check_tax_split_mixed(invoice: object, context: object) -> list[RuleResult]:
    """Emit only TAX_SPLIT_MIXED when IGST and either local tax head are nonzero."""
    del context
    igst = decimal_value(getattr(invoice, "igst", None))
    cgst = decimal_value(getattr(invoice, "cgst", None))
    sgst = decimal_value(getattr(invoice, "sgst", None))
    if not igst or not (cgst or sgst):
        return []
    actual = f"IGST {format_money(igst)}, CGST {format_money(cgst)}, SGST {format_money(sgst)}"
    message = f"Both IGST ({format_money(igst)}) and local tax heads are present; {actual}."
    message += separate_pos_note(invoice)
    return [make_result(
        "TAX_SPLIT_MIXED", ValidationSeverity.ERROR, "igst", message,
        "one inter-state or intra-state tax pattern, not both", actual,
    )]
