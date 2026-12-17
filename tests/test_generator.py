"""Acceptance checks for the deterministic synthetic invoice corpus."""

import hashlib
import json
from collections import Counter
from datetime import date
from decimal import Decimal
from pathlib import Path

from app.validation.gstin import is_valid_gstin
from generator.__main__ import generate


def _fingerprint(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_generator_is_deterministic(tmp_path: Path) -> None:
    first = generate(tmp_path / "first", 42)
    second = generate(tmp_path / "second", 42)
    assert first == second


def test_generator_has_exact_distribution_and_error_inventory(tmp_path: Path) -> None:
    ground_truth = generate(tmp_path / "out", 42)
    assert ground_truth["counts"]["invoices"] == 150
    assert ground_truth["counts"]["fy_2026_27"] == 130
    assert ground_truth["counts"]["fy_2025_26"] == 20
    assert Counter(entry["invoice"]["fy"] for entry in ground_truth["entries"]) == {
        "2026-27": 130, "2025-26": 20,
    }
    assert ground_truth["counts"]["clean"] == 110
    assert ground_truth["counts"]["planted_error_copies"] == 40
    assert ground_truth["counts"]["errors"] == {
        "bad_checksum": 5, "tax_split_mismatch": 6, "wrong_grand_total": 5,
        "wrong_line_math": 4, "unknown_state_code": 4, "date_outside_fy": 4,
        "exact_duplicate_file": 4, "invoice_number_reissued": 4, "soft_duplicate": 4,
    }
    assert [entry["split"] for entry in ground_truth["entries"][:40]] == ["dev"] * 40
    assert all(entry["split"] == "held_out" for entry in ground_truth["entries"][40:])
    assert Counter(entry["source_type"] for entry in ground_truth["entries"]) == {
        "text_pdf": 90, "image_pdf": 22, "photo_jpeg": 38,
    }
    assert {entry["invoice"]["template"] for entry in ground_truth["entries"]} == {
        "classic", "compact", "modern",
    }
    assert len({entry["invoice"]["supplier_gstin"][:2] for entry in ground_truth["entries"]}) >= 8
    for entry in ground_truth["entries"]:
        invoice = entry["invoice"]
        if not any(error["name"] == "date_outside_fy" for error in entry["planted_errors"]):
            start_year = int(invoice["fy"][:4])
            assert date(start_year, 4, 1) <= date.fromisoformat(invoice["date"])
            assert date.fromisoformat(invoice["date"]) <= date(2026, 11, 30)
        assert 1 <= len(invoice["line_items"]) <= 12
        for line in invoice["line_items"]:
            rate = Decimal(line["rate"])
            if invoice["fy"] == "2026-27":
                assert rate in {Decimal(0), Decimal(5), Decimal(18), Decimal(40), Decimal(3), Decimal("0.25")}
            elif rate in {Decimal(12), Decimal(28)}:
                assert invoice["date"] < "2025-09-22"


def test_clean_arithmetic_and_planted_faults_are_present(tmp_path: Path) -> None:
    out = tmp_path / "out"
    truth = generate(out, 42)
    for entry in truth["entries"][:110]:
        invoice = entry["invoice"]
        assert is_valid_gstin(invoice["supplier_gstin"])
        subtotal = sum((Decimal(line["taxable_value"]) for line in invoice["line_items"]), Decimal(0))
        taxes = sum((Decimal(line["tax"]) for line in invoice["line_items"]), Decimal(0))
        assert subtotal == Decimal(invoice["taxable_total"])
        assert taxes == Decimal(invoice["cgst"]) + Decimal(invoice["sgst"]) + Decimal(invoice["igst"])
        assert subtotal + taxes == Decimal(invoice["grand_total"])
        supplier_state = invoice["supplier_gstin"][:2]
        buyer_state = invoice["buyer_gstin"][:2]
        assert buyer_state == invoice["place_of_supply"]
        if supplier_state == buyer_state:
            assert Decimal(invoice["cgst"]) == Decimal(invoice["sgst"])
            assert Decimal(invoice["igst"]) == 0
        else:
            assert Decimal(invoice["cgst"]) == Decimal(invoice["sgst"]) == 0
            assert Decimal(invoice["igst"]) > 0

    planted = Counter()
    entries = truth["entries"]
    for entry in entries:
        if not entry["planted_errors"]:
            continue
        error = entry["planted_errors"][0]["name"]
        planted[error] += 1
        invoice = entry["invoice"]
        expected = entry["true_fields"]
        if error == "bad_checksum":
            assert not is_valid_gstin(invoice["supplier_gstin"])
        elif error == "tax_split_mismatch":
            assert invoice["cgst"] != expected["cgst"] or invoice["igst"] != expected["igst"]
        elif error == "wrong_grand_total":
            assert invoice["grand_total"] != expected["grand_total"]
        elif error == "wrong_line_math":
            assert invoice["line_items"][0]["taxable_value"] != expected["line_items"][0]["taxable_value"]
        elif error == "unknown_state_code":
            assert invoice["supplier_gstin"][:2] == "00"
            assert is_valid_gstin(invoice["supplier_gstin"])
        elif error == "date_outside_fy":
            if invoice["fy"] == "2025-26":
                assert invoice["date"] >= "2026-04-01"
            else:
                assert invoice["date"] < "2026-04-01"
        elif error == "exact_duplicate_file":
            assert entry["duplicate_of"]
            assert _fingerprint(out / entry["file"]) == _fingerprint(out / entry["duplicate_of"])
        elif error == "invoice_number_reissued":
            earlier = next(item for item in entries[:110]
                           if item["invoice"]["invoice_no"] == invoice["invoice_no"])
            assert invoice["client"] == earlier["invoice"]["client"]
            assert invoice["supplier_gstin"] == earlier["invoice"]["supplier_gstin"]
        elif error == "soft_duplicate":
            earlier = next(item for item in entries[:110] if (
                invoice["supplier_gstin"] == item["invoice"]["supplier_gstin"]
                and invoice["date"] == item["invoice"]["date"]
                and invoice["grand_total"] == item["invoice"]["grand_total"]
                and invoice["invoice_no"] != item["invoice"]["invoice_no"]
            ))
            assert invoice["client"] == earlier["invoice"]["client"]
    assert sum(planted.values()) == 40


def test_ground_truth_is_json_with_decimal_strings(tmp_path: Path) -> None:
    path = tmp_path / "out"
    generate(path, 42)
    document = json.loads((path / "ground_truth.json").read_text(encoding="utf-8"))
    assert isinstance(document["entries"][0]["invoice"]["grand_total"], str)
