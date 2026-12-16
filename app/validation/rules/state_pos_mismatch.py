"""Buyer GSTIN versus place-of-supply warning."""

from app.db.enums import ValidationSeverity
from app.validation.results import RuleResult, make_result
from app.validation.states import state_name_for_code


def check_state_pos_mismatch(invoice: object, context: object) -> list[RuleResult]:
    """Warn when a present buyer GSTIN state differs from an explicit POS."""
    del context
    buyer = getattr(invoice, "buyer_gstin", None)
    pos = getattr(invoice, "place_of_supply_code", None)
    if not buyer or len(buyer) < 2 or not pos or buyer[:2] == pos:
        return []
    buyer_name = state_name_for_code(buyer[:2]) or f"unknown state {buyer[:2]}"
    pos_name = state_name_for_code(pos) or f"unknown state {pos}"
    return [make_result(
        "STATE_POS_MISMATCH", ValidationSeverity.WARNING, "place_of_supply",
        f"Buyer GSTIN state {buyer_name} differs from place of supply {pos_name}.",
        buyer_name, pos_name,
    )]
