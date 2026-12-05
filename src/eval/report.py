"""Score a saved run and write the result tables.   Owner: Evaluation

    python -m src.eval.report results/raw/<run_id>.jsonl

Writes results/reports/<run_id>/:
    summary.md        tables for the report (heading 5) and the slides
    summary.json      the same numbers, machine-readable (for the final number check)
    per_question.csv  every question x method with its score
    failures.csv      wrong answers and errors (for Limitations / error analysis)

Scoring uses the CURRENT data files, so a corrected ground-truth record is
applied to every method at once (protocol §5.6). A warning is printed if the
data changed since the run.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
from collections import Counter
from pathlib import Path
from typing import Optional

from src.eval.metrics import (
    NUTRITION_FIELDS,
    compare_methods,
    has_unparsed_lt,
    question_tags,
    score_answer,
    score_extraction,
    summarize,
)
from src.eval.run_eval import ROOT, file_sha256, load_jsonl

MIN_GROUP = 10  # groups smaller than this are marked (§5.1)


# ---------------------------------------------------------------------------
# Scoring
# ---------------------------------------------------------------------------


def score_run(raw_path: Path, data_dir: Optional[Path] = None) -> tuple[dict, list[dict], list[str]]:
    meta_path = raw_path.parent / f"{raw_path.stem}.meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
    if data_dir is None:
        # The run stores the absolute data path of the computer it ran on. On another computer
        # (or a fresh clone) that path does not exist: use the repository's data/ folder. The
        # data hash check below still warns if those files differ from the ones that were run.
        stored = Path(meta["data_dir"]) if meta.get("data_dir") else None
        data_dir = stored if stored is not None and stored.exists() else ROOT / "data"
    gts = {g["image_id"]: g for g in load_jsonl(data_dir / "ground_truth.jsonl")}
    qs = {q["question_id"]: q for q in load_jsonl(data_dir / "questions.jsonl")}

    warnings: list[str] = []
    if meta.get("contains_mock"):
        warnings.append("MOCK METHOD IN THIS RUN: its answers are fake. Never use these numbers in the report.")
    if meta.get("split") != "test":
        warnings.append(f"Split is '{meta.get('split')}', not 'test': not for final results.")
    if meta.get("limit"):
        warnings.append(f"Run limited to the first {meta['limit']} questions.")
    if meta.get("git", {}).get("uncommitted_code_changes"):
        warnings.append("The code had uncommitted changes when this run started (not traceable to a commit).")
    now_hash = file_sha256(data_dir / "ground_truth.jsonl", data_dir / "questions.jsonl")
    if meta.get("data_sha256") and meta["data_sha256"] != now_hash:
        warnings.append("Data files changed since the run: scored with the current ground truth.")

    rows, missing = [], 0
    for raw in load_jsonl(raw_path):
        q = qs.get(raw["question_id"])
        gt = gts.get(raw["image_id"])
        if q is None or gt is None:
            missing += 1
            continue
        resp = raw["response"]
        rows.append({
            "question_id": raw["question_id"],
            "image_id": raw["image_id"],
            "method": raw["method"],
            "attempts": raw.get("attempts", 1),
            "retry_errors": raw.get("retry_errors") or [],
            "question": q["question"],
            "category": q["category"],
            "expected": q["expected"],
            "source": gt["source"],
            "label_language": gt["label"].get("label_language") or "unknown",
            "hard_case_tags": gt.get("hard_case_tags") or [],
            "tags": question_tags(q, gt),
            "response": resp,
            "answer": score_answer(q["expected"], resp),
            "extraction": score_extraction(gt, resp),
        })
    if missing:
        warnings.append(f"{missing} raw rows skipped: their question or image is no longer in the data.")

    used = {r["image_id"] for r in rows}
    lt_unparsed = sorted(i for i in used if has_unparsed_lt(gts[i].get("notes")))
    if lt_unparsed:
        warnings.append("Notes mention a '<' value but not in the agreed 'lt: field' format, so the field "
                        "IS scored: " + ", ".join(lt_unparsed))
    retried = sum(1 for r in rows if r["attempts"] > 1)
    if retried:
        warnings.append(f"{retried} calls needed retries after transient errors (§5.4).")
    return meta, rows, warnings


def group_rows(rows: list[dict]) -> dict[str, dict[str, list[dict]]]:
    """{group name: {group value: rows}} for the breakdown tables (§5.1)."""
    groups: dict[str, dict[str, list[dict]]] = {
        "category": {}, "source": {}, "label_language": {}, "hard_case": {}, "special": {},
    }
    for r in rows:
        groups["category"].setdefault(r["category"], []).append(r)
        groups["source"].setdefault(r["source"], []).append(r)
        groups["label_language"].setdefault(r["label_language"], []).append(r)
        for t in r["hard_case_tags"] or ["(none)"]:
            groups["hard_case"].setdefault(t, []).append(r)
        for t in r["tags"]:
            groups["special"].setdefault(t, []).append(r)
    return groups


def by_method(rows: list[dict]) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    for r in rows:
        out.setdefault(r["method"], []).append(r)
    return out


def field_accuracy(rows: list[dict]) -> dict[str, dict]:
    """Per nutrition field: correct / (fields with a value on the label)."""
    out = {}
    for f in NUTRITION_FIELDS:
        c = Counter(r["extraction"]["fields"][f] for r in rows)
        n = c["correct"] + c["wrong"] + c["missed"] + c["error"]
        out[f] = {"value": c["correct"] / n if n else None, "n": n, "fabricated": c["fabricated"]}
    return out


def _extraction_key(resp: dict) -> str:
    """Canonical form of one response's extraction, to compare answers on the same image."""
    e = resp["output"]["extraction"]
    return json.dumps({
        "reference_unit": e.get("reference_unit"),
        "nutrition": {f: e.get("nutrition", {}).get(f) for f in NUTRITION_FIELDS},
        "allergens": sorted(e.get("allergens") or []),
        "may_contain": sorted(e.get("may_contain") or []),
    }, sort_keys=True)


