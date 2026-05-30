# Task: Pokemon image quality outlier audit

Use the real image files. Create `image_quality_outliers.csv` containing the 10 darkest and 10 brightest images by RGB mean brightness. Columns must be `outlier_type,relative_path,width,height,brightness_mean,brightness_std,aspect_ratio`; outlier_type is `darkest` or `brightest`.

Also create `image_quality_summary.json` with total image count, square and non-square image counts, and the most common image size.

Verifier note: the deterministic reward emphasizes data-science correctness (the right rows, aggregations, metrics, and values) over cosmetic schema choices. Extra columns and common aliases are allowed; invented data, missing artifacts, wrong row sets, or materially wrong numbers fail.
