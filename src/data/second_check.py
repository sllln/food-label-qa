"""Second-annotator check.
    python src/data/second_check.py template off_0014 off_0015 ...
    python src/data/second_check.py compare
"""
from __future__ import annotations
import csv, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from src.schemas import normalize_allergen  # noqa: E402

SHEET = ROOT / "data" / "second_check.csv"
NUM = ["energy_kcal", "energy_kj", "fat_g", "saturated_fat_g", "carbohydrate_g",
       "sugars_g", "fiber_g", "protein_g", "salt_g"]
LISTS = ["allergens", "may_contain"]


def load_gt():
    out = {}
    for line in (ROOT / "data" / "ground_truth.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            r = json.loads(line)
            out[r["image_id"]] = r["label"]
    return out


def template(ids):
    gt = load_gt()
    missing = [i for i in ids if i not in gt]
    if missing:
        sys.exit(f"not in ground_truth.jsonl: {missing}")
    with open(SHEET, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["image_id"] + NUM + LISTS)
        for i in ids:
            w.writerow([i] + [""] * (len(NUM) + len(LISTS)))
    print(f"written {SHEET.relative_to(ROOT)} ({len(ids)} images)")


def num(v):
    v = (v or "").strip().replace(",", ".")
    return None if v == "" else float(v)


def lst(v):
    return {normalize_allergen(x) for x in (v or "").split(";") if x.strip()}


def compare():
    gt = load_gt()
    rows = list(csv.DictReader(open(SHEET, encoding="utf-8-sig")))
    total = agree = 0
    diffs = []
    for r in rows:
        g = gt[r["image_id"]]
        for k in NUM:
            a, b = g["nutrition"][k], num(r[k])
            total += 1
            same = (a is None and b is None) or (a is not None and b is not None and abs(a - b) < 1e-9)
            agree += same
            if not same:
                diffs.append((r["image_id"], k, a, b))
        for k in LISTS:
            a, b = {normalize_allergen(x) for x in g[k]}, lst(r[k])
            total += 1
            agree += a == b
            if a != b:
                diffs.append((r["image_id"], k, sorted(x.value for x in a), sorted(x.value for x in b)))
    print(f"images: {len(rows)}   fields: {total}   agreed: {agree}   disagreed: {total - agree}"
          f"   agreement: {agree / total:.1%}")
    for d in diffs:
        print(f"  {d[0]:9} {d[1]:16} ground_truth={d[2]}   second={d[3]}")


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "template":
        template(sys.argv[2:])
    elif len(sys.argv) == 2 and sys.argv[1] == "compare":
        compare()
    else:
        print(__doc__)
