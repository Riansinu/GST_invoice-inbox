"""Pass, fail, and exact-boundary cases for every validation rule."""

from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from types import SimpleNamespace

from app.db.enums import ValidationSeverity
from app.validation.gstin import compute_check_char
from app.validation.results import DuplicateTarget
from app.validation.rules.buyer_gstin_mismatch import check_buyer_gstin_mismatch
from app.validation.rules.date_future import check_date_future
from app.validation.rules.date_out_of_fy import check_date_out_of_fy
from app.validation.rules.duplicate_hash import check_duplicate_hash
from app.validation.rules.duplicate_invoice import check_duplicate_invoice
from app.validation.rules.duplicate_soft import check_duplicate_soft
from app.validation.rules.grand_total import check_grand_total
from app.validation.rules.gstin_checksum import check_gstin_checksum
from app.validation.rules.gstin_format import check_gstin_format
from app.validation.rules.gstin_state_unknown import check_gstin_state_unknown
from app.validation.rules.invoice_no_format import check_invoice_no_format
from app.validation.rules.line_total import check_line_total
from app.validation.rules.lines_sum import check_lines_sum
from app.validation.rules.missing_field import check_missing_field
from app.validation.rules.round_off_large import check_round_off_large
from app.validation.rules.state_pos_mismatch import check_state_pos_mismatch
from app.validation.rules.tax_rate_slab import check_tax_rate_slab
from app.validation.rules.tax_split_inter import check_tax_split_inter
from app.validation.rules.tax_split_intra import check_tax_split_intra
from app.validation.rules.tax_split_mixed import check_tax_split_mixed
from app.validation.rules.tax_sum import check_tax_sum


def _codes(results) -> set[str]:
    return {result.code for result in results}


