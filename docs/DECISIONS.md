# Project decisions

Decisions accepted before implementation. Apply these consistently in code, tests, fixtures, and documentation.

## D1 — Mixed tax split

If IGST and either CGST or SGST are both present, emit only `TAX_SPLIT_MIXED`. Do not also emit `TAX_SPLIT_INTRA` or `TAX_SPLIT_INTER` for that mixed condition.

## D2 — Place of supply and tax split

Expected supply type is intra-state when supplier state equals POS, otherwise inter-state. `TAX_SPLIT_INTRA` and `TAX_SPLIT_INTER` compare actual tax heads with this expectation. If POS is missing, fall back to buyer GSTIN state. If both are missing, emit error `MISSING_FIELD` for `place_of_supply`. `STATE_POS_MISMATCH` is a warning only when buyer GSTIN is present and its state differs from POS; the message names both states. If a tax split error occurs with that warning, its message must explain the distinct cause rather than implying the same root cause.

## D3 — Tax rate slab calculation

With line items, check each line using `(CGST + SGST + IGST) / taxable value * 100`; exclude cess and use taxable value after discount. A zero-taxable line is skipped and gets an info `ZERO_TAXABLE_LINE` result. Without line items, check at invoice level only when `taxable_total > 0`. Tolerance is 0.05 percentage points. Different rates on different lines are valid when each is in the configured slab list.

## D4 — Rejected status

Add `rejected` to invoice statuses. Reject requires a reason and is audit-logged in the same transaction. Rejected invoices are excluded from exports and the monthly register. A rejected invoice can be reopened to `needs_review`. Keep the allowed transition graph, dashboard counts, and tests aligned with this behavior.

## D5 — Secret key setup

`.env.example` represents secrets as empty assignments with comments, such as `SECRET_KEY=` and `ANTHROPIC_API_KEY=`. `APP_ENV` selects development mode; the application refuses to start outside development mode when `SECRET_KEY` is empty. Docker generates a strong key on first run, stores it in the persistent data volume, and reuses it on subsequent runs.

## D6 — Synthetic dataset

Generate exactly 150 invoices: 130 in FY 2026-27 and 20 in FY 2025-26, across 3 clients. There are 110 clean invoices and 40 planted-error invoice copies: bad checksum 5; tax split mismatch 6 (3 IGST-used-intra and 3 CGST/SGST-used-inter); wrong grand total 5; wrong line math 4; unknown state code 4; date outside FY 4; exact duplicate file 4; same invoice number re-issued as a different file 4; soft duplicate 4. Duplicate counts include only the duplicate copy; each original is clean.

FY 2026-27 rates are 0, 5, 18, and 40, with 3 or 0.25 used rarely. Rates 12 and 28 appear only in FY 2025-26 invoices dated before 22 Sep 2025. The default `GST_SLABS` configuration still includes all rates. Source mix is approximately 60% text PDF, 15% image-only PDF, and 25% photo-style JPEG. The first 40 invoices in fixed seeded order are the dev split; the remaining 110 are held out. Record the split in `ground_truth.json`.

## Documentation path correction

The architecture document is `docs/ARCHITECTURE.md`; the prior accidental `(1)` suffix was removed so paths in prompts and docs resolve consistently.

## T1 foundation note

`APP_ENV` is the explicit environment selector used to enforce D5's production secret requirement. Development, local, and test values permit an empty key; other values require one. T1's tests and lint checks were run with `python -m pytest` and `python -m ruff` because the environment's script entry points are not on PATH.

## D7 — Repository and artifact naming

The public GitHub repository name is `GST_invoice-inbox` and must remain unchanged. The local folder, Docker image and Compose project, and release zip use the lowercase name `gst-invoice-inbox`. The README title is `GST Invoice Inbox`.

## D8 — Windows development environment

Run lint and tests as `python -m ruff check .` and `python -m pytest -q`. The Makefile requires `make`, which is not available in the current Windows PowerShell 5.1 environment, so provide `scripts/install.ps1`, `scripts/run.ps1`, and `scripts/test.ps1`; retain the Makefile for Linux/macOS and Docker. Use `pathlib.Path` for filesystem paths and avoid hard-coded POSIX paths. Configure `TESSERACT_CMD` as empty by default; on Windows the usual executable path is `C:\Program Files\Tesseract-OCR\tesseract.exe`. The current project path is `C:\dev\gst-invoice-inbox`.

