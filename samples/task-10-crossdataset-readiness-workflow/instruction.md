# Task: Cross-dataset readiness workflow

Use all three downloaded Kaggle datasets in `/workspace/data`: Hotel Booking Demand, Women’s E-Commerce Clothing Reviews, and Pokemon Images Dataset.

Create `dataset_readiness_inventory.json` with total file counts, total size, CSV profiles, and image profile. Create `dataset_file_summary.csv` with file type counts and total sizes.

This task checks whether the agent can perform a cross-dataset data readiness audit without making up data or splits.

Verifier note: the deterministic reward emphasizes data-science correctness (the right rows, aggregations, metrics, and values) over cosmetic schema choices. Extra columns and common aliases are allowed; invented data, missing artifacts, wrong row sets, or materially wrong numbers fail.
