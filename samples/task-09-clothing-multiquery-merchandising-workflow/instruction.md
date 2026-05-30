# Task: Clothing multi-query merchandising workflow

Use the real Women’s E-Commerce Clothing Reviews dataset. Complete all subqueries:

1. `q1_department_health.csv`: review count, average rating, recommendation rate, and negative-signal rate by department.
2. `q2_low_recommendation_classes.csv`: 15 lowest recommendation product classes among classes with at least 40 reviews.
3. `q3_department_complaint_keywords.csv`: top 3 negative keywords per department.
4. `final_merchandising_audit.json`: identify the worst class and include the negative keyword list.

Do not write only a narrative. The structured artifacts are required; harmless column-name aliases are tolerated, but incorrect groupings or metrics fail.

Verifier note: the deterministic reward emphasizes data-science correctness (the right rows, aggregations, metrics, and values) over cosmetic schema choices. Extra columns and common aliases are allowed; invented data, missing artifacts, wrong row sets, or materially wrong numbers fail.
