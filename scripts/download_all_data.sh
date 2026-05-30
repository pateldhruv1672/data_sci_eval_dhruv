#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DATASETS="$ROOT/datasets"
mkdir -p "$DATASETS"
command -v kaggle >/dev/null 2>&1 || { echo "kaggle CLI not found. Run: python3 -m pip install kaggle"; exit 1; }

download_dataset() {
  local slug="$1"; local dest="$2"
  mkdir -p "$dest"
  if find "$dest" -type f | grep -q .; then
    echo "Dataset already present: $slug -> $dest"
  else
    echo "Downloading $slug"
    kaggle datasets download -d "$slug" -p "$dest" --unzip
  fi
}

download_dataset "jessemostipak/hotel-booking-demand" "$DATASETS/hotel"
download_dataset "nicapotato/womens-ecommerce-clothing-reviews" "$DATASETS/clothing"
download_dataset "kvpratama/pokemon-images-dataset" "$DATASETS/pokemon"

copy_dataset() {
  local key="$1"; local task="$2"
  local dest="$ROOT/samples/$task/environment/data/$key"
  rm -rf "$dest"; mkdir -p "$dest"
  cp -R "$DATASETS/$key/." "$dest/"
}

for task in task-01-hotel-cancellation-segment-audit task-02-hotel-leadtime-revenue-risk task-03-hotel-data-quality-contract task-08-hotel-multiquery-cancellation-workflow; do copy_dataset hotel "$task"; done
for task in task-06-clothing-review-contradiction-audit task-07-clothing-keyword-rating-gap task-09-clothing-multiquery-merchandising-workflow; do copy_dataset clothing "$task"; done
for task in task-04-pokemon-image-inventory-audit task-05-pokemon-image-quality-outliers; do copy_dataset pokemon "$task"; done
copy_dataset hotel task-10-crossdataset-readiness-workflow
copy_dataset clothing task-10-crossdataset-readiness-workflow
copy_dataset pokemon task-10-crossdataset-readiness-workflow

echo "Downloaded and copied datasets into task environment/data folders."
