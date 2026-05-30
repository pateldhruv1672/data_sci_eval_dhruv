# LLM-as-Judge Score Summary
Generated: 2026-05-30T03:21:09+00:00
Judge model: `gemini/gemini-3.5-flash`
Trials expected per task: **3**

## Aggregate
- Judged trials: **30**
- Judge pass count: **5 / 30**
- Mean overall score: **0.536**
- Median overall score: **0.490**

## Per-trial judge scores
| Task | Trial | Det Reward | Judge Score | Judge Pass | Primary failure mode |
|---|---:|---:|---:|---:|---|
| task-01-hotel-cancellation-segment-audit | 1 | 1 | 0.850 | 1 | none |
| task-01-hotel-cancellation-segment-audit | 2 | 0 | 0.650 | 0 | JSON schema mismatch |
| task-01-hotel-cancellation-segment-audit | 3 | 1 | 0.800 | 1 | none |
| task-02-hotel-leadtime-revenue-risk | 1 | 0 | 0.550 | 0 | artifact_schema_noncompliance |
| task-02-hotel-leadtime-revenue-risk | 2 | 0 | 0.520 | 0 | schema_mismatch |
| task-02-hotel-leadtime-revenue-risk | 3 | 0 | 0.550 | 0 | schema_mismatch |
| task-03-hotel-data-quality-contract | 1 | 1 | 0.800 | 1 | none |
| task-03-hotel-data-quality-contract | 2 | 1 | 0.800 | 1 | none |
| task-03-hotel-data-quality-contract | 3 | 0 | 0.600 | 0 | schema_mismatch |
| task-04-pokemon-image-inventory-audit | 1 | 0 | 0.550 | 0 | metric_calculation_error |
| task-04-pokemon-image-inventory-audit | 2 | 0 | 0.450 | 0 | numeric_and_categorical_mismatch |
| task-04-pokemon-image-inventory-audit | 3 | 0 | 0.650 | 0 | Incorrect path formatting / prefix in relative_path column |
| task-05-pokemon-image-quality-outliers | 1 | 0 | 0.480 | 0 | schema_mismatch |
| task-05-pokemon-image-quality-outliers | 2 | 0 | 0.550 | 0 | Incorrect image subset selection or brightness calculation methodology, possibly due to alpha channel handling in PNGs. |
| task-05-pokemon-image-quality-outliers | 3 | 0 | 0.720 | 1 | missing_required_fields |
| task-06-clothing-review-contradiction-audit | 1 | 0 | 0.450 | 0 | schema_mismatch |
| task-06-clothing-review-contradiction-audit | 2 | 0 | 0.400 | 0 | schema_mismatch |
| task-06-clothing-review-contradiction-audit | 3 | 0 | 0.450 | 0 | Incorrect aggregation/schema in contradiction_summary.csv |
| task-07-clothing-keyword-rating-gap | 1 | 0 | 0.500 | 0 | numeric_correctness_below_threshold |
| task-07-clothing-keyword-rating-gap | 2 | 0 | 0.550 | 0 | Numeric mismatch in aggregations |
| task-07-clothing-keyword-rating-gap | 3 | 0 | 0.450 | 0 | numeric_mismatch |
| task-08-hotel-multiquery-cancellation-workflow | 1 | 0 | 0.350 | 0 | Schema mismatch and incorrect aggregation/formatting (e.g., missing YYYY-MM format for arrival_year_month in Q1). |
| task-08-hotel-multiquery-cancellation-workflow | 2 | 0 | 0.450 | 0 | schema_mismatch |
| task-08-hotel-multiquery-cancellation-workflow | 3 | 0 | 0.400 | 0 | Schema mismatch / missing required column |
| task-09-clothing-multiquery-merchandising-workflow | 1 | 0 | 0.450 | 0 | Schema mismatch and numeric calculation errors in the generated CSV artifacts. |
| task-09-clothing-multiquery-merchandising-workflow | 2 | 0 | 0.450 | 0 | Schema mismatch / incorrect column names |
| task-09-clothing-multiquery-merchandising-workflow | 3 | 0 | 0.300 | 0 | missing_artifacts |
| task-10-crossdataset-readiness-workflow | 1 | 0 | 0.450 | 0 | Schema mismatch / incorrect aggregation |
| task-10-crossdataset-readiness-workflow | 2 | 0 | 0.480 | 0 | Schema mismatch / missing fields |
| task-10-crossdataset-readiness-workflow | 3 | 0 | 0.420 | 0 | artifact_schema_mismatch |

The LLM judge is a secondary evaluation channel. It does not modify Harbor deterministic `reward.txt` or pass@k.
