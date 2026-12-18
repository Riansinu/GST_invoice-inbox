# Demo Video Script (5–8 minutes)

**Goal**: Demonstrate end-to-end GST purchase-invoice ingestion, validation, human review, audit logging, and compliant exports for a CA firm.

## 1. Setup & System Health (0:00 – 0:45)
- Start the app (`.\scripts\run.ps1` or `docker compose up`) and open `http://127.0.0.1:8000`.
- Log in as `admin` (from `scripts/seed.py` output).
- Open **System status** (`/admin/system`) and `/health` to show the active background worker, queue depth, and detected Tesseract OCR version.

## 2. Client Workspace & Bulk Upload (0:45 – 1:45)
- Navigate to **Clients** (`/clients`) and select a seeded client workspace.
- Show the client **Upload** page: select a Financial Year and upload a mix of clean text PDFs, a scanned invoice, and an invoice with a planted error (e.g., bad GSTIN checksum or tax-split mismatch).
- Note that uploads are validated by magic bytes, hashed (SHA-256), and queued asynchronously.

## 3. Dashboard & Inbox Filtering (1:45 – 2:45)
- Open the client **Dashboard** (`/clients/<id>/dashboard`) to show document counts by status (`queued`, `processing`, `needs_review`, `ready`, `failed`, `approved`, `rejected`, `exported`), top rule codes, and recent failures with one-click retry.
- Click into the **Inbox** (`/clients/<id>/inbox`) and filter by `needs_review` or a specific rule code; point out the 5-second HTMX auto-refresh.

## 4. Side-by-Side Invoice Review & Revalidation (2:45 – 4:45)
- Open a `needs_review` invoice in the **Review** screen (`/clients/<id>/documents/<doc_id>/review`).
- Point out the sticky original PDF/image viewer on the left and validation findings on the right (plain-English messages with actual vs. expected values and "Go to field" links).
- Edit a misread field or line item, click **Save and revalidate**, and show the rule clearing.
- Demonstrate **Mark as reviewed** on a warning, then **Approve** (or **Reject** with a required reason on another invoice).

## 5. Audit Log & Exports (4:45 – 6:00)
- Open the client **Audit log** (`/clients/<id>/audit`) to show every field edit, status transition, and approval/rejection recorded in the same transaction.
- Open the **Monthly purchase register** (`/clients/<id>/register?month=YYYY-MM`) to show supplier subtotals and grand totals, then download the CSV and Tally XML exports (noting `app/exports/tally.xsd` validation).