def extraction_consistency(rows: list[dict]) -> dict:
    """Protocol §7.7: each answer's extraction is scored on its own; here we note how often the
    answers on the SAME image disagree. Only images with >= 2 valid responses count."""
    per_image: dict[str, set[str]] = {}
    for r in rows:
        resp = r["response"]
        if resp and resp.get("ok") and resp.get("output"):
            per_image.setdefault(r["image_id"], set()).add(_extraction_key(resp))
    counts = Counter(r["image_id"] for r in rows if r["response"] and r["response"].get("ok")
                     and r["response"].get("output"))
    eligible = [i for i, c in counts.items() if c >= 2]
    inconsistent = sorted(i for i in eligible if len(per_image[i]) > 1)
    return {"n_images": len(eligible), "inconsistent": len(inconsistent), "image_ids": inconsistent}


def _error_kind(error: str) -> str:
    e = error.lower()
    if re.search(r"429|rate.?limit|resource.?exhausted|quota", e):
        return "429 rate limit / quota"
    if re.search(r"503|unavailable|overloaded", e):
        return "503 unavailable / overloaded"
    if re.search(r"\b50[024]\b|internal.?server", e):
        return "other 5xx server error"
    if re.search(r"timed?.?out|timeout", e):
        return "timeout"
    if "connection" in e:
        return "connection"
    return "other"


def retry_summary(rows: list[dict]) -> dict:
    """Protocol §5.4: how many calls needed retries, why, and how many still failed."""
    kinds = Counter(_error_kind(e) for r in rows for e in r.get("retry_errors") or [])
    return {
        "calls": len(rows),
        "calls_retried": sum(1 for r in rows if r["attempts"] > 1),
        "retries": sum(r["attempts"] - 1 for r in rows),
        "failed_after_retries": sum(1 for r in rows if r["attempts"] > 1 and not (r["response"] or {}).get("ok")),
        "reasons": dict(kinds.most_common()),
    }


