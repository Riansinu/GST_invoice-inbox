# GST Invoice Inbox

> **Demo Video:** [Watch the walkthrough on Google Drive](https://drive.google.com/file/d/1SS8Pe6NAPJdnB3S15h-BX67lXBsN8lhq/view?usp=sharing)

A multi-client GST purchase-invoice inbox for CA firms. Accounts staff upload PDFs, scans, and photos; the app extracts invoice fields, validates them against GST arithmetic and compliance rules, routes doubtful invoices to a human review queue, and exports approved invoices to CSV, Tally-compatible XML, and a monthly purchase register.

## Features

- **Multi-client workspaces & isolation**: Staff only access clients they are assigned to; unauthorized client requests return `404`.
- **Single, bulk, and watched-folder ingestion**: Upload PDF, JPEG, PNG, or TIFF files (validated by magic bytes, size limit, and SHA-256) or drop them into `watch/<client-code>/`.
- **Deterministic extraction + OCR**: Uses `pdfplumber` / PyMuPDF for selectable-text PDFs and Tesseract OCR (with OpenCV/Pillow preprocessing) for image-only PDFs and photos.
- **GST validation engine**: Checks GSTIN format and checksum, state code vs. place of supply, CGST+SGST vs. IGST tax splits, configurable GST rate slabs, line/tax/grand totals (`decimal.Decimal` only), date bounds, and exact/invoice-number/soft duplicates.
- **Human review queue & audit log**: Side-by-side document viewer, editable fields and line items, rule explanations with field jump links, mandatory override/rejection reasons, and immutable audit logging in the same database transaction.
- **Exports**: CSV export, monthly purchase register (with supplier subtotals and CSV download), and Tally-compatible XML vouchers validated against `app/exports/tally.xsd`.
- **Observability**: JSON logs, `/health` endpoint (DB, worker, Tesseract), and `/admin/system` status page.

## Requirements

- Python 3.11+
- [Tesseract OCR](https://github.com/tesseract-ocr/tesseract) (`tesseract` on `PATH`, or set `TESSERACT_CMD`, e.g. `C:\Program Files\Tesseract-OCR\tesseract.exe` on Windows)
- Optional: Docker & Docker Compose (Tesseract is baked into the container image)

## Installation

### Windows (PowerShell)

```powershell
.\scripts\install.ps1
```

This creates `.venv`, installs the package with `[dev]` dependencies, copies `.env.example` to `.env` if missing, and generates a random `SECRET_KEY`.

### Linux / macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
make install
cp .env.example .env
```

Set `APP_ENV=dev` for local development, or generate a strong `SECRET_KEY` if running outside `dev` mode.

### Docker Compose

```bash
docker compose up --build -d
```

The container runs Alembic migrations, optionally seeds sample data when `SEED_SAMPLE_DATA=true`, persists the SQLite database and generated `SECRET_KEY` in the `data` volume (`/data`), and serves on `http://localhost:8000`.

## Configuration

All settings are loaded from environment variables (see `.env.example` for defaults and comments):

| Variable | Default | Purpose |
|---|---|---|
| `APP_ENV` | `dev` | Runtime mode (`dev` allows empty `SECRET_KEY`; other modes require it) |
| `SECRET_KEY` | *(empty)* | Cookie/session signing key (required outside `dev`) |
| `DATABASE_URL` | `sqlite:///./gst_inbox.db` | SQLAlchemy database URL |
| `DATA_DIR` | `./data` | Storage root for uploaded documents |
| `MAX_UPLOAD_MB` | `20` | Maximum upload file size in MB |
| `SESSION_TTL_SECONDS` | `28800` | Signed session cookie lifetime (seconds) |
| `COOKIE_SECURE` | `false` | Set `true` when serving over HTTPS |
| `OCR_LANG` | `eng` | Tesseract language code |
| `TESSERACT_CMD` | *(empty)* | Explicit path to `tesseract` binary if not on `PATH` |
| `WATCH_DIR` | `./watch` | Root folder for watched client drop folders (`watch/<client-code>/`) |
| `GST_SLABS` | `0,0.25,3,5,12,18,28,40` | Comma-separated valid GST rate slabs (%) |
| `AMOUNT_TOLERANCE` | `1.00` | Invoice-level arithmetic tolerance (₹) |
| `LINE_AMOUNT_TOLERANCE` | `0.05` | Line-item arithmetic tolerance (₹) |
| `TAX_RATE_TOLERANCE` | `0.05` | Tax-rate slab tolerance (percentage points) |
| `LOW_OCR_CONFIDENCE` | `50` | Mean OCR word confidence below this forces `needs_review` |
| `EXTRACTOR` | `regex` | Extraction mode (`regex`; `llm`/`auto` reserved for optional LLM) |
| `TALLY_PURCHASE_LEDGER` | `Purchase` | Tally purchase ledger name (plus `TALLY_CGST_LEDGER`, `TALLY_SGST_LEDGER`, `TALLY_IGST_LEDGER`, `TALLY_ROUNDOFF_LEDGER`) |

## Usage

### 1. Run migrations and seed sample data (optional)

```powershell
# Windows PowerShell
.\scripts\seed.ps1

# Linux / macOS
make seed
```

`scripts/seed.py` creates demo `admin` and `staff` users (printing their generated one-time passwords to stdout), sample clients, and queues synthetic invoices from `sample_data/`.

### 2. Start the server

```powershell
# Windows PowerShell
.\scripts\run.ps1

# Linux / macOS
make run
```

Or directly via Uvicorn:

```bash
python -m uvicorn app.main:create_app --factory
```

Open `http://127.0.0.1:8000` in your browser.

### 3. Review & Export Workflow

1. **Log in** and select a client workspace under **Clients**.
2. **Upload** single or bulk invoices (PDF/JPEG/PNG/TIFF), or drop files into `watch/<client-code>/`.
3. **Monitor** progress in the client **Inbox** (auto-refreshes every 5 seconds) or **Dashboard**.
4. **Review** flagged (`needs_review`) or `ready` invoices side-by-side against the original file, edit any fields or line items, **Save and revalidate**, and **Approve** (with an override reason if errors remain) or **Reject** (with a required reason).
5. **Export** approved invoices from the client **Dashboard** or **Inbox** using the **Exports** panel (choose the export month and click **CSV export**, **Tally XML export**, or **Monthly purchase register** — exports include approved invoices only).

> **Note on Tally XML validation**: Tally does not publish an official XSD schema. This project validates generated Tally XML vouchers against a custom `app/exports/tally.xsd` using `lxml` to enforce the `ENVELOPE > HEADER > BODY > IMPORTDATA > REQUESTDATA > TALLYMESSAGE > VOUCHER` structure and balanced debit/credit ledger entries.

### 4. Run tests and linter

```powershell
# Windows PowerShell
python -m ruff check .
.\scripts\test.ps1

# Linux / macOS
make lint
make test
```

To run the full 150-invoice slow integration test:

```powershell
$env:GST_RUN_SLOW = "1"
python -m pytest tests/integration/test_sample_set.py -q
```

### 5. Build a release archive

```bash
python -m scripts.build_release
```

Writes `dist/gst-invoice-inbox-0.1.0.zip` excluding `.git`, `.venv`, `.env`, local databases, and runtime data.

## Troubleshooting

- **Tesseract not found**: Install Tesseract OCR and either add it to `PATH` or set `TESSERACT_CMD` in `.env`. Check `/health` or `/admin/system` to confirm Tesseract detection.
- **Startup fails with `SECRET_KEY` error**: Outside `APP_ENV=dev`, `SECRET_KEY` must be non-empty. Run `scripts/install.ps1` or set a strong random `SECRET_KEY` in `.env`.
- **Invoices stay `queued`**: Check `/admin/system` to verify the background worker is running.
- **Upload rejected**: Only PDF, JPEG, PNG, and TIFF files up to `MAX_UPLOAD_MB` are accepted, checked by file magic bytes.

## Uninstall

1. Stop the server (`Ctrl+C` or `docker compose down -v` to also remove the Docker `data` volume).
2. Remove the local virtual environment, database, runtime data, and watched files:
   ```powershell
   Remove-Item -Recurse -Force .venv, data, dist, watch, gst_inbox.db, .env -ErrorAction SilentlyContinue
   ```
3. Delete the cloned/extracted project directory.
