"""Create a deterministic synthetic GST invoice corpus."""

import argparse
import copy
import json
import random
import shutil
from collections import Counter
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from app.validation.gstin import compute_check_char
from app.validation.states import STATE_CODES

CENT = Decimal("0.01")
STATE_PREFIXES = tuple(code for code in STATE_CODES if code.isdigit() and int(code) < 39)
ERRORS = {
    **{index: ("bad_checksum", "GSTIN_CHECKSUM") for index in range(110, 115)},
    **{index: ("tax_split_mismatch", "TAX_SPLIT_INTRA") for index in range(115, 118)},
    **{index: ("tax_split_mismatch", "TAX_SPLIT_INTER") for index in range(118, 121)},
    **{index: ("wrong_grand_total", "GRAND_TOTAL") for index in range(121, 126)},
    **{index: ("wrong_line_math", "LINE_TOTAL") for index in range(126, 130)},
    **{index: ("unknown_state_code", "GSTIN_STATE_UNKNOWN") for index in range(130, 134)},
    **{index: ("date_outside_fy", "DATE_OUT_OF_FY") for index in range(134, 138)},
    **{index: ("exact_duplicate_file", "DUPLICATE_HASH") for index in range(138, 142)},
    **{index: ("invoice_number_reissued", "DUPLICATE_INVOICE") for index in range(142, 146)},
    **{index: ("soft_duplicate", "DUPLICATE_SOFT") for index in range(146, 150)},
}
CLIENTS = ["NORTHSTAR", "BLUEPEAK", "CEDARWORKS"]
CLIENT_PANS = {"NORTHSTAR": "AAPFU0939F", "BLUEPEAK": "AABCT1332L", "CEDARWORKS": "AAACB1234C"}
SUPPLIER_PANS = ["AAPFU0939F", "AABCT1332L", "AAACB1234C", "AABCU9603R", "AAACG2115R"]
TEMPLATES = ["classic", "compact", "modern"]
LABELS = {
    "classic": ("Tax Invoice", "Invoice No", "Invoice Date", "Taxable Value"),
    "compact": ("GST BILL", "Bill #", "Dated", "Net Amount"),
    "modern": ("INVOICE", "Document Ref", "Issue Date", "Assessable Value"),
}


def _money(value: Decimal) -> str:
    return str(value.quantize(CENT, rounding=ROUND_HALF_UP))


def _rounded_even_paise(value: Decimal) -> Decimal:
    """Round a tax amount to paise so equal intra-state halves stay representable."""
    exact_paise = value * 100
    rounded_paise = int(exact_paise.quantize(Decimal(1), rounding=ROUND_HALF_UP))
    if rounded_paise % 2:
        lower = rounded_paise - 1
        upper = rounded_paise + 1
        rounded_paise = lower if exact_paise - lower < upper - exact_paise else upper
    return Decimal(rounded_paise) / 100


def _gstin(state: str, pan: str, entity: int = 1) -> str:
    prefix = f"{state}{pan}{entity}Z"
    return prefix + compute_check_char(prefix)


def _make_image(lines: list[str], rng: random.Random, photo: bool) -> Image.Image:
    image = Image.new("RGB", (1000, 1414), "#f7f4ec" if photo else "white")
    draw = ImageDraw.Draw(image)
    y = 70
    for line in lines:
        draw.text((70, y), line, fill="#20242b")
        y += 34
    if photo:
        image = image.rotate(rng.choice([-2.5, -1.2, 1.4, 2.1]), fillcolor="#d9d6ce")
        width, height = image.size
        image = image.transform(
            image.size,
            Image.Transform.PERSPECTIVE,
            (1, rng.choice([0.00001, 0.00003]), 0,
             rng.choice([0.00001, 0.00002]), 1, 0, 0, 0),
            resample=Image.Resampling.BICUBIC,
            fillcolor="#d9d6ce",
        )
        noise = Image.effect_noise((width, height), 10).convert("RGB")
        image = Image.blend(image, noise, 0.025)
        image = image.filter(ImageFilter.GaussianBlur(radius=0.45))
    return image


def _write_pdf(path: Path, lines: list[str], template: str) -> None:
    page = canvas.Canvas(str(path), pagesize=A4, invariant=1, pageCompression=1)
    page.setTitle("Synthetic GST invoice")
    page.setFont("Helvetica-Bold", 16)
    page.drawString(45, 800, LABELS[template][0])
    page.setFont("Helvetica", 9)
    for index, line in enumerate(lines):
        page.drawString(45, 770 - index * 18, line[:110])
    page.save()


def _date_for(index: int, rng: random.Random) -> date:
    start_year = 2025 if 94 <= index < 110 or index >= 146 else 2026
    start = date(start_year, 4, 1)
    end = date(start_year, 9, 21) if start_year == 2025 else date(start_year, 11, 30)
    return start + timedelta(days=rng.randrange((end - start).days + 1))


