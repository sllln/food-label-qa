"""Tests for the human baseline (protocol §6)."""

from __future__ import annotations

import io
import json

import pytest
from PIL import Image

from src.eval import human_baseline as H
from src.eval.run_eval import run


def _data(n_off=6, n_tr=6):
    gts, qs = {}, []
    for src, prefix, n in (("openfoodfacts", "off", n_off), ("own_photo", "tr", n_tr)):
        for i in range(1, n + 1):
            iid = f"{prefix}_{i:04d}"
            gts[iid] = {"image_id": iid, "source": src, "split": "dev"}
            qs += [{"question_id": f"{iid}_q{k}", "image_id": iid, "category": "nutrition",
                    "expected": {"answer_type": "number", "value": 1, "unit": "g"}} for k in (1, 2, 3)]
    return gts, qs


def test_selection_is_fixed_and_follows_sources():
    gts, qs = _data(6, 12)
    a = H.select_items(gts, qs, "dev", n_images=6, seed=1)
    b = H.select_items(gts, qs, "dev", n_images=6, seed=1)
    assert a["image_ids"] == b["image_ids"] and a["question_ids"] == b["question_ids"]
    assert a["source_counts"] == {"openfoodfacts": 2, "own_photo": 4}
    assert len(a["question_ids"]) == 18
    practice_image = a["practice_question_id"].rsplit("_q", 1)[0]
    assert practice_image not in a["image_ids"]
    with pytest.raises(ValueError):
        H.select_items(gts, qs, "test")


def test_each_participant_gets_own_order_with_practice_first():
    gts, qs = _data()
    items = H.select_items(gts, qs, "dev", n_images=4, seed=1)
    p1, p2 = H.participant_order(items, "P1"), H.participant_order(items, "P2")
    assert p1[0] == p2[0] == items["practice_question_id"]
    assert sorted(p1[1:]) == sorted(items["question_ids"])
    assert p1 != p2
    assert p1 == H.participant_order(items, "P1")


@pytest.mark.parametrize("text,etype,expected", [
    ("2,5 g", "number", ("number", 2.5, "g")),
    ("12", "number", ("number", 12.0, None)),
    ("250kcal", "number", ("number", 250.0, "kcal")),
    ("?", "number", ("not_on_label", None, None)),
    ("Etikette yazmıyor", "number", ("not_on_label", None, None)),
    ("evet", "boolean", ("boolean", True, None)),
    ("Hayır içermiyor", "boolean", ("boolean", False, None)),
    ("YOK", "boolean", ("boolean", False, None)),          # "yok" = does not contain
    ("süt, Fındık ve soya", "list", ("list", ["süt", "fındık", "soya"], None)),
    ("yok", "list", ("list", [], None)),
    ("?", "not_on_label", ("not_on_label", None, None)),
])
def test_parse_answer(text, etype, expected):
    ans, ok = H.parse_answer(text, etype)
    assert (ans["answer_type"], ans["value"], ans["unit"]) == expected
    assert ok


@pytest.mark.parametrize("text,etype", [
    ("2 ya da 3 g", "number"),      # two numbers
    ("emin değilim", "boolean"),
    ("", "number"),
])
def test_unreadable_answers_are_wrong_and_flagged(text, etype):
    ans, ok = H.parse_answer(text, etype)
    assert ans["answer_type"] == "text" and not ok


def test_scoring_uses_system_rules_and_overrides():
    qs = {
        "a": {"question": "Şeker?", "category": "nutrition", "expected": {"answer_type": "number", "value": 2.5, "unit": "g"}},
        "b": {"question": "Kafein?", "category": "unanswerable", "expected": {"answer_type": "not_on_label", "value": None, "unit": None}},
    }
    items = {"question_ids": ["a", "b"]}
    answers = [
        {"participant": "P1", "question_id": "a", "image_id": "x", "practice": "False", "skipped": "False", "answer_text": "2,52 g", "ms": "4000"},
        {"participant": "P1", "question_id": "b", "image_id": "x", "practice": "False", "skipped": "False", "answer_text": "3 mg", "ms": "6000"},
        {"participant": "P2", "question_id": "b", "image_id": "x", "practice": "False", "skipped": "False", "answer_text": "görünmüyor", "ms": "5000"},
        {"participant": "P2", "question_id": "a", "image_id": "x", "practice": "False", "skipped": "True", "answer_text": "", "ms": "1000"},
        {"participant": "P2", "question_id": "z", "image_id": "y", "practice": "True", "skipped": "False", "answer_text": "1", "ms": "9000"},
    ]
    rows = H.score_human(answers, qs, items)
    assert [(r["participant"], r["question_id"], r["correct"]) for r in rows] == [
        ("P1", "a", True), ("P1", "b", False), ("P2", "b", True)]
    assert rows[1]["hallucinated"] and rows[1]["check"]
    fixed = H.score_human(answers, qs, items, overrides={("P1", "b"): True})
    assert fixed[1]["correct"] is True and not fixed[1]["check"]