## T2 — Database fixture strategy

The per-test in-memory SQLite fixture creates its schema from SQLAlchemy metadata for isolation and speed. A separate test migrates a temporary SQLite file up to `head`, checks that the migrated schema matches metadata, and downgrades it to `base`.

## D9 — Test settings and app factory

Tests set `APP_ENV=test` and a fixed dummy `SECRET_KEY` in the root pytest configuration before collection. `get_settings()` disables `.env` loading during pytest, direct settings tests pass `_env_file=None`, and the cached settings getter is cleared around each test. The ASGI app is created only by `create_app`; Uvicorn uses its `--factory` mode.

## T3 — Authentication rate-limit storage

Login failure counters and block deadlines live in a lock-protected in-process sliding-window store keyed by normalized username and client IP. This avoids a schema migration for T3; counters reset on successful login, expiry, process restart, or test fixture teardown. Multi-process deployments need shared storage before scaling web workers.

Sessions use signed `itsdangerous` cookies with a cookie-bound CSRF token. HTMX 2.0.11 is vendored in `app/web/static/` and loaded same-origin; its version, hash, and license source are recorded in `HTMX_VERSION.txt`.

## T3 — Authentication rate-limit storage

Login failure counters and block deadlines live in a lock-protected in-process sliding-window store keyed by normalized username and client IP. This keeps T3 independent of a schema migration; counters reset on successful login, expiry, process restart, or test fixture teardown. Multi-process deployments will need shared storage before scaling web workers.

The browser uses signed `itsdangerous` cookies with a cookie-bound CSRF token. HTMX 2.0.11 is vendored in `app/web/static/` and loaded same-origin so the CSP does not permit a CDN.

## T4 — GSTIN state table and generated sample set