def _invoice(index: int, rng: random.Random) -> dict:
    fy = "2025-26" if 94 <= index < 110 or index >= 146 else "2026-27"
    invoice_date = _date_for(index, rng)
    template = TEMPLATES[index % len(TEMPLATES)]
    state = STATE_PREFIXES[index % len(STATE_PREFIXES)]
    client = CLIENTS[index % len(CLIENTS)]
    buyer_state = "27"
    if 115 <= index < 118:
        state = buyer_state
    elif 118 <= index < 121:
        state = "29"
    supplier = _gstin(state, SUPPLIER_PANS[index % len(SUPPLIER_PANS)])
    line_count = 1 + rng.randrange(12)
    rates = [Decimal(0), Decimal(5), Decimal(18), Decimal(40)]
    if fy == "2025-26" and invoice_date < date(2025, 9, 22):
        rates += [Decimal(12), Decimal(28)]
    if index % 23 == 0:
        rates += [Decimal(3), Decimal("0.25")]
    items = []
    taxable = Decimal("0.00")
    tax = Decimal("0.00")
    for line in range(line_count):
        quantity = Decimal(1 + rng.randrange(9))
        unit = Decimal(100 + rng.randrange(9900)) + Decimal(rng.randrange(100)) / 100
        discount = Decimal(rng.randrange(200)) / 100 if line == 0 and index % 4 == 0 else Decimal(0)
        line_taxable = (quantity * unit - discount).quantize(CENT)
        rate = rng.choice(rates)
        line_tax = _rounded_even_paise(line_taxable * rate / Decimal(100))
        items.append({"description": f"Product {line + 1}", "hsn": f"847{(index * 13 + line) % 1000:03d}",
                      "quantity": str(quantity), "unit": "pcs", "unit_price": _money(unit),
                      "discount": _money(discount), "taxable_value": _money(line_taxable),
                      "rate": str(rate), "tax": _money(line_tax)})
        taxable += line_taxable
        tax += line_tax
    if tax == 0:
        state = buyer_state
        supplier = _gstin(state, SUPPLIER_PANS[index % len(SUPPLIER_PANS)])
    if state == buyer_state:
        cgst = (tax / 2).quantize(CENT)
        sgst = tax - cgst
        igst = Decimal("0.00")
    else:
        cgst = Decimal("0.00")
        sgst = Decimal("0.00")
        igst = tax
    round_off = Decimal("0.00")
    grand = taxable + cgst + sgst + igst + round_off
    return {"invoice_no": f"SI-{2026 if fy == '2026-27' else 2025}-{index + 1:04d}",
            "date": invoice_date.isoformat(), "fy": fy, "client": client,
            "supplier_name": f"Supplier {SUPPLIER_PANS[index % len(SUPPLIER_PANS)]}",
            "supplier_gstin": supplier, "buyer_gstin": _gstin(buyer_state, CLIENT_PANS[client]),
            "place_of_supply": buyer_state, "template": template, "line_items": items,
            "taxable_total": _money(taxable), "cgst": _money(cgst), "sgst": _money(sgst),
            "igst": _money(igst), "grand_total": _money(grand),
            "round_off": _money(round_off)}


def _lines(invoice: dict) -> list[str]:
    labels = LABELS[invoice["template"]]
    values = [f"Supplier: {invoice['supplier_name']}", f"Supplier GSTIN: {invoice['supplier_gstin']}",
              f"Buyer GSTIN: {invoice['buyer_gstin']}", f"{labels[1]}: {invoice['invoice_no']}",
              f"{labels[2]}: {invoice['date']}", f"Place of Supply: {invoice['place_of_supply']}"]
    for number, row in enumerate(invoice["line_items"], 1):
        values.append(f"Item {number} Description: {row['description']} HSN: {row['hsn']}")
        values.append(f"Qty: {row['quantity']} Unit: {row['unit']} Unit Price: {row['unit_price']} "
                      f"Discount: {row['discount']} Rate: {row['rate']}% Taxable: {row['taxable_value']}")
    values += [f"{labels[3]}: {invoice['taxable_total']}", f"CGST: {invoice['cgst']}",
               f"SGST: {invoice['sgst']}", f"IGST: {invoice['igst']}", f"Grand Total: {invoice['grand_total']}"]
    return values


