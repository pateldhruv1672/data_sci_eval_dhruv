# Hybrid Semantic Score Summary
Generated: 2026-05-30T03:44:46.395448+00:00

## Rule
Hybrid pass = deterministic reward pass OR semantic pass despite schema/path/format issues.
Semantic pass uses LLM-judge dimensions and ignores cosmetic schema mismatch only when numeric/data-science correctness is high.

## Aggregate
- Tasks: **10**
- Judged trials: **30**
- Deterministic trial passes: **4 / 30**
- Hybrid trial passes: **9 / 30**
- Hybrid pass@1: **3 / 10 = 30.0%**
- Hybrid pass@3: **5 / 10 = 50.0%**
- Mean LLM judge score: **0.536**
- Median LLM judge score: **0.490**

## Per-task hybrid results
| Task | t1 | t2 | t3 | hybrid pass@1 | hybrid pass@3 |
|---|---:|---:|---:|---:|---:|
| task-01-hotel-cancellation-segment-audit | 1 | 1 | 1 | 1 | 1 |
| task-02-hotel-leadtime-revenue-risk | 1 | 0 | 0 | 1 | 1 |
| task-03-hotel-data-quality-contract | 1 | 1 | 1 | 1 | 1 |
| task-04-pokemon-image-inventory-audit | 0 | 0 | 1 | 0 | 1 |
| task-05-pokemon-image-quality-outliers | 0 | 0 | 1 | 0 | 1 |
| task-06-clothing-review-contradiction-audit | 0 | 0 | 0 | 0 | 0 |
| task-07-clothing-keyword-rating-gap | 0 | 0 | 0 | 0 | 0 |
| task-08-hotel-multiquery-cancellation-workflow | 0 | 0 | 0 | 0 | 0 |
| task-09-clothing-multiquery-merchandising-workflow | 0 | 0 | 0 | 0 | 0 |
| task-10-crossdataset-readiness-workflow | 0 | 0 | 0 | 0 | 0 |

## Notes
This is a secondary semantic analysis. It does not modify Harbor reward.txt or deterministic pass@k.
Use it to discuss how many deterministic failures were mainly artifact-contract issues versus substantive DS errors.
