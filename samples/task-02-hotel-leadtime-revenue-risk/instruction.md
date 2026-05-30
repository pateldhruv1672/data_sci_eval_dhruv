# Task: Hotel lead-time revenue risk

Use the real Hotel Booking Demand CSV. Do not create train/test splits.

Create `lead_time_risk.csv` by hotel and lead-time bands `00-07`, `08-30`, `31-90`, `91-180`, `181-plus`. Include bookings, cancellations, cancellation_rate, avg_total_nights, avg_adr, and gross_room_value where `gross_room_value = adr * (stays_in_week_nights + stays_in_weekend_nights)`.

Create `lead_time_summary.json` identifying the highest cancellation band and total gross room value. Round numeric rates/averages/sums to 6 decimals.

Verifier note: the deterministic reward emphasizes data-science correctness (the right rows, aggregations, metrics, and values) over cosmetic schema choices. Extra columns and common aliases are allowed; invented data, missing artifacts, wrong row sets, or materially wrong numbers fail.
