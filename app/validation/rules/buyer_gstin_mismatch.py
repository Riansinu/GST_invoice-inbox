"""Buyer GSTIN versus client GSTIN warning."""

from app.db.enums import ValidationSeverity
from app.validation.gstin import normalize_gstin
from app.validation.results import RuleResult, make_result


def check_buyer_gstin_mismatch(invoice: object, context: object) -> list[RuleResult]:
    """Warn when an entered buyer GSTIN differs from the client registration."""
    buyer = normalize_gstin(getattr(invoice, "buyer_gstin", None))
    client_gstin = normalize_gstin(context.client_gstin)
    if not buyer or not client_gstin or buyer == client_gstin:
        return []
    return [make_result(
        "BUYER_GSTIN_MISMATCH", ValidationSeverity.WARNING, "buyer_gstin",
        f"Buyer GSTIN {buyer} differs from this client's GSTIN {client_gstin}.",
        client_gstin, buyer,
    )]
