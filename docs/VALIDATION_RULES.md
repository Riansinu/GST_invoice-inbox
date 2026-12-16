# Validation rules

Each rule: pure function, stable code, severity, field, specific message with actual vs expected. Rules never mutate data. Tolerance from config (`AMOUNT_TOLERANCE`, default ₹1.00; line-level default ₹0.05).

| Code | Severity | Check |
|---|---|---|
| `GSTIN_FORMAT` | error | Matches `^\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]$` (supplier, and buyer if present) |
| `GSTIN_CHECKSUM` | error | Check digit (15th char) correct. Message states the expected character |
| `GSTIN_STATE_UNKNOWN` | error | First two digits not in the state/UT table |
| `STATE_POS_MISMATCH` | warning | Buyer GSTIN state differs from place of supply; message names both states |
| `TAX_SPLIT_INTRA` | error | Intra-state (supplier state == place of supply): need CGST == SGST and IGST == 0 |
| `TAX_SPLIT_INTER` | error | Inter-state: IGST only; CGST/SGST must be 0 |
| `TAX_SPLIT_MIXED` | error | Both IGST and CGST/SGST present; this is the only tax split rule emitted for that mixed condition |
| `TAX_RATE_SLAB` | warning | Effective rate not in configured slabs (within 0.05 percentage points) |
| `ZERO_TAXABLE_LINE` | info | A line with zero taxable value is skipped by the tax-rate check |
| `LINE_TOTAL` | error | qty x rate - discount != line taxable value (within line tolerance) |
| `LINES_SUM` | error | Sum of line taxable values != invoice taxable total |
| `TAX_SUM` | error | Sum of line taxes != invoice tax totals |
| `GRAND_TOTAL` | error | taxable + CGST + SGST + IGST + cess + round_off != grand total (within tolerance) |
| `ROUND_OFF_LARGE` | warning | abs(round_off) > 1.00 |
| `DUPLICATE_HASH` | error | Same sha256 already uploaded for this client |
| `DUPLICATE_INVOICE` | error | Same client + FY + supplier GSTIN + normalized invoice no. |
| `DUPLICATE_SOFT` | warning | Same supplier + date + grand total, different invoice no. |
| `DATE_OUT_OF_FY` | warning | Invoice date outside the selected financial year |
| `DATE_FUTURE` | error | Invoice date after today |
| `INVOICE_NO_FORMAT` | warning | Longer than 16 chars or contains characters other than letters, digits, `/` and `-` |
| `BUYER_GSTIN_MISMATCH` | warning | Buyer GSTIN differs from the client's own GSTIN |
| `MISSING_FIELD` | error | Required field empty (supplier GSTIN, invoice no., date, place of supply, taxable total, grand total) |

## GSTIN checksum algorithm
Charset `0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ` (value = index). For each of the first 14 characters (position i from 0): `p = value * (1 if i is even else 2)`; `sum += p // 36 + p % 36`. Check char = `charset[(36 - sum % 36) % 36]`. Compare with the 15th char. Unit-test against several known-valid GSTINs and generated ones.

## Normalizing invoice numbers
Uppercase, strip whitespace, remove leading zeros after non-alphanumeric splits only if documented in DECISIONS.md. Keep the raw value as well.

## Place of supply and tax split decisions
Expected supply type is intra-state when supplier state equals place-of-supply (POS) state; otherwise it is inter-state. `TAX_SPLIT_INTRA` and `TAX_SPLIT_INTER` compare actual tax heads with this expectation. If POS is missing, use the buyer GSTIN state. If both POS and buyer GSTIN state are missing, emit `MISSING_FIELD` for `place_of_supply` with error severity. `STATE_POS_MISMATCH` is a warning only when buyer GSTIN is present and its state differs from POS; its message must name both states. If a tax split error and this warning arise together, the tax split message must explain the distinct cause so the two findings are not misleadingly attributed to one root cause. If IGST and either CGST or SGST are both non-zero, emit only `TAX_SPLIT_MIXED`, never `TAX_SPLIT_INTRA` or `TAX_SPLIT_INTER` for that condition.

## Tax rate slab calculation
With line items, calculate each line's effective rate as `(CGST + SGST + IGST) / taxable_value * 100`; exclude cess and treat discount as already reflected in taxable value. A zero-taxable line is skipped and gets an info `ZERO_TAXABLE_LINE` result. Without line items, check at invoice level only when `taxable_total > 0`; otherwise skip the rate check. Compare each rate independently against configured slabs within 0.05 percentage points; different valid rates on separate lines are allowed.

## GST rate slabs (configurable, VERIFY against current rules)
Ship default `0, 0.25, 3, 5, 12, 18, 28, 40` so invoices from before and after the September 2025 rate restructuring both pass. Keep it as config, not hard-coded, and document it in the README.
For generator samples, FY 2026-27 uses 0, 5, 18, 40 (rarely 3 or 0.25); 12 and 28 appear only in FY 2025-26 invoices dated before 22 Sep 2025.

## State codes
Provide `states.py` with the 2-digit GST state/UT table (01 J&K ... 38 Ladakh, 97 Other Territory, 99 Centre). Verify the table against the official list when writing it.

## Planted errors (for the generator and integration tests)
Each must map to its expected rule code in `generator/ground_truth.json`: bad checksum (`GSTIN_CHECKSUM`), tax split mismatch (`TAX_SPLIT_*`), wrong grand total (`GRAND_TOTAL`), wrong line math (`LINE_TOTAL`), exact duplicate file (`DUPLICATE_HASH`), same invoice re-scanned (`DUPLICATE_INVOICE`), wrong state code (`GSTIN_STATE_UNKNOWN`/`STATE_POS_MISMATCH`), date out of FY (`DATE_OUT_OF_FY`).