def generate(out: Path, seed: int = 42) -> dict:
    """Write 150 reproducible synthetic invoices and return ground truth."""
    rng = random.Random(seed)
    out.mkdir(parents=True, exist_ok=True)
    categories = (["text_pdf"] * 66 + ["image_pdf"] * 16 + ["photo_jpeg"] * 28
                  + ["text_pdf"] * 24 + ["image_pdf"] * 6 + ["photo_jpeg"] * 10)
    dev_categories = categories[:110]
    held_categories = categories[110:]
    rng.shuffle(dev_categories)
    rng.shuffle(held_categories)
    categories = dev_categories + held_categories
    entries = []
    for index in range(150):
        data = _invoice(index, rng)
        true_data = copy.deepcopy(data)
        duplicate_of = None
        planted = ERRORS.get(index)
        error_name, rule = planted if planted else (None, None)
        if error_name == "bad_checksum":
            gstin = data["supplier_gstin"]
            data["supplier_gstin"] = gstin[:-1] + ("0" if gstin[-1] != "0" else "1")
        elif error_name == "tax_split_mismatch":
            if rule == "TAX_SPLIT_INTER":
                data["place_of_supply"] = "27"
                data["cgst"], data["sgst"], data["igst"] = "10.00", "10.00", "0.00"
            else:
                data["cgst"], data["sgst"], data["igst"] = "0.00", "0.00", "20.00"
        elif error_name == "wrong_grand_total":
            data["grand_total"] = _money(Decimal(data["grand_total"]) + Decimal("10.00"))
        elif error_name == "wrong_line_math":
            data["line_items"][0]["taxable_value"] = _money(Decimal(data["line_items"][0]["taxable_value"]) + Decimal(1))
        elif error_name == "unknown_state_code":
            prefix = "00" + data["supplier_gstin"][2:14]
            data["supplier_gstin"] = prefix + compute_check_char(prefix)
        elif error_name == "date_outside_fy":
            data["date"] = "2025-03-31" if data["fy"] == "2026-27" else "2026-04-01"
        elif error_name == "invoice_number_reissued":
            original = entries[index - 142]
            data["invoice_no"] = original["invoice"]["invoice_no"]
            data["supplier_gstin"] = original["invoice"]["supplier_gstin"]
            data["client"] = original["invoice"]["client"]
        elif error_name == "soft_duplicate":
            original = entries[index - 52]
            data["supplier_gstin"] = original["invoice"]["supplier_gstin"]
            data["date"] = original["invoice"]["date"]
            data["grand_total"] = original["invoice"]["grand_total"]
            data["client"] = original["invoice"]["client"]

        category = categories[index]
        name = f"invoice-{index + 1:03d}." + ("jpg" if category == "photo_jpeg" else "pdf")
        target = out / name
        lines = _lines(data)
        if category == "text_pdf":
            _write_pdf(target, lines, data["template"])
        elif category == "image_pdf":
            image = _make_image(lines, rng, False)
            image_path = out / f".render-{index}.jpg"
            image.save(image_path, format="JPEG", quality=92)
            page = canvas.Canvas(str(target), pagesize=A4, invariant=1)
            page.drawImage(str(image_path), 0, 0, width=A4[0], height=A4[1])
            page.save()
            image_path.unlink()
        else:
            _make_image(lines, rng, True).save(target, format="JPEG", quality=55, optimize=False)

        if error_name == "exact_duplicate_file":
            # Copy a clean source byte-for-byte; only the copy is marked erroneous.
            source_index = next(
                prior for prior in range(94)
                if categories[prior] == category
                and all(entries[item]["file"] != f"invoice-{prior + 1:03d}.{('jpg' if category == 'photo_jpeg' else 'pdf')}"
                        for item in range(138, index))
            )
            source_name = f"invoice-{source_index + 1:03d}." + ("jpg" if category == "photo_jpeg" else "pdf")
            shutil.copyfile(out / source_name, target)
            data = entries[source_index]["invoice"]
            true_data = entries[source_index]["true_fields"]
            duplicate_of = entries[source_index]["file"]

        entries.append({"file": name, "split": "dev" if index < 40 else "held_out",
                        "source_type": category, "invoice": data,
                        "true_fields": true_data,
                        "difficulty": ("easy", "medium", "hard")[index % 3],
                        "duplicate_of": duplicate_of,
                        "planted_errors": ([{"name": error_name, "rule_code": rule}]
                                           if error_name else [])})

    gt = {"seed": seed, "counts": {"invoices": 150, "fy_2026_27": 130, "fy_2025_26": 20,
          "clean": 110, "planted_error_copies": 40,
          "errors": dict(Counter(entry["planted_errors"][0]["name"] for entry in entries
                                  if entry["planted_errors"]))}, "entries": entries}
    (out / "ground_truth.json").write_text(json.dumps(gt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return gt


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out", type=Path, default=Path("sample_data"))
    args = parser.parse_args()
    result = generate(args.out, args.seed)
    print(f"Generated {result['counts']['invoices']} invoices in {args.out}")


if __name__ == "__main__":
    main()
