"""Tests for the evaluation scoring rules (docs/EVALUATION_PROTOCOL.md).

A scoring bug makes every result wrong, so each rule has a test here.
"""

from __future__ import annotations

import io
import json

import pytest
from PIL import Image

from src.eval import metrics as M
from src.eval.charts import make_charts
from src.eval.report import make_report
from src.eval.run_eval import call_with_retries, is_transient, run
from src.schemas import Allergen


# --- helpers ---------------------------------------------------------------

def resp(answer_type="number", value=None, unit=None, extraction=None, ok=True, error=None,
         ms=100.0, cost=0.001):
    """A QueryResponse-like dict."""
    ext = {"reference_unit": "100g", "nutrition": {}, "allergens": [], "may_contain": [],
           "ingredients_text": None, "label_language": "tr"}
    ext.update(extraction or {})
    return {
        "ok": ok, "error": error,
        "output": {"extraction": ext, "answer": {"answer_type": answer_type, "value": value, "unit": unit,
                                                 "text": "", "evidence": None}} if ok else None,
        "metrics": {"total_ms": ms, "stages": [{"name": "vlm", "ms": ms}], "llm_calls": [],
                    "input_tokens": 10, "output_tokens": 5, "cost_usd": cost},
    }


def exp(answer_type, value=None, unit=None):
    return {"answer_type": answer_type, "value": value, "unit": unit}


def gt(nutrition=None, allergens=(), may_contain=(), ingredients="un, şeker", notes=None, ref="100g"):
    return {"label": {"reference_unit": ref, "nutrition": {f: None for f in M.NUTRITION_FIELDS} | (nutrition or {}),
                      "allergens": list(allergens), "may_contain": list(may_contain),
                      "ingredients_text": ingredients, "label_language": "tr"},
            "notes": notes}


# --- numbers (§2.2) ---------------------------------------------------------

@pytest.mark.parametrize("pred,expected,ok", [
    (2.5, 2.5, True),
    (2.52, 2.5, True),        # 0.8 % off: inside 1 %
    (2.6, 2.5, False),        # 4 % off
    (25, 2.5, False),         # decimal-point read error
    (0, 0, True),
    (0.004, 0, True),         # float noise
    (0.01, 0, False),
    (True, 1, False),         # a boolean is not a number
    ("2.5", 2.5, False),
])
def test_numbers_match(pred, expected, ok):
    assert M.numbers_match(pred, expected) is ok


def test_number_answer_and_units():
    e = exp("number", 500, "kcal")
    assert M.score_answer(e, resp("number", 500.0, "kcal"))["correct"]
    assert M.score_answer(e, resp("number", 500.0, " KCAL "))["correct"]
    assert M.score_answer(e, resp("number", 500.0, None))["correct"]          # no unit: value decides
    r = M.score_answer(e, resp("number", 500.0, "kJ"))                          # wrong unit
    assert not r["correct"] and "unit" in r["reason"]
    assert M.score_answer(exp("number", 10, "g"), resp("number", 10, "gr"))["correct"]


def test_expected_number_but_model_says_not_on_label_is_missed():
    r = M.score_answer(exp("number", 10, "g"), resp("not_on_label", None))
    assert r["correct"] is False and r["missed"] and not r["hallucinated"]


# --- other answer types -----------------------------------------------------

def test_boolean():
    assert M.score_answer(exp("boolean", True), resp("boolean", True))["correct"]
    assert not M.score_answer(exp("boolean", True), resp("boolean", False))["correct"]


def test_list_uses_synonyms_and_f1():
    e = exp("list", ["gluten", "milk"])
    assert M.score_answer(e, resp("list", ["Buğday", "süt"]))["correct"]
    r = M.score_answer(e, resp("list", ["gluten"]))
    assert not r["correct"] and r["list_f1"] == pytest.approx(2 / 3)
    r = M.score_answer(exp("list", []), resp("list", []))
    assert r["correct"] and r["list_f1"] == 1.0
    # an unknown name is not dropped: it makes the answer wrong
    assert not M.score_answer(e, resp("list", ["gluten", "milk", "chocolate"]))["correct"]


def test_not_on_label_and_hallucination():
    e = exp("not_on_label")
    assert M.score_answer(e, resp("not_on_label", None))["correct"]
    r = M.score_answer(e, resp("number", 3.0, "mg"))
    assert r["correct"] is False and r["hallucinated"]


def test_failed_call_counts_as_wrong():
    r = M.score_answer(exp("boolean", True), resp(ok=False, error="invalid JSON: x"))
    assert r["correct"] is False and r["reason"].startswith("error")
    assert M.score_answer(exp("number", 1), None)["correct"] is False


def test_text_answers_are_not_scored():
    assert M.score_answer(exp("text", "x"), resp("text", "x"))["correct"] is None


# --- allergen questions -----------------------------------------------------