def build_report(meta: dict, rows: list[dict], warnings: list[str]) -> dict:
    methods = list(dict.fromkeys(meta.get("methods") or [r["method"] for r in rows]))
    per_m = by_method(rows)
    overall = {m: summarize(per_m.get(m, [])) for m in methods}
    groups = {
        g: {v: {m: summarize([r for r in vr if r["method"] == m]) for m in methods}
            for v, vr in sorted(values.items())}
        for g, values in group_rows(rows).items()
    }
    pairwise = []
    for i, a in enumerate(methods):
        for b in methods[i + 1:]:
            pairwise.append({"a": a, "b": b, **compare_methods(per_m.get(a, []), per_m.get(b, []))})
    for m in methods:
        o = overall[m]
        acc = o["accuracy"]["value"]
        # what one CORRECT answer costs: a cheap method that is often wrong is not cheap
        o["cost_usd_per_correct"] = (o["cost_usd_per_query"] / acc
                                     if o["cost_usd_per_query"] is not None and acc else None)
        if overall[m]["cost_usd_per_query"] is None and per_m.get(m):
            warnings.append(f"Cost unknown for '{m}': a model price is missing in config/pricing.json.")
    return {
        "meta": meta, "warnings": warnings, "methods": methods, "overall": overall,
        "fields": {m: field_accuracy(per_m.get(m, [])) for m in methods},
        "consistency": {m: extraction_consistency(per_m.get(m, [])) for m in methods},
        "retries": {m: retry_summary(per_m.get(m, [])) for m in methods},
        "groups": groups, "pairwise": pairwise,
    }


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------


def _pct(rate: Optional[dict], ci: bool = True) -> str:
    if not rate or rate.get("value") is None:
        return "–"
    s = f"{100 * rate['value']:.1f} %"
    if ci and rate.get("ci_low") is not None:
        s += f" [{100 * rate['ci_low']:.0f}–{100 * rate['ci_high']:.0f}]"
    return s + f" ({rate['k']}/{rate['n']})"


def _num(x: Optional[float], fmt: str = "{:.0f}") -> str:
    return "–" if x is None else fmt.format(x)


def _prf(d: dict) -> str:
    f = lambda v: "–" if v is None else f"{v:.2f}"  # noqa: E731
    return f"{f(d['precision'])} / {f(d['recall'])} / {f(d['f1'])}"


def _table(header: list[str], rows: list[list[str]]) -> str:
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    lines += ["| " + " | ".join(r) + " |" for r in rows]
    return "\n".join(lines)


