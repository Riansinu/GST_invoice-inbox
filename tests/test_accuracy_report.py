"""Accuracy reporting uses exact, explicitly documented normalization."""

from decimal import Decimal

from scripts.accuracy_report import normalize_exact


def test_accuracy_normalization_is_exact_for_numbers_and_identifiers() -> None:
    assert normalize_exact("supplier_gstin", "27 aaabC1234c1zv") == "27AAABC1234C1ZV"
    assert normalize_exact("invoice_no", " SI 2026-01 ") == "SI 2026-01"
    assert normalize_exact("grand_total", Decimal("100.00")) == "100.00"
    assert normalize_exact("grand_total", Decimal("100.01")) != "100.00"
