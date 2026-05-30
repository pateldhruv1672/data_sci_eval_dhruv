# Eval Score Summary

Generated: 2026-05-30T03:10:11Z

## Aggregate

- Tasks: **10**
- Gemini trials per task expected: **3**
- Oracle checks passing: **10 / 10**
- Nop checks passing: **10 / 10**
- pass@1: **2 / 10 = 20.0%**
- pass@3: **2 / 10 = 20.0%**
- Trial-level Gemini success rate: **4 / 30 observed trials = 13.3%**

## Per-task results

| Task | Oracle | Nop | Gemini t1 | Gemini t2 | Gemini t3 | pass@1 | pass@3 |
|---|---|---|---|---|---|---|---|
| task-01-hotel-cancellation-segment-audit | 1 | 0 | 1 | 0 | 1 | 1 | 1 |
| task-02-hotel-leadtime-revenue-risk | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| task-03-hotel-data-quality-contract | 1 | 0 | 1 | 1 | 0 | 1 | 1 |
| task-04-pokemon-image-inventory-audit | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| task-05-pokemon-image-quality-outliers | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| task-06-clothing-review-contradiction-audit | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| task-07-clothing-keyword-rating-gap | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| task-08-hotel-multiquery-cancellation-workflow | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| task-09-clothing-multiquery-merchandising-workflow | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| task-10-crossdataset-readiness-workflow | 1 | 0 | 0 | 0 | 0 | 0 | 0 |

Legend: `1` = reward pass, `0` = reward fail, `missing` = no reward found, `cmdfail` = command exited nonzero, `multi` = conflicting reward files.
