"""Page-wise OCR and image preprocessing for invoice documents."""

import logging
import os
import re
import shutil
import time
from collections import OrderedDict
from dataclasses import dataclass
from io import BytesIO

import cv2
import numpy as np
import pymupdf
import pytesseract
from PIL import Image, ImageSequence
from pytesseract import Output
from pytesseract.pytesseract import TesseractError, TesseractNotFoundError

from app.config import Settings

logger = logging.getLogger(__name__)
TEXT_LAYER_MIN_CHARS = 20
OCR_DPI = 300
_WINDOWS_TESSERACT_DEFAULT = r"C:\Program Files\Tesseract-OCR\tesseract.exe"


@dataclass(frozen=True)
class TesseractStatus:
    """Result of checking the configured Tesseract executable."""

    available: bool
    version: str | None
    message: str
    command: str


@dataclass(frozen=True)
class OCRPage:
    """Text and diagnostics produced for one PDF page or image frame."""

    page_number: int
    text: str
    source: str
    mean_word_confidence: float | None
    duration_ms: float
    error: str | None = None
    word_confidences: tuple[float, ...] = ()


@dataclass(frozen=True)
class OCRResult:
    """Combined document text and page-level OCR diagnostics."""

    text: str
    mean_word_confidence: float | None
    method: str | None
    pages: tuple[OCRPage, ...]
    error: str | None = None


def _tesseract_command(configured_path: str) -> str:
    if configured_path.strip():
        return configured_path.strip()
    discovered = shutil.which("tesseract")
    if discovered:
        return discovered
    return _WINDOWS_TESSERACT_DEFAULT if os.name == "nt" else "tesseract"


def check_tesseract(configured_path: str = "") -> TesseractStatus:
    """Check Tesseract without raising; return a concise setup diagnostic."""
    command = _tesseract_command(configured_path)
    pytesseract.pytesseract.tesseract_cmd = command
    try:
        version = str(pytesseract.get_tesseract_version()).strip()
    except (TesseractNotFoundError, OSError, TesseractError):
        message = f"Tesseract not found at {command}; install it or set TESSERACT_CMD"
        return TesseractStatus(False, None, message, command)
    return TesseractStatus(True, version, f"Tesseract {version}", command)


def _order_quad(points: np.ndarray) -> np.ndarray:
    """Order four page corners as top-left, top-right, bottom-right, bottom-left."""
    ordered = np.zeros((4, 2), dtype="float32")
    sums = points.sum(axis=1)
    differences = np.diff(points, axis=1).reshape(-1)
    ordered[0] = points[np.argmin(sums)]
    ordered[2] = points[np.argmax(sums)]
    ordered[1] = points[np.argmin(differences)]
    ordered[3] = points[np.argmax(differences)]
    return ordered


def _correct_perspective(gray: np.ndarray) -> np.ndarray:
    """Warp the largest page-like four-corner contour when one is visible."""
    height, width = gray.shape
    edges = cv2.Canny(cv2.GaussianBlur(gray, (5, 5), 0), 50, 150)
    contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    for contour in sorted(contours, key=cv2.contourArea, reverse=True):
        perimeter = cv2.arcLength(contour, True)
        approximation = cv2.approxPolyDP(contour, 0.02 * perimeter, True)
        if len(approximation) != 4 or cv2.contourArea(approximation) < height * width * 0.25:
            continue
        corners = _order_quad(approximation.reshape(4, 2).astype("float32"))
        top_left, top_right, bottom_right, bottom_left = corners
        target_width = int(max(np.linalg.norm(bottom_right - bottom_left),
                               np.linalg.norm(top_right - top_left)))
        target_height = int(max(np.linalg.norm(top_right - bottom_right),
                                np.linalg.norm(top_left - bottom_left)))
        if target_width < 20 or target_height < 20:
            continue
        target = np.array(
            [[0, 0], [target_width - 1, 0],
             [target_width - 1, target_height - 1], [0, target_height - 1]],
            dtype="float32",
        )
        transform = cv2.getPerspectiveTransform(corners, target)
        return cv2.warpPerspective(gray, transform, (target_width, target_height),
                                   borderMode=cv2.BORDER_REPLICATE)
    return gray