def _line(**overrides):
    values = {
        "qty": Decimal(2),
        "rate": Decimal(50),
        "discount": Decimal(0),
        "taxable_value": Decimal(100),
        "tax_rate": Decimal(18),
        "cgst": Decimal(9),
        "sgst": Decimal(9),
        "igst": Decimal(0),
        "cess": Decimal(0),
        "tax_source": "printed",
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def test_gstin_format_pass_fail_and_exact_length_boundary(invoice_factory, validation_context) -> None:
    assert check_gstin_format(invoice_factory(), validation_context) == []
    assert "GSTIN_FORMAT" in _codes(
        check_gstin_format(invoice_factory(supplier_gstin="27bad"), validation_context)
    )
    assert len("27AAPFU0939F1ZV") == 15
    assert check_gstin_format(invoice_factory(supplier_gstin="27AAPFU0939F1ZV"), validation_context) == []


def test_gstin_checksum_pass_fail_and_expected_character(invoice_factory, validation_context) -> None:
    assert check_gstin_checksum(invoice_factory(), validation_context) == []
    bad = "27AAPFU0939F1Z0"
    results = check_gstin_checksum(invoice_factory(supplier_gstin=bad), validation_context)
    assert len(results) == 1 and results[0].code == "GSTIN_CHECKSUM"
    assert results[0].expected == compute_check_char(bad[:14])
    assert results[0].expected in results[0].message


def test_gstin_state_known_reserved_boundary_and_unknown(invoice_factory, validation_context) -> None:
    assert check_gstin_state_unknown(invoice_factory(supplier_gstin="38AAPFU0939F1ZV"), validation_context) == []
    assert check_gstin_state_unknown(invoice_factory(supplier_gstin="97AAPFU0939F1ZV"), validation_context) == []
    assert "GSTIN_STATE_UNKNOWN" in _codes(
        check_gstin_state_unknown(invoice_factory(supplier_gstin="39AAPFU0939F1ZV"), validation_context)
    )


def test_state_pos_warning_only_for_explicit_buyer_difference(invoice_factory, validation_context) -> None:
    assert check_state_pos_mismatch(invoice_factory(), validation_context) == []
    assert "STATE_POS_MISMATCH" in _codes(check_state_pos_mismatch(
        invoice_factory(buyer_gstin="29AABCT1332L1ZA", place_of_supply_code="27"),
        validation_context,
    ))
    assert check_state_pos_mismatch(
        invoice_factory(buyer_gstin="29AABCT1332L1ZA", place_of_supply_code=None),
        validation_context,
    ) == []


def test_tax_split_mixed_suppresses_intra_and_inter(invoice_factory, validation_context) -> None:
    invoice = invoice_factory(cgst=Decimal(1), sgst=Decimal(0), igst=Decimal(5))
    mixed = check_tax_split_mixed(invoice, validation_context)
    assert [result.code for result in mixed] == ["TAX_SPLIT_MIXED"]
    assert check_tax_split_intra(invoice, validation_context) == []
    assert check_tax_split_inter(invoice, validation_context) == []
    assert check_tax_split_mixed(invoice_factory(igst=Decimal(0)), validation_context) == []


def test_tax_split_intra_pass_fail_and_equal_head_boundary(invoice_factory, validation_context) -> None:
    assert check_tax_split_intra(invoice_factory(), validation_context) == []
    invoice = invoice_factory(cgst=Decimal(90), sgst=Decimal("102.50"))
    results = check_tax_split_intra(invoice, validation_context)
    assert results[0].code == "TAX_SPLIT_INTRA"
    assert "CGST (₹90.00) and SGST (₹102.50) differ by ₹12.50" in results[0].message
    assert check_tax_split_intra(
        invoice_factory(cgst=Decimal(90), sgst=Decimal(90)), validation_context
    ) == []


def test_tax_split_inter_pass_fail_and_zero_local_head_boundary(invoice_factory, validation_context) -> None:
    inter = invoice_factory(place_of_supply_code="29", cgst=Decimal(0), sgst=Decimal(0), igst=Decimal(18))
    assert check_tax_split_inter(inter, validation_context) == []
    assert "TAX_SPLIT_INTER" in _codes(check_tax_split_inter(
        invoice_factory(place_of_supply_code="29", cgst=Decimal(1), sgst=Decimal(1), igst=Decimal(0)),
        validation_context,
    ))
    assert check_tax_split_inter(
        invoice_factory(place_of_supply_code="29", cgst=Decimal("0.00"), sgst=Decimal("0.00"), igst=Decimal(18)),
        validation_context,
    ) == []


def test_tax_split_uses_buyer_state_fallback_and_explains_distinct_pos_warning(
    invoice_factory, validation_context
) -> None:
    fallback = invoice_factory(
        place_of_supply_code=None,
        buyer_gstin="29AABCT1332L1ZA",
        cgst=Decimal(1),
        sgst=Decimal(1),
        igst=Decimal(0),
    )
    assert "TAX_SPLIT_INTER" in _codes(check_tax_split_inter(fallback, validation_context))
    explicit = invoice_factory(
        place_of_supply_code="29",
        buyer_gstin="27AAPFU0939F1ZV",
        cgst=Decimal(1),
        sgst=Decimal(1),
        igst=Decimal(0),
    )
    split_message = check_tax_split_inter(explicit, validation_context)[0].message
    assert "Separately, buyer GSTIN state Maharashtra differs from place of supply Karnataka" in split_message
    assert "Maharashtra differs from place of supply Karnataka" in check_state_pos_mismatch(
        explicit, validation_context
    )[0].message


def test_tax_rate_slab_each_line_cess_exclusion_and_exact_tolerance(
    invoice_factory, validation_context
) -> None:
    exact_edge = _line(taxable_value=Decimal(100), cgst=Decimal("5.05"), sgst=Decimal(0),
                       igst=Decimal(0), cess=Decimal(500))
    assert check_tax_rate_slab(invoice_factory(line_items=[exact_edge]), validation_context) == []
    too_far = _line(taxable_value=Decimal(100), cgst=Decimal("5.051"), sgst=Decimal(0), igst=Decimal(0))
    assert "TAX_RATE_SLAB" in _codes(check_tax_rate_slab(
        invoice_factory(line_items=[too_far]), validation_context
    ))
    second_valid_rate = _line(cgst=Decimal("2.50"), sgst=Decimal("2.50"), tax_rate=Decimal(5))
    assert check_tax_rate_slab(invoice_factory(line_items=[_line(), second_valid_rate]), validation_context) == []


def test_zero_taxable_line_is_info_and_invoice_fallback_skips_zero(
    invoice_factory, validation_context
) -> None:
    zero = _line(taxable_value=Decimal(0), cgst=Decimal(0), sgst=Decimal(0), igst=Decimal(0))
    results = check_tax_rate_slab(invoice_factory(line_items=[zero]), validation_context)
    assert len(results) == 1
    assert results[0].code == "ZERO_TAXABLE_LINE"
    assert results[0].severity is ValidationSeverity.INFO
    assert check_tax_rate_slab(
        invoice_factory(line_items=[], taxable_total=Decimal(0)), validation_context
    ) == []
    assert check_tax_rate_slab(
        invoice_factory(line_items=[], taxable_total=Decimal(100), cgst=Decimal(9), sgst=Decimal(9)),
        validation_context,
    ) == []
    assert "TAX_RATE_SLAB" in _codes(check_tax_rate_slab(
        invoice_factory(line_items=[], taxable_total=Decimal(100), cgst=Decimal(7), sgst=Decimal(0)),
        validation_context,
    ))


def test_line_total_pass_fail_and_exact_line_tolerance(invoice_factory, validation_context) -> None:
    boundary = _line(taxable_value=Decimal("99.95"))
    assert check_line_total(invoice_factory(line_items=[boundary]), validation_context) == []
    beyond = _line(taxable_value=Decimal("99.949"))
    assert "LINE_TOTAL" in _codes(check_line_total(
        invoice_factory(line_items=[beyond]), validation_context
    ))
    assert check_line_total(invoice_factory(line_items=[_line()]), validation_context) == []


def test_lines_sum_pass_fail_and_exact_amount_tolerance(invoice_factory, validation_context) -> None:
    assert check_lines_sum(
        invoice_factory(taxable_total=Decimal(101), line_items=[_line()]), validation_context
    ) == []
    assert "LINES_SUM" in _codes(check_lines_sum(
        invoice_factory(taxable_total=Decimal("101.01"), line_items=[_line()]), validation_context
    ))
    assert check_lines_sum(
        invoice_factory(taxable_total=Decimal(100), line_items=[_line()]), validation_context
    ) == []


def test_tax_sum_pass_fail_and_exact_amount_tolerance(invoice_factory, validation_context) -> None:
    line = _line(cgst=Decimal(10), sgst=Decimal(9), igst=Decimal(0), cess=Decimal(0))
    boundary = invoice_factory(cgst=Decimal(11), sgst=Decimal(9), line_items=[line])
    assert check_tax_sum(boundary, validation_context) == []
    beyond = invoice_factory(cgst=Decimal("11.01"), sgst=Decimal(9), line_items=[line])
    assert "TAX_SUM" in _codes(check_tax_sum(beyond, validation_context))
    assert check_tax_sum(invoice_factory(line_items=[_line()]), validation_context) == []


def test_derived_tax_sum_uses_per_line_tolerance_and_names_derived_values(
    invoice_factory, validation_context
) -> None:
    line = _line(tax_source="derived", cgst=Decimal("4.975"), sgst=Decimal("4.975"))
    boundary = invoice_factory(line_items=[line], cgst=Decimal(10), sgst=Decimal(0))
    assert check_tax_sum(boundary, validation_context) == []
    failing = invoice_factory(
        line_items=[_line(tax_source="derived", cgst=Decimal("4.974"), sgst=Decimal("4.974"))],
        cgst=Decimal(10),
        sgst=Decimal(0),
    )
    result = check_tax_sum(failing, validation_context)
    assert len(result) == 1 and result[0].code == "TAX_SUM"
    assert "Derived line GST totals" in result[0].message
    assert "tolerance ₹0.05 for derived line taxes" in result[0].message


def test_grand_total_pass_fail_and_exact_amount_tolerance(invoice_factory, validation_context) -> None:
    assert check_grand_total(
        invoice_factory(grand_total=Decimal(119)), validation_context
    ) == []
    assert "GRAND_TOTAL" in _codes(check_grand_total(
        invoice_factory(grand_total=Decimal("119.01")), validation_context
    ))
    assert check_grand_total(invoice_factory(grand_total=Decimal(118)), validation_context) == []


def test_round_off_large_pass_fail_and_exact_limit(invoice_factory, validation_context) -> None:
    assert check_round_off_large(invoice_factory(round_off=Decimal("1.00")), validation_context) == []
    assert "ROUND_OFF_LARGE" in _codes(check_round_off_large(
        invoice_factory(round_off=Decimal("1.01")), validation_context
    ))
    assert check_round_off_large(invoice_factory(round_off=Decimal("-1.00")), validation_context) == []


def test_duplicate_rules_have_pass_and_match_boundaries(invoice_factory, validation_context) -> None:
    rules = (check_duplicate_hash, check_duplicate_invoice, check_duplicate_soft)
    assert all(rule(invoice_factory(), validation_context) == [] for rule in rules)
    target = DuplicateTarget(3, "Earlier Supplier", "INV/000", date(2026, 4, 1), None)
    for field_name, rule, expected_code in (
        ("duplicate_hash", check_duplicate_hash, "DUPLICATE_HASH"),
        ("duplicate_invoice", check_duplicate_invoice, "DUPLICATE_INVOICE"),
        ("duplicate_soft", check_duplicate_soft, "DUPLICATE_SOFT"),
    ):
        context = replace(validation_context, **{field_name: target})
        result = rule(invoice_factory(), context)
        assert len(result) == 1 and result[0].code == expected_code
        assert "invoice #3" in result[0].message


def test_date_out_of_fy_inclusive_boundary_and_outside(invoice_factory, validation_context) -> None:
    assert check_date_out_of_fy(invoice_factory(invoice_date=date(2026, 4, 1)), validation_context) == []
    assert check_date_out_of_fy(invoice_factory(invoice_date=date(2027, 3, 31)), validation_context) == []
    assert "DATE_OUT_OF_FY" in _codes(check_date_out_of_fy(
        invoice_factory(invoice_date=date(2026, 3, 31)), validation_context
    ))


def test_date_out_of_fy_message_names_invoice_date_and_fy_bounds(
    invoice_factory, validation_context
) -> None:
    finding = check_date_out_of_fy(
        invoice_factory(invoice_date=date(2025, 3, 31)), validation_context
    )[0]
    assert "2025-03-31" in finding.message
    assert "2026-04-01" in finding.message
    assert "2027-03-31" in finding.message


def test_date_future_today_boundary_and_future_failure(invoice_factory, validation_context) -> None:
    assert check_date_future(invoice_factory(invoice_date=validation_context.today), validation_context) == []
    assert "DATE_FUTURE" in _codes(check_date_future(
        invoice_factory(invoice_date=validation_context.today + timedelta(days=1)), validation_context
    ))
    assert check_date_future(
        invoice_factory(invoice_date=validation_context.today - timedelta(days=1)), validation_context
    ) == []


def test_same_invoice_future_result_changes_only_with_fixed_context_clock(
    invoice_factory, validation_context
) -> None:
    invoice = invoice_factory(invoice_date=date(2026, 6, 2))
    before = replace(validation_context, today=date(2026, 6, 1))
    after = replace(validation_context, today=date(2026, 6, 3))
    assert "DATE_FUTURE" in _codes(check_date_future(invoice, before))
    assert check_date_future(invoice, after) == []


def test_invoice_number_format_sixteen_character_boundary(invoice_factory, validation_context) -> None:
    assert check_invoice_no_format(invoice_factory(invoice_no="A" * 16), validation_context) == []
    assert "INVOICE_NO_FORMAT" in _codes(check_invoice_no_format(
        invoice_factory(invoice_no="A" * 17), validation_context
    ))
    assert "INVOICE_NO_FORMAT" in _codes(check_invoice_no_format(
        invoice_factory(invoice_no="INV#1"), validation_context
    ))


def test_buyer_gstin_mismatch_equal_boundary_and_difference(invoice_factory, validation_context) -> None:
    assert check_buyer_gstin_mismatch(invoice_factory(), validation_context) == []
    assert "BUYER_GSTIN_MISMATCH" in _codes(check_buyer_gstin_mismatch(
        invoice_factory(buyer_gstin="29AABCT1332L1ZA"), validation_context
    ))


def test_missing_field_all_present_pos_fallback_and_missing_boundary(
    invoice_factory, validation_context
) -> None:
    assert check_missing_field(invoice_factory(), validation_context) == []
    fallback = invoice_factory(place_of_supply_code=None, buyer_gstin="27AAPFU0939F1ZV")
    assert all(result.field != "place_of_supply" for result in check_missing_field(fallback, validation_context))
    missing = invoice_factory(
        supplier_gstin=None,
        invoice_no=" ",
        invoice_date=None,
        place_of_supply_code=None,
        buyer_gstin=None,
        taxable_total=None,
        grand_total=None,
    )
    results = check_missing_field(missing, validation_context)
    assert len(results) == 6
    assert {result.field for result in results} == {
        "supplier_gstin", "invoice_no", "invoice_date", "place_of_supply", "taxable_total", "grand_total",
    }
