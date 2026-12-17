"""Monthly purchase register exact aggregation checks."""

from datetime import date
from decimal import Decimal
from types import SimpleNamespace

from app.exports.register import build_register, register_csv


def _item(gstin, taxable, cgst, sgst, igst, cess, total):
    return SimpleNamespace(supplier_gstin=gstin, supplier_name="Supplier", invoice_no="INV",
                           invoice_date=date(2026, 5, 1), taxable_total=Decimal(taxable),
                           cgst=Decimal(cgst), sgst=Decimal(sgst), igst=Decimal(igst),
                           cess=Decimal(cess), grand_total=Decimal(total))


def test_register_totals_equal_independently_computed_sums():
    invoices = [_item("GST-A", "100.10", "9.01", "9.01", "0", "1.00", "119.12"),
                _item("GST-B", "200.20", "0", "0", "36.04", "0.50", "236.74")]
    report = build_register(invoices)
    assert report.totals.taxable == sum((i.taxable_total for i in invoices), Decimal(0))
    assert report.totals.cgst == sum((i.cgst for i in invoices), Decimal(0))
    assert report.totals.sgst == sum((i.sgst for i in invoices), Decimal(0))
    assert report.totals.igst == sum((i.igst for i in invoices), Decimal(0))
    assert report.totals.cess == sum((i.cess for i in invoices), Decimal(0))
    assert report.totals.grand_total == sum((i.grand_total for i in invoices), Decimal(0))
    assert set(report.suppliers) == {"GST-A", "GST-B"}
    assert "TOTAL" in register_csv(report)


def test_register_empty_month_totals_are_exact_zero():
    report = build_register([])
    assert report.invoices == []
    assert report.suppliers == {}
    assert report.totals.grand_total == Decimal("0.00")


def test_empty_month_route_has_clear_state(upload_context):
    response = upload_context.client.get(
        f"/clients/{upload_context.client_id}/register?month=2026-05"
    )
    assert response.status_code == 200
    assert "No approved invoices were found" in response.text
