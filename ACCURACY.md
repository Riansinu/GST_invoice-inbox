# Extraction accuracy

Exact comparisons against `ground_truth.json`. GSTINs are uppercased and whitespace is removed; invoice numbers are uppercased and internal whitespace is collapsed; dates use ISO form. Amounts, quantities, rates, HSN and line order are exact. Missing values count as misses.

Tesseract: available 5.5.3.20260724

The dev split contains the first 40 records in the fixed generator order and was used during earlier parser work. Held-out figures are untouched evaluation data.

| Source | Difficulty | Split | Field | Exact matches | Total | Accuracy |
|---|---|---|---|---:|---:|---:|
| image_pdf | easy | dev | buyer_gstin | 0 | 4 | 0.0% |
| image_pdf | easy | dev | cgst | 4 | 4 | 100.0% |
| image_pdf | easy | dev | date | 0 | 4 | 0.0% |
| image_pdf | easy | dev | grand_total | 0 | 4 | 0.0% |
| image_pdf | easy | dev | igst | 1 | 4 | 25.0% |
| image_pdf | easy | dev | invoice_no | 0 | 4 | 0.0% |
| image_pdf | easy | dev | line_amount | 1 | 4 | 25.0% |
| image_pdf | easy | dev | line_count | 2 | 4 | 50.0% |
| image_pdf | easy | dev | line_hsn | 0 | 4 | 0.0% |
| image_pdf | easy | dev | line_quantity | 0 | 4 | 0.0% |
| image_pdf | easy | dev | line_rate | 0 | 4 | 0.0% |
| image_pdf | easy | dev | place_of_supply | 4 | 4 | 100.0% |
| image_pdf | easy | dev | sgst | 0 | 4 | 0.0% |
| image_pdf | easy | dev | supplier_gstin | 0 | 4 | 0.0% |
| image_pdf | easy | dev | taxable_total | 0 | 4 | 0.0% |
| image_pdf | easy | held_out | buyer_gstin | 0 | 4 | 0.0% |
| image_pdf | easy | held_out | cgst | 4 | 4 | 100.0% |
| image_pdf | easy | held_out | date | 0 | 4 | 0.0% |
| image_pdf | easy | held_out | grand_total | 0 | 4 | 0.0% |
| image_pdf | easy | held_out | igst | 1 | 4 | 25.0% |
| image_pdf | easy | held_out | invoice_no | 0 | 4 | 0.0% |
| image_pdf | easy | held_out | line_amount | 0 | 4 | 0.0% |
| image_pdf | easy | held_out | line_count | 1 | 4 | 25.0% |
| image_pdf | easy | held_out | line_hsn | 0 | 4 | 0.0% |
| image_pdf | easy | held_out | line_quantity | 0 | 4 | 0.0% |
| image_pdf | easy | held_out | line_rate | 0 | 4 | 0.0% |
| image_pdf | easy | held_out | place_of_supply | 4 | 4 | 100.0% |
| image_pdf | easy | held_out | sgst | 0 | 4 | 0.0% |
| image_pdf | easy | held_out | supplier_gstin | 0 | 4 | 0.0% |
| image_pdf | easy | held_out | taxable_total | 1 | 4 | 25.0% |
| image_pdf | hard | dev | buyer_gstin | 0 | 2 | 0.0% |
| image_pdf | hard | dev | cgst | 2 | 2 | 100.0% |
| image_pdf | hard | dev | date | 2 | 2 | 100.0% |
| image_pdf | hard | dev | grand_total | 0 | 2 | 0.0% |
| image_pdf | hard | dev | igst | 1 | 2 | 50.0% |
| image_pdf | hard | dev | invoice_no | 0 | 2 | 0.0% |
| image_pdf | hard | dev | line_amount | 0 | 2 | 0.0% |
| image_pdf | hard | dev | line_count | 0 | 2 | 0.0% |
| image_pdf | hard | dev | line_hsn | 0 | 2 | 0.0% |
| image_pdf | hard | dev | line_quantity | 0 | 2 | 0.0% |
| image_pdf | hard | dev | line_rate | 0 | 2 | 0.0% |
| image_pdf | hard | dev | place_of_supply | 2 | 2 | 100.0% |
| image_pdf | hard | dev | sgst | 0 | 2 | 0.0% |
| image_pdf | hard | dev | supplier_gstin | 0 | 2 | 0.0% |
| image_pdf | hard | dev | taxable_total | 0 | 2 | 0.0% |
| image_pdf | hard | held_out | buyer_gstin | 0 | 4 | 0.0% |
| image_pdf | hard | held_out | cgst | 2 | 4 | 50.0% |
| image_pdf | hard | held_out | date | 1 | 4 | 25.0% |
| image_pdf | hard | held_out | grand_total | 0 | 4 | 0.0% |
| image_pdf | hard | held_out | igst | 0 | 4 | 0.0% |
| image_pdf | hard | held_out | invoice_no | 0 | 4 | 0.0% |
| image_pdf | hard | held_out | line_amount | 0 | 4 | 0.0% |
| image_pdf | hard | held_out | line_count | 1 | 4 | 25.0% |
| image_pdf | hard | held_out | line_hsn | 0 | 4 | 0.0% |
| image_pdf | hard | held_out | line_quantity | 0 | 4 | 0.0% |
| image_pdf | hard | held_out | line_rate | 1 | 4 | 25.0% |
| image_pdf | hard | held_out | place_of_supply | 2 | 4 | 50.0% |
| image_pdf | hard | held_out | sgst | 0 | 4 | 0.0% |
| image_pdf | hard | held_out | supplier_gstin | 0 | 4 | 0.0% |
| image_pdf | hard | held_out | taxable_total | 0 | 4 | 0.0% |
| image_pdf | medium | dev | buyer_gstin | 0 | 3 | 0.0% |
| image_pdf | medium | dev | cgst | 2 | 3 | 66.7% |
| image_pdf | medium | dev | date | 1 | 3 | 33.3% |
| image_pdf | medium | dev | grand_total | 1 | 3 | 33.3% |
| image_pdf | medium | dev | igst | 0 | 3 | 0.0% |
| image_pdf | medium | dev | invoice_no | 0 | 3 | 0.0% |
| image_pdf | medium | dev | line_amount | 0 | 3 | 0.0% |
| image_pdf | medium | dev | line_count | 0 | 3 | 0.0% |
| image_pdf | medium | dev | line_hsn | 0 | 3 | 0.0% |
| image_pdf | medium | dev | line_quantity | 0 | 3 | 0.0% |
| image_pdf | medium | dev | line_rate | 0 | 3 | 0.0% |
| image_pdf | medium | dev | place_of_supply | 2 | 3 | 66.7% |
| image_pdf | medium | dev | sgst | 0 | 3 | 0.0% |
| image_pdf | medium | dev | supplier_gstin | 0 | 3 | 0.0% |
| image_pdf | medium | dev | taxable_total | 0 | 3 | 0.0% |
| image_pdf | medium | held_out | buyer_gstin | 0 | 5 | 0.0% |
| image_pdf | medium | held_out | cgst | 2 | 5 | 40.0% |
| image_pdf | medium | held_out | date | 0 | 5 | 0.0% |
| image_pdf | medium | held_out | grand_total | 1 | 5 | 20.0% |
| image_pdf | medium | held_out | igst | 0 | 5 | 0.0% |
| image_pdf | medium | held_out | invoice_no | 0 | 5 | 0.0% |
| image_pdf | medium | held_out | line_amount | 0 | 5 | 0.0% |
| image_pdf | medium | held_out | line_count | 1 | 5 | 20.0% |
| image_pdf | medium | held_out | line_hsn | 0 | 5 | 0.0% |
| image_pdf | medium | held_out | line_quantity | 0 | 5 | 0.0% |
| image_pdf | medium | held_out | line_rate | 1 | 5 | 20.0% |
| image_pdf | medium | held_out | place_of_supply | 2 | 5 | 40.0% |
| image_pdf | medium | held_out | sgst | 0 | 5 | 0.0% |
| image_pdf | medium | held_out | supplier_gstin | 0 | 5 | 0.0% |
| image_pdf | medium | held_out | taxable_total | 0 | 5 | 0.0% |
| photo_jpeg | easy | dev | buyer_gstin | 0 | 1 | 0.0% |
| photo_jpeg | easy | dev | cgst | 0 | 1 | 0.0% |
| photo_jpeg | easy | dev | date | 0 | 1 | 0.0% |
| photo_jpeg | easy | dev | grand_total | 0 | 1 | 0.0% |
| photo_jpeg | easy | dev | igst | 0 | 1 | 0.0% |
| photo_jpeg | easy | dev | invoice_no | 0 | 1 | 0.0% |
| photo_jpeg | easy | dev | line_amount | 0 | 1 | 0.0% |
| photo_jpeg | easy | dev | line_count | 0 | 1 | 0.0% |
| photo_jpeg | easy | dev | line_hsn | 0 | 1 | 0.0% |
| photo_jpeg | easy | dev | line_quantity | 0 | 1 | 0.0% |
| photo_jpeg | easy | dev | line_rate | 0 | 1 | 0.0% |
| photo_jpeg | easy | dev | place_of_supply | 0 | 1 | 0.0% |
| photo_jpeg | easy | dev | sgst | 0 | 1 | 0.0% |
| photo_jpeg | easy | dev | supplier_gstin | 0 | 1 | 0.0% |
| photo_jpeg | easy | dev | taxable_total | 0 | 1 | 0.0% |
| photo_jpeg | easy | held_out | buyer_gstin | 0 | 8 | 0.0% |
| photo_jpeg | easy | held_out | cgst | 0 | 8 | 0.0% |
| photo_jpeg | easy | held_out | date | 0 | 8 | 0.0% |
| photo_jpeg | easy | held_out | grand_total | 0 | 8 | 0.0% |
| photo_jpeg | easy | held_out | igst | 0 | 8 | 0.0% |
| photo_jpeg | easy | held_out | invoice_no | 0 | 8 | 0.0% |
| photo_jpeg | easy | held_out | line_amount | 0 | 8 | 0.0% |
| photo_jpeg | easy | held_out | line_count | 0 | 8 | 0.0% |
| photo_jpeg | easy | held_out | line_hsn | 0 | 8 | 0.0% |
| photo_jpeg | easy | held_out | line_quantity | 0 | 8 | 0.0% |
| photo_jpeg | easy | held_out | line_rate | 0 | 8 | 0.0% |
| photo_jpeg | easy | held_out | place_of_supply | 0 | 8 | 0.0% |
| photo_jpeg | easy | held_out | sgst | 0 | 8 | 0.0% |
| photo_jpeg | easy | held_out | supplier_gstin | 0 | 8 | 0.0% |
| photo_jpeg | easy | held_out | taxable_total | 0 | 8 | 0.0% |
| photo_jpeg | hard | dev | buyer_gstin | 0 | 3 | 0.0% |
| photo_jpeg | hard | dev | cgst | 0 | 3 | 0.0% |
| photo_jpeg | hard | dev | date | 0 | 3 | 0.0% |
| photo_jpeg | hard | dev | grand_total | 0 | 3 | 0.0% |
| photo_jpeg | hard | dev | igst | 0 | 3 | 0.0% |
| photo_jpeg | hard | dev | invoice_no | 0 | 3 | 0.0% |
| photo_jpeg | hard | dev | line_amount | 0 | 3 | 0.0% |
| photo_jpeg | hard | dev | line_count | 0 | 3 | 0.0% |
| photo_jpeg | hard | dev | line_hsn | 0 | 3 | 0.0% |
| photo_jpeg | hard | dev | line_quantity | 0 | 3 | 0.0% |
| photo_jpeg | hard | dev | line_rate | 0 | 3 | 0.0% |
| photo_jpeg | hard | dev | place_of_supply | 0 | 3 | 0.0% |
| photo_jpeg | hard | dev | sgst | 0 | 3 | 0.0% |
| photo_jpeg | hard | dev | supplier_gstin | 0 | 3 | 0.0% |
| photo_jpeg | hard | dev | taxable_total | 0 | 3 | 0.0% |
| photo_jpeg | hard | held_out | buyer_gstin | 0 | 13 | 0.0% |
| photo_jpeg | hard | held_out | cgst | 0 | 13 | 0.0% |
| photo_jpeg | hard | held_out | date | 0 | 13 | 0.0% |
| photo_jpeg | hard | held_out | grand_total | 0 | 13 | 0.0% |
| photo_jpeg | hard | held_out | igst | 0 | 13 | 0.0% |
| photo_jpeg | hard | held_out | invoice_no | 0 | 13 | 0.0% |
| photo_jpeg | hard | held_out | line_amount | 0 | 13 | 0.0% |
| photo_jpeg | hard | held_out | line_count | 0 | 13 | 0.0% |
| photo_jpeg | hard | held_out | line_hsn | 0 | 13 | 0.0% |
| photo_jpeg | hard | held_out | line_quantity | 0 | 13 | 0.0% |
| photo_jpeg | hard | held_out | line_rate | 0 | 13 | 0.0% |
| photo_jpeg | hard | held_out | place_of_supply | 0 | 13 | 0.0% |
| photo_jpeg | hard | held_out | sgst | 0 | 13 | 0.0% |
| photo_jpeg | hard | held_out | supplier_gstin | 0 | 13 | 0.0% |
| photo_jpeg | hard | held_out | taxable_total | 0 | 13 | 0.0% |
| photo_jpeg | medium | dev | buyer_gstin | 0 | 3 | 0.0% |
| photo_jpeg | medium | dev | cgst | 0 | 3 | 0.0% |
| photo_jpeg | medium | dev | date | 0 | 3 | 0.0% |
| photo_jpeg | medium | dev | grand_total | 0 | 3 | 0.0% |
| photo_jpeg | medium | dev | igst | 0 | 3 | 0.0% |
| photo_jpeg | medium | dev | invoice_no | 0 | 3 | 0.0% |
| photo_jpeg | medium | dev | line_amount | 0 | 3 | 0.0% |
| photo_jpeg | medium | dev | line_count | 0 | 3 | 0.0% |
| photo_jpeg | medium | dev | line_hsn | 0 | 3 | 0.0% |
| photo_jpeg | medium | dev | line_quantity | 0 | 3 | 0.0% |
| photo_jpeg | medium | dev | line_rate | 0 | 3 | 0.0% |
| photo_jpeg | medium | dev | place_of_supply | 0 | 3 | 0.0% |
| photo_jpeg | medium | dev | sgst | 0 | 3 | 0.0% |
| photo_jpeg | medium | dev | supplier_gstin | 0 | 3 | 0.0% |
| photo_jpeg | medium | dev | taxable_total | 0 | 3 | 0.0% |
| photo_jpeg | medium | held_out | buyer_gstin | 0 | 10 | 0.0% |
| photo_jpeg | medium | held_out | cgst | 0 | 10 | 0.0% |
| photo_jpeg | medium | held_out | date | 0 | 10 | 0.0% |
| photo_jpeg | medium | held_out | grand_total | 0 | 10 | 0.0% |
| photo_jpeg | medium | held_out | igst | 0 | 10 | 0.0% |
| photo_jpeg | medium | held_out | invoice_no | 0 | 10 | 0.0% |
| photo_jpeg | medium | held_out | line_amount | 0 | 10 | 0.0% |
| photo_jpeg | medium | held_out | line_count | 0 | 10 | 0.0% |
| photo_jpeg | medium | held_out | line_hsn | 0 | 10 | 0.0% |
| photo_jpeg | medium | held_out | line_quantity | 0 | 10 | 0.0% |
| photo_jpeg | medium | held_out | line_rate | 0 | 10 | 0.0% |
| photo_jpeg | medium | held_out | place_of_supply | 1 | 10 | 10.0% |
| photo_jpeg | medium | held_out | sgst | 0 | 10 | 0.0% |
| photo_jpeg | medium | held_out | supplier_gstin | 0 | 10 | 0.0% |
| photo_jpeg | medium | held_out | taxable_total | 0 | 10 | 0.0% |
| text_pdf | easy | dev | buyer_gstin | 9 | 9 | 100.0% |
| text_pdf | easy | dev | cgst | 9 | 9 | 100.0% |
| text_pdf | easy | dev | date | 9 | 9 | 100.0% |
| text_pdf | easy | dev | grand_total | 9 | 9 | 100.0% |
| text_pdf | easy | dev | igst | 9 | 9 | 100.0% |
| text_pdf | easy | dev | invoice_no | 9 | 9 | 100.0% |
| text_pdf | easy | dev | line_amount | 9 | 9 | 100.0% |
| text_pdf | easy | dev | line_count | 9 | 9 | 100.0% |
| text_pdf | easy | dev | line_hsn | 9 | 9 | 100.0% |
| text_pdf | easy | dev | line_quantity | 9 | 9 | 100.0% |
| text_pdf | easy | dev | line_rate | 9 | 9 | 100.0% |
| text_pdf | easy | dev | place_of_supply | 9 | 9 | 100.0% |
| text_pdf | easy | dev | sgst | 9 | 9 | 100.0% |
| text_pdf | easy | dev | supplier_gstin | 9 | 9 | 100.0% |
| text_pdf | easy | dev | taxable_total | 9 | 9 | 100.0% |
| text_pdf | easy | held_out | buyer_gstin | 24 | 24 | 100.0% |
| text_pdf | easy | held_out | cgst | 22 | 24 | 91.7% |
| text_pdf | easy | held_out | date | 22 | 24 | 91.7% |
| text_pdf | easy | held_out | grand_total | 23 | 24 | 95.8% |
| text_pdf | easy | held_out | igst | 22 | 24 | 91.7% |
| text_pdf | easy | held_out | invoice_no | 24 | 24 | 100.0% |
| text_pdf | easy | held_out | line_amount | 23 | 24 | 95.8% |
| text_pdf | easy | held_out | line_count | 24 | 24 | 100.0% |
| text_pdf | easy | held_out | line_hsn | 24 | 24 | 100.0% |
| text_pdf | easy | held_out | line_quantity | 24 | 24 | 100.0% |
| text_pdf | easy | held_out | line_rate | 24 | 24 | 100.0% |
| text_pdf | easy | held_out | place_of_supply | 24 | 24 | 100.0% |
| text_pdf | easy | held_out | sgst | 22 | 24 | 91.7% |
| text_pdf | easy | held_out | supplier_gstin | 22 | 24 | 91.7% |
| text_pdf | easy | held_out | taxable_total | 24 | 24 | 100.0% |
| text_pdf | hard | dev | buyer_gstin | 8 | 8 | 100.0% |
| text_pdf | hard | dev | cgst | 8 | 8 | 100.0% |
| text_pdf | hard | dev | date | 8 | 8 | 100.0% |
| text_pdf | hard | dev | grand_total | 8 | 8 | 100.0% |
| text_pdf | hard | dev | igst | 8 | 8 | 100.0% |
| text_pdf | hard | dev | invoice_no | 8 | 8 | 100.0% |
| text_pdf | hard | dev | line_amount | 8 | 8 | 100.0% |
| text_pdf | hard | dev | line_count | 8 | 8 | 100.0% |
| text_pdf | hard | dev | line_hsn | 8 | 8 | 100.0% |
| text_pdf | hard | dev | line_quantity | 8 | 8 | 100.0% |
| text_pdf | hard | dev | line_rate | 8 | 8 | 100.0% |
| text_pdf | hard | dev | place_of_supply | 8 | 8 | 100.0% |
| text_pdf | hard | dev | sgst | 8 | 8 | 100.0% |
| text_pdf | hard | dev | supplier_gstin | 8 | 8 | 100.0% |
| text_pdf | hard | dev | taxable_total | 8 | 8 | 100.0% |
| text_pdf | hard | held_out | buyer_gstin | 20 | 20 | 100.0% |
| text_pdf | hard | held_out | cgst | 18 | 20 | 90.0% |
| text_pdf | hard | held_out | date | 18 | 20 | 90.0% |
| text_pdf | hard | held_out | grand_total | 17 | 20 | 85.0% |
| text_pdf | hard | held_out | igst | 18 | 20 | 90.0% |
| text_pdf | hard | held_out | invoice_no | 20 | 20 | 100.0% |
| text_pdf | hard | held_out | line_amount | 20 | 20 | 100.0% |
| text_pdf | hard | held_out | line_count | 20 | 20 | 100.0% |
| text_pdf | hard | held_out | line_hsn | 20 | 20 | 100.0% |
| text_pdf | hard | held_out | line_quantity | 20 | 20 | 100.0% |
| text_pdf | hard | held_out | line_rate | 20 | 20 | 100.0% |
| text_pdf | hard | held_out | place_of_supply | 20 | 20 | 100.0% |
| text_pdf | hard | held_out | sgst | 18 | 20 | 90.0% |
| text_pdf | hard | held_out | supplier_gstin | 17 | 20 | 85.0% |
| text_pdf | hard | held_out | taxable_total | 20 | 20 | 100.0% |
| text_pdf | medium | dev | buyer_gstin | 7 | 7 | 100.0% |
| text_pdf | medium | dev | cgst | 7 | 7 | 100.0% |
| text_pdf | medium | dev | date | 7 | 7 | 100.0% |
| text_pdf | medium | dev | grand_total | 7 | 7 | 100.0% |
| text_pdf | medium | dev | igst | 7 | 7 | 100.0% |
| text_pdf | medium | dev | invoice_no | 7 | 7 | 100.0% |
| text_pdf | medium | dev | line_amount | 7 | 7 | 100.0% |
| text_pdf | medium | dev | line_count | 7 | 7 | 100.0% |
| text_pdf | medium | dev | line_hsn | 7 | 7 | 100.0% |
| text_pdf | medium | dev | line_quantity | 7 | 7 | 100.0% |
| text_pdf | medium | dev | line_rate | 7 | 7 | 100.0% |
| text_pdf | medium | dev | place_of_supply | 7 | 7 | 100.0% |
| text_pdf | medium | dev | sgst | 7 | 7 | 100.0% |
| text_pdf | medium | dev | supplier_gstin | 7 | 7 | 100.0% |
| text_pdf | medium | dev | taxable_total | 7 | 7 | 100.0% |
| text_pdf | medium | held_out | buyer_gstin | 22 | 22 | 100.0% |
| text_pdf | medium | held_out | cgst | 21 | 22 | 95.5% |
| text_pdf | medium | held_out | date | 22 | 22 | 100.0% |
| text_pdf | medium | held_out | grand_total | 20 | 22 | 90.9% |
| text_pdf | medium | held_out | igst | 21 | 22 | 95.5% |
| text_pdf | medium | held_out | invoice_no | 21 | 22 | 95.5% |
| text_pdf | medium | held_out | line_amount | 22 | 22 | 100.0% |
| text_pdf | medium | held_out | line_count | 22 | 22 | 100.0% |
| text_pdf | medium | held_out | line_hsn | 22 | 22 | 100.0% |
| text_pdf | medium | held_out | line_quantity | 22 | 22 | 100.0% |
| text_pdf | medium | held_out | line_rate | 22 | 22 | 100.0% |
| text_pdf | medium | held_out | place_of_supply | 22 | 22 | 100.0% |
| text_pdf | medium | held_out | sgst | 21 | 22 | 95.5% |
| text_pdf | medium | held_out | supplier_gstin | 19 | 22 | 86.4% |
| text_pdf | medium | held_out | taxable_total | 22 | 22 | 100.0% |

