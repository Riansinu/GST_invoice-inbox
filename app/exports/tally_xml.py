"""Balanced Tally-compatible purchase voucher XML and project XSD validation."""

from decimal import Decimal
from pathlib import Path

from lxml import etree

from app.config import Settings
from app.db.invoices import Invoice

XSD_PATH = Path(__file__).with_name("tally.xsd")


def _amount(value: Decimal) -> str:
    return format(value.quantize(Decimal("0.01")), ".2f")


def _ledger(parent: etree._Element, name: str, side: str, amount: Decimal) -> None:
    node = etree.SubElement(parent, "LEDGERENTRY", NAME=name, SIDE=side)
    etree.SubElement(node, "AMOUNT").text = _amount(amount)


def _voucher(invoice: Invoice, settings: Settings) -> etree._Element:
    taxable = invoice.taxable_total or Decimal("0.00")
    party_credit = invoice.grand_total
    if party_credit is None:
        raise ValueError(f"Invoice {invoice.invoice_no or invoice.id} has no grand total.")
    if invoice.invoice_date is None:
        raise ValueError(f"Invoice {invoice.invoice_no or invoice.id} has no invoice date.")
    debits = taxable + invoice.cgst + invoice.sgst + invoice.igst + invoice.cess
    round_off = invoice.round_off
    expected_total = debits + round_off
    if expected_total != party_credit:
        raise ValueError(
            f"Invoice {invoice.invoice_no or invoice.id} is out of balance: debits "
            f"{_amount(expected_total)} do not equal credits {_amount(party_credit)}."
        )
    message = etree.Element("TALLYMESSAGE")
    voucher = etree.SubElement(message, "VOUCHER", VCHTYPE="Purchase", ACTION="Create")
    etree.SubElement(voucher, "DATE").text = invoice.invoice_date.strftime("%Y%m%d") if invoice.invoice_date else ""
    etree.SubElement(voucher, "VOUCHERNUMBER").text = invoice.invoice_no or ""
    etree.SubElement(voucher, "NARRATION").text = f"Source document: {invoice.document.original_name}"
    entries = etree.SubElement(voucher, "LEDGERENTRIES")
    _ledger(entries, settings.tally_purchase_ledger, "Debit", taxable)
    for amount, ledger in ((invoice.cgst, settings.tally_cgst_ledger),
                           (invoice.sgst, settings.tally_sgst_ledger),
                           (invoice.igst, settings.tally_igst_ledger)):
        if amount:
            _ledger(entries, ledger, "Debit", amount)
    if invoice.cess:
        _ledger(entries, settings.tally_cess_ledger, "Debit", invoice.cess)
    if round_off:
        side = "Debit" if round_off > 0 else "Credit"
        _ledger(entries, settings.tally_roundoff_ledger, side, abs(round_off))
    _ledger(entries, invoice.supplier_name or settings.tally_party_ledger, "Credit", party_credit)
    return message


def export_tally_xml(invoices: list[Invoice], settings: Settings) -> bytes:
    """Build Tally envelope, verify balancing, and validate against our XSD."""
    envelope = etree.Element("ENVELOPE")
    header = etree.SubElement(envelope, "HEADER")
    etree.SubElement(header, "TALLYREQUEST").text = "Import Data"
    body = etree.SubElement(envelope, "BODY")
    data = etree.SubElement(body, "IMPORTDATA")
    desc = etree.SubElement(data, "REQUESTDESC")
    etree.SubElement(desc, "REPORTNAME").text = "Vouchers"
    request_data = etree.SubElement(data, "REQUESTDATA")
    for invoice in invoices:
        request_data.append(_voucher(invoice, settings))
    schema_doc = etree.parse(str(XSD_PATH))
    schema = etree.XMLSchema(schema_doc)
    tree = etree.ElementTree(envelope)
    if not schema.validate(tree):
        raise ValueError(f"Generated Tally XML failed project XSD validation: {schema.error_log.last_error}")
    return etree.tostring(tree, xml_declaration=True, encoding="UTF-8", pretty_print=True)
