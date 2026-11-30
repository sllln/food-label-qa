"""Scoring rules from docs/EVALUATION_PROTOCOL.md.

Everything here is a pure function: no model calls, no files. That way a scoring
bug can be fixed and the saved raw results scored again without calling any API.

Section numbers in comments (§2.2 ...) refer to the protocol.
"""

from __future__ import annotations

import math
import re
from statistics import mean
from typing import Iterable, Optional

from src.schemas import ALLERGEN_SYNONYMS, Allergen, Nutrition, normalize_allergen

# ---------------------------------------------------------------------------
# Numbers and units (§2.2)
# ---------------------------------------------------------------------------

REL_TOL = 0.01  # 1 % of the expected value
ABS_TOL = 0.005  # float noise, e.g. 0.30000001

NUTRITION_FIELDS: list[str] = list(Nutrition.model_fields)

_UNIT_ALIASES = {
    "gr": "g", "gram": "g", "grams": "g", "gramm": "g",
    "kilokalori": "kcal", "kilocalorie": "kcal", "kilocalories": "kcal",
    "kilojoule": "kj", "kilojoules": "kj",
}


def numbers_match(pred: object, expected: float) -> bool:
    """True if `pred` is a number within 1 % (or 0.005) of `expected`."""
    if isinstance(pred, bool) or not isinstance(pred, (int, float)):
        return False
    diff = abs(float(pred) - float(expected))
    return diff <= ABS_TOL or diff <= REL_TOL * abs(float(expected))


def normalize_unit(unit: Optional[str]) -> Optional[str]:
    if unit is None:
        return None
    u = unit.strip().lower().replace(" ", "").rstrip(".")
    if not u:
        return None
    return _UNIT_ALIASES.get(u, u)


# ---------------------------------------------------------------------------
# Allergens
# ---------------------------------------------------------------------------


def to_allergen_set(values: Optional[Iterable[object]]) -> set[str]:
    """Canonical allergen names. Unknown names are kept as 'unknown:<name>'
    so that they count as false positives instead of disappearing."""
    out: set[str] = set()
    for v in values or []:
        try:
            out.add(normalize_allergen(v).value)
        except ValueError:
            out.add(f"unknown:{str(v).strip().lower()}")
    return out


def turkish_lower(text: str) -> str:
    return text.replace("I", "ı").replace("İ", "i").lower()


# longest first, so "yer fıstığı" (peanuts) wins over shorter keys
_SYNONYM_KEYS = sorted(ALLERGEN_SYNONYMS, key=len, reverse=True)


def allergen_in_question(question: str) -> Optional[Allergen]:
    """Which allergen a yes/no question asks about ("Laktoz içeriyor mu?" -> milk)."""
    q = turkish_lower(question)
    for key in _SYNONYM_KEYS:
        if re.search(r"(?<!\w)" + re.escape(key), q):
            return ALLERGEN_SYNONYMS[key]
    return None


def f1_from_counts(tp: int, fp: int, fn: int) -> dict:
    """Micro precision / recall / F1. None where the denominator is 0."""
    p = tp / (tp + fp) if tp + fp else None
    r = tp / (tp + fn) if tp + fn else None
    f1 = None
    if p is not None and r is not None:
        f1 = 2 * p * r / (p + r) if p + r else 0.0
    return {"precision": p, "recall": r, "f1": f1, "tp": tp, "fp": fp, "fn": fn}


def set_f1(pred: set, gold: set) -> float:
    if not pred and not gold:
        return 1.0
    tp = len(pred & gold)
    if tp == 0:
        return 0.0
    p, r = tp / len(pred), tp / len(gold)
    return 2 * p * r / (p + r)


# ---------------------------------------------------------------------------
# Question-level scoring (§2)
# ---------------------------------------------------------------------------