## Ten worst failures

### invoice-005.jpg — photo_jpeg, medium, dev
Mismatched fields: 15/15; OCR confidence: 25.581818181818182
- `supplier_gstin`: expected `05AAACG2115R1ZN`, got `None`
- `buyer_gstin`: expected `27AABCT1332L1ZE`, got `None`
- `invoice_no`: expected `SI-2026-0005`, got `None`
- `date`: expected `2026-06-03`, got `None`
- `place_of_supply`: expected `27`, got `None`
- `taxable_total`: expected `34007.66`, got `None`
- `cgst`: expected `0.00`, got `None`
- `sgst`: expected `0.00`, got `None`
- `igst`: expected `4499.10`, got `None`
- `grand_total`: expected `38506.76`, got `None`
- `line_count`: expected `4`, got `0`
- `line_hsn`: expected `['847052', '847053', '847054', '847055']`, got `[]`
- `line_quantity`: expected `['2', '4', '4', '2']`, got `[]`
- `line_rate`: expected `['5', '0', '18', '18']`, got `[]`
- `line_amount`: expected `['11276.54', '868.36', '4816.16', '17046.60']`, got `[]`

```text
plior Buppler AACORITER
DeARACGZTIERIZN
Supk
Supper OST
pyr carne RECT IOI
pila 2028-4005,
pwied 2070-069
paca supe 7
tem atone REBT
tpn nt rb e002 OBEHUTE 6 Tomb: 1278S
png te: 10 Ts ATES
cag bu son ie RADE OIE
‘one zuitpestinis nc: _psxadoDacsunt 000
saptempunt 400788
eGsT.A0o
sasr00o
ose 4490.10
‘prana Toay SRO TS
```

