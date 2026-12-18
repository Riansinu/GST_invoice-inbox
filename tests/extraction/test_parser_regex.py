"""Strict schema and regex parser tests using only T4's designated dev split."""

import json
from datetime import date
from decimal import Decimal
from pathlib import Path

import pdfplumber
import pytest
from pydantic import ValidationError

from app.extraction.parser_regex import parse_invoice_text
from app.extraction.schema import ExtractedInvoice, ExtractedLine
from app.validation.gstin import is_valid_gstin

ROOT = Path(__file__).resolve().parents[2]


def _dev_entries() -> list[dict]:
    """Load only the first 40 ground-truth records, which are marked dev."""
    document = json.loads((ROOT / "sample_data" / "ground_truth.json").read_text(encoding="utf-8"))
    entries = document["entries"][:40]
    assert len(entries) == 40
    assert all(entry["split"] == "dev" for entry in entries)
    return entries


def test_parser_handles_all_dev_invoice_templates_and_fields() -> None:
    entries = _dev_entries()
    text_entries = [entry for entry in entries if entry["source_type"] == "text_pdf"]
    assert {entry["invoice"]["template"] for entry in text_entries} == {
        "classic", "compact", "modern",
    }
    for entry in entries:
        if entry["source_type"] != "text_pdf":
            continue
        path = ROOT / "sample_data" / entry["file"]
        with pdfplumber.open(path) as pdf:
            text = "\n".join(page.extract_text() or "" for page in pdf.pages)
        result = parse_invoice_text(text)
        expected = entry["invoice"]
        assert result.invoice.supplier_gstin == expected["supplier_gstin"]
        assert result.invoice.supplier_name == expected["supplier_name"]
        assert result.invoice.buyer_gstin == expected["buyer_gstin"]
        assert result.invoice.invoice_no == expected["invoice_no"]
        assert result.invoice.invoice_date == date.fromisoformat(expected["date"])
        assert result.invoice.place_of_supply == expected["place_of_supply"]
        assert result.invoice.taxable_total == Decimal(expected["taxable_total"])
        assert result.invoice.cgst == Decimal(expected["cgst"])
        assert result.invoice.sgst == Decimal(expected["sgst"])
        assert result.invoice.igst == Decimal(expected["igst"])
        assert result.invoice.grand_total == Decimal(expected["grand_total"])
        assert len(result.invoice.line_items) == len(expected["line_items"])
        assert [line.tax_rate for line in result.invoice.line_items] == [
            Decimal(line["rate"]) for line in expected["line_items"]
        ]
        assert [line.taxable_value for line in result.invoice.line_items] == [
            Decimal(line["taxable_value"]) for line in expected["line_items"]
        ]
        assert all(result.fields_found[field] for field in (
            "supplier_gstin", "invoice_no", "invoice_date", "place_of_supply",
            "line_items", "taxable_total", "cgst", "sgst", "igst", "grand_total",
        ))
        assert result.fields_found["buyer_gstin"] is True
        assert result.fields_found["supplier_name"] is True
        assert [line.description for line in result.invoice.line_items] == [
            line["description"] for line in expected["line_items"]
        ]
        assert [line.hsn for line in result.invoice.line_items] == [
            line["hsn"] for line in expected["line_items"]
        ]
        assert [line.unit for line in result.invoice.line_items] == [
            line["unit"] for line in expected["line_items"]
        ]


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("12/04/2026", date(2026, 4, 12)),
        ("12-04-2026", date(2026, 4, 12)),
        ("12-Apr-2026", date(2026, 4, 12)),
        ("2026-04-12", date(2026, 4, 12)),
    ],
)
def test_schema_accepts_supported_date_formats(raw: str, expected: date) -> None:
    assert ExtractedInvoice(invoice_date=raw).invoice_date == expected


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("1,23,456.78", Decimal("123456.78")),
        ("Rs. 1,23,456.78", Decimal("123456.78")),
        ("₹ 1,23,456.78", Decimal("123456.78")),
        ("123456.78", Decimal("123456.78")),
    ],
)
def test_schema_parses_exact_indian_money_values(raw: str, expected: Decimal) -> None:
    assert ExtractedInvoice(grand_total=raw).grand_total == expected


def test_multiline_line_item_and_currency_values_parse() -> None:
    text = """Tax Invoice
Supplier GSTIN: 27AAPFU0939F1ZV
Invoice No: X-1
Invoice Date: 12/04/2026
Place of Supply: 27
Item 1
Description: widget
Qty: 2
Unit Price: ₹ 1,234.50
Discount: Rs. 34.50
Rate: 18%
Taxable: 2,434.50
Line CGST: 219.11
Line SGST: 219.10
Line IGST: 0.00
Taxable Value: 2,434.50
CGST: 219.11
SGST: 219.10
IGST: 0.00
Grand Total: Rs. 2,872.71"""
    result = parse_invoice_text(text)
    line = result.invoice.line_items[0]
    assert line.description == "widget"
    assert line.quantity == Decimal(2)
    assert line.unit_price == Decimal("1234.50")
    assert line.discount == Decimal("34.50")
    assert line.tax_rate == Decimal(18)
    assert line.taxable_value == Decimal("2434.50")
    assert line.cgst == Decimal("219.11")
    assert line.sgst == Decimal("219.10")
    assert line.igst == Decimal("0.00")
    assert result.fields_found["line_items.0.cgst"] is True
    assert result.fields_found["line_items.0.quantity"] is True
    assert result.fields_found["line_items.0.unit_price"] is True
    assert result.fields_found["line_items.0.discount"] is True
    assert result.invoice.grand_total == Decimal("2872.71")


def test_missing_values_remain_none_and_are_marked_not_found() -> None:
    parsed = parse_invoice_text("Invoice No: A-1")
    assert parsed.invoice.invoice_no == "A-1"
    assert parsed.fields_found["invoice_no"] is True
    for name in ("supplier_gstin", "invoice_date", "buyer_gstin", "supplier_name", "taxable_total", "grand_total"):
        assert getattr(parsed.invoice, name) is None
        assert parsed.fields_found[name] is False
    assert parsed.invoice.line_items == []
    assert parsed.fields_found["line_items"] is False


def test_schema_rejects_extra_fields_and_float_money() -> None:
    with pytest.raises(ValidationError):
        ExtractedInvoice(unexpected_field="value")
    with pytest.raises(ValidationError):
        ExtractedInvoice(grand_total=0.1)
    with pytest.raises(ValidationError):
        ExtractedLine(taxable_value=0.1)


def test_parser_normalizes_gstin_without_treating_bad_checksum_as_missing() -> None:
    parsed = parse_invoice_text("Supplier GSTIN: 27 aapfu0939f1zv")
    assert parsed.invoice.supplier_gstin == "27AAPFU0939F1ZV"
    assert is_valid_gstin(parsed.invoice.supplier_gstin)


def test_checksum_gated_ocr_repair_is_logged_and_marked(caplog) -> None:
    caplog.set_level("INFO", logger="gst_inbox.extraction")
    valid = "27AABCT1332L1ZE"
    misread = "27AA8CT1332L1ZE"
    parsed = parse_invoice_text(f"Supplier GSTIN: {misread}", is_ocr=True)
    assert parsed.invoice.supplier_gstin == valid
    assert parsed.ocr_corrected_fields == ["supplier_gstin"]
    assert "GSTIN OCR correction accepted by checksum" in caplog.text

    untrusted = parse_invoice_text(f"Supplier GSTIN: {misread}")
    assert untrusted.invoice.supplier_gstin == misread
    assert untrusted.ocr_corrected_fields == []