def test_gain_report_end_to_end(tmp_path):
    data = tmp_path / "data"
    (data / "images").mkdir(parents=True)
    buf = io.BytesIO()
    Image.new("RGB", (40, 40), "white").save(buf, "JPEG")
    gts, qs = [], []
    label = {"reference_unit": "100g", "nutrition": {}, "allergens": [], "may_contain": [],
             "ingredients_text": "x", "label_language": "tr"}
    for iid in ("x_0001", "x_0002"):
        (data / "images" / f"{iid}.jpg").write_bytes(buf.getvalue())
        gts.append({"image_id": iid, "file": f"images/{iid}.jpg", "source": "own_photo", "split": "dev",
                    "hard_case_tags": [], "label": label, "notes": None})
        qs.append({"question_id": f"{iid}_q1", "image_id": iid, "question": "Kafein?", "language": "tr",
                   "category": "unanswerable", "expected": {"answer_type": "not_on_label", "value": None, "unit": None}})
    (data / "ground_truth.jsonl").write_text("".join(json.dumps(g) + "\n" for g in gts), encoding="utf-8")
    (data / "questions.jsonl").write_text("".join(json.dumps(q) + "\n" for q in qs), encoding="utf-8")

    items = {"seed": 1, "split": "dev", "image_ids": ["x_0001"], "question_ids": ["x_0001_q1"],
             "practice_question_id": "x_0002_q1", "source_counts": {"own_photo": 1}}
    items_path = tmp_path / "items.json"
    items_path.write_text(json.dumps(items), encoding="utf-8")
    answers_path = tmp_path / "answers.csv"
    for p, text, ms in (("P1", "?", 8000), ("P2", "5 mg", 12000)):
        H.append_answer({"participant": p, "question_id": "x_0001_q1", "image_id": "x_0001", "practice": False,
                         "skipped": False, "answer_text": text, "ms": ms}, answers_path)

    raw = run(["mock"], "dev", data, tmp_path / "raw")
    out = H.make_gain_report(raw, data, items_path, answers_path, tmp_path / "none.csv", tmp_path / "rep")
    g = json.loads((out / "gain.json").read_text(encoding="utf-8"))
    assert g["human"]["accuracy"]["value"] == 0.5
    assert g["human"]["time"]["mean_ms"] == 10000
    mock = g["systems"]["mock"]
    assert mock["accuracy"]["n"] == 1                   # only the chosen question, not the practice one
    assert mock["gain"]["time_saved_s_per_question"] == pytest.approx(10 - mock["time"]["mean_ms"] / 1000)
    assert any("MOCK" in w for w in g["warnings"]) and any("participant" in w for w in g["warnings"])
    assert g["human"]["by_language"]["tr"]["accuracy"]["n"] == 2
    assert "Time saved per question" in (out / "gain.md").read_text(encoding="utf-8")


def test_each_participant_writes_own_file_and_scoring_reads_all(tmp_path):
    for p in ("S1", "K1"):
        H.append_answer({"participant": p, "question_id": "q", "image_id": "x", "practice": False,
                         "skipped": False, "answer_text": "1 g", "ms": 1000},
                        H.answers_file(p, tmp_path))
    assert sorted(f.name for f in tmp_path.iterdir()) == ["answers_K1.csv", "answers_S1.csv"]
    assert H.participants_done(tmp_path) == {"S1", "K1"}
    assert len(H.load_answers(tmp_path / "answers_S1.csv")) == 1


def test_accuracy_is_also_reported_without_may_contain_only_questions():
    items = {"seed": 1, "split": "test", "image_ids": ["a", "b"], "question_ids": ["a_q1", "b_q1"],
             "source_counts": {}}

    def human(qid, correct):
        return {"participant": "P1", "question_id": qid, "category": "allergen", "label_language": "tr",
                "correct": correct, "hallucinated": False, "ms": 9000.0, "check": False}

    def system(qid, correct, tags):
        return {"method": "vlm", "question_id": qid, "category": "allergen", "label_language": "tr",
                "tags": tags, "answer": {"correct": correct, "hallucinated": False},
                "response": {"metrics": {"total_ms": 3000.0, "cost_usd": 0.001}}}

    g = H.compute_gain([human("a_q1", False), human("b_q1", True)],
                       [system("a_q1", True, ["may_contain_only"]), system("b_q1", False, [])],
                       items, {"run_id": "r", "split": "test"})
    assert g["may_contain_only_questions"] == ["a_q1"]
    assert g["human"]["accuracy"]["value"] == 0.5                       # main number unchanged
    assert g["human"]["accuracy_without_may_contain_only"]["value"] == 1.0
    vlm = g["systems"]["vlm"]
    assert vlm["accuracy_without_may_contain_only"]["value"] == 0.0
    assert vlm["gain"]["accuracy_diff_pp_without_may_contain_only"] == -100.0
    md = H.gain_markdown(g)
    assert "Accuracy without the 1 may-contain-only questions" in md and "a_q1" in md
