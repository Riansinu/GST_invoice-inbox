"""Intra-state tax-head validation."""

from app.db.enums import ValidationSeverity
from app.validation.results import (
    RuleResult,
    decimal_value,
    format_money,
    make_result,
    separate_pos_note,
)
from app.validation.states import state_name_for_code


def check_tax_split_intra(invoice: object, context: object) -> list[RuleResult]:
    """Check equal CGST/SGST and zero IGST when supplier state equals POS."""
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
        or supplier[:2] != resolved_pos
    ):
        return []
    cgst = decimal_value(getattr(invoice, "cgst", None))
    sgst = decimal_value(getattr(invoice, "sgst", None))
    igst = decimal_value(getattr(invoice, "igst", None))
    if igst and (cgst or sgst):
        return []
    if cgst == sgst and igst == 0:
        return []
    detail = (
        f"CGST ({format_money(cgst)}) and SGST ({format_money(sgst)}) "
        f"differ by {format_money(abs(cgst - sgst))}; "
        if cgst != sgst else ""
    )
    if igst:
        detail += f"IGST ({format_money(igst)}) is also present; "
    message = f"{detail}for an intra-state supply CGST and SGST should be equal and IGST should be ₹0.00."
    message += separate_pos_note(invoice)
    expected = "equal CGST and SGST; IGST ₹0.00"
    actual = f"CGST {format_money(cgst)}, SGST {format_money(sgst)}, IGST {format_money(igst)}"
    return [make_result(
        "TAX_SPLIT_INTRA", ValidationSeverity.ERROR, "cgst", message, expected, actual
    )]
