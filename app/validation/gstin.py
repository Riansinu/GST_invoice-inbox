"""GSTIN format and checksum helpers."""

import re

GSTIN_PATTERN = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")
GSTIN_CHARSET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
OCR_AMBIGUITIES = {
    "0": "OQ", "O": "0", "Q": "0", "1": "IL", "I": "1", "L": "1",
    "2": "Z", "Z": "2", "5": "S", "S": "5", "6": "G", "G": "6",
    "8": "B", "B": "8",
}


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


def repair_ocr_gstin(value: str | None) -> str | None:
    """Repair one OCR-confusable body character only when the unchanged check digit validates.

    A bad printed check digit is never repaired. Only a unique replacement in the first
    fourteen characters that preserves the printed fifteenth character is accepted.
    """
    normalized = normalize_gstin(value)
    if normalized is None or len(normalized) != 15 or is_valid_gstin(normalized):
        return None
    candidates: set[str] = set()
    for index, character in enumerate(normalized[:14]):
        for replacement in OCR_AMBIGUITIES.get(character, ""):
            candidate = normalized[:index] + replacement + normalized[index + 1:]
            if GSTIN_PATTERN.fullmatch(candidate) and is_valid_gstin(candidate):
                candidates.add(candidate)
    return next(iter(candidates)) if len(candidates) == 1 else None
