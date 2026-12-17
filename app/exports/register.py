"""Exact Decimal purchase-register aggregation."""

import csv
import io
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal

from app.db.invoices import Invoice


@dataclass(frozen=True)
class TaxTotals:
    taxable: Decimal = Decimal("0.00")
    cgst: Decimal = Decimal("0.00")
    sgst: Decimal = Decimal("0.00")
    igst: Decimal = Decimal("0.00")
    cess: Decimal = Decimal("0.00")
    grand_total: Decimal = Decimal("0.00")

    def add(self, invoice: Invoice) -> "TaxTotals":
        return TaxTotals(
            taxable=self.taxable + (invoice.taxable_total or Decimal("0.00")),
            cgst=self.cgst + invoice.cgst,
            sgst=self.sgst + invoice.sgst,
            igst=self.igst + invoice.igst,
            cess=self.cess + invoice.cess,
            grand_total=self.grand_total + (invoice.grand_total or Decimal("0.00")),
        )


@dataclass(frozen=True)
class PurchaseRegister:
    invoices: list[Invoice]
    suppliers: dict[str, TaxTotals]
    totals: TaxTotals


def build_register(invoices: list[Invoice]) -> PurchaseRegister:
    """Aggregate invoice rows, supplier GSTIN subtotals, and grand totals."""
    suppliers: defaultdict[str, TaxTotals] = defaultdict(TaxTotals)
    totals = TaxTotals()
    for invoice in invoices:
        key = invoice.supplier_gstin or "(GSTIN missing)"
        suppliers[key] = suppliers[key].add(invoice)
        totals = totals.add(invoice)
    return PurchaseRegister(invoices, dict(sorted(suppliers.items())), totals)


def register_csv(report: PurchaseRegister) -> str:
    """Serialize month invoice rows and overall totals as BOM-prefixed CSV."""
    output = io.StringIO(newline="")
    writer = csv.writer(output, lineterminator="\r\n")
    writer.writerow(("supplier_name", "supplier_gstin", "invoice_no", "invoice_date", "taxable",
                     "cgst", "sgst", "igst", "cess", "grand_total"))
    for invoice in report.invoices:
        writer.writerow((invoice.supplier_name or "", invoice.supplier_gstin or "", invoice.invoice_no or "",
                         invoice.invoice_date.isoformat() if invoice.invoice_date else "",
                         str(invoice.taxable_total or Decimal("0.00")), str(invoice.cgst), str(invoice.sgst),
                         str(invoice.igst), str(invoice.cess), str(invoice.grand_total or Decimal("0.00"))))
    writer.writerow(("TOTAL", "", "", "", str(report.totals.taxable), str(report.totals.cgst),
                     str(report.totals.sgst), str(report.totals.igst), str(report.totals.cess),
                     str(report.totals.grand_total)))
    return "\ufeff" + output.getvalue()