@pytest.mark.parametrize("q,a", [
    ("Gluten içeriyor mu?", Allergen.gluten),
    ("Laktoz içeriyor mu?", Allergen.milk),
    ("Soya içeriyor mu?", Allergen.soybeans),
    ("Hardal içeriyor mu?", Allergen.mustard),
    ("Yer fıstığı içeriyor mu?", Allergen.peanuts),
    ("Antep fıstığı içeriyor mu?", Allergen.tree_nuts),
    ("SÜT İÇERİYOR MU?", Allergen.milk),
    ("Does it contain eggs?", Allergen.eggs),
    ("100 gramda ne kadar şeker var?", None),
])
def test_allergen_in_question(q, a):
    assert M.allergen_in_question(q) == a


def test_may_contain_only_tag():
    q = {"question": "Susam içeriyor mu?", "category": "allergen", "expected": exp("boolean", True)}
    assert M.question_tags(q, gt(allergens=["gluten"], may_contain=["sesame"])) == ["may_contain_only"]
    assert M.question_tags(q, gt(allergens=["sesame"])) == []


# --- extraction (§3) --------------------------------------------------------

def test_extraction_fields():
    g = gt(nutrition={"energy_kcal": 500, "salt_g": 0.5, "fat_g": 10})
    r = resp(extraction={"nutrition": {"energy_kcal": 500, "salt_g": 0.4, "sugars_g": 3}})
    f = M.score_extraction(g, r)["fields"]
    assert f["energy_kcal"] == "correct"
    assert f["salt_g"] == "wrong"
    assert f["fat_g"] == "missed"
    assert f["sugars_g"] == "fabricated"
    assert f["protein_g"] == "tn"


def test_lt_values_are_skipped():
    assert M.parse_lt_fields("Printed as <0,5. lt: salt_g, sugars_g") == {"salt_g", "sugars_g"}
    assert M.parse_lt_fields("lt: not_a_field") == set()
    assert M.has_unparsed_lt("Printed as '<0,1 g' (fat)")
    assert not M.has_unparsed_lt("lt: fat_g (printed <0,1 g)")
    g = gt(nutrition={"salt_g": 0.5}, notes="lt: salt_g")
    assert M.score_extraction(g, resp(extraction={"nutrition": {"salt_g": 0.0}}))["fields"]["salt_g"] == "skipped"


def test_allergens_not_scored_when_ingredients_not_visible():
    g = gt(allergens=[], ingredients=None)
    assert M.score_extraction(g, resp(extraction={"allergens": ["gluten"]}))["allergens"] == {"scored": False}


def test_allergen_in_both_lists_counts_as_contains():
    g = gt(allergens=["milk"], may_contain=["tree_nuts"])
    r = resp(extraction={"allergens": ["milk"], "may_contain": ["milk", "tree_nuts"]})
    a = M.score_extraction(g, r)["allergens"]
    assert (a["a_tp"], a["a_fp"], a["a_fn"]) == (1, 0, 0)
    assert (a["m_tp"], a["m_fp"], a["m_fn"]) == (1, 0, 0)


def test_failed_call_misses_all_allergens():
    g = gt(nutrition={"fat_g": 1}, allergens=["gluten", "milk"])
    s = M.score_extraction(g, resp(ok=False, error="boom"))
    assert s["allergens"]["missed_allergens"] == ["gluten", "milk"]
    assert s["fields"]["fat_g"] == "error" and s["fields"]["salt_g"] == "error_null"


def test_warning_recall_counts_wrong_list_as_warned():
    g = gt(allergens=[], may_contain=["sesame"])
    a = M.score_extraction(g, resp(extraction={"allergens": ["sesame"]}))["allergens"]
    assert a["m_fn"] == 1 and a["warn_tp"] == 1 and a["warn_fn"] == 0


# --- statistics -------------------------------------------------------------

def test_statistics():
    assert M.percentile([1, 2, 3, 4], 50) == 2.5
    assert M.percentile([10], 95) == 10
    assert M.percentile([], 50) is None
    lo, hi = M.wilson_ci(8, 10)
    assert 0.44 < lo < 0.5 and 0.94 < hi < 0.97
    assert M.mcnemar_exact(0, 0) == 1.0
    assert M.mcnemar_exact(10, 0) == pytest.approx(2 / 1024)
    assert M.f1_from_counts(0, 0, 0)["f1"] is None


def test_summarize_keeps_failures_in_the_denominator():
    rows = []
    for ok in (True, True, False, False):
        r = resp("boolean", True) if ok else resp(ok=False, error="x")
        rows.append({"category": "allergen", "response": r,
                     "answer": M.score_answer(exp("boolean", True), r),
                     "extraction": M.score_extraction(gt(), r)})
    s = M.summarize(rows)
    assert s["accuracy"]["value"] == 0.5          # 2 of 4, not 2 of 2
    assert s["accuracy_on_valid"]["value"] == 1.0
    assert s["valid_json"]["value"] == 0.5


def test_cost_is_unknown_if_any_price_is_missing():
    rows = [{"category": "nutrition", "response": resp(cost=c), "answer": {"correct": True, "hallucinated": False,
             "list_f1": None}, "extraction": M.score_extraction(gt(), resp())} for c in (0.001, None)]
    assert M.summarize(rows)["cost_usd_per_query"] is None


