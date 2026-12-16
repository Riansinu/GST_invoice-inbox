"""GSTIN state-code validation."""

from app.db.enums import ValidationSeverity
from app.validation.results import RuleResult, make_result
from app.validation.states import state_name_for_code


def check_gstin_state_unknown(invoice: object, context: object) -> list[RuleResult]:
    """Report state/territory prefixes absent from the GST code table."""
    del context
    results: list[RuleResult] = []
    for field_name in ("supplier_gstin", "buyer_gstin"):
        value = getattr(invoice, field_name, None)
        if value and len(value) >= 2 and value[:2].isdigit() and state_name_for_code(value[:2]) is None:
            results.append(make_result(
                "GSTIN_STATE_UNKNOWN", ValidationSeverity.ERROR, field_name,
                f"GSTIN {value} uses unknown state code {value[:2]}.",
                "a code in the GST state/territory table", value[:2],
            ))
    return results
