# Task: Hotel multi-query cancellation workflow

Answer all four subqueries from the real Hotel Booking Demand data and save every required artifact:

1. `q1_monthly_hotel_kpis.csv`: monthly bookings/cancellations/cancellation_rate/avg_adr by hotel.
2. `q2_country_risk_top20.csv`: top 20 countries by cancellation rate among countries with at least 100 bookings.
3. `q3_stay_length_risk.csv`: cancellation risk by hotel and total stay length for groups with at least 100 bookings.
4. `q4_special_requests_effect.csv`: cancellation rate by total_of_special_requests.
5. `final_cancellation_recommendation.json`: summarize the highest-risk month/hotel and country.

This is a DSAEval-style multi-query workflow task: missing one artifact or computing the wrong subquery fails. Harmless column-name aliases are tolerated.

Verifier note: the deterministic reward emphasizes data-science correctness (the right rows, aggregations, metrics, and values) over cosmetic schema choices. Extra columns and common aliases are allowed; invented data, missing artifacts, wrong row sets, or materially wrong numbers fail.
