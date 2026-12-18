"""Measure exact extraction matches against the generated, labeled corpus."""

import json
from collections import defaultdict
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from app.config import Settings
from app.extraction.ocr import check_tesseract, extract_document_text
from app.extraction.parser_regex import parse_invoice_text

ROOT = Path(__file__).resolve().parents[1]
TRUTH = ROOT / "sample_data" / "ground_truth.json"
FIELDS = (
    "supplier_gstin", "buyer_gstin", "invoice_no", "date", "place_of_supply",
    "taxable_total", "cgst", "sgst", "igst", "grand_total", "line_count",
    "line_hsn", "line_quantity", "line_rate", "line_amount",
)


def normalize_exact(field: str, value: Any) -> str | None:
    """Normalize only representation: GSTIN case/spacing and ISO date; no fuzzy amounts."""
    if value is None:
        return None
    if field.endswith("gstin"):
        return "".join(str(value).upper().split())
    if field == "invoice_no":
        return " ".join(str(value).strip().upper().split())
    if field == "date":
        if isinstance(value, date):
            return value.isoformat()
        return str(value).strip()
    if field in {"taxable_total", "cgst", "sgst", "igst", "grand_total",
                 "line_quantity", "line_rate", "line_amount"}:
        try:
            return str(Decimal(str(value)))
        except InvalidOperation:
            return str(value)
    return " ".join(str(value).strip().split())


def _actual(parsed, field: str) -> Any:
    invoice = parsed.invoice
    if field == "line_count":
        return len(invoice.line_items)
    if field.startswith("line_"):
        key = field.removeprefix("line_")
        return [getattr(line, {"quantity": "quantity", "rate": "tax_rate",
                               "amount": "taxable_value", "hsn": "hsn"}[key])
                for line in invoice.line_items]
    return getattr(invoice, "invoice_date" if field == "date" else field)


def _expected(entry: dict, field: str) -> Any:
    invoice = entry["true_fields"]
    if field == "line_count":
        return len(invoice["line_items"])
    if field.startswith("line_"):
        key = field.removeprefix("line_")
        source_key = {"quantity": "quantity", "rate": "rate", "amount": "taxable_value",
                      "hsn": "hsn"}[key]
        return [row.get(source_key) for row in invoice["line_items"]]
    return invoice.get(field)


def _matches(field: str, actual: Any, expected: Any) -> bool:
    if isinstance(expected, list):
        if not isinstance(actual, list) or len(actual) != len(expected):
            return False
        return all(normalize_exact(field, a) == normalize_exact(field, e)
                   for a, e in zip(actual, expected, strict=True))
    return normalize_exact(field, actual) == normalize_exact(field, expected)


def generate_report(*, output: Path = ROOT / "ACCURACY.md") -> str:
    """Run extraction over the full corpus and write grouped exact-match metrics."""
    corpus = json.loads(TRUTH.read_text(encoding="utf-8"))["entries"]
    settings = Settings(_env_file=None, app_env="test", secret_key="accuracy-report")
    tesseract = check_tesseract(settings.tesseract_cmd)
    records: list[dict[str, Any]] = []
    grouped: dict[tuple[str, str, str, str], list[bool]] = defaultdict(list)
    failed_text: dict[str, str] = {}

    for entry in corpus:
        path = ROOT / "sample_data" / entry["file"]
        mime = {".pdf": "application/pdf", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
                ".png": "image/png", ".tif": "image/tiff", ".tiff": "image/tiff"}[path.suffix.lower()]
        extracted = extract_document_text(path.read_bytes(), mime, settings)
        try:
            parsed = parse_invoice_text(extracted.text)
        except (ValidationError, ValueError) as exc:
            parsed = None
            failed_text[entry["file"]] = f"Parser error: {type(exc).__name__}: {exc}"
        mismatches: list[dict[str, Any]] = []
        for field in FIELDS:
            actual = _actual(parsed, field) if parsed else None
            expected = _expected(entry, field)
            matched = _matches(field, actual, expected)
            grouped[(entry["source_type"], entry["difficulty"], entry["split"], field)].append(matched)
            if not matched:
                mismatches.append({"field": field, "expected": expected, "actual": actual})
        records.append({"entry": entry, "mismatches": mismatches,
                        "ocr_text": extracted.text, "confidence": extracted.mean_word_confidence,
                        "parser_error": failed_text.get(entry["file"])})

    lines = ["# Extraction accuracy", "",
             "Exact comparisons against `ground_truth.json`. GSTINs are uppercased and whitespace is removed; invoice numbers are uppercased and internal whitespace is collapsed; dates use ISO form. Amounts, quantities, rates, HSN and line order are exact. Missing values count as misses.", "",
             f"Tesseract: {'available ' + str(tesseract.version) if tesseract.available else tesseract.message}", "",
             "The dev split contains the first 40 records in the fixed generator order and was used during earlier parser work. Held-out figures are untouched evaluation data.", "",
             "| Source | Difficulty | Split | Field | Exact matches | Total | Accuracy |",
             "|---|---|---|---|---:|---:|---:|"]
    for key in sorted(grouped):
        source, difficulty, split, field = key
        values = grouped[key]
        hit = sum(values)
        lines.append(f"| {source} | {difficulty} | {split} | {field} | {hit} | {len(values)} | {hit/len(values):.1%} |")

    worst = sorted(records, key=lambda record: len(record["mismatches"]), reverse=True)[:10]
    lines.extend(["", "## Ten worst failures", ""])
    for record in worst:
        entry = record["entry"]
        lines.extend([f"### {entry['file']} — {entry['source_type']}, {entry['difficulty']}, {entry['split']}",
                      f"Mismatched fields: {len(record['mismatches'])}/{len(FIELDS)}; OCR confidence: {record['confidence']}"])
        for mismatch in record["mismatches"]:
            lines.append(f"- `{mismatch['field']}`: expected `{mismatch['expected']}`, got `{mismatch['actual']}`")
        if record["parser_error"]:
            lines.append(f"- {record['parser_error']}")
        lines.extend(["", "```text", record["ocr_text"][:5000] or "(no OCR text)", "```", ""])
    exact = sum(not record["mismatches"] for record in records)
    misses = sum(len(record["mismatches"]) for record in records)
    lines.extend(["## Commentary", "",
                  f"{exact} of {len(records)} invoices matched every reported field exactly. There were {misses} field-level mismatches; OCR noise and parser misses are counted directly rather than corrected using expected values.",
                  ""])
    report = "\n".join(lines)
    output.write_text(report, encoding="utf-8")
    return report


if __name__ == "__main__":
    generate_report()