### invoice-008.pdf — image_pdf, medium, dev
Mismatched fields: 15/15; OCR confidence: 65.9957805907173
- `supplier_gstin`: expected `08AAACB1234C1ZF`, got `None`
- `buyer_gstin`: expected `27AABCT1332L1ZE`, got `None`
- `invoice_no`: expected `SI-2026-0008`, got `None`
- `date`: expected `2026-04-15`, got `None`
- `place_of_supply`: expected `27`, got `None`
- `taxable_total`: expected `235918.15`, got `None`
- `cgst`: expected `0.00`, got `None`
- `sgst`: expected `0.00`, got `None`
- `igst`: expected `8650.24`, got `None`
- `grand_total`: expected `244568.39`, got `None`
- `line_count`: expected `10`, got `None`
- `line_hsn`: expected `['847091', '847092', '847093', '847094', '847095', '847096', '847097', '847098', '847099', '847100']`, got `None`
- `line_quantity`: expected `['9', '1', '9', '9', '2', '4', '2', '5', '4', '5']`, got `None`
- `line_rate`: expected `['18', '40', '0', '0', '0', '0', '18', '18', '5', '0']`, got `None`
- `line_amount`: expected `['9890.55', '921.74', '79210.80', '12710.07', '7907.02', '38343.04', '13937.68', '17234.25', '17806.00', '37957.00']`, got `None`
- Parser error: ValidationError: 1 validation error for ExtractedInvoice
invoice_date
  Value error, date must use dd/mm/yyyy, dd-mm-yyyy, dd-Mon-yyyy, or yyyy-mm-dd [type=value_error, input_value='2026404415', input_type=str]
    For further information visit https://errors.pydantic.dev/2.13/v/value_error