def _deskew(binary: np.ndarray) -> np.ndarray:
    """Rotate a thresholded page to align the dominant text baseline."""
    points = np.column_stack(np.where(binary < 255))
    if len(points) < 100:
        return binary
    angle = cv2.minAreaRect(points.astype("float32"))[-1]
    angle = -(90 + angle) if angle < -45 else -angle
    if abs(angle) < 0.15 or abs(angle) > 15:
        return binary
    height, width = binary.shape
    center = (width // 2, height // 2)
    rotation = cv2.getRotationMatrix2D(center, angle, 1.0)
    return cv2.warpAffine(binary, rotation, (width, height),
                          flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)


def preprocess_image(image: Image.Image) -> Image.Image:
    """Grayscale, perspective-correct, denoise, threshold, and deskew a page."""
    rgb = np.asarray(image.convert("RGB"))
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    gray = _correct_perspective(gray)
    denoised = cv2.fastNlMeansDenoising(gray, None, 10, 7, 21)
    binary = cv2.adaptiveThreshold(
        denoised,
        255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY,
        31,
        11,
    )
    return Image.fromarray(_deskew(binary))


def _read_words(image: Image.Image, language: str, psm: int) -> tuple[str, tuple[float, ...]]:
    data = pytesseract.image_to_data(
        image,
        lang=language,
        config=f"--oem 3 --psm {psm}",
        output_type=Output.DICT,
    )
    lines: OrderedDict[tuple[str, str, str, str], list[str]] = OrderedDict()
    confidences: list[float] = []
    for index, (word, confidence) in enumerate(zip(data["text"], data["conf"], strict=True)):
        token = str(word).strip()
        if not token:
            continue
        key = tuple(
            str(data.get(field, [""] * len(data["text"]))[index])
            for field in ("block_num", "par_num", "line_num", "page_num")
        )
        lines.setdefault(key, []).append(token)
        try:
            numeric_confidence = float(confidence)
        except (TypeError, ValueError):
            continue
        if numeric_confidence >= 0:
            confidences.append(numeric_confidence)
    return "\n".join(" ".join(tokens) for tokens in lines.values()), tuple(confidences)


def _read_summary_total(image: Image.Image, language: str) -> str | None:
    """Read the printed grand-total row from an unthresholded lower-page crop."""
    top = int(image.height * 0.35)
    crop = image.crop((0, top, image.width, image.height))
    text, _ = _read_words(crop, language, 6)
    pattern = re.compile(
        r"(?i)\bGrand\s+Tot\w*\s*[:.]?\s*(?:₹|Rs\.?|INR)?\s*([+-]?\d[\d,]*(?:\.\d+)?)\b"
    )
    for line in reversed(text.splitlines()):
        match = pattern.search(line)
        if match:
            return f"Grand Total: {match.group(1)}"
    return None


def _replace_grand_total(text: str, summary_total: str) -> str:
    """Replace a full-page total token with the separately read summary-row token."""
    lines = [
        line for line in text.splitlines()
        if not re.match(r"(?i)^\s*Grand\s+Tot\w*\b", line)
    ]
    lines.append(summary_total)
    return "\n".join(lines)


def _recognize_frame(image: Image.Image, language: str) -> tuple[str, tuple[float, ...]]:
    """Use PSM 6 first and PSM 4 when the first pass is empty or low confidence."""
    preprocessed = preprocess_image(image)
    first_text, first_confidences = _read_words(preprocessed, language, 6)
    first_mean = sum(first_confidences) / len(first_confidences) if first_confidences else 0.0
    if first_text and first_mean >= 35:
        return first_text, first_confidences
    fallback_text, fallback_confidences = _read_words(preprocessed, language, 4)
    fallback_mean = (
        sum(fallback_confidences) / len(fallback_confidences) if fallback_confidences else 0.0
    )
    if (fallback_mean, len(fallback_text)) > (first_mean, len(first_text)):
        return fallback_text, fallback_confidences
    return first_text, first_confidences


def _ocr_page(image: Image.Image, page_number: int, language: str) -> OCRPage:
    started = time.perf_counter()
    try:
        text, confidences = _recognize_frame(image, language)
    except (TesseractNotFoundError, OSError, TesseractError):
        command = pytesseract.pytesseract.tesseract_cmd
        message = f"Tesseract not found at {command}; install it or set TESSERACT_CMD"
        logger.info("OCR page could not start Tesseract", extra={"page_number": page_number})
        duration_ms = (time.perf_counter() - started) * 1000
        return OCRPage(page_number, "", "ocr_unavailable", None, duration_ms, error=message)
    duration_ms = (time.perf_counter() - started) * 1000
    confidence = sum(confidences) / len(confidences) if confidences else None
    logger.info(
        "OCR page complete",
        extra={"page_number": page_number, "duration_ms": round(duration_ms, 2),
               "word_confidence": confidence},
    )
    return OCRPage(page_number, text, "tesseract", confidence, duration_ms,
                   word_confidences=confidences)


def _aggregate(pages: list[OCRPage], error: str | None = None) -> OCRResult:
    confidences = tuple(
        confidence for page in pages for confidence in page.word_confidences
    )
    mean_confidence = sum(confidences) / len(confidences) if confidences else None
    methods = {page.source for page in pages}
    method = "+".join(sorted(methods)) if methods else None
    return OCRResult(
        text="\n\n".join(page.text for page in pages if page.text).strip(),
        mean_word_confidence=mean_confidence,
        method=method,
        pages=tuple(pages),
        error=error or next((page.error for page in pages if page.error), None),
    )


def extract_document_text(content: bytes, mime: str, settings: Settings) -> OCRResult:
    """Extract text from every PDF page or each frame of an accepted image."""
    if mime not in {"application/pdf", "image/jpeg", "image/png", "image/tiff"}:
        return OCRResult("", None, None, (), "This file type is not supported for extraction.")
    status = check_tesseract(settings.tesseract_cmd)
    pages: list[OCRPage] = []
    if mime == "application/pdf":
        try:
            with pymupdf.open(stream=content, filetype="pdf") as document:
                for page_index, page in enumerate(document):
                    started = time.perf_counter()
                    text_layer = page.get_text("text").strip()
                    if len(text_layer) >= TEXT_LAYER_MIN_CHARS:
                        duration_ms = (time.perf_counter() - started) * 1000
                        result = OCRPage(page_index + 1, text_layer, "text_layer", None, duration_ms)
                    elif not status.available:
                        result = OCRPage(
                            page_index + 1,
                            text_layer,
                            "text_layer_below_threshold",
                            None,
                            (time.perf_counter() - started) * 1000,
                            error=status.message,
                        )
                    else:
                        pixmap = page.get_pixmap(
                            matrix=pymupdf.Matrix(OCR_DPI / 72, OCR_DPI / 72), alpha=False
                        )
                        image = Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)
                        ocr_page = _ocr_page(image, page_index + 1, settings.ocr_lang)
                        ocr_text = ocr_page.text
                        if (ocr_page.mean_word_confidence is not None
                                and ocr_page.mean_word_confidence < 80):
                            summary_total = _read_summary_total(image, settings.ocr_lang)
                            if summary_total:
                                ocr_text = _replace_grand_total(ocr_text, summary_total)
                        combined = "\n".join(value for value in (text_layer, ocr_text) if value)
                        result = OCRPage(
                            ocr_page.page_number,
                            combined,
                            "ocr_unavailable" if ocr_page.error else (
                                "text_layer+ocr" if text_layer else "tesseract"
                            ),
                            ocr_page.mean_word_confidence,
                            (time.perf_counter() - started) * 1000,
                            error=ocr_page.error,
                            word_confidences=ocr_page.word_confidences,
                        )
                    if result.source != "tesseract":
                        logger.info(
                            "OCR page complete",
                            extra={"page_number": result.page_number,
                                   "duration_ms": round(result.duration_ms, 2),
                                   "source": result.source},
                        )
                    pages.append(result)
            if not pages:
                return OCRResult("", None, None, (), "This PDF has no pages to read.")
        except (pymupdf.FileDataError, ValueError, RuntimeError):
            return OCRResult("", None, None, (), "This PDF is damaged or could not be read.")
    else:
        try:
            with Image.open(BytesIO(content)) as source_image:
                for page_number, frame in enumerate(ImageSequence.Iterator(source_image), start=1):
                    if not status.available:
                        pages.append(
                            OCRPage(page_number, "", "ocr_unavailable", None, 0.0,
                                    error=status.message)
                        )
                        continue
                    pages.append(_ocr_page(frame.copy(), page_number, settings.ocr_lang))
        except (OSError, ValueError):
            return OCRResult("", None, None, (), "This image is damaged or could not be read.")
    return _aggregate(pages)
