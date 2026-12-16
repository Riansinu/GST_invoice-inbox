"""Required invoice field validation."""

from app.db.enums import ValidationSeverity
from app.validation.results import RuleResult, make_result

_REQUIRED = (
    ("supplier_gstin", "supplier GSTIN"),
    ("invoice_no", "invoice number"),
    ("invoice_date", "invoice date"),
    ("taxable_total", "taxable total"),
    ("grand_total", "grand total"),
)


def check_missing_field(invoice: object, context: object) -> list[RuleResult]:
    """Report absent required fields, including POS after its buyer-state fallback."""
    del context
    results: list[RuleResult] = []
    for field_name, label in _REQUIRED:
        value = getattr(invoice, field_name, None)
        if value is None or (isinstance(value, str) and not value.strip()):
            results.append(make_result(
                "MISSING_FIELD", ValidationSeverity.ERROR, field_name,
                f"{label.title()} is missing.", f"a {label}", None,
            ))
    pos = getattr(invoice, "place_of_supply_code", None)
    buyer = getattr(invoice, "buyer_gstin", None)
    if not (pos and pos.strip()) and not (buyer and len(buyer) >= 2):
        results.append(make_result(
            "MISSING_FIELD", ValidationSeverity.ERROR, "place_of_supply",
            "Place of supply is missing and cannot be taken from a buyer GSTIN.",
            "place of supply or buyer GSTIN state", None,
        ))
    return results
