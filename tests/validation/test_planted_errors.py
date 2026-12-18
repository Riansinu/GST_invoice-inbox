"""Exercise all 150 synthetic truth records through rules without OCR."""

import hashlib
import json
from datetime import date
from decimal import Decimal
from pathlib import Path

from app.db.clients import Client, FinancialYear
from app.db.documents import Document
from app.db.enums import DocumentStatus, InvoiceStatus, ValidationSeverity
from app.db.invoices import Invoice, LineItem
from app.extraction.schema import ExtractedInvoice, ExtractedLine
from app.ingest.pipeline import _derived_line_taxes
from app.validation.engine import validate_invoice
from app.validation.states import state_code_for_name

ROOT = Path(__file__).resolve().parents[2]


def _invoice_from_truth(entry: dict) -> tuple[ExtractedInvoice, str]:
    """Apply only each planted corruption to the ground-truth source fields."""
    source = entry["true_fields"]
    observed = entry["invoice"]
    errors = entry["planted_errors"]
    error_name = errors[0]["name"] if errors else ""
    values = dict(source)
    if error_name == "bad_checksum":
        values["supplier_gstin"] = observed["supplier_gstin"]
    elif error_name == "tax_split_mismatch":
        for field in ("cgst", "sgst", "igst", "place_of_supply"):
            values[field] = observed[field]
    elif error_name == "wrong_grand_total":
        values["grand_total"] = observed["grand_total"]
    elif error_name == "wrong_line_math":
        values["line_items"] = [dict(line) for line in source["line_items"]]
        values["line_items"][0]["taxable_value"] = observed["line_items"][0]["taxable_value"]
    elif error_name == "unknown_state_code":
        values["supplier_gstin"] = observed["supplier_gstin"]
    elif error_name == "date_outside_fy":
        values["date"] = observed["date"]
    elif error_name in {"invoice_number_reissued", "soft_duplicate"}:
        for field in ("client", "supplier_gstin", "invoice_no", "date", "grand_total"):
            values[field] = observed[field]

    line_items = [
        ExtractedLine(
            quantity=Decimal(row["quantity"]),
            unit_price=Decimal(row["unit_price"]),
            discount=Decimal(row["discount"]),
            taxable_value=Decimal(row["taxable_value"]),
            tax_rate=Decimal(row["rate"]),
        )
        for row in values["line_items"]
    ]
    return ExtractedInvoice(
        supplier_gstin=values["supplier_gstin"],
        buyer_gstin=values["buyer_gstin"],
        invoice_no=values["invoice_no"],
        invoice_date=values["date"],
        place_of_supply=values["place_of_supply"],
        line_items=line_items,
        taxable_total=Decimal(values["taxable_total"]),
        cgst=Decimal(values["cgst"]),
        sgst=Decimal(values["sgst"]),
        igst=Decimal(values["igst"]),
        grand_total=Decimal(values["grand_total"]),
    ), values["client"]


def _message_has_specific_value(error_name: str, result, entry: dict) -> bool:
    message = result.message
    invoice = entry["invoice"]
    if error_name == "bad_checksum":
        return result.expected in message and result.actual in message
    if error_name == "tax_split_mismatch":
        amount = invoice["igst"] if result.code == "TAX_SPLIT_INTRA" else invoice["cgst"]
        return f"₹{Decimal(amount):,.2f}" in message
    if error_name == "wrong_grand_total":
        return f"₹{Decimal(invoice['grand_total']):,.2f}" in message
    if error_name == "wrong_line_math":
        value = Decimal(invoice["line_items"][0]["taxable_value"])
        return f"₹{value:,.2f}" in message
    if error_name == "unknown_state_code":
        return "00" in message
    if error_name == "date_outside_fy":
        fy_start = int(invoice["fy"][:4])
        return all(value in message for value in (
            invoice["date"], f"{fy_start}-04-01", f"{fy_start + 1}-03-31"
        ))
    if error_name in {"exact_duplicate_file", "invoice_number_reissued", "soft_duplicate"}:
        return "earlier invoice #" in message
    return False