def score_answer(expected: dict, response: Optional[dict]) -> dict:
    """Compare one model answer with the expected answer.

    `expected`: the "expected" object of a question record.
    `response`: a QueryResponse as dict, or None if the call did not happen.

    Returns {"correct", "hallucinated", "missed", "list_f1", "reason"}.
    `correct` is None only for answer type 'text', which is not scored.
    A failed call (ok = false) is a wrong answer, never left out (§2.1).
    """
    et = expected["answer_type"]
    res = {"correct": False, "hallucinated": False, "missed": False,
           "list_f1": None, "reason": ""}

    if response is None or not response.get("ok") or not response.get("output"):
        res["reason"] = "error: " + str((response or {}).get("error") or "no response")
        if et == "list":
            res["list_f1"] = 0.0
        return res

    pred = response["output"]["answer"]
    pt, pv = pred["answer_type"], pred.get("value")

    if et == "text":
        res["correct"] = None
        res["reason"] = "text answers are not scored"
        return res

    if et == "not_on_label":
        res["correct"] = pt == "not_on_label"
        res["hallucinated"] = not res["correct"]
        res["reason"] = "ok" if res["correct"] else f"hallucination: gave {pt} {pv!r}"
        return res

    if pt != et:
        res["missed"] = pt == "not_on_label"
        res["reason"] = f"type mismatch: expected {et}, got {pt}"
        if et == "list":
            res["list_f1"] = 0.0
        return res

    if et == "number":
        eu, pu = normalize_unit(expected.get("unit")), normalize_unit(pred.get("unit"))
        if eu and pu and eu != pu:
            res["reason"] = f"unit mismatch: expected {eu}, got {pu}"
            return res
        res["correct"] = numbers_match(pv, expected["value"])
        res["reason"] = "ok" if res["correct"] else f"value {pv!r} != {expected['value']!r}"
    elif et == "boolean":
        res["correct"] = isinstance(pv, bool) and pv == expected["value"]
        res["reason"] = "ok" if res["correct"] else f"said {pv!r}"
    elif et == "list":
        gold, got = to_allergen_set(expected["value"]), to_allergen_set(pv)
        res["correct"] = got == gold
        res["list_f1"] = set_f1(got, gold)
        res["reason"] = "ok" if res["correct"] else f"got {sorted(got)}, expected {sorted(gold)}"
    return res


def question_tags(question: dict, gt: dict) -> list[str]:
    """Extra sub-groups for one question.

    'may_contain_only': a yes/no allergen question about an allergen that appears
    only in the 'may contain' warning (§2.2, §7.1) - the most interesting hard case.
    """
    tags = []
    if question["expected"]["answer_type"] == "boolean" and question["category"] == "allergen":
        a = allergen_in_question(question["question"])
        label = gt["label"]
        if a is not None and a.value in to_allergen_set(label.get("may_contain")) \
                and a.value not in to_allergen_set(label.get("allergens")):
            tags.append("may_contain_only")
    return tags


# ---------------------------------------------------------------------------
# Field-level extraction scoring (§3)
# ---------------------------------------------------------------------------

_LT_RE = re.compile(r"\blt:\s*([a-z_]+(?:\s*,\s*[a-z_]+)*)", re.IGNORECASE)


def parse_lt_fields(notes: Optional[str]) -> set[str]:
    """Fields printed as '<0,5 g' etc. Notes format agreed with the data engineer:
    'lt: salt_g' or 'lt: salt_g, sugars_g' (§3.1, §7.2)."""
    if not notes:
        return set()
    out: set[str] = set()
    for m in _LT_RE.finditer(notes):
        out |= {f.strip().lower() for f in m.group(1).split(",")}
    return out & set(NUTRITION_FIELDS)


def has_unparsed_lt(notes: Optional[str]) -> bool:
    """Notes mention a '<' value but not in the 'lt:' format -> warn in the report."""
    return bool(notes) and "<" in notes and not parse_lt_fields(notes)


