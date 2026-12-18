"""Table-driven tests for GSTIN checksum and state-code helpers."""

import pytest

from app.validation.gstin import (
    GSTIN_CHARSET,
    compute_check_char,
    extract_pan,
    is_valid_gstin,
    normalize_gstin,
    repair_ocr_gstin,
)
from app.validation.states import STATE_CODES, state_code_for_name, state_name_for_code

KNOWN_VALID_GSTINS = (
    "27AAPFU0939F1ZV", "29AABCT1332L1ZA", "07AAACB1234C1ZH",
    "06AABCU9603R1ZR", "24AAACG2115R1ZN", "09AAACD1234E1Z7",
    "33AABCT1332L1ZL", "19AACCF1234G1ZY", "32AAACR5055K1ZG",
    "03AAACB1234C1ZP", "08AAACD1234E1Z9", "36AAACG2115R1ZI",
    "10AABCU9603R1Z2", "22AACCF1234G1ZB", "18AAACR5055K1Z6",
)


@pytest.mark.parametrize(
    "gstin",
    KNOWN_VALID_GSTINS,
)
def test_valid_gstin_checksums(gstin: str) -> None:
    assert is_valid_gstin(gstin)
    assert not is_valid_gstin(gstin[:-1] + ("0" if gstin[-1] != "0" else "1"))


@pytest.mark.parametrize("code", ["01", "27", "36", "38", "97", "99"])
def test_state_table_contains_expected_codes(code: str) -> None:
    assert STATE_CODES[code]


def test_checksum_rejects_invalid_input() -> None:
    with pytest.raises(ValueError):
        compute_check_char("not-a-gstin!!!")


@pytest.mark.parametrize("position", range(15))
def test_format_failure_at_each_gstin_position(position: int) -> None:
    gstin = KNOWN_VALID_GSTINS[0]
    invalid_character = (
        "A" if position in {0, 1, 7, 8, 9, 10}
        else "0" if position in {2, 3, 4, 5, 6, 11, 12}
        else "X" if position == 13
        else "!"
    )
    assert not is_valid_gstin(gstin[:position] + invalid_character + gstin[position + 1 :])


def test_every_format_preserving_single_character_change_fails_checksum() -> None:
    digit_positions = {0, 1, 7, 8, 9, 10}
    letter_positions = {2, 3, 4, 5, 6, 11}
    for gstin in KNOWN_VALID_GSTINS[:3]:
        assert is_valid_gstin(gstin)
        for position, current in enumerate(gstin):
            if position == 13:
                substitutions = ("X",)
            elif position in digit_positions:
                substitutions = tuple(char for char in "0123456789" if char != current)
            elif position in letter_positions:
                substitutions = tuple(char for char in "ABCDEFGHIJKLMNOPQRSTUVWXYZ" if char != current)
            elif position == 12:
                substitutions = tuple(char for char in "123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ" if char != current)
            else:
                substitutions = tuple(char for char in GSTIN_CHARSET if char != current)
            for replacement in substitutions:
                changed = gstin[:position] + replacement + gstin[position + 1 :]
                assert not is_valid_gstin(changed), f"single-character change unexpectedly passed at {position}"


def test_ocr_gstin_repair_requires_unique_body_confusion_and_unchanged_check_digit() -> None:
    valid = "27AABCT1332L1ZE"
    ocr_confusion = "27AA8CT1332L1ZE"
    bad_check_digit = valid[:-1] + "F"
    assert repair_ocr_gstin(ocr_confusion) == valid
    assert repair_ocr_gstin(bad_check_digit) is None


def test_normalization_pan_extraction_and_missing_input() -> None:
    gstin = KNOWN_VALID_GSTINS[0]
    assert normalize_gstin(" 27aapfu0939f1zv\n") == gstin
    assert normalize_gstin("27 AAPFU 0939F1ZV") == gstin
    assert normalize_gstin(None) is None
    assert is_valid_gstin(None) is False
    assert extract_pan(" 27 aapfu0939f1zv ") == "AAPFU0939F"
    assert extract_pan(None) is None
    assert extract_pan("not a GSTIN") is None


@pytest.mark.parametrize(
    ("code", "name"),
    [(" 27 ", "Maharashtra"), ("01", "Jammu and Kashmir"), ("38", "Ladakh"),
     ("97", "Other Territory"), ("99", "Centre")],
)
def test_state_lookup_by_code_and_normalized_name(code: str, name: str) -> None:
    assert state_name_for_code(code) == name
    assert state_code_for_name(f"  {name.lower()}  ") == code.strip()


@pytest.mark.parametrize("code", [None, "00", "39", "40", "96", "98", "100"])
def test_reserved_or_unknown_state_codes_are_not_resolved(code: str | None) -> None:
    assert state_name_for_code(code) is None


@pytest.mark.parametrize("name", [None, "Unknown State", "Dadra   unknown"])
def test_unknown_state_names_are_not_resolved(name: str | None) -> None:
    assert state_code_for_name(name) is None
