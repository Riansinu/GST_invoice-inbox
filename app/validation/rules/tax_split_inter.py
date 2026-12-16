"""Inter-state tax-head validation."""

from app.db.enums import ValidationSeverity
from app.validation.results import (
    RuleResult,
    decimal_value,
    format_money,
    make_result,
    separate_pos_note,
)
from app.validation.states import state_name_for_code


def check_tax_split_inter(invoice: object, context: object) -> list[RuleResult]:
    """Check IGST-only tax when supplier state differs from resolved POS."""
    del context
    supplier = getattr(invoice, "supplier_gstin", None)
    pos = getattr(invoice, "place_of_supply_code", None)
    buyer = getattr(invoice, "buyer_gstin", None)
    resolved_pos = pos or (buyer[:2] if buyer and len(buyer) >= 2 else None)
    if (
        not supplier
        or len(supplier) < 2
        or state_name_for_code(supplier[:2]) is None
        or not resolved_pos
        or supplier[:2] == resolved_pos
    ):
        return []
    cgst = decimal_value(getattr(invoice, "cgst", None))
    sgst = decimal_value(getattr(invoice, "sgst", None))
    igst = decimal_value(getattr(invoice, "igst", None))
    if igst and (cgst or sgst):
        return []
    if cgst == 0 and sgst == 0 and igst != 0:
        return []
    actual = f"CGST {format_money(cgst)}, SGST {format_money(sgst)}, IGST {format_money(igst)}"
    message = (
        f"For an inter-state supply, IGST should be used alone; found {actual}."
    ) + separate_pos_note(invoice)
    return [make_result(
        "TAX_SPLIT_INTER", ValidationSeverity.ERROR, "igst",
        message, "CGST ₹0.00, SGST ₹0.00, and positive IGST", actual,
    )]
