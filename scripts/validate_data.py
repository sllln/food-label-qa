"""Check data/ground_truth.jsonl and data/questions.jsonl against the schema.

Usage:
    python scripts/validate_data.py                     # real files
    python scripts/validate_data.py --example           # the example files
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pydantic import ValidationError  # noqa: E402

from src.schemas import GroundTruthRecord, QuestionRecord  # noqa: E402


def _read(path: Path, model):
    records, errors = [], []
    for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            records.append(model.model_validate(json.loads(line)))
        except (json.JSONDecodeError, ValidationError) as e:
            errors.append(f"{path.name}:{i}: {e}")
    return records, errors


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--example", action="store_true")
    args = ap.parse_args()
    suffix = ".example.jsonl" if args.example else ".jsonl"
    gt_path = ROOT / "data" / f"ground_truth{suffix}"
    q_path = ROOT / "data" / f"questions{suffix}"

    errors: list[str] = []
    for p in (gt_path, q_path):
        if not p.exists():
            print(f"missing: {p.relative_to(ROOT)}")
            return 1
    gts, e1 = _read(gt_path, GroundTruthRecord)
    qs, e2 = _read(q_path, QuestionRecord)
    errors += e1 + e2

    ids = Counter(g.image_id for g in gts)
    errors += [f"duplicate image_id: {k}" for k, n in ids.items() if n > 1]
    qids = Counter(q.question_id for q in qs)
    errors += [f"duplicate question_id: {k}" for k, n in qids.items() if n > 1]
    errors += [f"{q.question_id}: unknown image_id {q.image_id}" for q in qs if q.image_id not in ids]
    if not args.example:
        errors += [
            f"{g.image_id}: file not found: data/{g.file}"
            for g in gts
            if not (ROOT / "data" / g.file).exists()
        ]

    print(f"images: {len(gts)}  (" + ", ".join(f"{k}={v}" for k, v in Counter(g.split for g in gts).items()) + ")")
    print("sources: " + ", ".join(f"{k}={v}" for k, v in Counter(g.source for g in gts).items()))
    print(f"questions: {len(qs)}  (" + ", ".join(f"{k}={v}" for k, v in Counter(q.category for q in qs).items()) + ")")
    if errors:
        print(f"\n{len(errors)} problem(s):")
        for e in errors:
            print("  -", e)
        return 1
    print("OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
