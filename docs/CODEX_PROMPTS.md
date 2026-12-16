# Codex prompts: run in order

How to use:
1. Create an empty git repo, copy `AGENTS.md` to the root and the `docs/` folder in.
2. Paste ONE prompt at a time into Codex. Wait for it to finish, then run `pytest -q` yourself and read the diff before moving on. You are accountable for every line.
3. If a run goes off track, start a fresh session and paste the "Resume prompt" at the bottom.

Each prompt ends with the same closing rule, repeated here so you can append it if you shorten a prompt:
> Run `ruff check .` and `pytest -q`. Tick the task in docs/TASKS.md, log decisions in docs/DECISIONS.md, and give me a summary of files changed and anything you were unsure about. Do not start the next task.

---

## Prompt 0: Orientation (no code)
```
Read AGENTS.md, docs/SPEC.md, docs/ARCHITECTURE.md, docs/VALIDATION_RULES.md and docs/TASKS.md fully.
Do not write code yet. Reply with: (1) a 10-line summary of the product, (2) the 5 riskiest parts of the build and how you will handle each, (3) any contradictions or gaps you found in the docs, (4) the exact commands you will use to test and lint. Wait for my go-ahead.
```

## Prompt 1: T1 Scaffold
```
Do task T1 from docs/TASKS.md. Create the repository layout from AGENTS.md with empty packages containing only __init__.py, pyproject.toml (dependencies pinned with compatible ranges: fastapi, uvicorn, jinja2, python-multipart, sqlalchemy>=2, alembic, pydantic>=2, pydantic-settings, argon2-cffi, itsdangerous, pdfplumber, pymupdf, pytesseract, opencv-python-headless, pillow, reportlab, lxml, watchdog, httpx, pytest, pytest-cov, ruff), app/config.py using pydantic-settings, JSON structured logging with a request-id middleware, a `/health` route returning {"status":"ok"}, `.env.example` with every variable in ARCHITECTURE.md and a comment on each; represent secrets as empty assignments and refuse startup outside dev mode if `SECRET_KEY` is empty. Add a Makefile (install, run, test, lint, seed), and one passing smoke test for /health. Expose `create_app` without a module-level app instance; run with `python -m uvicorn app.main:create_app --factory`. No business logic yet.
Closing rule: ruff, pytest, tick task, log decisions, summarize, stop.
```

## Prompt 2: T2 Data model
```
Do task T2. Implement all SQLAlchemy 2.x models exactly per docs/ARCHITECTURE.md (typed Mapped[] style), including indexes and constraints. Money columns use Numeric(14,2) with Decimal in Python (verify SQLite round-trips Decimals without float conversion, and add a test proving 0.10 + 0.20 stays exact). Add Alembic with an initial migration generated and then reviewed by you for correctness. Add a session factory and a test fixture providing a fresh in-memory DB per test.
Tests: create each model, enforce unique constraints (user username, client code, financial year per client), cascade behavior, and Decimal exactness.
Closing rule.
```

## Prompt 3: T3 Auth
```
Do task T3. Implement login/logout with argon2 password hashing, signed cookie sessions (itsdangerous, HttpOnly, SameSite=Lax), CSRF tokens on every state-changing form/HTMX request, roles admin/staff, and a `current_user` dependency. Add a `scripts/create_user.py` CLI. Add a base Jinja layout with nav, flash messages and a clean login page. Failed login shows a generic message; log every login success/failure to audit_log (write the audit helper in app/audit/ now, same-transaction semantics).
Tests: login success/failure, CSRF rejection, protected route redirects to login, passwords never stored in plain text, audit rows written.
Closing rule.
```