```text
Supplier Supplier AARC 6123.40
Supplier GSTIN: OF ARSC B12540 1 ZF
Buyer GST1N: 27AABCTIS32L12E
Bill #: Sh2026-0008
Dated: 2026404415
Place of Supply 27
tem 1 Description: Product 1 HSN: 647091
Cty 2 Unit pos Unit Prise: 1099.95 Discount 0.00 Rate: 15% Taxable: 9890.55
tem 2? Description: Product 2 HSN: 647092
Cty. 7 Unit pes Unit Prise: 921.74 Discount 0.00 Rate: 40% Taxa bbe: 92 1.74
tem 3 Description: Product 3 HSN: 647093
Cty 8 Unit pos Unit Prise: 8901.20 Discount 0.00 Rate: 0% Taxable: 792 10.60
tem 4 Description: Product 4 HSN: 647094
Cty 8 Unit pos Unit Price: 1412.23 Discount 0.00 Rate: 0% Taxable: 127 10.07
tem 5 Description: Product HSN: 647095
Oty 2 Unit pes Unit Prise: $955.81 Discount 0.00 Rate: 0% Taxable: 7907.02
tem 8 Description: Product 6 HSN: 647096
Oh: 4 Unit pes Unit Price: 9655.76 Discount 0.00 Rate: 0% Taxable: 36345.04
tem ? Description: Product? HSN: 847097
Oty 2 Unit pos Unit Price: 6965.64 Discount 0.00 Rate: 16% Taxable: 13937.60
tem 8 Deseription: Preduet® HSN: 647098
Oty & Unit pes Unit Price: 3446.95 Discount 0.00 Rate: 13% Taxable: 1723425
tem 9 Description: Product 9 HSN: 647099
Oty 4 Unit pes Unit Pries: 4457.60 Discount 0.00 Rate: 5% Taxable: 1706.00
Item 10 Description: Product 10 HSN: 547 100
Cty 8 Unit pos Unit Price: 7591.40 Discount 0.00 Rate: 0% Taxable: 37957.00
Net Amount 295918.15
CGST 0.00
SG5T 0.00
IGST. 3650.24
Grand Total 244666.59
```

