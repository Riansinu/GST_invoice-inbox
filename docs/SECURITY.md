# Security and route access

Client isolation is enforced by `ScopedData` in `app/clients/scoped.py`. A route that accepts a client, invoice, financial-year, document, or validation-result identifier must load it through that helper before reading or mutating client data. A missing membership and a missing record both return 404. The administrator overview is the only cross-client report and checks the administrator role in `admin_client_status_counts()`.

All state-changing browser routes require the cookie-bound CSRF token. Login rate limits use normalized username and client IP. Uploads are checked by the ASGI request-body cap and again by upload handlers for each file's size and signature. Stored names are generated server-side; original names are reduced to a safe basename for display.

| Method | Path | Who may call it | Scope and checks |
|---|---|---|---|
| GET | `/health` | Public | Reports health only; no user data. |
| GET, POST | `/login` | Public | Login POST validates CSRF and applies username/IP rate limits. |
| POST | `/logout` | Signed-in user | Authenticated session; writes logout audit row. |
| GET | `/` | Signed-in user | Shows no client records. |
| GET | `/clients` | Signed-in user | Lists only `ScopedData.clients()`. |
| GET | `/clients/{client_id}` | Member of client | `ScopedData.client()`. |
| POST | `/clients/{client_id}/upload` | Member of client | Scoped client and financial year; body cap, file cap, signature check; queues and audits. |
| POST | `/clients/{client_id}/upload/bulk` | Member of client | Scoped client and financial year; body cap and independent per-file checks; accepted files are audited. |
| GET | `/clients/{client_id}/inbox` | Member of client | Membership-joined document and invoice queries, filters, and pagination. |
| POST | `/clients/{client_id}/documents/{document_id}/retry` | Member of document's client | `ScopedData.document()` before retry. |
| GET | `/clients/{client_id}/documents/{document_id}/file` | Member of document's client | `ScopedData.document()` before file access. |
| GET | `/clients/{client_id}/documents/{document_id}/review` | Member of document's client | `ScopedData.document()`; invoice is selected through that document. |
| POST | `/clients/{client_id}/invoices/{invoice_id}/save` | Member of invoice's client | `ScopedData.invoice()`; field changes and validation share one transaction. |
| POST | `/clients/{client_id}/invoices/{invoice_id}/approve` | Member of invoice's client | `ScopedData.invoice()`; unresolved errors require an audited reason override. |
| POST | `/clients/{client_id}/invoices/{invoice_id}/reject` | Member of invoice's client | `ScopedData.invoice()`; reason required and audited with status change. |
| POST | `/clients/{client_id}/validation/{result_id}/resolve` | Member of result's invoice client | Result's invoice must pass `ScopedData.invoice()` before mutation. |
| GET | `/clients/{client_id}/audit` | Member of client | `ScopedData.audit_entries()` filters on client membership. |
| GET | `/clients/{client_id}/exports/csv` | Member of client | `ScopedData.invoices()` restricts export to that client and approved statuses. |
| GET | `/clients/{client_id}/exports/tally.xml` | Member of client | Same invoice membership scope; XSD and balance validation before response. |
| GET | `/clients/{client_id}/register` | Member of client | `ScopedData.invoices()` restricts register rows. |
| GET | `/clients/{client_id}/dashboard` | Member of client | Scoped status, rule-code, and failure queries. |
| GET | `/admin` | Administrator | Administrator role dependency. |
| GET | `/admin/dashboard` | Administrator | `ScopedData.admin_client_status_counts()` checks role before cross-client aggregation. |
| GET | `/static/{path}` | Public | Same-origin static assets only. |
| GET | `/openapi.json`, `/docs`, `/redoc`, `/docs/oauth2-redirect` | Public when enabled | Framework-generated API documentation; contains route schemas, not invoice records. |

The watched-folder scanner is a background system process rather than an HTTP route. It resolves folder names to known client codes, ignores unknown folders, and appends an audit row for accepted files.
