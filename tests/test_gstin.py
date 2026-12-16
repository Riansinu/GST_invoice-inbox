"""Table-driven tests for GSTIN checksum and state-code helpers."""

import pytest

from app.validation.gstin import compute_check_char, is_valid_gstin
from app.validation.states import STATE_CODES


@pytest.mark.parametrize(
    "gstin",
    [
        "27AAPFU0939F1ZV", "29AABCT1332L1ZA", "07AAACB1234C1ZH",
        "06AABCU9603R1ZR", "24AAACG2115R1ZN", "09AAACD1234E1Z7",
        "33AABCT1332L1ZL", "19AACCF1234G1ZY", "32AAACR5055K1ZG",
        "03AAACB1234C1ZP", "08AAACD1234E1Z9", "36AAACG2115R1ZI",
        "10AABCU9603R1Z2", "22AACCF1234G1ZB", "18AAACR5055K1Z6",
    ],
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