# --- runner -----------------------------------------------------------------

def test_retries_only_transient_errors():
    calls = []

    def flaky():
        calls.append(1)
        return {"ok": len(calls) == 3, "error": None if len(calls) == 3 else "RateLimitError: 429"}

    r, n = call_with_retries(flaky, sleep=lambda s: None)
    assert r["ok"] and n == 3
    calls.clear()
    r, n = call_with_retries(lambda: {"ok": False, "error": "invalid JSON: x"}, sleep=lambda s: None)
    assert n == 1
    assert is_transient("ServiceUnavailable: 503") and not is_transient("schema mismatch")


def test_end_to_end_with_mock(tmp_path):
    data = tmp_path / "data"
    (data / "images").mkdir(parents=True)
    buf = io.BytesIO()
    Image.new("RGB", (40, 40), "white").save(buf, "JPEG")
    (data / "images" / "x_0001.jpg").write_bytes(buf.getvalue())
    label = gt(nutrition={"energy_kcal": 500}, allergens=["gluten", "milk"])["label"]
    (data / "ground_truth.jsonl").write_text(json.dumps({
        "image_id": "x_0001", "file": "images/x_0001.jpg", "source": "own_photo", "split": "dev",
        "hard_case_tags": ["glare"], "label": label, "notes": None}) + "\n", encoding="utf-8")
    qs = [("q1", "100 gramda kaç kalori var?", "nutrition", exp("number", 500, "kcal")),
          ("q2", "Gluten içeriyor mu?", "allergen", exp("boolean", True)),
          ("q3", "Kaç mg kafein var?", "unanswerable", exp("not_on_label"))]
    (data / "questions.jsonl").write_text("".join(json.dumps(
        {"question_id": i, "image_id": "x_0001", "question": t, "language": "tr", "category": c, "expected": e}
    ) + "\n" for i, t, c, e in qs), encoding="utf-8")

    raw = run(["mock"], "dev", data, tmp_path / "raw")
    assert len(raw.read_text(encoding="utf-8").splitlines()) == 3
    out = make_report(raw, tmp_path / "rep")
    rep = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert rep["overall"]["mock"]["accuracy"]["value"] == 1.0
    assert any("MOCK" in w for w in rep["warnings"])
    assert (out / "summary.md").exists() and (out / "per_question.csv").exists()
    charts = make_charts(out)
    assert len(charts) == 5 and all(c.stat().st_size > 0 for c in charts)


def test_extraction_consistency_counts_images_whose_answers_disagree():
    from src.eval.report import extraction_consistency

    def row(iid, sugar, ok=True, allergens=("milk",)):
        ext = {"reference_unit": "100g", "nutrition": {"sugars_g": sugar},
               "allergens": list(allergens), "may_contain": []}
        return {"image_id": iid, "response": {"ok": ok, "output": {"extraction": ext} if ok else None}}

    rows = [
        row("a", 2.5), row("a", 2.5, allergens=("milk",)),          # same extraction
        row("b", 2.5), row("b", 25.0),                              # disagree
        row("c", 1.0), row("c", 9.9, ok=False),                     # one valid answer: not counted
    ]
    c = extraction_consistency(rows)
    assert c == {"n_images": 2, "inconsistent": 1, "image_ids": ["b"]}


def test_retry_errors_are_recorded_and_summarised():
    from src.eval.report import retry_summary

    answers = iter([{"ok": False, "error": "429 RESOURCE_EXHAUSTED"},
                    {"ok": False, "error": "503 UNAVAILABLE: overloaded"},
                    {"ok": True, "error": None}])
    errors: list[str] = []
    r, n = call_with_retries(lambda: next(answers), sleep=lambda s: None, errors=errors)
    assert r["ok"] and n == 3 and len(errors) == 2

    rows = [
        {"attempts": 3, "retry_errors": errors, "response": r},
        {"attempts": 4, "retry_errors": ["timed out"] * 3, "response": {"ok": False}},
        {"attempts": 1, "retry_errors": [], "response": {"ok": True}},
    ]
    s = retry_summary(rows)
    assert (s["calls"], s["calls_retried"], s["retries"], s["failed_after_retries"]) == (3, 2, 5, 1)
    assert s["reasons"] == {"timeout": 3, "429 rate limit / quota": 1, "503 unavailable / overloaded": 1}


def test_report_works_when_stored_data_path_is_from_another_computer(tmp_path):
    """A raw run copied to another computer (or a fresh clone) still scores with the repo's data/."""
    from src.eval.report import score_run
    from src.eval.run_eval import DEFAULT_DATA
    raw = run(["mock"], "dev", DEFAULT_DATA, tmp_path, limit=2)
    meta_path = raw.parent / f"{raw.stem}.meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    meta["data_dir"] = "/no/such/computer/food-label-qa/data"
    meta_path.write_text(json.dumps(meta), encoding="utf-8")
    _, rows, warnings = score_run(raw)
    assert len(rows) == 2
    assert not any("data" in w.lower() and "changed" in w.lower() for w in warnings)
