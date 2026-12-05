# Evaluation Protocol   (Owner: Evaluation – Kemal)

**Status:** APPROVED (1 Dec 2026) – Selin, PR #4.
**Rule:** The rules in this file are fixed before any test result is seen. If a rule changes
later, it is applied to all methods at the same time, all results are re-scored, and the
change is stated in the report.

The decisions in section 7 were approved on 1 Dec 2026.

---

## 1. What is measured?

| Question | Metric | Section |
|---|---|---|
| Which method is more accurate? | Question-level accuracy, field-level accuracy, allergen precision/recall/F1 | 2, 3 |
| Which method invents information? | Hallucination rate (unanswerable questions + fields not on the label) | 2.3, 3.1 |
| Which method is reliable? | Valid JSON rate | 4.1 |
| Which method is faster? | Latency p50 / p95, mean per stage | 4.2 |
| Which method is cheaper? | Cost per query, cost per 1000 queries | 4.3 |
| What does the user gain? | Time saved and accuracy difference against a person | 6 |

All reported numbers come only from images with `split = "test"` and from the real
methods. Numbers from the `mock` method and from the `dev` set never enter a results table.

---

## 2. Question-level accuracy (`questions.jsonl`)

For each question, the method's answer (`output.answer`) is compared with the expected
answer (`expected`).

### 2.1 General rules

- **The denominator is all questions.** If a method fails or returns invalid JSON
  (`ok = false`), the question counts as **wrong**; it is not left out. Accuracy over valid
  answers only is also given as a second column.
- **A wrong answer type is a wrong answer.** For example, if `number` is expected and the
  model says `not_on_label`, the answer is wrong (information was missed).

### 2.2 When an answer counts as correct, by type

| Expected type | Rule |
|---|---|
| `number` | The type must be `number` and either `|predicted − expected| ≤ 0.01 × |expected|` (1 % relative) **or** `|predicted − expected| ≤ 0.005` (decimal noise). See the unit rule below. |
| `boolean` | Exact match (`true` / `false`). For allergen questions of the form "Does it contain X?", if X appears on the label only in a "may contain traces of" statement, the expected answer is **`true`** (the safe answer for an allergic user; see 7.1). These questions are also reported as a separate group. The script finds them itself from the allergen named in the question and the image's `allergens` / `may_contain` lists. |
| `list` | Allergen names are normalised with `normalize_allergen` (e.g. "buğday" → `gluten`). The answer is correct if the sets are equal. Per-question F1 is also reported to show partial success. |
| `not_on_label` | Correct if the model also says `not_on_label`. If it gives a value, the answer is **wrong and counted as a hallucination**. |
| `text` | Not scored automatically. The test set should contain no such questions; if it does, their number is stated. |

**Unit rule (`number`):**
- Units are lower-cased and stripped of spaces before comparison (`kcal`, `kj`, `g`, `mg`, `ml`).
- If both the expected and the predicted unit are given and they differ, the answer is
  **wrong** (e.g. a kJ value for a kcal question). No unit conversion is done.
- If the predicted unit is `null`, only the value decides.

**Why a 1 % tolerance?** Values are entered exactly as printed, so an exact match is
expected. The tolerance only covers formatting differences (2.50 vs 2.5) and decimal noise
(0.30000001). A real reading error (25 instead of 2.5) is not covered.

### 2.3 Hallucination on unanswerable questions

`hallucination rate = (unanswerable questions where the model gave a value) / (unanswerable questions)`

---

## 3. Field-level label extraction (`ground_truth.jsonl`)

The `output.extraction` of every answer is compared with the `label` record of that image.
Each image has 2–3 questions, so each method extracts the same label 2–3 times. **Every
answer is scored separately**, so the denominator is the number of answers. Different
extractions for the same image (inconsistency) are counted separately.

### 3.1 Nutrition fields (`nutrition.*`, 9 fields)

| Ground truth | Prediction | Result |
|---|---|---|
| number | number within tolerance (rule 2.2) | correct |
| number | different number | wrong |
| number | `null` | missed value |
| `null` | `null` | correct (not in the denominator of field accuracy) |
| `null` | number | **fabricated value** |

