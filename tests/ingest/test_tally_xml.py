"""Project Tally XML structure, escaping, and balance checks."""

from datetime import date
from decimal import Decimal
from types import SimpleNamespace

import pytest
from lxml import etree

from app.config import Settings
from app.exports.tally_xml import XSD_PATH, export_tally_xml


def _invoice(*, inter=False, supplier='A & B <₹>'):
    return SimpleNamespace(
        id=1, invoice_no="INV<&1", invoice_date=date(2026, 5, 2), supplier_name=supplier,
        taxable_total=Decimal("100.00"), cgst=Decimal("0.00") if inter else Decimal("9.00"),
        sgst=Decimal("0.00") if inter else Decimal("9.00"), igst=Decimal("18.00") if inter else Decimal("0.00"),
        cess=Decimal("0.00"), round_off=Decimal("0.00"), grand_total=Decimal("118.00"),
        document=SimpleNamespace(original_name="invoice & source.pdf"),
    )


def test_tally_xml_validates_and_escapes_intra_and_inter():
    settings = Settings(_env_file=None, app_env="test", secret_key="dummy")
    for invoice in (_invoice(), _invoice(inter=True)):
        content = export_tally_xml([invoice], settings)
        root = etree.fromstring(content)
        schema = etree.XMLSchema(etree.parse(str(XSD_PATH)))
        assert schema.validate(root)
        assert "VCHTYPE=\"Purchase\"" in content.decode()
        assert "INV&lt;&amp;1" in content.decode()
        assert "A &amp; B &lt;₹&gt;" in content.decode()
        assert "invoice &amp; source.pdf" in content.decode()


def test_unbalanced_tally_export_is_refused():
    invoice = _invoice()
    invoice.grand_total = Decimal("119.00")
    with pytest.raises(ValueError, match="out of balance"):
        export_tally_xml([invoice], Settings(_env_file=None, app_env="test", secret_key="dummy"))


def test_invalid_structure_fails_project_xsd():
    schema = etree.XMLSchema(etree.parse(str(XSD_PATH)))
    invalid = etree.fromstring(b"<ENVELOPE><HEADER/></ENVELOPE>")
    assert not schema.validate(invalid)
