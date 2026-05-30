# Task: Clothing review contradiction audit

Use the real Women’s E-Commerce Clothing Reviews CSV. This is text + tabular: use both `Review Text` and structured `Rating` / `Recommended IND`.

A contradiction is either: high rating but not recommended (`Recommended IND=0` and `Rating>=4`) or low rating but recommended (`Recommended IND=1` and `Rating<=2`).

Create `contradiction_summary.csv`, `contradiction_examples.csv` with the first 25 contradiction examples by source row id, and `contradiction_report.json`. Use the requested schemas where possible. The verifier accepts harmless naming aliases but requires the correct contradiction definitions, rows, and counts.

Verifier note: the deterministic reward emphasizes data-science correctness (the right rows, aggregations, metrics, and values) over cosmetic schema choices. Extra columns and common aliases are allowed; invented data, missing artifacts, wrong row sets, or materially wrong numbers fail.