## Prompt 4: T4 Synthetic generator (critical, take your time)
```
Do task T4. Build generator/ producing 150 synthetic GST purchase invoices into `sample_data/`:
- Fake but format-valid GSTINs with CORRECT checksums (implement a shared `gstin.compute_check_char` in app/validation/gstin.py first, with unit tests) across at least 8 states; 3 sample clients with their own GSTINs and financial year 2026-27 (also a few in 2025-26).
- 3 or more visually different invoice templates with reportlab (different layouts, label wording like "Inv No."/"Invoice #", HSN tables, 1 to 12 line items, discounts, CGST/SGST or IGST, round-off). Mix of 5%, 12%, 18%, 28% slabs.
- Outputs: text PDFs (about 60%), image-only PDFs, and photographed-style JPEGs (about 40%) with rotation, blur, noise, uneven lighting, perspective warp, JPEG compression. Severity levels from clean to hard.
- Planted errors (about 25% of invoices, at least 5 of each kind): bad GSTIN checksum, tax split mismatch (IGST used intra-state and the reverse), wrong grand total, wrong line math, unknown state code, date outside FY, exact duplicate file, same invoice number re-issued as a different file, soft duplicate.
- `ground_truth.json`: for every file, the true field values AND the list of planted errors with the expected rule_code. Deterministic with a fixed seed.
- Exact dataset: 150 invoices total, 130 in FY 2026-27 and 20 in FY 2025-26 across 3 clients; 110 clean and 40 with planted errors: bad checksum 5, tax split mismatch 6 (3 IGST-used-intra, 3 CGST/SGST-used-inter), wrong grand total 5, wrong line math 4, unknown state code 4, date outside FY 4, exact duplicate file 4, same invoice number re-issued as a different file 4, soft duplicate 4. Duplicate counts include only the copy; each original remains clean.
- Rates: FY 2026-27 uses 0, 5, 18, 40 (rarely 3 or 0.25); 12 and 28 appear only in FY 2025-26 dated before 22 Sep 2025. Default `GST_SLABS` still includes all listed rates.
- Source mix: approximately 60% text PDF, 15% image-only PDF, 25% photo-style JPEG. First 40 invoices in fixed seeded order are dev; remaining 110 are held out. Record each invoice's split in `ground_truth.json`.
- CLI: `python -m generator --seed 42 --out sample_data`.
Tests: determinism, ground truth completeness, every clean invoice's own arithmetic is correct, every planted error is actually present in the data.
Closing rule.
```

## Prompt 5: T5 Thin slice
```
Do task T5. Build the thinnest end-to-end slice: an authenticated page to pick a client and upload one PDF; save it with the upload checks from AGENTS.md rule 4 (magic bytes, size limit, sha256, generated filename); extract the text layer with pdfplumber; show the raw text and the file on a result page. Include the client-scoped helper in app/clients/scoped.py and use it, because later tasks depend on it. Add clear error pages for bad type, too large, and corrupt PDF.
Tests: valid PDF accepted; .exe renamed to .pdf rejected by magic bytes; oversize rejected; user without membership gets 404.
Closing rule.
```

## Prompt 6: T6 GSTIN and states
```
Do task T6. Finish app/validation/gstin.py (format check, checksum, expected check char, state extraction, PAN extraction) and app/validation/states.py (full state/UT table with codes; verify carefully against the official GST state code list and note your source in DECISIONS.md). Table-driven tests: at least 15 known-valid GSTINs (include the ones the generator made), format failures for each position, checksum failures with a single-character change, lowercase input, whitespace, and None.
Closing rule.
```

## Prompt 7: T7 Schema + regex parser
```
Do task T7. Implement app/extraction/schema.py (Pydantic v2 strict `ExtractedInvoice` and `ExtractedLine`, Decimal money, tolerant date parsing for dd/mm/yyyy, dd-Mon-yyyy etc., GSTIN normalization, forbids extra fields) and app/extraction/parser_regex.py that parses text from the generator's templates. Return the schema plus per-field "found/not found" flags. Handle the Indian number format (1,23,456.78), "Rs."/"₹" prefixes and label variants. Do not tune against the whole set yet; build a small dev split (first 40 invoices) and hold out the rest for honest accuracy later.
Tests: per-template parsing, number/date format edge cases, missing fields yield None rather than guesses.
Closing rule.
```

## Prompt 8: T8 OCR
```
Do task T8. Implement app/extraction/ocr.py: decide text-layer vs scan per PDF page (text length threshold), rasterize with PyMuPDF at 300 DPI, preprocess with OpenCV (grayscale, deskew, denoise, adaptive threshold, optional perspective correction), run Tesseract with `--psm 6` and fall back to `--psm 4`, and return text plus mean word confidence. Images (JPEG/PNG/TIFF) go through the same path. Check at startup that tesseract is installed and expose the result for /health. Log timing per page.
Tests: clean image gives expected key tokens; rotated image still parsed; missing tesseract gives a clear error message, not a stack trace.
Closing rule.
```

