# Product spec

## Users and problem
Accounts staff at CA firms receive hundreds of purchase invoices per client per month as PDFs, scans and phone photos, and retype GSTIN, invoice number, taxable value and tax splits. Mistakes surface only at return filing. This product extracts, checks arithmetic and GST rules, and asks a human only about doubtful invoices.

## In scope
- Multi-client workspace: clients, financial years, an invoice inbox per client
- Upload single/bulk PDFs and images, plus a watched folder (`watch/<client-code>/`)
- Extraction: text PDFs parsed directly; scans through Tesseract OCR; fields structured by regex parser and/or LLM into a strict schema
- Validation: GSTIN format + checksum, state code vs place of supply, CGST+SGST vs IGST logic, line totals, rounding, duplicate detection
- Review queue: document beside extracted fields; every failed rule explained; fields editable; re-validate on save
- Exports of approved invoices: CSV, Tally-compatible XML voucher import, monthly purchase register
- Audit log (who changed which field), per-staff login, processing status dashboard

## Out of scope
Filing returns, sales invoices, e-invoice IRN, any real client data.

## Roles
- `admin`: manage users, clients, memberships, settings
- `staff`: works only on clients they are members of (view, edit, approve, export)

## Invoice status flow
`queued -> processing -> (failed | needs_review | ready) -> approved -> exported`
- `needs_review`: at least one error/warning rule failed, or extraction confidence is low
- `ready`: all rules passed; still needs a human to approve
- `failed`: extraction error; retry button; file kept
- Editing an approved invoice reopens it to `needs_review` and is audit-logged
- `rejected`: a human rejected the invoice with a required reason; rejection is audit-logged. Rejected invoices are excluded from exports and the monthly register. Reopening a rejected invoice moves it to `needs_review`.

Allowed transitions: `queued -> processing`; `processing -> failed | needs_review | ready`; `failed -> queued`; `needs_review -> needs_review | ready | approved | rejected`; `ready -> needs_review | approved | rejected`; `approved -> needs_review | exported`; `rejected -> needs_review`; `exported -> needs_review` only when an edit reopens it. Reject and reopen actions require audit entries; reject requires a non-empty reason.

## Screens
1. Login
2. Client switcher / client list
3. Client dashboard: counts by status (including rejected), FY selector, recent errors
4. Inbox: table with filters (status, supplier, date, rule code), bulk upload drop zone
5. Review: document viewer (left), editable fields + line items + failed rules (right), Save / Approve / Reject / Next
6. Exports: choose month/FY, export CSV / Tally XML / register
7. Audit log (per client, filterable)
8. System status: worker state, queue depth, last errors, OCR/LLM config, `/health`
9. Admin: users, clients, memberships

Every list needs an empty state and every action an error state with a plain-English message.

## Acceptance (how it will be checked)
1. Clean machine install from README alone in under 15 minutes
2. Runs end to end on the 150 sample invoices and on reviewer-provided files
3. Every planted error (bad GSTIN checksum, tax split mismatch, wrong total, duplicate) flagged with a specific message
4. Approved batch exports to CSV and a Tally XML that passes an XSD check; register totals equal invoice totals
5. Staff of client A cannot see client B's invoices; every field edit is in the audit log
6. Nothing placeholder or unfinished; consistent code, UI text and docs

## Deliverables
Installable app + 150 synthetic invoices, field-level accuracy report (`ACCURACY.md`), versioned release zip with README and CHANGELOG, 5-8 minute demo video script.
