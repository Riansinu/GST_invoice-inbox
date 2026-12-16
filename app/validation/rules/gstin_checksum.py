"""GSTIN checksum validation."""

from app.db.enums import ValidationSeverity
from app.validation.gstin import GSTIN_PATTERN, compute_check_char, normalize_gstin
from app.validation.results import RuleResult, make_result


def check_gstin_checksum(invoice: object, context: object) -> list[RuleResult]:
    """Report expected GSTIN check characters for structurally valid GSTINs."""
    del context
    results: list[RuleResult] = []
    for field_name in ("supplier_gstin", "buyer_gstin"):
        value = normalize_gstin(getattr(invoice, field_name, None))
        if not value or not GSTIN_PATTERN.fullmatch(value):
            continue
        expected = compute_check_char(value[:14])
        if value[-1] != expected:
            results.append(make_result(
                "GSTIN_CHECKSUM", ValidationSeverity.ERROR, field_name,
                f"GSTIN {value} has check character {value[-1]}; expected {expected}.",
                expected, value[-1],
            ))
    return results