### invoice-011.jpg — photo_jpeg, medium, dev
Mismatched fields: 15/15; OCR confidence: 28.052083333333332
- `supplier_gstin`: expected `11AAPFU0939F1Z8`, got `None`
- `buyer_gstin`: expected `27AABCT1332L1ZE`, got `None`
- `invoice_no`: expected `SI-2026-0011`, got `None`
- `date`: expected `2026-09-22`, got `None`
- `place_of_supply`: expected `27`, got `None`
- `taxable_total`: expected `56425.50`, got `None`
- `cgst`: expected `0.00`, got `None`
- `sgst`: expected `0.00`, got `None`
- `igst`: expected `7408.44`, got `None`
- `grand_total`: expected `63833.94`, got `None`
- `line_count`: expected `4`, got `None`
- `line_hsn`: expected `['847130', '847131', '847132', '847133']`, got `None`
- `line_quantity`: expected `['2', '3', '7', '7']`, got `None`
- `line_rate`: expected `['40', '5', '18', '5']`, got `None`
- `line_amount`: expected `['11789.98', '11934.60', '3543.54', '29157.38']`, got `None`
- Parser error: ValidationError: 1 validation error for ExtractedInvoice
invoice_date
  Value error, date must use dd/mm/yyyy, dd-mm-yyyy, dd-Mon-yyyy, or yyyy-mm-dd [type=value_error, input_value='2020-0822', input_type=str]
    For further information visit https://errors.pydantic.dev/2.13/v/value_error

```text
‘Suuplinr. Suppor ANPFUgGSOE
Supply 65TH TTARPEUDEaSEI Za
SuyerGeTN MARCTIBZLIZR
Bue sanzeants
Dated: 2020-0822
Pace of Supply 2
Yom Descriptor: Preluct WSN: 847 130
(OF 2 nt pstint rie: 626408 Disccunt 00 Rts 4ONTeeabe! 1178.8
tem 2 Dowciptanc Praluet2 HSN BAT aD
O03 rit est rie 678.20 Dacannt 100 Pat $x Teme Heap
tama Desrinton. Pralucta HEN AAT
‘07 Dot ean 806 28 Dacor Pn: Taba 364854
Nam 4 Doveripion Pract 4 HSN: BAT 1g
(O67 UM pint Pe 4788.4 scr 0a ts 6 Tobi 2016798
Net Amount 425.60
esr aon
sastang
fesr 74044
Grand Tot 6383304
```

### invoice-018.jpg — photo_jpeg, hard, dev
Mismatched fields: 15/15; OCR confidence: 18.57894736842105
- `supplier_gstin`: expected `18AAACB1234C1ZE`, got `None`
- `buyer_gstin`: expected `27AAACB1234C1ZF`, got `None`
- `invoice_no`: expected `SI-2026-0018`, got `None`
- `date`: expected `2026-08-03`, got `None`
- `place_of_supply`: expected `27`, got `None`
- `taxable_total`: expected `39254.95`, got `None`
- `cgst`: expected `0.00`, got `None`
- `sgst`: expected `0.00`, got `None`
- `igst`: expected `15701.98`, got `None`
- `grand_total`: expected `54956.93`, got `None`
- `line_count`: expected `1`, got `0`
- `line_hsn`: expected `['847221']`, got `[]`
- `line_quantity`: expected `['7']`, got `[]`
- `line_rate`: expected `['40']`, got `[]`
- `line_amount`: expected `['39254.95']`, got `[]`

