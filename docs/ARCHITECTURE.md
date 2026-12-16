# Architecture

## Flow
```
Upload / watched folder -> file checks (magic bytes, size, sha256)
 -> documents row (queued) -> worker thread polls DB queue
 -> PDF has text layer? pdfplumber : (preprocess image -> Tesseract)
 -> extractor (regex parser; optional LLM) -> Pydantic strict schema
 -> validation engine -> status ready | needs_review | failed
 -> review UI (edits audit-logged, re-validate) -> approve | reject (reason required)
 -> exports: CSV, Tally XML, monthly register
```
Job queue: a `jobs`-style status on `documents` plus one background worker thread. No Celery/Redis. Worker must survive restarts (re-queue `processing` rows older than a timeout on startup).

Run the app factory with Uvicorn: `python -m uvicorn app.main:create_app --factory`. Importing `app.main` does not instantiate an application or load settings.

HTMX is pinned at htmx.org 2.0.11 and served from `app/web/static/htmx.min.js`; pages do not load JavaScript from a CDN. `SESSION_TTL_SECONDS` controls signed-cookie expiry and `COOKIE_SECURE` enables the cookie's Secure flag for HTTPS deployments.

## Data model (SQLAlchemy)
- `users(id, username, password_hash, role, is_active)`
- `clients(id, code, name, gstin, state_code)`
- `user_clients(user_id, client_id)`: membership = isolation boundary
- `financial_years(id, client_id, label '2026-27', start_date, end_date)`
- `documents(id, client_id, fy_id, original_name, stored_path, sha256, mime, size, status, error, ocr_text, extraction_method, confidence, uploaded_by, created_at)`
- `invoices(id, document_id, client_id, fy_id, supplier_name, supplier_gstin, buyer_gstin, invoice_no, invoice_no_norm, invoice_date, place_of_supply_code, reverse_charge, taxable_total, cgst, sgst, igst, cess, round_off, grand_total, status, approved_by, approved_at)`
- `line_items(id, invoice_id, position, description, hsn, qty, unit, rate, discount, taxable_value, tax_rate, cgst, sgst, igst, cess)`
- `validation_results(id, invoice_id, rule_code, severity 'error|warning|info', field, message, expected, actual, resolved, resolved_by)`
- `audit_log(id, ts, user_id, client_id, entity, entity_id, action, field, old_value, new_value)`

Indexes: `(client_id, fy_id, supplier_gstin, invoice_no_norm)` for duplicates; `documents.sha256`; `(client_id, status)`.

Invoice statuses include `queued`, `processing`, `failed`, `needs_review`, `ready`, `approved`, `rejected`, and `exported`. Allowed transitions: `queued -> processing`; `processing -> failed | needs_review | ready`; `failed -> queued`; `needs_review -> needs_review | ready | approved | rejected`; `ready -> needs_review | approved | rejected`; `approved -> needs_review | exported`; `rejected -> needs_review`; `exported -> needs_review` only when an edit reopens it. Reject requires a reason and is audit-logged in the same transaction. Rejected invoices are excluded from exports and the monthly register. Dashboard counts include rejected.

## Isolation
`app/clients/scoped.py` exposes `ScopedSession(user)`, whose methods always filter by the user's client memberships. Routes depend on it via FastAPI dependency. Test: user A requesting client B's invoice, document file, export or audit log gets 404.

## Extraction
- `schema.py`: Pydantic v2 model `ExtractedInvoice` (strict, Decimal money, date parsing, GSTIN uppercase). Reject unknown fields.
- `parser_regex.py`: label-driven patterns for the generator's templates plus common Indian invoice layouts (Invoice No, Date, GSTIN, HSN table, CGST/SGST/IGST, Total).
- `llm.py`: provider interface `extract(text) -> ExtractedInvoice`; providers `ollama`, `anthropic`; prompt demands JSON only; on invalid JSON retry up to 2 times with the validation error; on failure fall back to regex result. Selected by `EXTRACTOR=regex|llm|auto`. Default `regex`.
- Record per-field confidence where available; low OCR confidence pushes status to `needs_review`.

## Config (env, `.env.example`)
`APP_ENV`, `SECRET_KEY`, `DATABASE_URL`, `DATA_DIR`, `MAX_UPLOAD_MB`, `SESSION_TTL_SECONDS`, `COOKIE_SECURE`, `EXTRACTOR`, `LLM_PROVIDER`, `OLLAMA_URL`, `OLLAMA_MODEL`, `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL`, `OCR_LANG`, `TESSERACT_CMD`, `WATCH_DIR`, `GST_SLABS`, `AMOUNT_TOLERANCE`, Tally ledger names (`TALLY_PURCHASE_LEDGER`, `TALLY_CGST_LEDGER`, `TALLY_SGST_LEDGER`, `TALLY_IGST_LEDGER`, `TALLY_ROUNDOFF_LEDGER`).
Secret values in `.env.example` are empty assignments with comments explaining their purpose. Outside development mode, startup must refuse an empty `SECRET_KEY`. Docker generates a strong key on first run, stores it in the persistent `DATA_DIR` volume, and reuses it on later runs.

Validation decisions: POS is supplier state when present; otherwise derive it from buyer GSTIN state. If neither is available, emit `MISSING_FIELD` for `place_of_supply`. Expected supply is intra-state when supplier state equals POS and inter-state otherwise. A mixed IGST plus CGST/SGST split emits only `TAX_SPLIT_MIXED`. `STATE_POS_MISMATCH` is emitted only when buyer GSTIN state differs from POS and names both states. Any concurrent tax split message must describe its separate cause. Tax slab checks use each line's (CGST + SGST + IGST) / taxable value, excluding cess; zero-taxable lines produce an info result. Without line items, check the invoice rate only when taxable total is positive. Tolerance is 0.05 percentage points.

## Observability
Structured JSON logs (request id, user, client, document id). `/health` returns db, worker, tesseract status. Status page shows queue depth, last 20 errors, extractor config.

## Tally XML
Envelope: `ENVELOPE > HEADER (TALLYREQUEST=Import Data) > BODY > IMPORTDATA > REQUESTDESC (REPORTNAME=Vouchers) + REQUESTDATA > TALLYMESSAGE > VOUCHER (VCHTYPE="Purchase", ACTION="Create")`. Ledger entries: party ledger (credit), purchase ledger (debit), tax ledgers (debit). Debits must equal credits. Dates `YYYYMMDD`. Tally publishes no official XSD: write our own `tally.xsd` for this structure, validate with `lxml`, and say so honestly in the README. Escape XML properly.

## Monthly register
Per client, per month: rows per invoice plus subtotals by supplier GSTIN and tax head; grand totals must equal the sum of approved invoices (test this). Exclude rejected invoices.
