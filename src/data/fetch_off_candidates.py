"""Download the Open Food Facts candidate images for the test set.

Source: Hugging Face dataset `openfoodfacts/nutrient-detection-layout`
(licence: CC-BY-SA-3.0), `test` split.

The images are saved OUTSIDE the repo (default: ../off_candidates/) together
with candidates.csv. You then look at the images, pick the ones you want and
copy them into data/images/ as off_0001.jpg, off_0002.jpg, ...

candidates.csv has a column `ingredients_visible_guess`: it is True when the
OCR tokens contain a word such as "ingredients", "ingrédients", "zutaten",
"içindekiler". It is only a hint for finding images that also show the
ingredient list (needed for allergen questions). Always check the image itself.

Usage (run locally, needs internet):
    pip install datasets
    python src/data/fetch_off_candidates.py
    python src/data/fetch_off_candidates.py --out ../off_candidates --split test
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

DATASET = "openfoodfacts/nutrient-detection-layout"

# Words that usually start an ingredient list or an allergen statement.
INGREDIENT_WORDS = (
    "ingredients", "ingredient", "ingrédients", "ingredientes", "ingredienti",
    "zutaten", "ingrediënten", "składniki", "içindekiler", "icindekiler",
    "allergens", "allergènes", "may contain", "peut contenir", "kann spuren",
)


def ingredients_visible_guess(tokens: list[str]) -> bool:
    text = " ".join(t.strip().lower() for t in tokens if t)
    return any(w in text for w in INGREDIENT_WORDS)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="../off_candidates", help="output folder (outside the repo)")
    ap.add_argument("--split", default="test", choices=["train", "test"])
    args = ap.parse_args()

    from datasets import load_dataset  # imported here so --help works without it

    out = Path(args.out)
    (out / "images").mkdir(parents=True, exist_ok=True)

    ds = load_dataset(DATASET, split=args.split)
    print(f"{DATASET} [{args.split}]: {len(ds)} rows")

    rows = []
    for i, ex in enumerate(ds):
        meta = ex.get("meta") or {}
        name = f"cand_{i:04d}.jpg"
        img = ex["image"].convert("RGB")
        img.save(out / "images" / name, quality=95)
        rows.append({
            "candidate_file": f"images/{name}",
            "barcode": meta.get("barcode"),
            "image_url": meta.get("image_url"),
            "width": img.width,
            "height": img.height,
            "ingredients_visible_guess": ingredients_visible_guess(ex.get("tokens") or []),
            "ocr_preview": " ".join((ex.get("tokens") or [])[:40]),
        })

    with open(out / "candidates.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    n_ing = sum(r["ingredients_visible_guess"] for r in rows)
    print(f"saved {len(rows)} images to {out / 'images'}")
    print(f"ingredients_visible_guess=True: {n_ing} (check each image by eye)")
    print(f"list: {out / 'candidates.csv'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