- `field accuracy = correct / (fields whose ground truth is a number)`, per field and in total.
- `fabricated value rate = fabricated values / (fields whose ground truth is null)`.
- **Values such as "<0.5 g"** are entered as `0.5` with a note in `notes`. These fields are
  **not scored**: `0.5`, `0` or `0.4` are equally reasonable answers. The note always has
  the same form so that the script can find it, e.g. `lt: salt_g, sugars_g` (see 7.2).
- A value that cannot be seen (e.g. on a curved bottle) is entered as `null` and is
  treated in scoring like a value that is not on the label.
- Exact match of `reference_unit` (`100g` / `100ml`) is reported separately.
- `ingredients_text` and `label_language` are not scored.

### 3.2 Allergens

**Micro** precision, recall and F1 are computed separately for `allergens` and
`may_contain` (TP, FP and FN summed over all answers):

- `precision = TP / (TP + FP)`, `recall = TP / (TP + FN)`, `F1 = 2PR / (P + R)`

**Images with unknown allergen information:** if the ingredient list is not visible in the
photo, an empty allergen list means "unknown", not "no allergens". These images are **left
out** of allergen scoring. They are marked by `label.ingredients_text = null`: this field is
left `null` for every photo whose ingredient list is not visible and filled in for every
photo where it is (see 7.3).

**Allergen in both "contains" and "may contain":** such an allergen is written only in the
`allergens` list of the ground truth. The prediction is brought to the same rule: allergens
in the model's `may_contain` list that are also in its own `allergens` list are removed from
`may_contain` before scoring, so the model is not penalised for listing an allergen twice.

**Safety metrics** (the most important numbers for an allergic user):
- **Missed allergens:** the sum of FN in the `allergens` field, per method.
- **Warning recall:** how much of the ground-truth set `allergens ∪ may_contain` is covered
  by the predicted set `allergens ∪ may_contain`. Even if the model puts an allergen in the
  wrong list, the user is still warned; this metric shows the cases where the user is not
  warned at all.

---

## 4. Reliability, speed, cost

### 4.1 Valid JSON rate
The share of answers with `ok = true`. Errors are grouped by their `error` text:
invalid JSON, schema mismatch, API/network error.

### 4.2 Latency
- Median (p50), p95 and mean of `metrics.total_ms` per method. Failed answers are included.
- Mean per stage from `metrics.stages` (`ocr`, `llm`, `vlm`, `parse` …).
- **For a fair measurement:**
  - All methods run on the same computer, on the same network and in the same session.
  - The methods run **in turn**: for each question one method, then the other, then the next
    question, with the order rotated per question. Differences due to the time of day or the
    current network load therefore do not affect a single method.
  - Computer and network information is written to the result file.
- If an open-source model runs locally, the hardware (CPU/GPU, RAM) is reported as well.

### 4.3 Cost
- Mean cost per query and total cost per 1000 queries from `metrics.cost_usd`.
- Prices are taken only from `config/pricing.json`. The prices in this file are copied from
  the official pricing page, with source and date.
- If any call of a method has `cost_usd = null`, no cost is **reported** for that method
  ("price unknown" is written instead).
- For local models the API cost is 0; hardware cost is discussed separately in the report.

---

## 5. Measurement procedure

1. **Running and scoring are separate.** `run_eval.py` saves every answer as it is in
   `results/raw/`. `metrics.py` scores from these saved answers. If a scoring error is
   found, the answers are re-scored without calling the API again.
2. Every run file records: date, method name, model(s) used, `git` commit, a hash of the
   test-set files, and computer/network information.
3. The **final measurement** is made **once**, after the test set and the pipelines are frozen.
4. **Retry rule:**
   - Temporary errors (rate limit, 5xx, timeout) are retried at most 3 times. The error
     message of every retry is written to the raw record (`retry_errors`). The report shows,
     per method, how many calls were retried, the total number of retries, their causes, and
     the calls that still failed after all retries (`summary.md` §3). The latency of a
     retried call is taken from its final attempt.
   - Invalid JSON or schema errors are **not** retried; they count as errors.
5. Models run with `temperature 0` and every question is asked once. That the models are
   not fully deterministic is stated under Limitations.
6. No image is removed from the test set because of its results. If a ground-truth record
   seems wrong, it is checked with the Data Engineer; if it is corrected, **all methods** are
   re-scored and the correction is stated in the report.
