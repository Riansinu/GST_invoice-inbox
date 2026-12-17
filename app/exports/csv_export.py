"""CSV serialization for approved purchase invoices."""

import csv
import io
import zipfile
from datetime import date

from app.db.invoices import Invoice

HEADER_FIELDS = (
    "supplier_name", "supplier_gstin", "buyer_gstin", "invoice_no", "invoice_date",
    "place_of_supply_code", "reverse_charge", "taxable_total", "cgst", "sgst", "igst",
    "cess", "round_off", "grand_total", "status",
)


def _value(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, date):
        return value.isoformat()
    if hasattr(value, "value"):
        return str(value.value)
    return str(value)


def invoice_csv(invoices: list[Invoice]) -> str:
    """Return invoice CSV with exact Decimal strings and ISO dates."""
    output = io.StringIO(newline="")
    writer = csv.writer(output, lineterminator="\r\n")
    writer.writerow(HEADER_FIELDS)
    for invoice in invoices:
        writer.writerow([_value(getattr(invoice, field)) for field in HEADER_FIELDS])
    return "\ufeff" + output.getvalue()


def line_csv(invoices: list[Invoice]) -> str:
    """Return a separate optional line-item CSV."""
    output = io.StringIO(newline="")
    writer = csv.writer(output, lineterminator="\r\n")
    writer.writerow(("invoice_no", "position", "description", "hsn", "quantity", "unit", "unit_price",
                     "discount", "taxable_value", "tax_rate", "cgst", "sgst", "igst", "cess"))
    for invoice in invoices:
        for line in invoice.line_items:
            writer.writerow([_value(value) for value in (
                invoice.invoice_no, line.position, line.description, line.hsn, line.qty, line.unit,
                line.rate, line.discount, line.taxable_value, line.tax_rate,
                line.cgst, line.sgst, line.igst, line.cess,
            )])
    return "\ufeff" + output.getvalue()


def csv_bundle(invoices: list[Invoice]) -> bytes:
    """Bundle header and line CSVs in a ZIP archive."""
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("invoices.csv", invoice_csv(invoices).encode("utf-8"))
        archive.writestr("line_items.csv", line_csv(invoices).encode("utf-8"))
    return output.getvalue()
