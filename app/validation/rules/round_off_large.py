"""Round-off magnitude warning."""

from decimal import Decimal

from app.db.enums import ValidationSeverity
from app.validation.results import RuleResult, decimal_value, format_money, make_result


def check_round_off_large(invoice: object, context: object) -> list[RuleResult]:
    """Warn only when absolute round-off exceeds the configured amount tolerance."""
    value = decimal_value(getattr(invoice, "round_off", None))
    limit = Decimal(context.settings.amount_tolerance)
    if abs(value) <= limit:
        return []
    return [make_result(
        "ROUND_OFF_LARGE", ValidationSeverity.WARNING, "round_off",
        f"Round-off {format_money(value)} exceeds the allowed magnitude of {format_money(limit)}.",
        f"between {format_money(-limit)} and {format_money(limit)}", format_money(value),
    )]