## Prompt 9: T9 LLM extractor
```
Do task T9. Implement app/extraction/llm.py with a provider interface and two providers (Ollama via HTTP, Anthropic via httpx or the official SDK). Prompt asks for JSON only matching the ExtractedInvoice schema (include the JSON schema in the prompt). Validate with Pydantic; on failure retry up to 2 times feeding back the validation error; then fall back to the regex result. Selected by EXTRACTOR=regex|llm|auto (auto = regex first, LLM only for missing or low-confidence fields). Never send data anywhere unless the env explicitly enables a cloud provider; log which provider handled each document. Mock the HTTP layer in tests; no network in tests.
Tests: valid JSON, invalid JSON then recovery, persistent failure then fallback, provider timeout, and no cloud call when disabled.
Closing rule.
```

## Prompt 10: T10 Validation engine (the heart of the project)
```
Do task T10. Implement every rule in docs/VALIDATION_RULES.md as a pure function in app/validation/rules/, plus engine.py that runs them all, returns RuleResult objects (code, severity, field, message, expected, actual) and persists them to validation_results (replacing unresolved results on re-run). Messages must be specific with real numbers, for example "CGST (₹90.00) and SGST (₹102.50) differ by ₹12.50; for an intra-state supply they should be equal". Use Decimal only; tolerances from config. Slabs from config (GST_SLABS).
Tests: for EACH rule one passing case, one failing case, and one boundary case (exactly at tolerance). Also test the engine on an invoice that fails several rules at once.
Closing rule.
```

## Prompt 11: T11 Duplicates
```
Do task T11. Implement DUPLICATE_HASH, DUPLICATE_INVOICE and DUPLICATE_SOFT inside the validation engine using indexed queries scoped to the client (and FY for the invoice-number check). Normalize invoice numbers per VALIDATION_RULES.md. A duplicate finding must name the earlier invoice (id, supplier, number, date, upload date) and link to it. Make sure the first-seen invoice is not flagged as a duplicate of the later one, and that re-running validation is idempotent.
Tests: all three kinds, cross-client isolation (same invoice in a different client is NOT a duplicate), re-run stability, differing invoice-number formatting like "INV/001" vs "inv-001". For exact-file, re-issued-invoice, and soft duplicates, only the later duplicate copy receives the planted error; its original remains clean.
Closing rule.
```

## Prompt 12: T12 Worker
```
Do task T12. Implement the pipeline orchestrator and background worker: poll documents with status queued, claim atomically, set processing, run text-or-OCR, extract, persist invoice and line items, run validation, set status ready or needs_review (or failed with a readable reason). Retry endpoint requeues a failed document. On startup, requeue stuck `processing` rows. Every status change is audit-logged. One worker thread, graceful shutdown, structured logs with document id. Uploads (T5) now only enqueue.
Tests: happy path, extraction exception becomes failed with reason and retry succeeds, stuck row recovery, status transitions follow the allowed graph only, including reject and reopen transitions.
Closing rule.
```

## Prompt 13: T13 Inbox, bulk upload, watched folder
```
Do task T13. Build the client inbox page: sortable/filterable table (status, supplier, date range, rule code), pagination, HTMX live status refresh while documents are processing, multi-file drag-and-drop upload with per-file result (accepted/rejected with reason). Add a watchdog-based watched folder at WATCH_DIR/<client-code>/ that ingests new files only once they are fully written (size stable for 2 seconds), moves processed files to a `processed/` subfolder, and ignores unknown client folders with a log warning. Empty states: no documents, no matches for filter.
Tests: bulk upload with mixed valid/invalid files, partially-written file ignored until stable, unknown folder ignored, filters correct.
Closing rule.
```

## Prompt 14: T14 Review screen
```
Do task T14. Build the review screen: left pane shows the original (PDF via embedded viewer, images via <img>, served only by the authenticated scoped route); right pane shows editable header fields, an editable line-items table (add/remove rows), and failed rules grouped by severity with the message, the field it relates to (clicking highlights the field), and a "mark as reviewed" option for warnings. Saving writes the audit_log (one row per changed field with old/new, same transaction), re-runs validation and refreshes the rule panel. Approve is blocked while any unresolved error exists unless the user explicitly overrides with a mandatory reason (audited). Next/previous within the filtered queue. Keyboard friendly.
Reject requires a non-empty reason, sets status to `rejected`, and writes an audit row in the same transaction. Rejected invoices can be reopened to `needs_review`. Tests: edit creates audit rows, re-validation after edit clears a fixed error, approve blocked with errors, override requires reason, reject requires reason and is audited, rejected invoice reopens, editing an approved invoice reopens it, cross-client access returns 404.
Closing rule.
```

