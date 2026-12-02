# Report draft: evaluation parts of heading 5, and heading 6

Owner: Kemal (Evaluation). Status: **skeleton, no numbers yet.**

How to fill it:
- Every `⟨…⟩` is filled from the file named next to it. Nothing is typed from memory,
  from a model card or from an AI answer (assignment §9: that would count as a fabricated result).
- Final numbers come from **one** test-set run (protocol §5.2):
  - `results/reports/<run_id>/summary.md` and `summary.json`: tables and numbers.
  - `results/reports/<run_id>/charts/*.png`: figures.
  - `results/reports/human_baseline_<run_id>/gain.md` and `gain.json`: heading 6.
  - `results/reports/<run_id>/failures.csv`: failure example for heading 7.
- Commands, in order:
  ```bash
  python -m src.eval.run_eval --methods ocr_llm vlm --split test
  python -m src.eval.report results/raw/<run_id>.jsonl
  python -m src.eval.human_baseline score results/raw/<run_id>.jsonl
  python -m src.eval.charts results/reports/<run_id> --gain results/reports/human_baseline_<run_id>/gain.json
  ```
- Before copying anything, check that the "⚠ Warnings" list at the top of `summary.md` and
  `gain.md` is empty, or explain each warning in the text.

---

## 5. Implementation and Results

> 5.1 Data (Zülal) and 5.2 Implementation (Zelal: OCR + LLM, Begüm: VLM) go here.
> The parts below are the evaluation parts.

### 5.3 Test set

We evaluate on our own labelled test set:
- ⟨n_images⟩ food-label photos with ⟨n_questions⟩ questions (`summary.md`, header).
- Photos come from two sources (`summary.md`, "By image source"):
  - ⟨n⟩ product photos from Open Food Facts (CC BY-SA).
  - ⟨n⟩ photos we took ourselves.
- Label languages: ⟨tr n, fr n, …⟩.
- Questions by category: ⟨nutrition n, allergen n, not on label n⟩.

A separate development set of 20 images was used to build and tune the methods. The test set was
not looked at during development, and it was run **once** with the final code (commit
⟨commit⟩, `summary.md` header).

Each image has a hand-made ground-truth record: the nutrition values per 100 g / 100 ml, the
allergens, the "may contain" allergens and the ingredient text. Each question also has an expected
answer.

Some questions ask for something that is not printed on the label. These "not on label" questions
test whether a method admits that the label does not say, instead of inventing a value.

### 5.4 Metrics

The full scoring rules are in `docs/EVALUATION_PROTOCOL.md`; the code is `src/eval/metrics.py`,
with one unit test per rule.

| Metric | Definition | Why it matters to the user |
|---|---|---|
| Answer accuracy | Correct answers ÷ all questions. A failed call or invalid JSON counts as wrong. | Can I trust the answer? |
| Valid JSON rate | Responses that match our output schema ÷ all calls | The app can only show a structured answer if one comes back |
| Hallucination rate | "Not on label" questions where the method gave a value ÷ all such questions | An invented calorie value or allergen answer is worse than "not on the label" |
| Nutrition field accuracy | Correct per-100 g fields ÷ fields printed on the label | Quality of the extraction behind every answer |
| Allergen precision / recall / F1 | Over the 14 EU allergens, with Turkish / English synonyms (e.g. "laktoz" counts as milk) | Recall is the safety-critical one |
| Missed allergens | Number of allergens on the label that the method did not report | One miss can hurt an allergic user |
| Latency p50 / p95 | Median and 95th-percentile time from request to answer, model time only | Waiting time at the shelf |
| Cost per query / per 1000 / per correct answer | Measured tokens × list price (`config/pricing.json`) | Running cost of the service |

Number answers count as correct within 1 % (or 0.005 absolute), so 2.52 g is accepted for 2.5 g
but a decimal-point error (25 for 2.5) is not.

Accuracy rates are given with 95 % Wilson confidence intervals. The difference between the two
methods is tested with McNemar's exact test on the same questions.

To keep the comparison fair, both methods:
- ran on the same machine and network, in a rotated order;
- used temperature 0;
- got at most 3 retries, and only for temporary API errors (rate limit, timeout).

### 5.5 Results

**Table 5.1 – Main results on the test set** (`summary.md`, section 1)

| Metric | OCR + LLM | VLM |
|---|---|---|
| Answer accuracy | ⟨⟩ | ⟨⟩ |
| Valid JSON rate | ⟨⟩ | ⟨⟩ |
| Hallucination (not-on-label questions) | ⟨⟩ | ⟨⟩ |
| Nutrition field accuracy | ⟨⟩ | ⟨⟩ |
| Allergen precision / recall / F1 | ⟨⟩ | ⟨⟩ |
| Missed allergens (count) | ⟨⟩ | ⟨⟩ |
| Latency p50 / p95 | ⟨⟩ | ⟨⟩ |
| Cost per 1000 queries (USD) | ⟨⟩ | ⟨⟩ |

