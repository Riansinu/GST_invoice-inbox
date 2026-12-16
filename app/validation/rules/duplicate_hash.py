"""Exact-file duplicate finding from an optional earlier-match context."""

from app.db.enums import ValidationSeverity
from app.validation.results import RuleResult, make_result


def check_duplicate_hash(invoice: object, context: object) -> list[RuleResult]:
    """Report a same-client exact file already seen before this invoice."""
    target = context.duplicate_hash
    if target is None:
        return []
    document = getattr(invoice, "document", None)
    actual_hash = getattr(document, "sha256", None)
    return [make_result(
        "DUPLICATE_HASH", ValidationSeverity.ERROR, "document.sha256",
        f"This file is an exact duplicate of earlier {target.description()}.",
        f"a unique file for this client (earlier {target.description()})", actual_hash,
    )]
