"""Strict Pydantic schemas for deterministic invoice extraction."""

import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator
from pydantic_core import PydanticCustomError

from app.validation.gstin import normalize_gstin

_DATE_FORMATS = ("%d/%m/%Y", "%d-%m-%Y", "%d-%b-%Y", "%Y-%m-%d")
_INDIAN_NUMBER = re.compile(r"^[+-]?(?:\d+|\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d{2})*,\d{3})(?:\.\d+)?$")
_CURRENCY = re.compile(r"^(?:₹|Rs\.?|INR)\s*", re.IGNORECASE)


def _to_decimal(value: Any) -> Decimal | None:
    """Parse exact decimal text; floats are rejected to prevent money loss."""
    if value is None or isinstance(value, Decimal):
        return value
    if not isinstance(value, str):
        raise PydanticCustomError("decimal_type", "amounts must be Decimal values or numeric text")
    normalized = _CURRENCY.sub("", value.strip()).replace("\u00a0", " ").strip()
    if not _INDIAN_NUMBER.fullmatch(normalized):
        raise ValueError("amount is not a valid Indian or ungrouped number")
    try:
        return Decimal(normalized.replace(",", ""))
    except InvalidOperation as exc:
        raise ValueError("amount is not a valid decimal") from exc


def _to_date(value: Any) -> date | None:
    """Parse supported invoice date strings to a date without guessing formats."""
    if value is None:
        return value
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        candidate = value.strip()
        for date_format in _DATE_FORMATS:
            try:
                return datetime.strptime(candidate, date_format).date()
            except ValueError:
                continue
    raise ValueError("date must use dd/mm/yyyy, dd-mm-yyyy, dd-Mon-yyyy, or yyyy-mm-dd")


class ExtractedLine(BaseModel):
    """A parsed invoice line; absent values remain None."""

    model_config = ConfigDict(strict=True, extra="forbid")

    description: str | None = None
    hsn: str | None = None
    quantity: Decimal | None = None
    unit: str | None = None
    unit_price: Decimal | None = None
    discount: Decimal | None = None
    taxable_value: Decimal | None = None
    tax_rate: Decimal | None = None
    cgst: Decimal | None = None
    sgst: Decimal | None = None
    igst: Decimal | None = None
    cess: Decimal | None = None

    @field_validator(
        "quantity", "unit_price", "discount", "taxable_value", "tax_rate",
        "cgst", "sgst", "igst", "cess", mode="before",
    )
    @classmethod
    def parse_decimal_values(cls, value: Any) -> Decimal | None:
        return _to_decimal(value)


class ExtractedInvoice(BaseModel):
    """Strictly typed invoice fields produced by an extractor."""

    model_config = ConfigDict(strict=True, extra="forbid")

    supplier_name: str | None = None
    supplier_gstin: str | None = None
    buyer_gstin: str | None = None
    invoice_no: str | None = None
    invoice_date: date | None = None
    place_of_supply: str | None = None
    line_items: list[ExtractedLine] = Field(default_factory=list)
    taxable_total: Decimal | None = None
    cgst: Decimal | None = None
    sgst: Decimal | None = None
    igst: Decimal | None = None
    grand_total: Decimal | None = None

    @field_validator("supplier_gstin", "buyer_gstin", mode="before")
    @classmethod
    def normalize_gstins(cls, value: Any) -> str | None:
        if value is None:
            return None
        if not isinstance(value, str):
            raise PydanticCustomError("gstin_type", "GSTIN values must be text")
        return normalize_gstin(value)

    @field_validator("invoice_date", mode="before")
    @classmethod
    def parse_invoice_date(cls, value: Any) -> date | None:
        return _to_date(value)

    @field_validator("taxable_total", "cgst", "sgst", "igst", "grand_total", mode="before")
    @classmethod
    def parse_money_fields(cls, value: Any) -> Decimal | None:
        return _to_decimal(value)


class ParsedInvoice(BaseModel):
    """An extracted invoice and explicit per-field found/not-found indicators."""

    model_config = ConfigDict(strict=True, extra="forbid")

    invoice: ExtractedInvoice
    fields_found: dict[str, bool]
    ocr_corrected_fields: list[str] = Field(default_factory=list)
