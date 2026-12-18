# Changelog

All notable changes to GST Invoice Inbox are documented in this file.

## [0.1.0] - 2026-12-18

### Added
- FastAPI application factory (`app.main:create_app`), SQLAlchemy 2.x models, and Alembic migrations.
- Argon2id authentication, signed session cookies, CSRF protection, and role-based access (`admin`, `staff`).
- Client-scoped isolation boundary (`app/clients/scoped.py`) returning `404` for unauthorized client access.
- Upload validation (magic bytes, size limit, SHA-256), watched folder ingestion (`watch/<client-code>/`), and background worker queue with startup recovery.
- Deterministic text-PDF (`pdfplumber`/PyMuPDF) and Tesseract OCR extraction (`app/extraction/ocr.py`, `parser_regex.py`, `schema.py`) with checksum-gated GSTIN OCR repair.
- GST validation engine covering GSTIN format/checksum/state, place-of-supply and tax-split rules, configurable GST rate slabs, line/tax/grand totals (`Decimal`), date bounds, and exact/invoice-number/soft duplicate detection.
- Server-rendered Jinja2 + HTMX UI with dashboard, filterable inbox, side-by-side review screen, audit log viewer, and `/admin/system` + `/health` diagnostics.
- Approved invoice exports: CSV, monthly purchase register with supplier subtotals, and Tally-compatible XML validated against `app/exports/tally.xsd`.
- Synthetic 150-invoice generator (`generator/`), field-level accuracy script (`scripts/accuracy_report.py`, `ACCURACY.md`), Docker Compose packaging, and release archive builder (`scripts/build_release.py`).