```text
BERN a ai
Seater asm, eCoraserae
Mercere PAC 2540 Ze
mt See,
{8 Coty Resor ay
Pe Son ay
fom, Peston, Procic HoH Séragy
Uitte 5607.95 ae
Feb “il 2026406
C88 O69
8009
88 rota
dae
—
|
```

### invoice-023.jpg — photo_jpeg, medium, dev
Mismatched fields: 15/15; OCR confidence: 34.231155778894475
- `supplier_gstin`: expected `23AAACB1234C1ZN`, got `None`
- `buyer_gstin`: expected `27AABCT1332L1ZE`, got `None`
- `invoice_no`: expected `SI-2026-0023`, got `None`
- `date`: expected `2026-11-12`, got `None`
- `place_of_supply`: expected `27`, got `None`
- `taxable_total`: expected `404942.23`, got `None`
- `cgst`: expected `0.00`, got `None`
- `sgst`: expected `0.00`, got `None`
- `igst`: expected `48486.04`, got `None`
- `grand_total`: expected `453428.27`, got `None`
- `line_count`: expected `10`, got `0`
- `line_hsn`: expected `['847286', '847287', '847288', '847289', '847290', '847291', '847292', '847293', '847294', '847295']`, got `[]`
- `line_quantity`: expected `['5', '2', '8', '8', '2', '4', '8', '7', '8', '4']`, got `[]`
- `line_rate`: expected `['5', '40', '5', '0', '40', '18', '18', '18', '18', '5']`, got `[]`
- `line_amount`: expected `['46030.05', '8109.84', '73575.76', '65132.56', '9840.56', '20467.36', '73349.36', '63821.94', '36307.12', '8307.68']`, got `[]`

```text
suppl Supplier AACE Z340
‘Sorte GTN OANCRTIBACATN
BuyerQSTIN- 27 MABETHSORLNZE
sua: 8-7026-0023
Deted 2028-17-12
Puce a Supply
‘ham 1 Dascrptior, Product 4 HSN: 847258
‘Ory B unit palin Prem 89080) Diu 9.09 Parte Term 4090.05
ftom 2 Dosripor: Psiuct HEN:B7207
‘0.2 Unit pa it Price: 408452 Discount OG Rem 40K Taeabe: B10884
tem Depcrnion, Product HSN 247288
ty 8 Unit pa titPros 9184.07 Din 0 Ft Taal: 7676 78
{tam 4 Deserption:Prasuet 4HSN:BA?208
‘hy 8 Linke peatintPre, BU4TST Decnunt 00 Tat OX Tobie BS 1R258
stam Dost Product HSN 847280:
(hy 2 Unit px Urut Prin: 4820.28 couric. Fat AO Taxable 9840 66
nam Desription Preduct HSN:847251
{y-4 Unit psn rig: 6116.84 zou 00 ete 16% Tal 2048738
tiem? Desrintore Pluck? WEN A725
‘hy Bit pean Pre ATONBT DmoLnt O00 Pa 16M Taal 7954828
iter @ Dvtcriptere Product HSN #47208
(07 nt po Unit Price. 9117.42 Discount 2.0 Wet: 18% Taba 2A
tome pastor Pratuet® HSN. 847264
(bea Unit pes tet Price, ASB. Orcoun COR TBR Taambia. 3907 12
{tam 18 Doeription: Pract 10 HSN: B47 208,
Gly dunt peas Pros 307082 incur 200 Rate: B Tenable, B07 88
‘Net Amaunt 40484285
cesro0a
sqenaa
vosr 4248504
(Grune You 0828.27
```

### invoice-024.jpg — photo_jpeg, hard, dev
Mismatched fields: 15/15; OCR confidence: 35.86138613861386
- `supplier_gstin`: expected `24AABCU9603R1ZT`, got `None`
- `buyer_gstin`: expected `27AAACB1234C1ZF`, got `None`
- `invoice_no`: expected `SI-2026-0024`, got `None`
- `date`: expected `2026-05-20`, got `None`
- `place_of_supply`: expected `27`, got `None`
- `taxable_total`: expected `160912.79`, got `None`
- `cgst`: expected `0.00`, got `None`
- `sgst`: expected `0.00`, got `None`
- `igst`: expected `4715.68`, got `None`
- `grand_total`: expected `165628.47`, got `None`
- `line_count`: expected `4`, got `0`
- `line_hsn`: expected `['847299', '847300', '847301', '847302']`, got `[]`
- `line_quantity`: expected `['8', '9', '4', '3']`, got `[]`
- `line_rate`: expected `['3', '0', '18', '0.25']`, got `[]`
- `line_amount`: expected `['37047.36', '88896.24', '19813.16', '15156.03']`, got `[]`

```text
‘SURpliat: Supbuer AABCLOBGIR,
‘Supplier GSTIN: 24AARCUBAOSAT ZT
‘Siuynr GSTIN: 27AAACRTZS4CYZE
Documenta s1-2079-0024
fun Cute: 2028-06-20
Place a Supply. 27
hem Gescripton; Predut | HSN: 847208
‘Oty Unit pas nit Price: 4820.82 Discount Oa Rate 36 Team 7147.36,
{fem Description’ Product’? HEN @47200
(y.8 Unit po Lint Pris 2877.38 Dust Cpa Pte 0% Teme: HBB 24
{toma Description; Products HSN: m47901
(hy tint pcs Uni Prion: 4963.26 Oscount 1.00 Pat 78% Tube: BOTS. 1E-
{tam 4 Description: Product 4HSN 847302
O9¢9 Unit pest Pree 605201 Omeourt 690 ft 25% Teme: 1615803
‘Assessable Veluer 19081278
esst.aoa
sastooa
es q71698
Gouri Tout tegaze 47
```

### invoice-036.jpg — photo_jpeg, hard, dev
Mismatched fields: 15/15; OCR confidence: 36.10050251256281
- `supplier_gstin`: expected `36AAPFU0939F1ZW`, got `None`
- `buyer_gstin`: expected `27AAACB1234C1ZF`, got `None`
- `invoice_no`: expected `SI-2026-0036`, got `None`
- `date`: expected `2026-11-20`, got `None`
- `place_of_supply`: expected `27`, got `None`
- `taxable_total`: expected `195334.65`, got `None`
- `cgst`: expected `0.00`, got `None`
- `sgst`: expected `0.00`, got `None`
- `igst`: expected `19238.34`, got `None`
- `grand_total`: expected `214572.99`, got `None`
- `line_count`: expected `10`, got `0`
- `line_hsn`: expected `['847455', '847456', '847457', '847458', '847459', '847460', '847461', '847462', '847463', '847464']`, got `[]`
- `line_quantity`: expected `['8', '6', '5', '1', '6', '6', '3', '3', '6', '3']`, got `[]`
- `line_rate`: expected `['5', '5', '0', '0', '18', '5', '18', '18', '0', '40']`, got `[]`
- `line_amount`: expected `['38319.92', '22132.86', '11704.00', '5161.56', '13518.66', '41443.32', '26812.38', '12931.83', '11919.54', '11390.58']`, got `[]`

