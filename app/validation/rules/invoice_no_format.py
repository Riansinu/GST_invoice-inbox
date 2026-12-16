"""Invoice-number shape warning."""

import re

from app.db.enums import ValidationSeverity
from app.validation.results import RuleResult, make_result

_INVOICE_NUMBER = re.compile(r"^[A-Za-z0-9/-]+$")


def check_invoice_no_format(invoice: object, context: object) -> list[RuleResult]:
    """Warn for invoice numbers longer than 16 characters or with unsupported symbols."""
    del context
    value = getattr(invoice, "invoice_no", None)
    if not value or (len(value) <= 16 and _INVOICE_NUMBER.fullmatch(value)):
        return []
    return [make_result(
        "INVOICE_NO_FORMAT", ValidationSeverity.WARNING, "invoice_no",
        f"Invoice number {value!r} must be at most 16 characters and contain only letters, digits, slash, or hyphen.",
        "1–16 letters, digits, / or -", value,
    )]