def test_all_ground_truth_entries_through_validation_engine_without_ocr(
    validation_session, validation_settings
) -> None:
    ground_truth = json.loads(
        (ROOT / "sample_data" / "ground_truth.json").read_text(encoding="utf-8")
    )
    entries = ground_truth["entries"]
    assert len(entries) == 150
    settings = validation_settings.model_copy(update={"validation_today": date(2026, 12, 1)})
    clients: dict[str, Client] = {}
    years: dict[tuple[str, str], FinancialYear] = {}
    misses: list[str] = []

    for entry in entries:
        extracted, client_code = _invoice_from_truth(entry)
        observed = entry["invoice"]
        buyer_gstin = extracted.buyer_gstin
        client = clients.get(client_code)
        if client is None:
            client = Client(
                code=client_code,
                name=client_code,
                gstin=buyer_gstin,
                state_code=buyer_gstin[:2],
            )
            validation_session.add(client)
            validation_session.flush()
            clients[client_code] = client

        fy_label = observed["fy"]
        year_key = (client_code, fy_label)
        financial_year = years.get(year_key)
        if financial_year is None:
            start_year = int(fy_label[:4])
            financial_year = FinancialYear(
                client_id=client.id,
                label=fy_label,
                start_date=date(start_year, 4, 1),
                end_date=date(start_year + 1, 3, 31),
            )
            validation_session.add(financial_year)
            validation_session.flush()
            years[year_key] = financial_year

        sample_path = ROOT / "sample_data" / entry["file"]
        document = Document(
            client_id=client.id,
            fy_id=financial_year.id,
            original_name=entry["file"],
            stored_path=str(sample_path),
            sha256=hashlib.sha256(sample_path.read_bytes()).hexdigest(),
            mime="image/jpeg" if sample_path.suffix.lower() == ".jpg" else "application/pdf",
            size=sample_path.stat().st_size,
            status=DocumentStatus.QUEUED,
        )
        validation_session.add(document)
        validation_session.flush()
        invoice = Invoice(
            document_id=document.id,
            client_id=client.id,
            fy_id=financial_year.id,
            supplier_gstin=extracted.supplier_gstin,
            buyer_gstin=extracted.buyer_gstin,
            invoice_no=extracted.invoice_no,
            invoice_date=extracted.invoice_date,
            place_of_supply_code=(
                extracted.place_of_supply
                if extracted.place_of_supply and extracted.place_of_supply.isdigit()
                else state_code_for_name(extracted.place_of_supply)
            ),
            taxable_total=extracted.taxable_total,
            cgst=extracted.cgst,
            sgst=extracted.sgst,
            igst=extracted.igst,
            grand_total=extracted.grand_total,
            invoice_no_norm=extracted.invoice_no,
            status=InvoiceStatus.NEEDS_REVIEW,
        )
        validation_session.add(invoice)
        validation_session.flush()
        for position, line in enumerate(extracted.line_items, start=1):
            taxable = line.taxable_value
            cgst, sgst, igst = _derived_line_taxes(
                taxable,
                line.tax_rate,
                extracted.supplier_gstin,
                invoice.place_of_supply_code,
                extracted.buyer_gstin,
            )
            validation_session.add(LineItem(
                invoice_id=invoice.id,
                position=position,
                qty=line.quantity,
                rate=line.unit_price,
                discount=line.discount or Decimal("0.00"),
                taxable_value=taxable,
                tax_rate=line.tax_rate,
                cgst=cgst,
                sgst=sgst,
                igst=igst,
                tax_source="derived",
            ))
        validation_session.flush()
        results = validate_invoice(validation_session, invoice, settings=settings)
        expected = {item["rule_code"] for item in entry["planted_errors"]}
        if expected:
            for code in expected:
                match = next((result for result in results if result.code == code), None)
                if match is None:
                    misses.append(f"{entry['file']}: missing {code}")
                elif not _message_has_specific_value(entry["planted_errors"][0]["name"], match, entry):
                    misses.append(f"{entry['file']}: {code} message lacks a specific value: {match.message}")
        elif any(result.severity is ValidationSeverity.ERROR for result in results):
            errors = ",".join(sorted(result.code for result in results
                                     if result.severity is ValidationSeverity.ERROR))
            misses.append(f"{entry['file']}: clean invoice has error findings {errors}")

    print("Rules-only planted-error test misses:")
    print("file | miss")
    for miss in misses:
        print(miss)
    if not misses:
        print("none | —")
    assert not misses, "\n".join(misses)
