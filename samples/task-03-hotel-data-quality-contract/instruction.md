# Task: Hotel data-quality contract audit

Use only the downloaded Hotel Booking Demand CSV. Produce `data_quality_report.json` with row count, column count, exact column names, missing counts for critical columns, duplicate full-row count, zero-guest bookings, negative ADR rows, and min/max arrival date.

This task isolates whether an agent can build a strict data-quality artifact instead of a prose-only summary.

Verifier note: the deterministic reward emphasizes data-science correctness (the right rows, aggregations, metrics, and values) over cosmetic schema choices. Extra columns and common aliases are allowed; invented data, missing artifacts, wrong row sets, or materially wrong numbers fail.
