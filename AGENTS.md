# AGENTS.md: GST Invoice Inbox

Codex reads this file first, every session. Keep it open as the source of truth for conventions.

## What this project is
A multi-client GST purchase-invoice inbox for CA firms. Staff upload PDFs/scans/photos; the app extracts fields, validates them against GST rules, routes doubtful invoices to a human review queue, and exports approved invoices to CSV, Tally XML and a monthly purchase register.

Read before coding: `docs/SPEC.md` (what), `docs/ARCHITECTURE.md` (how), `docs/VALIDATION_RULES.md` (the rules), `docs/TASKS.md` (progress checklist).

## Stack (do not change without asking)
- Python 3.11+, FastAPI, Jinja2 templates + HTMX (no JS build step)
- SQLite via SQLAlchemy 2.x + Alembic migrations
- PDF text: pdfplumber (fallback PyMuPDF). OCR: Tesseract via pytesseract, OpenCV/Pillow preprocessing
- Extraction: deterministic regex/layout parser first; optional LLM (Ollama or Anthropic API) selected by env var; Pydantic v2 strict schema
- Tests: pytest. Lint/format: ruff. Packaging: Docker Compose (Tesseract baked into image) plus a plain venv path
- Money: `decimal.Decimal` ONLY. Never `float` for any amount, rate or total. Store money as integer paise or fixed-precision Decimal strings.

## Repository layout
```
app/
  main.py            FastAPI app factory, routers
  config.py          Settings from env (pydantic-settings)
  db/                models.py, session.py, migrations/
  auth/              login, password hashing (argon2), sessions, CSRF
  clients/           client-scoped query helpers (isolation boundary)
  ingest/            upload checks, watched folder, job queue, worker
  extraction/        pdf_text.py, ocr.py, parser_regex.py, llm.py, schema.py
  validation/        one module per rule + engine.py + gstin.py + states.py
  review/            routes + templates for review queue
  exports/           csv_export.py, tally_xml.py, tally.xsd, register.py
  audit/             audit log writer
  web/               templates/, static/
generator/           synthetic invoice generator + ground_truth.json
tests/               mirrors app/ layout
scripts/             seed.py, accuracy_report.py, build_release.py
docs/                SPEC, ARCHITECTURE, VALIDATION_RULES, TASKS, README pieces
```

## Hard rules
1. No secrets in code. All config via env; ship `.env.example` only.
2. Every DB query for client data goes through `app/clients/scoped.py`. Never query invoices/documents by id alone. A user without membership gets 404 (not 403).
3. Every field edit, approval, status change, login and export writes an `audit_log` row in the SAME transaction as the change.
4. Uploads: check magic bytes (not just extension), allowed types PDF/JPEG/PNG/TIFF, max size from config, store under a generated filename, compute sha256.
5. Files are served only through an authenticated route that checks client membership.
6. Validation rules are pure functions: `(invoice, context) -> list[RuleResult]` with a stable `rule_code`, severity, field, and a SPECIFIC human message (include actual and expected values).
7. Nothing auto-approves. Clean invoices become `ready`; a human approves.
8. A failed extraction never loses the file: status `failed`, visible reason, retry button.
9. No placeholder text, TODOs left in shipped code, dead code, or unexplained generated code. If you cannot explain a block, delete or simplify it.
10. UI wording: plain, precise, consistent. Messages like "CGST (₹90.00) and SGST (₹102.50) differ by ₹12.50", never "Error 4".
11. Add or update tests with every change. Do not mark a task done while tests fail.
12. Do not use real client data. Only synthetic data with valid-format fake GSTINs.

## Working method
- Work on ONE task from `docs/TASKS.md` at a time. Before coding, state a short plan. After coding, run `python -m ruff check .` and `python -m pytest -q`, then tick the task and note decisions in `docs/DECISIONS.md`.
- On Windows PowerShell, use `scripts/install.ps1`, `scripts/run.ps1`, and `scripts/test.ps1` because `make` may not be installed. Keep the Makefile for Linux/macOS and Docker workflows.
- Use `pathlib.Path` for filesystem paths and path operations; do not hard-code POSIX paths.
- Prefer small commits with clear messages. Do not refactor unrelated code.
- If the spec is ambiguous, choose the simplest option consistent with this file, record it in `docs/DECISIONS.md`, and continue. Ask only when a choice is expensive to reverse.
- Keep functions small, typed, and documented where the "why" is non-obvious (especially GST rules).

## Definition of done (every task)
- Code + tests written, `pytest -q` and `ruff check .` pass
- Clean-environment check: tests pass with no `.env` file and no `APP_ENV` or `SECRET_KEY` environment variables set.
- Works from a clean checkout following README commands
- Error and empty states handled visibly in the UI
- TASKS.md ticked, DECISIONS.md updated if a choice was made
