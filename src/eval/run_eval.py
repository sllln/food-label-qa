"""Run methods on the data set and save every raw response.   Owner: Evaluation

    python -m src.eval.run_eval --methods ocr_llm vlm --split test
    python -m src.eval.run_eval --methods mock --split dev --limit 5     # quick check
    python -m src.eval.run_eval --resume <run_id>                        # continue a stopped run

Running and scoring are separate (protocol §5.1): this script only calls the
methods and writes results/raw/<run_id>.jsonl (one line per question x method)
plus <run_id>.meta.json. Scoring is done by `python -m src.eval.report`.

It calls `answer_question()` directly - the same code as the demo - not the HTTP API.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Optional

from src.pipelines import get_pipeline
from src.service import answer_question
from src.utils.images import validate_image

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATA = ROOT / "data"
DEFAULT_OUT = ROOT / "results" / "raw"

# Errors worth retrying: rate limits, server errors, timeouts, network (§5.4).
# Invalid JSON / schema errors are NOT retried - they count as failures.
TRANSIENT = re.compile(
    r"429|rate.?limit|resource.?exhausted|quota|overloaded|timed?.?out|timeout|"
    r"\b50[0234]\b|service.?unavailable|internal.?server|connection|temporarily",
    re.IGNORECASE,
)
MAX_RETRIES = 3


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def file_sha256(*paths: Path) -> str:
    h = hashlib.sha256()
    for p in paths:
        h.update(p.read_bytes())
    return h.hexdigest()[:16]


def git_info() -> dict:
    def git(*args: str) -> str:
        try:
            return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True,
                                  check=True).stdout.strip()
        except (OSError, subprocess.CalledProcessError):
            return ""
    dirty = git("status", "--porcelain", "--", "src", "config")
    return {"commit": git("rev-parse", "HEAD"), "branch": git("rev-parse", "--abbrev-ref", "HEAD"),
            "uncommitted_code_changes": bool(dirty)}


def is_transient(error: Optional[str]) -> bool:
    return bool(error) and bool(TRANSIENT.search(error))


def select_questions(data_dir: Path, split: str, limit: Optional[int]) -> tuple[list[dict], dict]:
    gts = {g["image_id"]: g for g in load_jsonl(data_dir / "ground_truth.jsonl") if g["split"] == split}
    qs = [q for q in load_jsonl(data_dir / "questions.jsonl") if q["image_id"] in gts]
    if limit:
        qs = qs[:limit]
    return qs, gts


def check_inputs(methods: list[str], qs: list[dict], gts: dict, data_dir: Path) -> None:
    """Fail before any API call if a method is not ready or an image is unusable."""
    for m in methods:
        if not get_pipeline(m).ready:
            sys.exit(f"method '{m}' is not ready (ready = False in its pipeline)")
    bad = []
    for image_id in sorted({q["image_id"] for q in qs}):
        path = data_dir / gts[image_id]["file"]
        try:
            validate_image(path.read_bytes())
        except Exception as e:  # noqa: BLE001
            bad.append(f"{image_id}: {type(e).__name__}: {e}")
    if bad:
        sys.exit("unusable images (tell the data engineer):\n  " + "\n  ".join(bad))


def call_with_retries(fn: Callable[[], dict], sleep: Callable[[float], None] = time.sleep,
                      errors: Optional[list] = None) -> tuple[dict, int]:
    """Call `fn` (returns a QueryResponse dict); retry transient errors with backoff.
    The error of every retried attempt is appended to `errors`, so the report can say
    how many retries there were and why (§5.4)."""
    attempt = 0
    while True:
        attempt += 1
        resp = fn()
        if resp.get("ok") or not is_transient(resp.get("error")) or attempt > MAX_RETRIES:
            return resp, attempt
        if errors is not None:
            errors.append((resp.get("error") or "")[:300])
        sleep(2 ** attempt)  # 2, 4, 8 s


def run(methods: list[str], split: str, data_dir: Path = DEFAULT_DATA, out_dir: Path = DEFAULT_OUT,
        limit: Optional[int] = None, resume: Optional[str] = None,
        sleep: Callable[[float], None] = time.sleep) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)

    if resume:
        meta = json.loads((out_dir / f"{resume}.meta.json").read_text(encoding="utf-8"))
        run_id, methods, split, limit = resume, meta["methods"], meta["split"], meta.get("limit")
        data_dir = Path(meta["data_dir"])
    else:
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        run_id = f"{stamp}_{split}_{'-'.join(methods)}"

    qs, gts = select_questions(data_dir, split, limit)
    if not qs:
        sys.exit(f"no questions for split '{split}' in {data_dir}")
    check_inputs(methods, qs, gts, data_dir)

    raw_path = out_dir / f"{run_id}.jsonl"
    meta_path = out_dir / f"{run_id}.meta.json"
    done: set[tuple[str, str]] = set()
    if resume and raw_path.exists():
        for r in load_jsonl(raw_path):
            if not is_transient((r["response"] or {}).get("error")):
                done.add((r["question_id"], r["method"]))
        # keep only the finished rows; transient failures are run again
        kept = [r for r in load_jsonl(raw_path) if (r["question_id"], r["method"]) in done]
        raw_path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in kept), encoding="utf-8")
    else:
        meta = {
            "run_id": run_id,
            "started_at": datetime.now(timezone.utc).isoformat(),
            "methods": methods,
            "split": split,
            "limit": limit,
            "data_dir": str(data_dir),
            "data_sha256": file_sha256(data_dir / "ground_truth.jsonl", data_dir / "questions.jsonl"),
            "n_questions": len(qs),
            "n_images": len({q["image_id"] for q in qs}),
            "git": git_info(),
            "machine": {"platform": platform.platform(), "python": platform.python_version()},
            "contains_mock": "mock" in methods,
            "method_order": "rotated per question (protocol §4.2)",
        }
        meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")

    total = len(qs) * len(methods)
    images: dict[str, bytes] = {}
    with raw_path.open("a", encoding="utf-8") as out:
        for i, q in enumerate(qs):
            # rotate the order so no method always runs first (§4.2)
            k = i % len(methods)
            for method in methods[k:] + methods[:k]:
                if (q["question_id"], method) in done:
                    continue
                gt = gts[q["image_id"]]
                if q["image_id"] not in images:
                    images[q["image_id"]] = (data_dir / gt["file"]).read_bytes()
                image = images[q["image_id"]]
                started = datetime.now(timezone.utc).isoformat()
                retry_errors: list[str] = []
                resp, attempts = call_with_retries(
                    lambda: answer_question(image, q["question"], method,
                                            request_id=f"{run_id}:{q['question_id']}:{method}"
                                            ).model_dump(mode="json"),
                    sleep=sleep, errors=retry_errors,
                )
                row = {"run_id": run_id, "question_id": q["question_id"], "image_id": q["image_id"],
                       "method": method, "started_at": started, "attempts": attempts,
                       "retry_errors": retry_errors, "response": resp}
                out.write(json.dumps(row, ensure_ascii=False) + "\n")
                out.flush()  # a crash must not lose finished calls
                done.add((q["question_id"], method))
                status = "ok" if resp["ok"] else f"FAIL ({(resp.get('error') or '')[:60]})"
                print(f"[{len(done)}/{total}] {q['question_id']:<14} {method:<10} "
                      f"{resp['metrics']['total_ms']:>8.0f} ms  {status}", flush=True)

    print(f"\nraw results: {raw_path.relative_to(ROOT) if raw_path.is_relative_to(ROOT) else raw_path}")
    print(f"next: python -m src.eval.report {raw_path.relative_to(ROOT) if raw_path.is_relative_to(ROOT) else raw_path}")
    return raw_path


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--methods", nargs="+", help="e.g. ocr_llm vlm (see src/pipelines/__init__.py)")
    ap.add_argument("--split", choices=["dev", "test"], default="dev")
    ap.add_argument("--data-dir", type=Path, default=DEFAULT_DATA)
    ap.add_argument("--out-dir", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--limit", type=int, help="only the first N questions (for quick checks)")
    ap.add_argument("--resume", metavar="RUN_ID", help="continue a stopped run")
    args = ap.parse_args()
    if not args.resume and not args.methods:
        ap.error("--methods is required (or --resume RUN_ID)")
    if args.methods and "mock" in args.methods and args.split == "test":
        print("WARNING: mock answers are fake; never use these numbers in the report.\n")
    run(args.methods or [], args.split, args.data_dir.resolve(), args.out_dir.resolve(),
        args.limit, args.resume)


if __name__ == "__main__":
    main()
