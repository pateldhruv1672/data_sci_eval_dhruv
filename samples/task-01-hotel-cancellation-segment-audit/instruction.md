# Task: Hotel cancellation segment audit

Use the real Kaggle Hotel Booking Demand data in `/workspace/data`. Do not invent rows, labels, or splits.

Create:
1. `segment_cancellation_audit.csv` with columns `hotel,deposit_type,market_segment,bookings,cancellations,cancellation_rate,avg_lead_time,avg_adr`. Group by hotel/deposit_type/market_segment. Include only groups with at least 50 bookings. Round rates/averages to 6 decimals. Sort by cancellation_rate descending, bookings descending.
2. `audit_summary.json` with total bookings, total cancellations, overall cancellation rate, number of segments evaluated, and the top-risk segment.

Use the requested filenames and columns where possible. The verifier focuses on correct computations and row sets; harmless aliases are tolerated, but missing artifacts or wrong values fail.

Verifier note: the deterministic reward emphasizes data-science correctness (the right rows, aggregations, metrics, and values) over cosmetic schema choices. Extra columns and common aliases are allowed; invented data, missing artifacts, wrong row sets, or materially wrong numbers fail.
