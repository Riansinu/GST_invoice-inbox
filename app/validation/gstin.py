"""GSTIN format and checksum helpers."""

import re

GSTIN_PATTERN = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")
GSTIN_CHARSET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def normalize_gstin(value: str | None) -> str | None:
    """Normalize a GSTIN by removing whitespace and applying uppercase."""
    if value is None:
        return None
    return "".join(value.split()).upper()


def extract_pan(value: str | None) -> str | None:
    """Return the PAN embedded in a structurally valid GSTIN, else None."""
    normalized = normalize_gstin(value)
    if normalized is None or not GSTIN_PATTERN.fullmatch(normalized):
        return None
    return normalized[2:12]


def compute_check_char(first_fourteen: str) -> str:
    """Calculate the GSTIN base-36 check character for the first 14 characters."""
    value = first_fourteen.upper()
    if len(value) != 14 or any(char not in GSTIN_CHARSET for char in value):
        raise ValueError("GSTIN checksum input must contain 14 base-36 characters")
    checksum = 0
    for index, char in enumerate(value):
        product = GSTIN_CHARSET.index(char) * (1 if index % 2 == 0 else 2)
        checksum += product // 36 + product % 36
    return GSTIN_CHARSET[(36 - checksum % 36) % 36]


def is_valid_gstin(value: str | None) -> bool:
    """Return whether value has the GSTIN shape and a valid check character."""
    normalized = normalize_gstin(value)
    if normalized is None:
        return False
    return bool(
        GSTIN_PATTERN.fullmatch(normalized)
        and compute_check_char(normalized[:14]) == normalized[14]
    )
