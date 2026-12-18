"""Deterministic regular-expression parser for generated and user invoice text."""

import logging
import re
from decimal import Decimal

from app.extraction.schema import ExtractedInvoice, ExtractedLine, ParsedInvoice
from app.validation.gstin import normalize_gstin, repair_ocr_gstin

_NUMBER = r"[+-]?(?:\d{1,3}(?:,\d{2,3})+|\d+)(?:\.\d+)?"
_AMOUNT = rf"(?:₹|Rs\.?|INR\s*)?\s*({_NUMBER})"
_LABELS: dict[str, tuple[str, ...]] = {
    "supplier_name": (r"Supplier\s+Name", r"Supplier(?!\s+GSTIN)"),
    "supplier_gstin": (r"Supplier\s+GSTIN",),
    "buyer_gstin": (r"Buyer\s+GSTIN",),
    "invoice_no": (r"Invoice\s+No\.?", r"Bill\s*#", r"Document\s+Ref"),
    "invoice_date": (r"Invoice\s+Date", r"Dated", r"Issue\s+Date"),
    "place_of_supply": (r"Place\s+of\s+Supply",),
    "taxable_total": (r"Taxable\s+Value", r"Net\s+Amount", r"Assessable\s+Value"),
    "cgst": (r"CGST(?:\s+Total)?",),
    "sgst": (r"SGST(?:\s+Total)?",),
    "igst": (r"IGST(?:\s+Total)?",),
    "grand_total": (r"Grand\s+Total",),
}
_LINE_START = re.compile(r"(?im)^\s*I?tem\s+(\d+)\b")
_TOTAL_START = re.compile(
    r"(?im)^\s*(?:Taxable\s+Value|Net\s+Amount|Assessable\s+Value|CGST|SGST|IGST|Grand\s+Total)\s*:"
)
logger = logging.getLogger("gst_inbox.extraction")


def _capture(text: str, labels: tuple[str, ...]) -> str | None:
    for label in labels:
        match = re.search(rf"(?im)^\s*(?:{label})\s*[:#]?\s*(.*?)\s*$", text)
        if match:
            return match.group(1).strip()
    return None


def _amount(value: str | None) -> Decimal | None:
    if value is None:
        return None
    match = re.search(_AMOUNT, value)
    if not match:
        return None
    try:
        return Decimal(match.group(1).replace(",", ""))
    except ArithmeticError:
        return None


def _parse_lines(text: str) -> list[ExtractedLine]:
    starts = list(_LINE_START.finditer(text))
    result: list[ExtractedLine] = []
    for index, match in enumerate(starts):
        end = starts[index + 1].start() if index + 1 < len(starts) else len(text)
        block = text[match.end() : end]
        total = _TOTAL_START.search(block)
        if total:
            block = block[: total.start()]
        qty = re.search(rf"(?i)\bQty\s*[:=]?\s*({_NUMBER})", block)
        rate = re.search(rf"(?i)\bRate\s*[:=]?\s*({_NUMBER})\s*%", block)
        taxable = re.search(rf"(?i)\bTaxable\s*[:=]?\s*{_AMOUNT}", block)
        unit_price = re.search(rf"(?i)\b(?:Unit\s+Price|Price\s+Each)\s*[:=]?\s*{_AMOUNT}", block)
        discount = re.search(rf"(?i)\bDiscount\s*[:=]?\s*{_AMOUNT}", block)
        line_tax: dict[str, Decimal | None] = {}
        for head in ("cgst", "sgst", "igst", "cess"):
            match_tax = re.search(rf"(?i)\bLine\s+{head}\s*[:=]?\s*{_AMOUNT}", block)
            line_tax[head] = _amount(match_tax.group(0).split(":", 1)[-1]) if match_tax else None
        description = re.search(
            r"(?i)\bDescription\s*[:=]\s*(.+?)(?=\s+HSN\b|[\r\n]|$)", block
        )
        hsn = re.search(r"(?i)\bHSN\s*[:=]\s*([A-Z0-9]+)", block)
        unit = re.search(r"(?i)\bUnit\s*[:=]\s*([A-Z]+)", block)
        result.append(
            ExtractedLine(
                description=description.group(1).strip() if description else None,
                hsn=hsn.group(1).strip() if hsn else None,
                quantity=Decimal(qty.group(1).replace(",", "")) if qty else None,
                unit=unit.group(1).strip() if unit else None,
                unit_price=_amount(unit_price.group(0).split(":", 1)[-1]) if unit_price else None,
                discount=_amount(discount.group(0).split(":", 1)[-1]) if discount else None,
                taxable_value=Decimal(taxable.group(1).replace(",", "")) if taxable else None,
                tax_rate=Decimal(rate.group(1).replace(",", "")) if rate else None,
                **line_tax,
            )
        )
    return result


def parse_invoice_text(text: str, *, is_ocr: bool = False) -> ParsedInvoice:
    """Parse labeled invoice text, returning missing values as None and flags."""
    raw: dict[str, str | None] = {
        field: _capture(text, labels) for field, labels in _LABELS.items()
    }
    corrected_fields: list[str] = []
    supplier_gstin = normalize_gstin(raw["supplier_gstin"])
    buyer_gstin = normalize_gstin(raw["buyer_gstin"])
    for field_name, value in (("supplier_gstin", supplier_gstin), ("buyer_gstin", buyer_gstin)):
        repaired = repair_ocr_gstin(value) if is_ocr else None
        if repaired is not None:
            logger.info("GSTIN OCR correction accepted by checksum",
                        extra={"field": field_name, "correction": "ocr_corrected"})
            corrected_fields.append(field_name)
            if field_name == "supplier_gstin":
                supplier_gstin = repaired
            else:
                buyer_gstin = repaired
    invoice = ExtractedInvoice(
        supplier_name=raw["supplier_name"] or None,
        supplier_gstin=supplier_gstin,
        buyer_gstin=buyer_gstin,
        invoice_no=raw["invoice_no"] or None,
        invoice_date=raw["invoice_date"],
        place_of_supply=raw["place_of_supply"] or None,
        line_items=_parse_lines(text),
        taxable_total=_amount(raw["taxable_total"]),
        cgst=_amount(raw["cgst"]),
        sgst=_amount(raw["sgst"]),
        igst=_amount(raw["igst"]),
        grand_total=_amount(raw["grand_total"]),
    )
    found = {
        "supplier_name": invoice.supplier_name is not None,
        "supplier_gstin": supplier_gstin is not None,
        "buyer_gstin": invoice.buyer_gstin is not None,
        "invoice_no": invoice.invoice_no is not None,
        "invoice_date": invoice.invoice_date is not None,
        "place_of_supply": invoice.place_of_supply is not None,
        "line_items": bool(invoice.line_items),
        "taxable_total": invoice.taxable_total is not None,
        "cgst": invoice.cgst is not None,
        "sgst": invoice.sgst is not None,
        "igst": invoice.igst is not None,
        "grand_total": invoice.grand_total is not None,
    }
    for index, line in enumerate(invoice.line_items):
        for field_name in ExtractedLine.model_fields:
            found[f"line_items.{index}.{field_name}"] = getattr(line, field_name) is not None
    return ParsedInvoice(invoice=invoice, fields_found=found,
                         ocr_corrected_fields=corrected_fields)
