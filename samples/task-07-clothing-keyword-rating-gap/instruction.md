# Task: Clothing keyword/rating gap audit

Use the real Women’s E-Commerce Clothing Reviews CSV. Identify product classes where complaint language appears despite ratings and recommendation patterns.

Complaint keywords are: return, returned, small, large, poor, cheap, disappointed, uncomfortable, scratchy.

Create `keyword_rating_gap.csv` by Department Name and Class Name for groups with at least 30 reviews. Include n_reviews, avg_rating, recommendation_rate, complaint_keyword_rate, and median_review_length. Also create `keyword_rating_gap_summary.json`.

Verifier note: the deterministic reward emphasizes data-science correctness (the right rows, aggregations, metrics, and values) over cosmetic schema choices. Extra columns and common aliases are allowed; invented data, missing artifacts, wrong row sets, or materially wrong numbers fail.