def score_extraction(gt: dict, response: Optional[dict]) -> dict:
    """Compare one response's `extraction` with the ground-truth label.

    Field outcomes: correct, wrong, missed (value on label, model said null),
    fabricated (label has no value, model gave one), tn (both null),
    skipped (value printed as '<x', not scored), error (call failed).
    """
    label = gt["label"]
    lt = parse_lt_fields(gt.get("notes"))
    ok = bool(response and response.get("ok") and response.get("output"))
    pred = response["output"]["extraction"] if ok else None

    fields: dict[str, str] = {}
    for f in NUTRITION_FIELDS:
        g = label["nutrition"].get(f)
        if f in lt:
            fields[f] = "skipped"
        elif not ok:
            fields[f] = "error" if g is not None else "error_null"
        else:
            p = pred["nutrition"].get(f)
            if g is None:
                fields[f] = "tn" if p is None else "fabricated"
            elif p is None:
                fields[f] = "missed"
            else:
                fields[f] = "correct" if numbers_match(p, g) else "wrong"

    ref_unit = None
    if label.get("reference_unit") is not None:
        ref_unit = bool(ok and pred.get("reference_unit") == label["reference_unit"])

    # Allergens (§3.2). No visible ingredient list -> allergens unknown -> not scored.
    allergens_scored = label.get("ingredients_text") is not None
    al = {"scored": allergens_scored}
    if allergens_scored:
        gold_a = to_allergen_set(label.get("allergens"))
        gold_m = to_allergen_set(label.get("may_contain")) - gold_a
        pred_a = to_allergen_set(pred.get("allergens")) if ok else set()
        # same rule as the annotation: an allergen in both lists counts as 'contains'
        pred_m = (to_allergen_set(pred.get("may_contain")) if ok else set()) - pred_a
        gold_u, pred_u = gold_a | gold_m, pred_a | pred_m
        al.update({
            "a_tp": len(pred_a & gold_a), "a_fp": len(pred_a - gold_a), "a_fn": len(gold_a - pred_a),
            "m_tp": len(pred_m & gold_m), "m_fp": len(pred_m - gold_m), "m_fn": len(gold_m - pred_m),
            "warn_tp": len(pred_u & gold_u), "warn_fn": len(gold_u - pred_u),
            "missed_allergens": sorted(gold_a - pred_a),
        })
    return {"fields": fields, "reference_unit": ref_unit, "allergens": al}


# ---------------------------------------------------------------------------
# Statistics (§5.7)
# ---------------------------------------------------------------------------


def percentile(values: list[float], q: float) -> Optional[float]:
    """Linear interpolation, same as numpy's default."""
    if not values:
        return None
    s = sorted(values)
    pos = (len(s) - 1) * q / 100
    lo, hi = math.floor(pos), math.ceil(pos)
    return s[lo] + (s[hi] - s[lo]) * (pos - lo)