## Prompt 15: T15 to T17 Exports (do as three separate runs)
```
Do task T15 (CSV export). Export approved invoices for a client and FY or month: one row per invoice with all header fields, plus an optional line-item CSV. Exclude rejected invoices. UTF-8 with BOM for Excel, ISO dates, plain decimals (no thousands separators). Marks exported invoices as `exported` with audit log. Include a re-export option that does not duplicate status changes.
Tests: columns, escaping of commas and quotes, only approved invoices included, sums match.
Closing rule.
```
```
Do task T16 (Tally XML). Implement app/exports/tally_xml.py per docs/ARCHITECTURE.md using lxml, ledger names from config. Voucher: purchase, date YYYYMMDD, voucher number = invoice number, narration includes the document reference. Party ledger credit = grand total; purchase ledger debit = taxable total; CGST/SGST/IGST/round-off ledgers as needed. Assert debits equal credits before writing; refuse and explain if not. Write app/exports/tally.xsd for OUR documented structure and validate every export against it. State in the README that Tally has no official public XSD.
Tests: XSD validation passes, balance check, special characters (&, <, ₹) escaped, IGST vs CGST/SGST variants, an invalid structure fails the XSD.
Closing rule.
```
```
Do task T17 (monthly purchase register). Implement a register for a client and month: rows per approved invoice, subtotals per supplier GSTIN, totals per tax head, grand total. Exclude rejected invoices. Export as an HTML view and CSV. Add the key test: the register's totals (taxable, CGST, SGST, IGST, cess, grand total) equal the sums computed independently from the approved invoices in the DB, with Decimal exactness. Cover empty month and multi-supplier cases and confirm rejected invoices are excluded.
Closing rule.
```

## Prompt 16: T18 Dashboard
```
Do task T18. Client dashboard: counts by status (queued, processing, needs_review, ready, failed, approved, rejected, exported), count of invoices by rule code (top 10), recent failures with retry links, month selector, and a cross-client overview for admins. Counts must respect isolation. Rejected invoices are counted and excluded from exports/register. Use plain tables and simple CSS bars (no JS chart library). Helpful empty states.
Tests: counts correct for a seeded fixture; staff only see their clients.
Closing rule.
```

## Prompt 17: T19 and T20 Security review
```
Do tasks T19 and T20 together as a security pass. (1) Audit every route and query: list in docs/SECURITY.md which routes exist, who may call them, and how client scoping is enforced. Fix any route that fetches by id without scoping. (2) Add an automated "isolation matrix" test that, for two clients and two users, calls EVERY route that takes an id (invoice, document, file, export, audit, review) as the wrong user and asserts 404 and no data leak. (3) Confirm audit coverage: login, logout, field edit, approve, override, reject, status change, export, user/membership changes. (4) Enforce upload limits at the server (request body size) as well as in code, sanitize filenames, add security headers (CSP, X-Content-Type-Options, frame-ancestors), set cookies Secure when configured, and rate-limit login attempts. (5) Check no secret appears in code or logs.
Closing rule.
```

## Prompt 18: T21 Docker and seed
```
Do task T21. Write a Dockerfile (python slim, tesseract-ocr and the English language data installed, non-root user, healthcheck on /health) and docker-compose.yml with a persistent volume for DATA_DIR and a mounted watch folder. Start Uvicorn with `python -m uvicorn app.main:create_app --factory`. On first run, the Docker entrypoint generates a strong `SECRET_KEY`, stores it in the DATA_DIR volume, and reuses it on later starts. Entry point runs migrations, seeds on first start if SEED_SAMPLE_DATA=true: 3 clients, FY, staff users with documented demo passwords generated at first run and printed once to the log, memberships (one staff user belongs to only one client for isolation demos), and ingests the 150 sample invoices through the real pipeline. The seed must be idempotent. Also provide the non-Docker path: `make install && make run` in a venv, with a clear error if tesseract is missing.
Tests: seed idempotency; a smoke test script `scripts/smoke.sh` that builds, starts, logs in and checks /health.
Closing rule.
```

## Prompt 19: T22 Integration test
```
Do task T22. Write tests/integration/test_sample_set.py: run the real pipeline over the generated sample set (use a smaller deterministic subset for CI speed plus a marked `slow` full run), then for every entry in ground_truth.json with planted errors assert that the expected rule_code appears with the expected severity and a message containing the specific values. Also assert clean invoices produce no error-severity results. Print a table of misses. If a planted error is missed, fix the product, not the test.
Closing rule.
```