def to_markdown(rep: dict) -> str:
    meta, methods, ov = rep["meta"], rep["methods"], rep["overall"]
    out = [f"# Evaluation results – `{meta.get('run_id', '?')}`", ""]
    out += [
        f"- Split: **{meta.get('split')}** · questions: {meta.get('n_questions')} · images: {meta.get('n_images')}",
        f"- Methods: {', '.join(methods)}",
        f"- Run started: {meta.get('started_at')} · commit `{meta.get('git', {}).get('commit', '')[:10]}`"
        f" · data `{meta.get('data_sha256')}` · {meta.get('machine', {}).get('platform', '')}",
        "- Rates: value [95 % Wilson CI] (k/n). Scoring rules: `docs/EVALUATION_PROTOCOL.md`.",
        "",
    ]
    if rep["warnings"]:
        out += ["## ⚠ Warnings", ""] + [f"- {w}" for w in rep["warnings"]] + [""]

    H = ["Metric"] + methods
    out += ["## 1. Main results", "", _table(H, [
        ["Accuracy (all questions)"] + [_pct(ov[m]["accuracy"]) for m in methods],
        ["Accuracy (valid answers only)"] + [_pct(ov[m]["accuracy_on_valid"]) for m in methods],
        ["Valid JSON rate"] + [_pct(ov[m]["valid_json"]) for m in methods],
        ["Hallucination (unanswerable questions)"] + [_pct(ov[m]["hallucination_unanswerable"]) for m in methods],
        ["List answers, mean F1"] + [_num(ov[m]["list_f1_mean"], "{:.2f}") for m in methods],
    ]), ""]

    out += ["## 2. Label extraction", "", _table(H, [
        ["Nutrition field accuracy"] + [_pct(ov[m]["field_accuracy"]) for m in methods],
        ["Fabricated field values"] + [_pct(ov[m]["fabricated_fields"]) for m in methods],
        ["Reference unit (100g/100ml)"] + [_pct(ov[m]["reference_unit_accuracy"]) for m in methods],
        ["Allergens P / R / F1"] + [_prf(ov[m]["allergens"]) for m in methods],
        ["May contain P / R / F1"] + [_prf(ov[m]["may_contain"]) for m in methods],
        ["**Missed allergens (count)**"] + [str(ov[m]["missed_allergens"]) for m in methods],
        ["Warning recall (contains ∪ may contain)"] + [_pct(ov[m]["warning_recall"]) for m in methods],
        ["Images whose answers disagree on the extraction (§7.7)"]
        + [f"{rep['consistency'][m]['inconsistent']} of {rep['consistency'][m]['n_images']}" for m in methods],
    ]), ""]

    def field_cell(d: dict) -> str:
        acc = "–" if d["value"] is None else f"{100 * d['value']:.0f} % (n={d['n']})"
        return f"{acc}, fabricated {d['fabricated']}"

    out += ["### Accuracy per nutrition field", "", _table(
        ["Field"] + methods,
        [[f] + [field_cell(rep["fields"][m][f]) for m in methods] for f in NUTRITION_FIELDS]), ""]

    out += ["## 3. Speed and cost", "", _table(H, [
        ["Latency p50 (ms)"] + [_num(ov[m]["latency_ms"]["p50"]) for m in methods],
        ["Latency p95 (ms)"] + [_num(ov[m]["latency_ms"]["p95"]) for m in methods],
        ["Latency mean (ms)"] + [_num(ov[m]["latency_ms"]["mean"]) for m in methods],
        ["Stage means (ms)"] + [", ".join(f"{k} {v:.0f}" for k, v in ov[m]["stage_ms_mean"].items()) or "–"
                                for m in methods],
        ["Cost per query (USD)"] + [_num(ov[m]["cost_usd_per_query"], "{:.6f}") for m in methods],
        ["Cost per 1000 queries (USD)"] + [_num(ov[m]["cost_usd_per_1000"], "{:.3f}") for m in methods],
        ["Cost per correct answer (USD)"] + [_num(ov[m]["cost_usd_per_correct"], "{:.6f}") for m in methods],
        ["Tokens in / out (mean)"] + [f"{_num(ov[m]['tokens_in_mean'])} / {_num(ov[m]['tokens_out_mean'])}"
                                      for m in methods],
    ]), ""]

    rt = rep["retries"]
    out += ["### Retries after temporary API errors (§5.4)", "", _table(H, [
        ["Calls that needed a retry"] + [f"{rt[m]['calls_retried']} of {rt[m]['calls']}" for m in methods],
        ["Retries in total"] + [str(rt[m]["retries"]) for m in methods],
        ["Still failed after all retries"] + [str(rt[m]["failed_after_retries"]) for m in methods],
        ["Reasons"] + [", ".join(f"{k}: {v}" for k, v in rt[m]["reasons"].items())
                       or ("not recorded (older run)" if rt[m]["retries"] else "–") for m in methods],
    ]), "", "Retried calls are timed on their final attempt only; a call that still failed counts as wrong.", ""]

    if rep["pairwise"]:
        out += ["## 4. Is the accuracy difference significant? (McNemar, same questions)", "", _table(
            ["A", "B", "Questions", "Only A right", "Only B right", "p-value"],
            [[p["a"], p["b"], str(p["n_common"]), str(p["only_a_correct"]), str(p["only_b_correct"]),
              f"{p['p_value']:.3f}"] for p in rep["pairwise"]]), ""]

    titles = {"category": "question category", "source": "image source", "label_language": "label language",
              "hard_case": "hard-case tag", "special": "special groups (may_contain_only: §2.2)"}
    out += ["## 5. Accuracy by group", ""]
    for g, values in rep["groups"].items():
        if not values:
            continue
        rows_md = []
        for v, per in values.items():
            n = max((s["accuracy"]["n"] for s in per.values()), default=0)
            label = f"{v} ⚠ n<{MIN_GROUP}" if n < MIN_GROUP else v
            rows_md.append([label] + [_pct(per[m]["accuracy"], ci=False) for m in methods])
        out += [f"### By {titles.get(g, g)}", "", _table([g] + methods, rows_md), ""]
    return "\n".join(out)


