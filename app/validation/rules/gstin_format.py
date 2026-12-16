"""GSTIN structure validation."""

from app.db.enums import ValidationSeverity
from app.validation.gstin import GSTIN_PATTERN, normalize_gstin
from app.validation.results import RuleResult, make_result


def check_gstin_format(invoice: object, context: object) -> list[RuleResult]:
    """Report malformed supplier or buyer GSTINs without mutating the invoice."""
    del context
    results: list[RuleResult] = []
    for field_name in ("supplier_gstin", "buyer_gstin"):
        value = normalize_gstin(getattr(invoice, field_name, None))
        if value and not GSTIN_PATTERN.fullmatch(value):
            results.append(make_result(
                "GSTIN_FORMAT", ValidationSeverity.ERROR, field_name,
                f"{field_name.replace('_', ' ').title()} {value} does not match the GSTIN format.",
                "15 characters: state, PAN, entity, Z, and checksum", value,
            ))
    return results
