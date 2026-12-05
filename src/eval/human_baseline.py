"""Human baseline (protocol §6): how fast and how well a person answers the same
questions by looking at the label photo, compared with the system.   Owner: Evaluation

1. Pick the items once with a fixed seed, then commit the file:
       python -m src.eval.human_baseline select --split test
2. Each participant answers in the browser (one session per person, code P1, P2, ...):
       streamlit run src/eval/human_baseline_app.py
3. Score the answers and compare with a system run that covers the same questions:
       python -m src.eval.human_baseline score results/raw/<run_id>.jsonl

Files:
    results/human_baseline_items.json      chosen images and questions (step 1)
    results/human_baseline.csv             raw answers and times, one row per answer (step 2)
    results/human_baseline_overrides.csv   optional manual fixes of the answer parser (see below)
    results/reports/human_baseline_<run_id>/   gain.md, gain.json, human_scored.csv (step 3)

Participants type free text. `parse_answer` turns it into the same Answer shape as
the system, and `score_answer` (the same rules as for the system) scores it. A
parser can misread free text, so every WRONG human answer is listed in
human_scored.csv for a check. If the text clearly states the expected answer (for
example "etikette görünmüyor" for "not on the label"), add a row to the overrides
file: participant,question_id,correct,note. Overrides fix parsing only, never
the content of an answer.
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import re
import statistics
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from src.eval.metrics import score_answer, turkish_lower, wilson_ci
from src.eval.report import score_run
from src.eval.run_eval import DEFAULT_DATA, ROOT, file_sha256, load_jsonl
from src.schemas import ALLERGEN_SYNONYMS

SEED = 20261201
N_IMAGES = 10
MIN_PARTICIPANTS = 3

RESULTS = ROOT / "results"
ITEMS_PATH = RESULTS / "human_baseline_items.json"
# One answers file per participant (answers_<code>.csv), so answers collected on different
# computers can be committed side by side without merge conflicts.
ANSWERS_DIR = RESULTS / "human_baseline"
OVERRIDES_PATH = RESULTS / "human_baseline_overrides.csv"

ANSWER_COLUMNS = ["participant", "session_started", "order", "question_id", "image_id", "practice",
                  "skipped", "answer_text", "ms", "recorded_at"]

# Shown with every question; it does not reveal the expected answer type.
ANSWER_HINT = ("Sayı soruluyorsa birimiyle yaz (ör. `2,5 g`). Evet/hayır sorusuna `evet` ya da `hayır` yaz. "
               "Liste soruluyorsa virgülle ayır (ör. `süt, fındık`), hiç yoksa `yok` yaz. "
               "**Etikette yazmıyorsa sadece `?` yaz.**")


# ---------------------------------------------------------------------------
# 1. Selecting the items
# ---------------------------------------------------------------------------


def select_items(gts: dict, qs: list[dict], split: str, n_images: int = N_IMAGES, seed: int = SEED) -> dict:
    """Pick `n_images` images of a split at random (fixed seed), in proportion to
    their source (Open Food Facts / own photo), plus one other image for a
    practice question. All scorable questions of the chosen images are used."""
    with_questions = {q["image_id"] for q in qs}
    pool = sorted(i for i, g in gts.items() if g["split"] == split and i in with_questions)
    if len(pool) < n_images + 1:
        raise ValueError(f"split '{split}' has {len(pool)} images with questions; need {n_images + 1}")

    by_source: dict[str, list[str]] = {}
    for i in pool:
        by_source.setdefault(gts[i]["source"], []).append(i)
    # proportional allocation, largest remainder first
    share = {s: n_images * len(v) / len(pool) for s, v in by_source.items()}
    alloc = {s: int(x) for s, x in share.items()}
    for s in sorted(share, key=lambda s: (alloc[s] - share[s], s))[: n_images - sum(alloc.values())]:
        alloc[s] += 1

    rng = random.Random(seed)
    chosen: list[str] = []
    for s in sorted(by_source):
        chosen += rng.sample(by_source[s], alloc[s])
    practice_image = rng.choice([i for i in pool if i not in chosen])

    scorable = [q for q in qs if q["expected"]["answer_type"] != "text"]
    return {
        "seed": seed,
        "split": split,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "image_ids": sorted(chosen),
        "question_ids": [q["question_id"] for q in scorable if q["image_id"] in chosen],
        "practice_question_id": next(q["question_id"] for q in scorable if q["image_id"] == practice_image),
        "source_counts": {s: alloc[s] for s in sorted(alloc)},
    }


def participant_order(items: dict, participant: str) -> list[str]:
    """Practice question first, then the questions in an order of their own for
    each participant (reproducible from the participant code)."""
    order = list(items["question_ids"])
    random.Random(f"{items['seed']}:{participant}").shuffle(order)
    return [items["practice_question_id"]] + order


# ---------------------------------------------------------------------------
# 2. Recording answers (used by the Streamlit app)
# ---------------------------------------------------------------------------


def answers_file(participant: str, answers_dir: Path = ANSWERS_DIR) -> Path:
    safe = re.sub(r"[^A-Za-z0-9_-]", "_", participant)
    return answers_dir / f"answers_{safe}.csv"


def append_answer(row: dict, path: Optional[Path] = None) -> None:
    """Write one answer at once, so a crash loses nothing.
    Default file: results/human_baseline/answers_<participant>.csv."""
    path = path or answers_file(str(row["participant"]))
    new = not path.exists()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=ANSWER_COLUMNS)
        if new:
            w.writeheader()
        w.writerow({k: row.get(k) for k in ANSWER_COLUMNS})


def load_answers(path: Path = ANSWERS_DIR) -> list[dict]:
    """Read one answers CSV, or every answers_*.csv in a folder."""
    if not path.exists():
        return []
    files = sorted(path.glob("answers_*.csv")) if path.is_dir() else [path]
    rows: list[dict] = []
    for p in files:
        with p.open(encoding="utf-8", newline="") as f:
            rows += list(csv.DictReader(f))
    return rows


def participants_done(path: Path = ANSWERS_DIR) -> set[str]:
    return {r["participant"] for r in load_answers(path)}


# ---------------------------------------------------------------------------
# 3. Reading free-text answers
# ---------------------------------------------------------------------------

_NOT_ON_LABEL = re.compile(
    r"^\?+$|etikette\s+(yok|yaz|belirt|görün)|yazm[ıi]yor|görünmüyor|belirtilmemiş|bilmiyorum|"
    r"bilinmiyor|not on (the )?label|unknown|^n/?a$"
)
_YES = {"evet", "var", "içeriyor", "içerir", "e", "yes", "y"}
_NO = {"hayır", "hayir", "yok", "içermiyor", "içermez", "h", "no", "n"}
_NONE = {"yok", "hiç", "hiçbiri", "hiçbir", "yok.", "-", "none", "no"}
_NUMBER = re.compile(r"(\d+(?:[.,]\d+)?)\s*([a-zµ]+)?")
_LIST_SPLIT = re.compile(r"\s*(?:,|;|/|\+|\bve\b|\band\b)\s*")


def parse_answer(text: str, expected_type: str) -> tuple[dict, bool]:
    """Free text -> (Answer-like dict, parsed_ok).

    `expected_type` only decides how a number / yes-no / list is read; it is
    never used to make an answer right. "?" always means "not on the label".
    Text that cannot be read becomes answer_type 'text', which scores as wrong.
    """
    t = turkish_lower(text or "").strip().rstrip(".!")
    unread = ({"answer_type": "text", "value": text, "unit": None}, False)
    if not t:
        return unread
    if _NOT_ON_LABEL.search(t):
        return {"answer_type": "not_on_label", "value": None, "unit": None}, True

    if expected_type == "number":
        nums = _NUMBER.findall(t)
        if len(nums) != 1:
            return unread
        value, unit = nums[0]
        return {"answer_type": "number", "value": float(value.replace(",", ".")), "unit": unit or None}, True

    if expected_type == "boolean":
        words = set(re.findall(r"[a-zçğıöşü]+", t))
        yes, no = bool(words & _YES), bool(words & _NO)
        if yes == no:
            return unread
        return {"answer_type": "boolean", "value": yes, "unit": None}, True

    if expected_type == "list":
        if t in _NONE:
            return {"answer_type": "list", "value": [], "unit": None}, True
        values = [v for v in _LIST_SPLIT.split(t) if v]
        known = all(v in ALLERGEN_SYNONYMS for v in values)
        return {"answer_type": "list", "value": values, "unit": None}, known

    # expected not_on_label: anything but "?" is an answer the label does not support
    return {"answer_type": "text", "value": text, "unit": None}, True


def _as_response(answer: dict) -> dict:
    return {"ok": True, "error": None, "output": {"extraction": None, "answer": {**answer, "text": "", "evidence": None}}}


# ---------------------------------------------------------------------------
# 4. Scoring and gain
# ---------------------------------------------------------------------------


def load_overrides(path: Path = OVERRIDES_PATH) -> dict[tuple[str, str], bool]:
    if not path.exists():
        return {}
    with path.open(encoding="utf-8", newline="") as f:
        return {(r["participant"], r["question_id"]): r["correct"].strip().lower() in {"true", "1", "yes", "evet"}
                for r in csv.DictReader(f)}


def score_human(answers: list[dict], qs: dict, items: dict, overrides: Optional[dict] = None,
                languages: Optional[dict] = None) -> list[dict]:
    """`languages`: image_id -> label language, for the per-language breakdown."""
    overrides = overrides or {}
    languages = languages or {}
    wanted = set(items["question_ids"])
    out = []
    for a in answers:
        if a["question_id"] not in wanted or a["practice"] == "True" or a["skipped"] == "True":
            continue
        q = qs[a["question_id"]]
        parsed, parsed_ok = parse_answer(a["answer_text"], q["expected"]["answer_type"])
        s = score_answer(q["expected"], _as_response(parsed))
        key = (a["participant"], a["question_id"])
        if key in overrides:
            s = {**s, "correct": overrides[key], "reason": "manual override (parser fix)"}
        out.append({
            "participant": a["participant"], "question_id": a["question_id"], "image_id": a["image_id"],
            "category": q["category"], "label_language": languages.get(a["image_id"], "unknown"),
            "question": q["question"],
            "expected": json.dumps(q["expected"]["value"], ensure_ascii=False),
            "answer_text": a["answer_text"], "parsed_type": parsed["answer_type"],
            "parsed_value": json.dumps(parsed["value"], ensure_ascii=False), "parsed_ok": parsed_ok,
            "correct": s["correct"], "hallucinated": s["hallucinated"], "reason": s["reason"],
            "ms": float(a["ms"]), "check": (not s["correct"]) and key not in overrides,
        })
    return out


def _rate(k: int, n: int) -> dict:
    lo, hi = wilson_ci(k, n) if n else (None, None)
    return {"value": k / n if n else None, "k": k, "n": n, "ci_low": lo, "ci_high": hi}


def _time(ms: list[float]) -> dict:
    return {"mean_ms": statistics.fmean(ms) if ms else None,
            "median_ms": statistics.median(ms) if ms else None, "n": len(ms)}


def _accuracy_by(rows: list[dict], key: str) -> dict[str, dict]:
    groups: dict[str, list[dict]] = {}
    for r in rows:
        groups.setdefault(r[key], []).append(r)
    return {g: _rate(sum(bool(r["correct"]) for r in v), len(v)) for g, v in sorted(groups.items())}


def _participant_summary(rows: list[dict]) -> dict:
    return {"accuracy": _rate(sum(bool(r["correct"]) for r in rows), len(rows)), "time": _time([r["ms"] for r in rows])}


def _by_language(rows: list[dict]) -> dict[str, dict]:
    """Accuracy and time per label language: is a foreign label slower for a person?"""
    langs = sorted({r["label_language"] for r in rows})
    return {lang: _participant_summary([r for r in rows if r["label_language"] == lang]) for lang in langs}


def compute_gain(human: list[dict], system_rows: list[dict], items: dict, run_meta: dict) -> dict:
    """Human vs each system method on the same questions (protocol §6)."""
    wanted = set(items["question_ids"])
    warnings = []
    participants = sorted({r["participant"] for r in human})
    if len(participants) < MIN_PARTICIPANTS:
        warnings.append(f"Only {len(participants)} participant(s); the protocol asks for at least {MIN_PARTICIPANTS}.")
    if run_meta.get("contains_mock"):
        warnings.append("MOCK METHOD IN THIS RUN: its answers are fake. Never use these numbers in the report.")
    if run_meta.get("split") != items["split"]:
        warnings.append(f"System run split '{run_meta.get('split')}' differs from the items split '{items['split']}'.")
    if items["split"] != "test":
        warnings.append(f"Items come from split '{items['split']}', not 'test': not for final results.")
    for p in participants:
        n = sum(r["participant"] == p for r in human)
        if n < len(wanted):
            warnings.append(f"Participant {p} has {n} of {len(wanted)} questions scored (skipped or unfinished).")
    to_check = sum(r["check"] for r in human)
    if to_check:
        warnings.append(f"{to_check} wrong human answers not yet checked for parser errors (column 'check').")

    # Questions about an allergen listed only under "may contain" (§2.2): the expected answer is
    # "yes". The system is told this rule; participants were not. Accuracy is also reported
    # without these questions, next to the main number (never instead of it).
    mco = sorted({r["question_id"] for r in system_rows
                  if r["question_id"] in wanted and "may_contain_only" in (r.get("tags") or [])})

    def acc_without_mco(rows: list[dict], correct) -> dict:
        kept = [r for r in rows if r["question_id"] not in mco]
        return _rate(sum(correct(r) for r in kept), len(kept))

    h_correct = sum(bool(r["correct"]) for r in human)
    h_time = _time([r["ms"] for r in human])
    h_unans = [r for r in human if r["category"] == "unanswerable"]
    out = {
        "items": {k: items[k] for k in ("seed", "split", "image_ids", "source_counts")} | {
            "n_questions": len(wanted)},
        "human": {
            "participants": participants,
            "n_answers": len(human),
            "accuracy": _rate(h_correct, len(human)),
            "accuracy_without_may_contain_only": acc_without_mco(human, lambda r: bool(r["correct"])),
            "time": h_time,
            "hallucination_unanswerable": _rate(sum(r["hallucinated"] for r in h_unans), len(h_unans)),
            "by_category": _accuracy_by(human, "category"),
            "by_language": _by_language(human),
            "by_participant": {p: _participant_summary([r for r in human if r["participant"] == p])
                               for p in participants},
        },
        "systems": {},
        "may_contain_only_questions": mco,
        "run_id": run_meta.get("run_id"),
        "warnings": warnings,
    }
    methods = list(dict.fromkeys(r["method"] for r in system_rows))
    for m in methods:
        rows = [r for r in system_rows if r["method"] == m and r["question_id"] in wanted]
        missing = wanted - {r["question_id"] for r in rows}
        if missing:
            warnings.append(f"System run has no answer from '{m}' for {len(missing)} of the {len(wanted)} questions.")
        ms = [r["response"]["metrics"]["total_ms"] for r in rows if r["response"]]
        costs = [(r["response"] or {}).get("metrics", {}).get("cost_usd") for r in rows]
        cost = statistics.fmean(costs) if costs and all(c is not None for c in costs) else None
        sys_correct = sum(r["answer"]["correct"] is True for r in rows)
        s_time = _time(ms)
        acc = _rate(sys_correct, len(rows))
        unans = [r for r in rows if r["category"] == "unanswerable"]
        acc_wo = acc_without_mco(rows, lambda r: r["answer"]["correct"] is True)
        h_wo = out["human"]["accuracy_without_may_contain_only"]
        out["systems"][m] = {
            "accuracy": acc,
            "accuracy_without_may_contain_only": acc_wo,
            "time": s_time,
            "hallucination_unanswerable": _rate(sum(r["answer"]["hallucinated"] for r in unans), len(unans)),
            "by_category": _accuracy_by([{"category": r["category"], "correct": r["answer"]["correct"]}
                                         for r in rows], "category"),
            "by_language": _by_language([{"label_language": r["label_language"], "correct": r["answer"]["correct"],
                                          "ms": r["response"]["metrics"]["total_ms"]} for r in rows]),
            "cost_usd_per_query": cost,
            "gain": {
                "time_saved_s_per_question": None if None in (h_time["mean_ms"], s_time["mean_ms"])
                else (h_time["mean_ms"] - s_time["mean_ms"]) / 1000,
                "speedup_x": None if not (h_time["mean_ms"] and s_time["mean_ms"])
                else h_time["mean_ms"] / s_time["mean_ms"],
                "accuracy_diff_pp": None if None in (acc["value"], out["human"]["accuracy"]["value"])
                else 100 * (acc["value"] - out["human"]["accuracy"]["value"]),
                "accuracy_diff_pp_without_may_contain_only": None if None in (acc_wo["value"], h_wo["value"])
                else 100 * (acc_wo["value"] - h_wo["value"]),
            },
        }
    return out


def _fmt_rate(r: dict) -> str:
    if r["value"] is None:
        return "–"
    return f"{100 * r['value']:.1f} % [{100 * r['ci_low']:.0f}–{100 * r['ci_high']:.0f}] ({r['k']}/{r['n']})"


def _s(ms: Optional[float]) -> str:
    return "–" if ms is None else f"{ms / 1000:.1f} s"


def gain_markdown(g: dict) -> str:
    h, systems = g["human"], g["systems"]
    methods = list(systems)
    out = [f"# Human baseline vs system – run `{g['run_id']}`", "",
           f"- Items: {g['items']['n_questions']} questions on {len(g['items']['image_ids'])} images "
           f"from split **{g['items']['split']}** (seed {g['items']['seed']}, sources {g['items']['source_counts']})",
           f"- Participants: {len(h['participants'])} ({', '.join(h['participants'])}) · scored answers: {h['n_answers']}",
           "- Rates: value [95 % Wilson CI] (k/n). Human answers are scored with the same rules as the system "
           "(`docs/EVALUATION_PROTOCOL.md` §2, §6).", ""]
    if g["warnings"]:
        out += ["## ⚠ Warnings", ""] + [f"- {w}" for w in g["warnings"]] + [""]

    def table(header, rows):
        return "\n".join(["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
                         + ["| " + " | ".join(r) + " |" for r in rows])

    mco = g.get("may_contain_only_questions") or []
    wo_label = f"Accuracy without the {len(mco)} may-contain-only questions"
    wo_rows = [[wo_label, _fmt_rate(h["accuracy_without_may_contain_only"])]
               + [_fmt_rate(systems[m]["accuracy_without_may_contain_only"]) for m in methods]] if mco else []
    out += ["## Same questions: human vs system", "", table(["Metric", "Human"] + methods, [
        ["Accuracy", _fmt_rate(h["accuracy"])] + [_fmt_rate(systems[m]["accuracy"]) for m in methods],
        *wo_rows,
        ["Hallucination (unanswerable)", _fmt_rate(h["hallucination_unanswerable"])]
        + [_fmt_rate(systems[m]["hallucination_unanswerable"]) for m in methods],
        ["Time per question, mean", _s(h["time"]["mean_ms"])] + [_s(systems[m]["time"]["mean_ms"]) for m in methods],
        ["Time per question, median", _s(h["time"]["median_ms"])]
        + [_s(systems[m]["time"]["median_ms"]) for m in methods],
        ["Cost per query (USD)", "–"] + ["–" if systems[m]["cost_usd_per_query"] is None
                                         else f"{systems[m]['cost_usd_per_query']:.6f}" for m in methods],
    ]), ""]
    if mco:
        out += [f"May-contain-only questions ({', '.join(mco)}): yes/no questions about an allergen that the "
                "label lists only under \"may contain\". The expected answer is \"yes\" (§2.2). The system is "
                "told this rule; participants were not. Both accuracy rows are reported.", ""]

    out += ["## Gain (R7)", "", table(["Gain", "Formula"] + methods, [
        ["Time saved per question", "human mean time − system mean time"]
        + ["–" if systems[m]["gain"]["time_saved_s_per_question"] is None
           else f"{systems[m]['gain']['time_saved_s_per_question']:.1f} s" for m in methods],
        ["Speed-up", "human mean time ÷ system mean time"]
        + ["–" if systems[m]["gain"]["speedup_x"] is None else f"{systems[m]['gain']['speedup_x']:.1f}×"
           for m in methods],
        ["Accuracy difference", "system accuracy − human accuracy"]
        + ["–" if systems[m]["gain"]["accuracy_diff_pp"] is None
           else f"{systems[m]['gain']['accuracy_diff_pp']:+.1f} pp" for m in methods],
        *([["Accuracy difference without may-contain-only questions",
            "same, without the may-contain-only questions"]
           + ["–" if systems[m]["gain"]["accuracy_diff_pp_without_may_contain_only"] is None
              else f"{systems[m]['gain']['accuracy_diff_pp_without_may_contain_only']:+.1f} pp"
              for m in methods]] if mco else []),
    ]), "",
        "System time is model time only (`total_ms`); taking the photo and typing the question are not "
        "included. Human time runs from the moment the image and question appear until the answer is sent.", ""]

    cats = sorted(set(h["by_category"]) | {c for m in methods for c in systems[m]["by_category"]})
    out += ["## Accuracy by question category", "", table(["Category", "Human"] + methods, [
        [c, _fmt_rate(h["by_category"][c]) if c in h["by_category"] else "–"]
        + [_fmt_rate(systems[m]["by_category"][c]) if c in systems[m]["by_category"] else "–" for m in methods]
        for c in cats]), ""]

    langs = sorted(set(h["by_language"]) | {x for m in methods for x in systems[m]["by_language"]})

    def lang_cell(d: dict, lang: str) -> str:
        if lang not in d:
            return "–"
        a = d[lang]["accuracy"]
        warn = " ⚠" if a["n"] < 10 else ""
        return f"{100 * a['value']:.0f} % ({a['k']}/{a['n']}){warn}, {_s(d[lang]['time']['mean_ms'])}"

    out += ["## By label language (accuracy, mean time)", "", table(["Label language", "Human"] + methods, [
        [lang, lang_cell(h["by_language"], lang)] + [lang_cell(systems[m]["by_language"], lang) for m in methods]
        for lang in langs]), "", "⚠ = fewer than 10 answers: too few to conclude.", ""]

    out += ["## Per participant", "", table(["Participant", "Accuracy", "Mean time", "Median time"], [
        [p, _fmt_rate(d["accuracy"]), _s(d["time"]["mean_ms"]), _s(d["time"]["median_ms"])]
        for p, d in h["by_participant"].items()]), ""]
    return "\n".join(out)


def make_gain_report(raw_path: Path, data_dir: Path = DEFAULT_DATA, items_path: Path = ITEMS_PATH,
                     answers_path: Path = ANSWERS_DIR, overrides_path: Path = OVERRIDES_PATH,
                     out_dir: Optional[Path] = None) -> Path:
    items = json.loads(items_path.read_text(encoding="utf-8"))
    qs = {q["question_id"]: q for q in load_jsonl(data_dir / "questions.jsonl")}
    languages = {g["image_id"]: g["label"].get("label_language") or "unknown"
                 for g in load_jsonl(data_dir / "ground_truth.jsonl")}
    human = score_human(load_answers(answers_path), qs, items, load_overrides(overrides_path), languages)
    if not human:
        raise SystemExit(f"no scored human answers in {answers_path}")
    meta, system_rows, _ = score_run(raw_path, data_dir)
    gain = compute_gain(human, system_rows, items, meta)
    if items.get("data_sha256") and items["data_sha256"] != file_sha256(data_dir / "ground_truth.jsonl",
                                                                        data_dir / "questions.jsonl"):
        gain["warnings"].append("Data files changed since the items were selected: scored with the current data.")

    out_dir = out_dir or RESULTS / "reports" / f"human_baseline_{meta.get('run_id', raw_path.stem)}"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "gain.md").write_text(gain_markdown(gain), encoding="utf-8")
    (out_dir / "gain.json").write_text(json.dumps(gain, indent=2, ensure_ascii=False), encoding="utf-8")
    with (out_dir / "human_scored.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(human[0]))
        w.writeheader()
        w.writerows(human)
    return out_dir


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sel = sub.add_parser("select", help="pick the images and questions (once)")
    sel.add_argument("--split", choices=["dev", "test"], default="test")
    sel.add_argument("--data-dir", type=Path, default=DEFAULT_DATA)
    sel.add_argument("--force", action="store_true", help="overwrite an existing items file")
    sc = sub.add_parser("score", help="score the answers and compare with a system run")
    sc.add_argument("raw", type=Path, help="results/raw/<run_id>.jsonl covering the same questions")
    sc.add_argument("--data-dir", type=Path, default=DEFAULT_DATA)
    args = ap.parse_args()

    if args.cmd == "select":
        if ITEMS_PATH.exists() and not args.force:
            raise SystemExit(f"{ITEMS_PATH} exists. The selection must not change once people answered; "
                             "use --force only before anyone took part.")
        gts = {g["image_id"]: g for g in load_jsonl(args.data_dir / "ground_truth.jsonl")}
        qs = load_jsonl(args.data_dir / "questions.jsonl")
        items = select_items(gts, qs, args.split)
        items["data_sha256"] = file_sha256(args.data_dir / "ground_truth.jsonl", args.data_dir / "questions.jsonl")
        ITEMS_PATH.parent.mkdir(parents=True, exist_ok=True)
        ITEMS_PATH.write_text(json.dumps(items, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"{len(items['question_ids'])} questions on {len(items['image_ids'])} images "
              f"({items['source_counts']}), practice: {items['practice_question_id']}\nwritten: {ITEMS_PATH}")
    else:
        out = make_gain_report(args.raw.resolve(), args.data_dir)
        print(f"report: {out}")
        for w in json.loads((out / "gain.json").read_text(encoding="utf-8"))["warnings"]:
            print("WARNING:", w)


if __name__ == "__main__":
    main()
