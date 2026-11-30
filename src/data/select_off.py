"""Copy chosen Open Food Facts candidates into data/images/ with the next free
off_XXXX.jpg names, and record where each one came from.

Usage:
    python src/data/select_off.py cand_0012 cand_0045 cand_0101

For every image it appends one row to data/off_selection.csv:
    image_id, candidate_file, barcode, source_url
Numbering continues from the highest off_XXXX.jpg already in data/images/.
"""

from __future__ import annotations

import argparse
import csv
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
IMAGES = ROOT / "data" / "images"
LOG = ROOT / "data" / "off_selection.csv"


def next_index() -> int:
    nums = [int(m.group(1)) for p in IMAGES.glob("off_*.jpg") if (m := re.fullmatch(r"off_(\d{4})\.jpg", p.name))]
    return max(nums, default=0) + 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("names", nargs="+", help="candidate names, e.g. cand_0012")
    ap.add_argument("--candidates", default=str(ROOT.parent / "off_candidates"))
    args = ap.parse_args()

    cand_dir = Path(args.candidates)
    with open(cand_dir / "candidates.csv", encoding="utf-8") as f:
        info = {Path(r["candidate_file"]).stem: r for r in csv.DictReader(f)}

    already = set()
    if LOG.exists():
        with open(LOG, encoding="utf-8") as f:
            already = {Path(r["candidate_file"]).stem for r in csv.DictReader(f)}

    names = [Path(n).stem for n in args.names]
    for n in names:
        if n not in info:
            print(f"not in candidates.csv: {n}")
            return 1
        if n in already:
            print(f"already selected earlier: {n}")
            return 1

    IMAGES.mkdir(parents=True, exist_ok=True)
    new_log = not LOG.exists()
    i = next_index()
    with open(LOG, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        if new_log:
            w.writerow(["image_id", "candidate_file", "barcode", "source_url"])
        for n in names:
            image_id = f"off_{i:04d}"
            shutil.copy(cand_dir / "images" / f"{n}.jpg", IMAGES / f"{image_id}.jpg")
            r = info[n]
            w.writerow([image_id, f"{n}.jpg", r["barcode"], r["image_url"]])
            print(f"{n}.jpg -> data/images/{image_id}.jpg   barcode={r['barcode']}")
            i += 1
    print(f"recorded in {LOG.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