```text
‘Supplier Supplier AAPFUOSSSE
‘Soper GOT SeAerLNSBary ZW
‘Buyer GSTIN.Z7aMCaTza4ctze
‘Document Pet 81-2028-o039
‘enue Duty 2020-17-20
Place al Supply 27
(am 1 Deseret, Product $ HSN. 847456
‘OBB Unt pain Pr. 4/8898 Daraunt 9 teh TeatesteaTeae
ftom 2 Destiptor: Product? HSN 84745@
(Unt Unit Price. 286881 Dpeount 00 Rte BK Tamla 221488
Reena Description; Praduct’ HSN BAP457
OY BUnit palit rice: 2340.80 DimeUnt 208 Rte Teal: 1770400
‘fom 4 Deseription: Prtuet ASN 847468
‘45 Un pea nk 6483 8 Deowunt 000 a OX Tale ay
Ham Descriptary Pratuct HSN 847 459
O86 Unit pet Pre: 2765.11 acon 0.00 Fats, 8 Tanabe 12518 68
‘tom Description: Product ll HSN B474aq
(Oy Unit paint Pree: 8807-27 Drcount 00 Fat 6% Taxa 4144.99
tem? Descriptor: Product? HSN 847401
‘SAE Go ent Pra 748 Keon 0 Fal 16% habe Pom 1298
‘tem Dotcriptor Preduct 8 Hsw Ba gap
FF Untt px Unit Pris 71081 Pscaunt 00a YX Tab 253% ba
‘fem Descriptor: Preduet 8 HSN 47409.
HB Unt pest Pie 688.5 acount 0 Fete 0% Table 11018
‘am 10 Doseription:Preiuet 18 HSN: 47454:
‘Sunt pest Orem a7RE Ba Daou 0.00 Reta: 0% Teable 1390.58
‘Asosmble Value 19533485
casroca
sistooa
Was yo2z0824
Grand You 21467269
```

### invoice-040.jpg — photo_jpeg, easy, dev
Mismatched fields: 15/15; OCR confidence: 23.423728813559322
- `supplier_gstin`: expected `02AAACG2115R1ZT`, got `None`
- `buyer_gstin`: expected `27AAPFU0939F1ZV`, got `None`
- `invoice_no`: expected `SI-2026-0040`, got `None`
- `date`: expected `2026-04-13`, got `None`
- `place_of_supply`: expected `27`, got `None`
- `taxable_total`: expected `93708.53`, got `None`
- `cgst`: expected `0.00`, got `None`
- `sgst`: expected `0.00`, got `None`
- `igst`: expected `3086.28`, got `None`
- `grand_total`: expected `96794.81`, got `None`
- `line_count`: expected `6`, got `0`
- `line_hsn`: expected `['847507', '847508', '847509', '847510', '847511', '847512']`, got `[]`
- `line_quantity`: expected `['4', '2', '4', '1', '9', '1']`, got `[]`
- `line_rate`: expected `['5', '5', '5', '5', '0', '18']`, got `[]`
- `line_amount`: expected `['8654.88', '18360.52', '21935.96', '4642.18', '37855.98', '2259.01']`, got `[]`

```text
Split Suppuer Aas yt¢q
SMralet STH OnMCa2 15m 27
Baer oN 27AsPF oscar ey
‘mica Na St20z6-9043
(rvcion Outs: maza.o4 ry
Pace Supply 27
"31 Eescton Pu HSN papggy
A Uni eters 218972 oeaone 00 Re 5% Tembie as 4
m2 dosha Predict HSw8i7608
Oy 2 ean Price 8 00.90, ent 800 FS tole eceap
"Sm Despont Sh marsog
AU ee Pc 695806 Cseounen 90 ete Tabi 21696 59
4am Deseripton: Praustsiswearsig
O87 Unie SUNT 28D acur toate g
"SME Oneeto Pas Hen 87634
8 Unit pea UritPric: azoe CRSPUNEO0N Rt Tae ase
{fam Doerr: Pre HSN Bar612
OF untae 22588 cunt ty Tie Toable: 2255.03
testis rte 37a@63
Sesto0g
s65Ta00
sr soa 28
Sri To oeragay
|
```

### invoice-042.jpg — photo_jpeg, hard, held_out
Mismatched fields: 15/15; OCR confidence: 36.68072289156626
- `supplier_gstin`: expected `04AABCT1332L1ZM`, got `None`
- `buyer_gstin`: expected `27AAACB1234C1ZF`, got `None`
- `invoice_no`: expected `SI-2026-0042`, got `None`
- `date`: expected `2026-04-16`, got `None`
- `place_of_supply`: expected `27`, got `None`
- `taxable_total`: expected `364878.33`, got `None`
- `cgst`: expected `0.00`, got `None`
- `sgst`: expected `0.00`, got `None`
- `igst`: expected `69956.68`, got `None`
- `grand_total`: expected `434835.01`, got `None`
- `line_count`: expected `8`, got `0`
- `line_hsn`: expected `['847533', '847534', '847535', '847536', '847537', '847538', '847539', '847540']`, got `[]`
- `line_quantity`: expected `['7', '8', '6', '5', '7', '8', '2', '7']`, got `[]`
- `line_rate`: expected `['0', '0', '5', '18', '18', '40', '5', '40']`, got `[]`
- `line_amount`: expected `['49594.09', '58936.72', '15180.48', '48453.50', '69213.69', '67062.16', '3949.66', '52488.03']`, got `[]`