def wilson_ci(k: int, n: int, z: float = 1.96) -> tuple[Optional[float], Optional[float]]:
    """95 % Wilson score interval for k successes out of n."""
    if n == 0:
        return None, None
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def mcnemar_exact(b: int, c: int) -> float:
    """Two-sided exact McNemar p-value.
    b = questions only method A got right, c = questions only method B got right."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * tail)


# ---------------------------------------------------------------------------
# Aggregation: one summary for a group of scored rows
# ---------------------------------------------------------------------------


def _rate(k: int, n: int) -> dict:
    lo, hi = wilson_ci(k, n)
    return {"value": k / n if n else None, "k": k, "n": n, "ci_low": lo, "ci_high": hi}


def summarize(rows: list[dict]) -> dict:
    """Metrics for a list of scored rows (normally: one method, one group).

    Each row needs: "answer" (score_answer result), "extraction" (score_extraction
    result), "category", "response" (QueryResponse dict or None).
    """
    def is_ok(r: dict) -> bool:
        return bool(r["response"] and r["response"].get("ok"))

    n = len(rows)
    ok_rows = [r for r in rows if is_ok(r)]
    scored = [r for r in rows if r["answer"]["correct"] is not None]
    scored_ok = [r for r in scored if is_ok(r)]
    correct = sum(1 for r in scored if r["answer"]["correct"])
    unans = [r for r in rows if r["category"] == "unanswerable"]
    lists = [r["answer"]["list_f1"] for r in rows if r["answer"]["list_f1"] is not None]

    # fields
    outcomes = [o for r in rows for o in r["extraction"]["fields"].values()]
    f_correct = outcomes.count("correct")
    f_with_value = sum(outcomes.count(x) for x in ("correct", "wrong", "missed", "error"))
    f_fabricated = outcomes.count("fabricated")
    f_null = outcomes.count("fabricated") + outcomes.count("tn")
    ru = [r["extraction"]["reference_unit"] for r in rows if r["extraction"]["reference_unit"] is not None]

    # allergens
    al = [r["extraction"]["allergens"] for r in rows if r["extraction"]["allergens"]["scored"]]
    tot = {k: sum(a[k] for a in al) for k in ("a_tp", "a_fp", "a_fn", "m_tp", "m_fp", "m_fn",
                                              "warn_tp", "warn_fn")}

    # latency and cost (every row, failures included)
    ms = [r["response"]["metrics"]["total_ms"] for r in rows if r["response"]]
    stage_ms: dict[str, list[float]] = {}
    for r in rows:
        for s in (r["response"] or {}).get("metrics", {}).get("stages", []):
            stage_ms.setdefault(s["name"], []).append(s["ms"])
    costs = [r["response"]["metrics"].get("cost_usd") for r in rows if r["response"]]
    cost_known = bool(costs) and all(c is not None for c in costs)
    tokens_in = [r["response"]["metrics"].get("input_tokens", 0) for r in rows if r["response"]]
    tokens_out = [r["response"]["metrics"].get("output_tokens", 0) for r in rows if r["response"]]

    return {
        "n_questions": n,
        "valid_json": _rate(len(ok_rows), n),
        "accuracy": _rate(correct, len(scored)),
        "accuracy_on_valid": _rate(sum(1 for r in scored_ok if r["answer"]["correct"]), len(scored_ok)),
        "list_f1_mean": mean(lists) if lists else None,
        "hallucination_unanswerable": _rate(sum(1 for r in unans if r["answer"]["hallucinated"]), len(unans)),
        "field_accuracy": _rate(f_correct, f_with_value),
        "fabricated_fields": _rate(f_fabricated, f_null),
        "reference_unit_accuracy": _rate(sum(ru), len(ru)),
        "allergens": f1_from_counts(tot["a_tp"], tot["a_fp"], tot["a_fn"]),
        "may_contain": f1_from_counts(tot["m_tp"], tot["m_fp"], tot["m_fn"]),
        "missed_allergens": tot["a_fn"],
        "warning_recall": _rate(tot["warn_tp"], tot["warn_tp"] + tot["warn_fn"]),
        "latency_ms": {"p50": percentile(ms, 50), "p95": percentile(ms, 95),
                       "mean": mean(ms) if ms else None, "n": len(ms)},
        "stage_ms_mean": {k: mean(v) for k, v in stage_ms.items()},
        "cost_usd_per_query": mean(costs) if cost_known else None,
        "cost_usd_per_1000": mean(costs) * 1000 if cost_known else None,
        "tokens_in_mean": mean(tokens_in) if tokens_in else None,
        "tokens_out_mean": mean(tokens_out) if tokens_out else None,
    }


def compare_methods(rows_a: list[dict], rows_b: list[dict]) -> dict:
    """Paired accuracy comparison of two methods on the same questions (McNemar)."""
    a = {r["question_id"]: bool(r["answer"]["correct"]) for r in rows_a if r["answer"]["correct"] is not None}
    b = {r["question_id"]: bool(r["answer"]["correct"]) for r in rows_b if r["answer"]["correct"] is not None}
    common = sorted(set(a) & set(b))
    only_a = sum(1 for q in common if a[q] and not b[q])
    only_b = sum(1 for q in common if b[q] and not a[q])
    return {"n_common": len(common), "only_a_correct": only_a, "only_b_correct": only_b,
            "p_value": mcnemar_exact(only_a, only_b)}