def write_csvs(rows: list[dict], out_dir: Path) -> None:
    cols = ["question_id", "image_id", "method", "category", "source", "label_language", "hard_case_tags",
            "tags", "question", "expected", "predicted_type", "predicted_value", "predicted_unit", "correct",
            "hallucinated", "reason", "evidence", "ok", "error", "total_ms", "cost_usd", "attempts"]
    all_rows, fails = [], []
    for r in rows:
        resp = r["response"] or {}
        ans = (resp.get("output") or {}).get("answer") or {}
        line = {
            "question_id": r["question_id"], "image_id": r["image_id"], "method": r["method"],
            "category": r["category"], "source": r["source"], "label_language": r["label_language"],
            "hard_case_tags": ";".join(r["hard_case_tags"]), "tags": ";".join(r["tags"]),
            "question": r["question"], "expected": json.dumps(r["expected"]["value"], ensure_ascii=False),
            "predicted_type": ans.get("answer_type"),
            "predicted_value": json.dumps(ans.get("value"), ensure_ascii=False) if ans else "",
            "predicted_unit": ans.get("unit"), "correct": r["answer"]["correct"],
            "hallucinated": r["answer"]["hallucinated"], "reason": r["answer"]["reason"],
            "evidence": ans.get("evidence"), "ok": resp.get("ok"), "error": resp.get("error"),
            "total_ms": round(resp.get("metrics", {}).get("total_ms", 0)),
            "cost_usd": resp.get("metrics", {}).get("cost_usd"), "attempts": r["attempts"],
        }
        all_rows.append(line)
        if r["answer"]["correct"] is False:
            fails.append(line)
    for name, data in (("per_question.csv", all_rows), ("failures.csv", fails)):
        with (out_dir / name).open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=cols)
            w.writeheader()
            w.writerows(data)


def make_report(raw_path: Path, out_dir: Optional[Path] = None, data_dir: Optional[Path] = None) -> Path:
    meta, rows, warnings = score_run(raw_path, data_dir)
    rep = build_report(meta, rows, warnings)
    out_dir = out_dir or ROOT / "results" / "reports" / meta.get("run_id", raw_path.stem)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "summary.md").write_text(to_markdown(rep), encoding="utf-8")
    (out_dir / "summary.json").write_text(json.dumps(rep, indent=2, ensure_ascii=False, default=str),
                                          encoding="utf-8")
    write_csvs(rows, out_dir)
    return out_dir


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("raw", type=Path, help="results/raw/<run_id>.jsonl")
    ap.add_argument("--data-dir", type=Path, help="default: the data dir recorded in the run")
    ap.add_argument("--out-dir", type=Path)
    args = ap.parse_args()
    out = make_report(args.raw.resolve(), args.out_dir, args.data_dir)
    print(f"report: {out}")
    for w in json.loads((out / "summary.json").read_text(encoding="utf-8"))["warnings"]:
        print("WARNING:", w)


if __name__ == "__main__":
    main()