```text
Supplion Supplier AAGCTIA321.
Soper GST baMacTiagaL yy
Suyer GSTIN: 27aAACATadCIZP
Document at 81-2076-0042
usu Dats 2026-0418
Place ot Suny 27
{tam 1 Description Product 4 HSN. 847693
(0% 7 Lint pain re: 798487 Dapaunt 190 Fee 0 Tame AGRA
{fem 2 Description: Product HSN 847534
(Oh Unit pcx Unit rie 7387.08 Discount 0.0 Rete, 0% Tambo 809572
Heed Description; Product HSN 847595:
OPA Unit posit Pre 2650.08 Dune. Ft Tain 18180 8
{fom 4 Description: Presuet 4HSN-847638
‘Os tnt pa nit; 9690.70 eouunt 0 a 18% Tumble 6
Hom Descriptir: Product HSN Ba7Say
‘OY¢7 Unit px Unt Pre: 888787 cui O00 Fat: T8 Tanabe eo2i3¢a
{tam € Detention: Product HSN: 847699
“O¥.4 Unit palin Price: 898277 Dissount 0100 Rate 40% Towne, 87082,18
‘tem? Descriptor Product? HEN 87609
‘OFF 2 Unt poe Union: 1874 CReaUnt 0 tsER Teen 384966
Nomi Oecripiors Preduct HSN Bar 49
(967 Unit. pox Unt Price: 7458.28 Discount 2.00 Fate: AK Tarabla: 6748803
Assembla Value 984078.34
casrocq
sasT.900
‘est sessge3
‘rand Totat a34805.0}
```

### invoice-045.jpg — photo_jpeg, hard, held_out
Mismatched fields: 15/15; OCR confidence: 35.00413223140496
- `supplier_gstin`: expected `07AAACG2115R1ZJ`, got `None`
- `buyer_gstin`: expected `27AAACB1234C1ZF`, got `ZIAAAGB2940126`
- `invoice_no`: expected `SI-2026-0045`, got `None`
- `date`: expected `2026-04-24`, got `None`
- `place_of_supply`: expected `27`, got `None`
- `taxable_total`: expected `383162.34`, got `None`
- `cgst`: expected `0.00`, got `None`
- `sgst`: expected `0.00`, got `None`
- `igst`: expected `44968.64`, got `None`
- `grand_total`: expected `428130.98`, got `None`
- `line_count`: expected `12`, got `0`
- `line_hsn`: expected `['847572', '847573', '847574', '847575', '847576', '847577', '847578', '847579', '847580', '847581', '847582', '847583']`, got `[]`
- `line_quantity`: expected `['9', '6', '6', '1', '2', '8', '4', '7', '9', '7', '4', '5']`, got `[]`
- `line_rate`: expected `['40', '18', '0', '0', '40', '18', '18', '40', '5', '0', '5', '0']`, got `[]`
- `line_amount`: expected `['32619.25', '16070.82', '56398.56', '2649.20', '9117.12', '58740.24', '33976.56', '13414.52', '46377.45', '69433.49', '20153.08', '24212.05']`, got `[]`

```text
“Suppl Suppor AMER? IER
‘Supplier GOTH O7AACGZT ERI ZS
Buyer GSTIN: ZIAAAGB2940126
Document Ast s-20760048
‘tou ete: 2070.04.94
toa of apy 2.
am 1 Dexctpton: Product t HSN-B 47572
RB Lln postin Pris, 3624 58 Cisink 07 Rts AON ambi 3261.95
{iam 2 Description: Product 2 HSN: e767
‘ot 8 Unit ers nt rcs 28787 acount 0.09 Pats 18% Traber tBgvtiad
{tema Deserption: Product HEN: B 47574
Se BU patron 926876 Gass 00 et: 08 Tabi SecBER
{tam 4 Donerption: Product 4A. 847675
(3 Unit ps Lint re 2068 20 set 0.00 sO Tomb 34020
{tam § Description: Product HSN: 847670
‘OMe 2Unl pesLinit Pree 4550. Bart a Re 408 Tame TP 12
‘iam 6 Desorption Product HEN: 847677
‘CBU Unt Pro'794259 amour Ake 18K Tab 6879 2%
am? Description Product? Msw-aa7é7e,
hr 4Unt pert Pie 8464 et 20 ke TON Tenn 7G
{fam 8 Description: Praiuctls HSN: 47673
OY 7 Unit pti Pre: 88.98 cunt O00 Ra 4m ex 134145
‘Rem Doueripion: Prducta HSN: 84759
Shy Unit pstmt Price 616305 Doeeunt 20 le 5 bie
{fam 10 Description: Prue 10 HSN 768
7 Unit feat Price: 887287 Decotnt 00 ate D8 Taare Epa 4e
ftom 41 Destription: Preduat 11 HSN:8 47609"
‘Oe 4Untt potinit rie: 6098.27 Dieount 09 Pats EX Taxabir 2916408
‘fom 42 Description: Praduet 12 HSN 847603
UB UNI Pint Pre: 484241 Daxount 000 Fae. 0% nai 242 72.5
‘Asoeatia Yatue 363192.34
‘cesrany
s5Tb00
fasraspege4
Giared Tout Aza 2098
```

## Commentary

70 of 150 invoices matched every reported field exactly. There were 884 field-level mismatches; OCR noise and parser misses are counted directly rather than corrected using expected values.

## Integration test exclusions (measurement limitations)

The strict `text_pdf` integration tier in `tests/integration/test_sample_set.py` expects 100% rule detection on selectable-text PDFs. Two `text_pdf` soft-duplicate (`DUPLICATE_SOFT`) cases are excluded from that strict assertion because their prior originals are `image_pdf` scans whose OCR output prevents reliable duplicate matching. **This is a measurement limitation caused by upstream OCR errors on the scanned originals, not a passing validation result:**

- **`invoice-148.pdf`** (`text_pdf`, `easy`, planted `DUPLICATE_SOFT`): Its prior original `invoice-096.pdf` (`image_pdf`, `hard`) is misread by Tesseract OCR (`Supplier GSTIN: 2088PFU09SOF1 Zo` instead of `20AAPFU0939F1Z9`, and `Issue Date: 2025-05-25` instead of `2025-08-25`). Because `DUPLICATE_SOFT` requires matching `supplier_gstin`, `invoice_date`, and `grand_total` on a prior invoice, the misread original cannot match `invoice-148.pdf`.
- **`invoice-150.pdf`** (`text_pdf`, `hard`, planted `DUPLICATE_SOFT`): Its prior original `invoice-098.pdf` (`image_pdf`, `medium`) fails OCR/parsing (`Dated: 2025-06-51` instead of `2025-05-31`, which fails `ExtractedInvoice` date validation and leaves the document in `failed` with no persisted `Invoice` row; OCR also reads `Supplier GSTIN: Z2RA8C B12540 1 2P` and truncates `Grand Total: 15047`). With no persisted prior invoice, `DUPLICATE_SOFT` cannot fire on `invoice-150.pdf`.

Both `invoice-096.pdf` and `invoice-098.pdf` remain in the integration run and are verified by the scanned-PDF safety invariants (no crash, no incorrect invoice marked `ready`, and readable failure/review reasons). All remaining `text_pdf` cases in the strict tier pass 100%.