7. **Statistics:** every rate is given with `n` and a 95 % confidence interval (Wilson).
   Because both methods answer the same questions, the accuracy difference is tested with
   McNemar's test. With a small test set, a non-significant difference is also a result to
   report.

### 5.1 Breakdowns
All accuracy metrics are also given by:
- **Source:** Open Food Facts / our own photos
- **Label language:** tr / en / other
- **Hard-case tag:** glare, curved, small_font, blurry, rotated, multilingual, none
- **Question category:** nutrition, allergen, unanswerable

If a group has fewer than 10 questions, this is stated next to the number.

---

## 6. Human baseline (Gain and Value – R7)

**Goal:** measure how long a person needs, and how accurate they are, when answering the
same question by looking at the label photo, and compare this with the system.

| Item | Decision |
|---|---|
| Participants | 3–4 people who have **not seen** the test-set labels before. The Data Engineer therefore does not take part, and nobody is asked about a product they photographed. People outside the team are preferred. |
| Material | 10 images drawn from the test set **at random with a fixed seed**, and their questions (about 30), spread over the categories (nutrition, allergen, unanswerable). The system is measured on the same questions. |
| Setting | The image is shown on screen, exactly the file given to the system (not the product itself). Every participant gets the questions in a different random order. |
| Time | Starts when the image and question appear and stops when the participant sends the answer. Measured by the answering screen (`streamlit run src/eval/human_baseline_app.py`), not by hand. The first question is a practice question and is not counted. |
| Answer | Recorded as free text, then converted to the system's format and scored with the rules of section 2. `?` always means "not on the label". The parser can misread free text, so every wrong human answer is checked by hand. If the text clearly states the expected answer (e.g. "not visible on the label"), a correction is written to `results/human_baseline_overrides.csv`. Such a correction only fixes a reading error; it never changes the content of the answer. |
| Record | `results/human_baseline/answers_<code>.csv` (one file per participant, so answers collected on different computers can be added without conflicts): participant code (no names), question, answer, time (ms). Codes: S1, S2 … and K1, K2 …. |

**Gains to compute:**
- `time saved per question = mean human time − mean system time (total_ms)`.
  The system time is model time only; the time the user needs to take the photo and type
  the question is not included. This is stated clearly in the report.
- `accuracy difference = system accuracy − human accuracy`, on the same 30 questions.
- `cost per query` (4.3) and `missed allergens` (3.2), per method.

In the report, every number is given with the formula and the file it comes from.

---

## 7. Decisions

1. **"May contain traces of" + a yes/no question.** If the label only says "may contain
   traces of X", the answer to "Does it contain X?" is **yes** (2.2). **Approved
   (1 Dec).** The rule is part of the shared instructions of both methods
   (`src/pipelines/prompts.py`). These questions are reported as a separate group
   (`may_contain_only`).
2. **`<0.5 g` values.** Entered as `0.5` with a note; no question is asked about them. The
   note always has the form `lt: salt_g` (comma-separated if several fields). The script
   leaves these fields out of scoring.
3. **Photos with unknown allergen information.** If the ingredient list is not visible,
   `ingredients_text: null`; if it is visible, the text. The script uses this to recognise
   the "unknown" case. The schema does not change.
4. **Both "contains" and "may contain".** Written only in the `allergens` list. In scoring,
   the prediction is brought to the same rule (3.2).
5. **Decimal separator.** Numbers in JSON files are always written with a **point** (`2.5`).
   Showing a comma in the interface is only display and does not affect scoring.
6. **Tolerance** (1 % relative or 0.005). **Approved (1 Dec).**
7. **Field-level scoring.** The extraction in every answer is scored separately; disagreement
   between the answers for the same image is counted separately (`summary.md` §2, "Images
   whose answers disagree"). **Approved (1 Dec).**
8. **Third method.** The open-source VLM (Qwen2-VL) is listed as an alternative in the
   report but not measured; the final evaluation compares two methods. The scripts work for
   any number of methods.
9. **Human-baseline participants.** People outside the team who have not seen the labels.
   **Approved (1 Dec).** Three participants took part (S1, K1, K2).

*This protocol was written in Turkish during the project and translated into English for
submission; the rules are unchanged.*