The GST state/territory codes in `app/validation/states.py` were checked against the GSTN-powered [IRIS IRP General Master](https://einvoice6.gst.gov.in/content/general-master/) state-code master and the GST Portal's [Other Territory (97) guidance](https://tutorial.gst.gov.in/userguide/registration/Apply_for_Registration_Normal_Taxpayer.htm). Legacy codes 25 and 28 are retained alongside current codes, as the validation range in `docs/VALIDATION_RULES.md` requires.

The seeded generator writes a 3.3 MB synthetic `sample_data/` corpus, below the 50 MB tracking limit, so the generated corpus and `ground_truth.json` are committed. Ground truth records true source fields separately from observed invoice fields for planted errors, with the first 40 ordered invoices assigned to `dev` and the remaining 110 to `held_out`.

## T5 — Upload storage and extraction boundary

Uploads are stored below `Settings.data_dir/uploads/` under a generated UUID filename with an extension selected from the detected magic bytes. The original basename is sanitized and kept only as metadata. PDF text extraction uses pdfplumber; image uploads are stored and audited for a later OCR task. An unreadable PDF remains stored with `failed` status and a visible reason. The upload record and its audit event commit in one database transaction. Request `Content-Length` is checked before multipart parsing, and the file itself is read with a one-byte-over-limit cap.

## T6 — GSTIN normalization and lookups

GSTIN normalization removes all Unicode whitespace and uppercases letters; a missing GSTIN normalizes to `None`. PAN extraction returns the embedded PAN only when the GSTIN has a valid structural format. State lookup accepts whitespace around codes and compares names case-insensitively with repeated whitespace collapsed; unknown and reserved codes return `None`.

## T7 — Strict extraction schema and parser evaluation split

The regex parser returns `ParsedInvoice`, with a strict `ExtractedInvoice` plus field-presence flags (including nested line fields). Missing values remain `None`; no fields are inferred. Parser tuning and file-based regression tests read only the 40 `dev` invoices at the start of `ground_truth.json`. Regex parsing targets selectable PDF text; image-only inputs are routed to OCR in T8.

## T8 — OCR threshold and unavailable dependency behavior

PDF pages use selectable text when it contains at least 20 characters; shorter pages are rasterized at 300 DPI and OCR'd, retaining any short text already found. Images and scan pages share grayscale, perspective correction, denoising, adaptive-threshold, and deskew preprocessing before Tesseract PSM 6 with PSM 4 fallback. Missing Tesseract is reported at app creation and in `/health`; an image or scan that needs OCR remains stored with `failed` status and the actionable executable-path message. The current Windows test environment has no Tesseract binary, so its two real-image recognition tests skip with that message; text-layer, preprocessing, mocked routing, and diagnostic tests still run.

## T10 — Validation tolerances and result persistence

The validation engine receives `Settings` explicitly and flushes findings into the caller-owned transaction. It replaces unresolved results while preserving resolved history. Status changes caused by validation are audited in that same transaction. Line arithmetic uses `LINE_AMOUNT_TOLERANCE` (default 0.05 currency units); rate slab comparison uses `TAX_RATE_TOLERANCE` (default 0.05 percentage points). Rate slabs remain configured by `GST_SLABS`. T9 is deferred until after T12 as directed.

## T11 — Invoice number duplicate normalization

For duplicate lookup, `invoice_no_norm` is the uppercase invoice number with all non-ASCII-alphanumeric separators removed. Thus `INV/001` and `inv-001` both normalize to `INV001`; leading zeros are preserved. The original invoice number remains unchanged for display and audit.

The T11 engine populates indexed duplicate lookup context only from the same client. Exact file hashes are client-scoped; invoice-number matches also require the same FY and supplier GSTIN. A target must precede the current invoice by document upload timestamp then invoice ID; rejected invoices are excluded.

## T12 — Background processing and recovery

Uploads persist and enqueue only; the app factory starts one polling worker during lifespan startup. A conditional status update claims each queued document and audits the transition. `processing_started_at` is persisted for timeout recovery and is cleared when processing ends. Startup recovery requeues stale processing documents through an explicit recovery-only exception to the normal transition graph. Extraction, invoice persistence, validation results, and final document status share one database transaction; a processing failure rolls that transaction back, then stores a readable reason and audited failed status. Text-layer pages with no OCR confidence are not treated as low-confidence; OCR confidence below `LOW_OCR_CONFIDENCE` forces review.

## D10 — Synthetic date bounds and deterministic validation clock

Generated FY 2026-27 dates end no later than 30 Nov 2026; generated FY 2025-26 dates end 21 Sep 2025 so inherited soft-duplicate dates cannot pair 12% or 28% rates with a post-change date. Planted `date_outside_fy` examples remain outside their selected FY. To keep intra-state sample tax heads equal, each generated line tax is rounded to the nearest even paise (ties upward), then divided equally between CGST and SGST. `VALIDATION_TODAY` optionally fixes the validation engine's context date; unset, it uses the system date. Date-rule tests always supply fixed context dates.

## D11 — Line-tax provenance and derivation

Line items store `tax_source` as `printed` only when line-level tax heads are found in source text; otherwise they are `derived`. For derived taxes, compute taxable value × printed rate; round to paise with `ROUND_HALF_UP`. Intra-state CGST and SGST are each half of the unrounded tax, independently rounded to paise with `ROUND_HALF_UP`; inter-state tax is stored as IGST. The independent half rounding can differ by one paise from the unrounded combined amount. `TAX_SUM` compares printed line heads by head; if any line is derived, it compares total line GST to invoice GST with `LINE_AMOUNT_TOLERANCE × line count`, and labels that comparison as derived.

## T22 — Integration test tiers and OCR repair gating

The sample-set integration suite (`tests/integration/test_sample_set.py`) separates evaluation into two tiers:
1. **Strict `text_pdf` tier**: Selectable-text PDFs must achieve 100% expected rule detection with specific messages and zero false-positive `ERROR` findings. Two `text_pdf` `DUPLICATE_SOFT` cases (`invoice-148.pdf` and `invoice-150.pdf`) are excluded from this strict assertion (and documented in `ACCURACY.md` as measurement limitations) because their prior originals (`invoice-096.pdf` and `invoice-098.pdf`) are `image_pdf` scans whose OCR misreads or fails on `DUPLICATE_SOFT` key fields.
2. **Scanned `image_pdf` and `photo_jpeg` tier**: Enforces safety invariants rather than 100% extraction—no pipeline crashes, no misparsed invoice marked `ready`, and readable reasons for every `failed` or `needs_review` state—while measuring rule detection rates by source type and difficulty.

GSTIN OCR repair (`repair_ocr_gstin`) is strictly checksum-gated: it only repairs a single OCR-confusable character in the first 14 characters when the printed 15th check digit validates uniquely, and every accepted repair is logged and recorded in `ocr_corrected_fields`.
