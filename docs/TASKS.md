# Task checklist (tick as completed)

## Day 1: Foundation
- [x] T1 Scaffold repo, config, logging, ruff/pytest, `.env.example`
- [x] T2 DB models + Alembic initial migration
- [x] T3 Auth: users, argon2, sessions, CSRF, login page, roles
- [x] T4 Synthetic generator: 150 invoices (PDF + image variants), `ground_truth.json`, planted errors
- [x] T5 Thin slice: upload one PDF, extract text, show on a page

## Day 2: Extraction + validation
- [x] T6 GSTIN + states modules with tests
- [x] T7 Regex parser + Pydantic schema
- [x] T8 OCR pipeline with preprocessing
- [ ] T9 Optional LLM extractor (Ollama/Anthropic) with retry and fallback — deferred until after T12
- [x] T10 All validation rules + engine + unit tests (pass and fail case each)
- [x] T11 Duplicate detection
- [x] T12 Job queue + worker + status transitions

## Day 3: Review + exports
- [x] T13 Inbox, bulk upload, watched folder
- [x] T14 Review screen: viewer, editable fields, rule explanations, re-validate, approve
- [x] T15 CSV export
- [x] T16 Tally XML + XSD + validation test
- [ ] T17 Monthly register + totals test
- [ ] T18 Dashboard with counts by status

## Day 4: Packaging, security, tests
- [ ] T19 Client isolation helper + tests
- [ ] T20 Upload checks, authenticated file serving, audit log coverage
- [ ] T21 Dockerfile + compose + seed script (sample clients/invoices)
- [ ] T22 Integration test: sample set -> every planted error flagged
- [ ] T23 Accuracy script + `ACCURACY.md`
- [ ] T24 Health endpoint + status page

## Day 5: Polish + release
- [ ] T25 Fix worst fields from accuracy report
- [ ] T26 UX pass: empty/error states, wording consistency
- [ ] T27 README (install, configure, use, troubleshoot, uninstall) + CHANGELOG
- [ ] T28 `build_release.py` versioned zip; clean-machine install test from README only
- [ ] T29 Demo video script (`docs/DEMO_SCRIPT.md`)