## Prompt 20: T23 Accuracy report
```
Do task T23. Write scripts/accuracy_report.py comparing extracted values with ground_truth.json per field (supplier GSTIN, buyer GSTIN, invoice no., date, place of supply, taxable total, each tax head, grand total, line count, line-level HSN/qty/rate/amount), split by source type (text PDF, image-only PDF, photo) and by difficulty level, and on dev vs held-out invoices. Output ACCURACY.md with a table, the 10 worst failures with examples, and an honest commentary. Normalization rules for comparison must be documented and not generous (exact match for GSTIN and amounts).
Closing rule.
```

## Prompt 21: T24 Health and status
```
Do task T24. Improve /health (db, worker heartbeat, tesseract, extractor config; 503 if unhealthy) and add an admin-only System Status page: queue depth, processing counts, last 20 errors, worker last heartbeat, OCR and LLM config (never show keys), disk usage of DATA_DIR, app version. Log files rotate. Add a visible banner in the UI when the worker is down.
Tests: healthy and unhealthy states.
Closing rule.
```

## Prompt 22: T25 Accuracy fixes
```
Do task T25. Read ACCURACY.md. Pick the 3 worst fields by held-out accuracy. For each, diagnose from real failing examples (print the OCR text), fix the cause (preprocessing, parser patterns, or LLM fallback), re-run the report, and record before/after numbers in ACCURACY.md. Do not overfit by hard-coding values from the sample set. Do not make validation rules more lenient to inflate results.
Closing rule.
```

## Prompt 23: T26 UX pass
```
Do task T26. Review every screen against docs/SPEC.md. For each: empty state, loading state, error state, success message, and consistent wording and button labels (a glossary table in docs/UI_COPY.md: Approve, Reject, Needs review, Ready, etc.). Check keyboard navigation, focus states, contrast, and a narrow-window layout. Remove any unused CSS/JS/templates. Report what you changed screen by screen.
Closing rule.
```

## Prompt 24: T27 Docs
```
Do task T27. Write README.md for a non-developer: what it is; requirements; install with Docker (copy-paste commands, expected output, how to log in); install without Docker; configuration table for every env var; first-use walkthrough (upload, review a flagged invoice, approve, export CSV/Tally/register, import into Tally); validation rules explained in plain words; the LLM option (local Ollama vs cloud, with the privacy note); troubleshooting (tesseract missing, port in use, stuck queue, OCR poor on photos); backup and uninstall; the honest Tally XSD note; known limitations. Write CHANGELOG.md in Keep-a-Changelog format for v1.0.0. Every command in the README must be actually run by you and verified.
Closing rule.
```

## Prompt 25: T28 Release
```
Do task T28. Write scripts/build_release.py producing `dist/gst-invoice-inbox-<version>.zip` with source, README, CHANGELOG, sample_data, docker files, and no .env, caches, tests data junk or git history; version read from one place (app/__init__.py). Then unzip it in a temp directory and follow ONLY the README commands, recording the time taken and any step that failed or was unclear in docs/CLEAN_INSTALL_TEST.md. Fix README or code for every issue found and repeat until it passes cleanly.
Closing rule.
```

## Prompt 26: T29 Demo script
```
Do task T29. Write docs/DEMO_SCRIPT.md for a 5 to 8 minute video with timestamps: fresh install, login, upload a mix including a phone photo, watch processing, open a flagged invoice (bad checksum), fix and approve, show the duplicate catch, show isolation by logging in as a staff user of another client, export CSV and Tally XML, show the register totals matching, show the audit log and the status page. Include a pre-recording checklist and what to say honestly about limitations.
Closing rule.
```

---

## Review prompt (run after every 3 to 4 tasks, in a fresh session)
```
Act as a strict reviewer, not the author. Read AGENTS.md, then review the code changed since the last tag. Report only real problems with file and line: float used for money, unscoped queries, missing audit rows, rules with vague messages, untested branches, dead or unexplained code, secrets, inconsistent UI wording, README commands that would fail. Then fix each issue with a test. Do not add features.
```

## Resume prompt (when starting a fresh session)
```
Read AGENTS.md and docs/TASKS.md. Run `git log --oneline -15`, `ruff check .` and `pytest -q` and tell me the current state: which tasks are done, what fails, and what the next unticked task is. Do not change anything yet.
```

## Final pre-submission prompt
```
Verify every item in the "Acceptance" section of docs/SPEC.md with evidence: run the clean install test, run the integration test, run the export tests, run the isolation matrix, grep for TODO/FIXME/placeholder text, and list any acceptance item that is not fully met. Do not claim anything you did not run.
```