**Figure 5.1:** `charts/accuracy.png`. **Figure 5.2:** `charts/accuracy_by_category.png`.
**Figure 5.3:** `charts/accuracy_vs_speed.png`.

Write the text from the tables, one point per paragraph:
1. **Overall:** ⟨method⟩ answered ⟨x %⟩ of the questions correctly, against ⟨y %⟩ for ⟨other
   method⟩. McNemar p = ⟨p⟩ (`summary.md`, section 4).
   - If p ≥ 0.05, write that the test set is too small to say one is more accurate. Do not
     call it "better".
2. **Where they differ:** by category (Figure 5.2), and by label language and hard case
   (`summary.md`, section 5).
   - Groups marked ⚠ have fewer than 10 questions. Mention them only as a tendency.
3. **Safety:** missed allergens and the hallucination rate.
4. **Speed and cost:** p50 / p95 and cost per 1000 (Figure 5.3, `charts/cost_per_1000.png`).
   - Also give the cost per **correct** answer (`summary.md`, section 3).
5. **Choice:** which method the app uses by default, and why, in one sentence. Tie it back to
   heading 3, Alternative Methods.

---

## 6. Gain and Value

**Who gains:** a shopper who must check a label quickly. Two cases matter most:
- People with a food allergy, who need to know whether a product contains or may contain an
  allergen.
- People reading a label in a language they do not know. ⟨n⟩ of our ⟨N⟩ test labels are not in
  Turkish (`summary.md`, "By label language").

**How we measured it:**
- ⟨n_participants⟩ people who had not seen the labels answered the same ⟨n⟩ questions on ⟨n⟩ test
  images by looking at the photo (protocol §6).
- Their answers were timed by a script and scored with the same rules as the system
  (`src/eval/human_baseline.py`).

**Table 6.1 – Gain per question, same questions** (`gain.md`)

| Figure | Value | How it is calculated | Source |
|---|---|---|---|
| Time saved per question | ⟨s⟩ | mean human time − mean system time (`total_ms`) | `gain.md`, "Gain" |
| Speed-up | ⟨×⟩ | mean human time ÷ mean system time | `gain.md`, "Gain" |
| Accuracy vs a person | ⟨pp⟩ | system accuracy − human accuracy, same questions | `gain.md`, "Gain" |
| Time saved on non-Turkish labels | ⟨s⟩ | the same, foreign-language labels only | `gain.md`, "By label language" |
| Cost per query | ⟨USD⟩ | mean of (input tokens × input price + output tokens × output price) | `summary.md`, section 3 |
| Cost per 1000 questions | ⟨USD⟩ | cost per query × 1000 | `summary.md`, section 3 |
| Cost per correct answer | ⟨USD⟩ | cost per query ÷ accuracy | `summary.md`, section 3 |
| Allergens missed | ⟨n of N⟩ | allergens on the label the method did not report | `summary.md`, section 2 |

**Figure 6.1:** `charts/human_vs_system_time.png`.

**Manual steps removed:** to answer "Does it contain gluten?", a person has to:
1. Find the ingredient list.
2. If the label is in a foreign language, translate it.
3. Scan it for every gluten source (wheat, barley, rye, oats…).
4. Check the "may contain" line.

The app replaces these four steps with two: take a photo and type the question. For a nutrition
question, the person has to:
1. Find the nutrition table.
2. Find the per-100 g column.
3. Find the right row.

**Honest limits of these numbers** (put them in the text, not only in heading 7):
- System time is model time only. Taking the photo and typing the question are not included, and
  the person also needs time to read the answer.
- The human group is small (⟨n⟩ people), so the confidence intervals in `gain.md` are wide.
- Costs use list prices on ⟨date⟩ from `config/pricing.json`. If we ran on a free tier, say so:
  the real bill was then 0, and the figure shows the cost at list price.

---

## For the slides and the video (1:40–2:00)

One results slide:
- Figure 5.1, plus one sentence on accuracy with the McNemar result.

One gain slide:
- Figure 6.1, plus three numbers: time saved per question, cost per 1000 questions, allergens
  missed.

Video narration, about 20 seconds; fill the brackets from Table 6.1:
> "On our ⟨N⟩-image test set, ⟨method⟩ answered ⟨x⟩ % of the questions correctly. A person
> needed ⟨h⟩ seconds per question; our system needs ⟨s⟩, ⟨k⟩ times faster, at ⟨c⟩ dollars per
> thousand questions. It missed ⟨m⟩ of ⟨N⟩ allergens, so users should still check the
> label if their allergy is severe."
