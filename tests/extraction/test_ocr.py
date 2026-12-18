"""OCR diagnostics, preprocessing, and optional Tesseract integration tests."""

import json
from decimal import Decimal
from io import BytesIO
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

import app.extraction.ocr as ocr_module
from app.config import Settings
from app.extraction.ocr import (
    TesseractStatus,
    check_tesseract,
    extract_document_text,
    preprocess_image,
)
from app.extraction.parser_regex import parse_invoice_text


def _settings(tmp_path: Path, tesseract_cmd: str = "") -> Settings:
    return Settings(
        _env_file=None,
        app_env="test",
        secret_key="test-only-ocr-key",
        data_dir=tmp_path / "data",
        tesseract_cmd=tesseract_cmd,
    )


def _text_pdf(pages: tuple[str, ...]) -> bytes:
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    for text in pages:
        pdf.drawString(72, 720, text)
        pdf.showPage()
    pdf.save()
    return buffer.getvalue()


def _invoice_image(rotation: float = 0) -> Image.Image:
    image = Image.new("RGB", (1800, 1000), "white")
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=72)
    draw.text((90, 100), "GST INVOICE", fill="black", font=font)
    draw.text((90, 330), "INVOICE NO: OCR-2026-1", fill="black", font=font)
    draw.text((90, 560), "GRAND TOTAL: 12345.67", fill="black", font=font)
    if rotation:
        image = image.rotate(rotation, expand=True, fillcolor="white")
    return image


def test_missing_tesseract_returns_clear_configured_path_message(tmp_path: Path) -> None:
    missing = str(tmp_path / "missing" / "tesseract.exe")
    status = check_tesseract(missing)
    assert not status.available
    assert status.version is None
    assert status.message == (
        f"Tesseract not found at {missing}; install it or set TESSERACT_CMD"
    )


def test_preprocessing_returns_grayscale_thresholded_image() -> None:
    processed = preprocess_image(_invoice_image(2))
    assert processed.mode == "L"
    assert processed.width > 0 and processed.height > 0
    assert np.unique(np.asarray(processed)).size > 1


def test_pdf_uses_text_layer_without_requiring_tesseract(tmp_path: Path) -> None:
    missing = str(tmp_path / "missing-tesseract.exe")
    result = extract_document_text(
        _text_pdf(("This invoice page has a readable text layer and no scan needed.",)),
        "application/pdf",
        _settings(tmp_path, missing),
    )
    assert result.error is None
    assert result.method == "text_layer"
    assert result.pages[0].source == "text_layer"
    assert "readable text layer" in result.text


def test_pdf_text_or_scan_decision_is_made_per_page(monkeypatch: pytest.MonkeyPatch,
                                                   tmp_path: Path) -> None:
    calls: list[str] = []
    monkeypatch.setattr(
        ocr_module,
        "check_tesseract",
        lambda _: TesseractStatus(True, "test-version", "ready", "tesseract"),
    )

    def fake_recognize(image: Image.Image, language: str) -> tuple[str, tuple[float, ...]]:
        calls.append(language)
        return "SCANNED PAGE TEXT", (91.0, 89.0)

    monkeypatch.setattr(ocr_module, "_recognize_frame", fake_recognize)
    result = extract_document_text(
        _text_pdf(("This page has enough selectable text to skip recognition.", "tiny")),
        "application/pdf",
        _settings(tmp_path),
    )
    assert [page.source for page in result.pages] == ["text_layer", "text_layer+ocr"]
    assert len(calls) == 1
    assert result.pages[1].mean_word_confidence == 90
    assert result.mean_word_confidence == 90


def test_low_confidence_pass_falls_back_from_psm6_to_psm4(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[int] = []

    def fake_words(image: Image.Image, language: str, psm: int) -> tuple[str, tuple[float, ...]]:
        calls.append(psm)
        return ("weak", (20.0,)) if psm == 6 else ("fallback invoice", (88.0, 92.0))

    monkeypatch.setattr(ocr_module, "_read_words", fake_words)
    text, confidences = ocr_module._recognize_frame(_invoice_image(), "eng")
    assert calls == [6, 4]
    assert text == "fallback invoice"
    assert confidences == (88.0, 92.0)


def test_clean_invoice_image_ocr_has_expected_tokens(tmp_path: Path) -> None:
    status = check_tesseract(_settings(tmp_path).tesseract_cmd)
    if not status.available:
        pytest.skip(status.message)
    buffer = BytesIO()
    _invoice_image().save(buffer, format="PNG")
    result = extract_document_text(buffer.getvalue(), "image/png", _settings(tmp_path))
    assert result.error is None
    assert "INVOICE" in result.text.upper()
    assert result.mean_word_confidence is not None
    assert 0 <= result.mean_word_confidence <= 100


def test_rotated_invoice_image_ocr_still_finds_key_tokens(tmp_path: Path) -> None:
    status = check_tesseract(_settings(tmp_path).tesseract_cmd)
    if not status.available:
        pytest.skip(status.message)
    buffer = BytesIO()
    _invoice_image(8).save(buffer, format="JPEG", quality=95)
    result = extract_document_text(buffer.getvalue(), "image/jpeg", _settings(tmp_path))
    assert result.error is None
    assert "INVOICE" in result.text.upper()
    assert "GRAND" in result.text.upper()


def test_unavailable_tesseract_is_returned_as_an_image_error(tmp_path: Path) -> None:
    missing = str(tmp_path / "not-installed.exe")
    buffer = BytesIO()
    _invoice_image().save(buffer, format="PNG")
    result = extract_document_text(
        buffer.getvalue(), "image/png", _settings(tmp_path, missing)
    )
    assert result.error == f"Tesseract not found at {missing}; install it or set TESSERACT_CMD"
    assert result.pages[0].source == "ocr_unavailable"


@pytest.mark.parametrize("filename", ["invoice-025.pdf", "invoice-034.pdf", "invoice-037.pdf"])
def test_scanned_pdf_grand_total_uses_raw_summary_crop(filename: str, tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[2]
    status = check_tesseract(_settings(tmp_path).tesseract_cmd)
    if not status.available:
        pytest.skip(status.message)
    ground_truth = json.loads((root / "sample_data" / "ground_truth.json").read_text(encoding="utf-8"))
    entry = next(item for item in ground_truth["entries"] if item["file"] == filename)
    path = root / "sample_data" / filename
    result = extract_document_text(path.read_bytes(), "application/pdf", _settings(tmp_path))
    parsed = parse_invoice_text(result.text)
    assert parsed.invoice.grand_total == Decimal(entry["true_fields"]["grand_total"])
