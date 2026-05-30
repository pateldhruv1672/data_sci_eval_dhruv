# Task: Pokemon image inventory audit

Use the real downloaded Pokemon image dataset in `/workspace/data`. Do not create or alter images.

Create `image_inventory.csv` with one row per image and columns `relative_path,width,height,mode,has_alpha,file_size_bytes,sha256_prefix,brightness_mean`. Use Pillow and compute brightness from RGB pixels.

Create `image_summary.json` with image count, mode counts, alpha-image count, min/max dimensions, and median brightness.

Verifier note: the deterministic reward emphasizes data-science correctness (the right rows, aggregations, metrics, and values) over cosmetic schema choices. Extra columns and common aliases are allowed; invented data, missing artifacts, wrong row sets, or materially wrong numbers fail.
