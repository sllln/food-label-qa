# Report: sections 5.4–5.6 and heading 6 (Evaluation)

Owner: Kemal (Evaluation). Status: **final numbers, read and checked by Kemal (5 December 2026).**

Every number below comes from one of these files. Nothing was typed from memory or from a model card.
- `results/reports/20261204-015435_test_ocr_llm-vlm/summary.md` (and `summary.json`): final test run.
- `results/reports/human_baseline_20261204-015435_test_ocr_llm-vlm/gain.md` (and `gain.json`): human baseline.
- `results/reports/20261204-015435_test_ocr_llm-vlm/charts/*.png`: figures.

Run `20261204-015435_test_ocr_llm-vlm` was made once, on 4 December 2026, with commit `7c1f838`. It was re-scored on
5 December after a fix in allergen-name matching (PR #24). The re-scoring made no new API calls.

---

### 5.4 Test set

We evaluate on our own labelled test set (`summary.md`, header and section 5):
- **58 food-label photos** with **174 questions**, three per photo.
- Photos come from two sources:
  - 22 product photos from Open Food Facts (CC BY-SA).
  - 36 photos we took ourselves of products bought in Turkey.
- Label languages (per photo): Turkish 34, French 17, Spanish 3, and one each in Italian, Catalan, English and
  German. So 24 of the 58 labels are not in Turkish.
- Questions by category: 83 allergen questions, 76 nutrition questions and 15 "not on label" questions.

A separate development set of 20 photos (60 questions) was used to build and tune the methods. We did not look at
the test set during development. We ran the test set **once**, with the final code (commit `7c1f838`).

Each photo has a hand-made ground-truth record:
- the nutrition values per 100 g / 100 ml;
- the allergens;
- the "may contain" allergens;
- the ingredient text.

Each question also has an expected answer.

The 15 "not on label" questions ask for something the label does not show, such as a value that is not printed.
They test whether a method admits that the label does not say, instead of inventing a value.

Most photos carry at least one hard-case tag, for example glare (26 photos), curved surface (18), small font (17)
and rotated (7). We tag each photo, and each of its three questions then counts toward that tag. This is why the
`summary.md` tables give 78, 54, 51 and 21 questions for these four tags.

### 5.5 Metrics

The full scoring rules are in `docs/EVALUATION_PROTOCOL.md`. Selin approved them on 1 December, before any test
result existed. The code is `src/eval/metrics.py`, with unit tests for every rule.

| Metric | Definition | Why it matters to the user |
|---|---|---|
| Answer accuracy | Correct answers ÷ all questions. A failed call or invalid JSON counts as wrong. | Can I trust the answer? |
| Valid JSON rate | Responses that match our output schema ÷ all calls | The app can show a structured answer only if one comes back. |
| Hallucination rate | "Not on label" questions where the method gave a value ÷ all such questions | An invented value is worse than "not on the label". |
| Nutrition field accuracy | Correct per-100 g fields ÷ fields printed on the label | Quality of the extraction behind every answer |
| Fabricated field values | Fields filled in by the method although the label does not print them ÷ all such fields | Shows invented numbers. |
| Allergen precision / recall / F1 | Over the 14 EU allergens, with Turkish and English synonyms (for example "laktoz" counts as milk) | Recall is the safety-critical one. |
| Missed allergens | Allergens on the label that the method did not report | One miss can hurt an allergic user. |
| Latency p50 / p95 | Median and 95th-percentile time from request to answer, model time only | Waiting time at the shelf |
| Cost per query / per 1000 / per correct answer | Measured tokens × list price (`config/pricing.json`) | Running cost of the service |

Scoring rules:
- **Numbers:** a number answer is correct if it is within 1 % of the expected value, or within 0.005 in absolute
  terms. So 2.52 g is accepted for 2.5 g, but a decimal-point error (25 for 2.5) is not.
- **"May contain" questions:** if a label lists an allergen only under "may contain", the expected answer to
  "Does it contain X?" is "yes". This is the safe answer for an allergic user. These 15 questions are also reported
  as a separate group.
- **Statistics:** accuracy rates are given with 95 % Wilson confidence intervals. We compare the two methods with
  McNemar's exact test on the same questions.

Fair comparison. Both methods:
- used the same model (Gemini 3.5 Flash-Lite), the same instructions and the same output schema;
- ran on the same computer and network, on the same night, with the order of the two methods alternating from
  question to question;
- used temperature 0;
- got at most 3 retries, and only for temporary API errors.

21 of the 348 calls needed a retry: 12 for OCR + LLM and 9 for VLM. The causes were temporary 429 (rate limit) and
503 (overloaded) errors. No call failed after all retries (`summary.md`, section 3).

Two corrections were made after the run. Both were made without new API calls and both are visible in the
repository:
- **Allergen-name matching (PR #24).** The scorer did not recognise some correct names, such as "Sert kabuklu
  meyveler (kaju fıstığı)". We fixed the matching and re-scored the same raw answers. 2 answers became correct:
  one for each method.
- **Human answers.** We checked every wrong human answer by hand for parser errors. The parser had read all 27
  correctly, so no answer was changed (`results/human_baseline_overrides.csv`).

### 5.6 Results

**Table 5.1 – Main results on the test set (174 questions)** (`summary.md`, sections 1–3)

| Metric | OCR + LLM | VLM |
|---|---|---|
| Answer accuracy | 43.7 % [37–51] (76/174) | **95.4 % [91–98] (166/174)** |
| Valid JSON rate | 100 % (174/174) | 100 % (174/174) |
| Hallucination ("not on label" questions) | **0.0 % (0/15)** | 6.7 % (1/15) |
| Nutrition field accuracy | 23.6 % (325/1380) | **97.5 % (1346/1380)** |
| Fabricated field values | **0.0 % (0/135)** | 31.1 % (42/135) |
| Allergen precision / recall / F1 | 0.94 / 0.48 / 0.63 | **0.95 / 0.93 / 0.94** |
| Missed allergens | 147 of 282 | **21 of 282** |
| Latency p50 / p95 | 4.3 s / 7.3 s | **4.1 s / 6.5 s** |
| Cost per 1000 queries | **$0.76** | $1.09 |
| Cost per correct answer | $0.00175 | **$0.00114** |

"Missed allergens" counts over all 174 answers. Every answer contains the method's own extraction of the label, so
each photo's allergens are counted three times. In total, 282 allergens should have been found.

**Figure 5.1:** `charts/accuracy.png`. **Figure 5.2:** `charts/accuracy_by_category.png`.
**Figure 5.3:** `charts/accuracy_vs_speed.png`.

**Overall.**
- VLM answered 95.4 % of the questions correctly. OCR + LLM answered 43.7 %.
- The two methods answered the same 174 questions:
  - only VLM was right on 93 of them;
  - only OCR + LLM was right on 3.
- McNemar's test gives p < 0.001, so the difference is not due to chance.

**Where they differ** (`summary.md`, section 5).
- **Nutrition questions** show the largest gap: VLM 94.7 % (72/76), OCR + LLM 25.0 % (19/76). On many of our photos,
  Tesseract does not read the nutrition table well enough. Without the table, the language model has no values to
  work with.
- **Allergen questions:** VLM 96.4 % (80/83), OCR + LLM 50.6 % (42/83).
- **Our own photos** are harder than the Open Food Facts photos for both methods:
  - OCR + LLM: 36.1 % on our photos, 56.1 % on Open Food Facts.
  - VLM: 93.5 % on our photos, 98.5 % on Open Food Facts.
- **Hard cases:** OCR + LLM drops on small font (29.4 %, 15/51), glare (37.2 %, 29/78) and curved labels
  (38.9 %, 21/54). VLM stays at 94–98 % on these tags. VLM's weakest tags are rotated photos (85.7 %, 18/21) and
  misaligned tables (87.5 %, 21/24).
- Groups with fewer than 10 questions (most non-Turkish languages) are too small to draw conclusions from.

**Safety.**
- **Missed allergens:** VLM missed 21 of 282 allergens. OCR + LLM missed 147.
- **"May contain" questions:** VLM answered all 15 correctly. OCR + LLM answered 8 of 15.
- **Invented values: VLM's weakness.**
  - VLM filled in 42 of the 135 nutrition fields that the label does not show.
  - 24 of these 42 come from one photo (tr_0044). On that photo the per-100 g column is cut off, and VLM gave
    per-100 g values anyway (heading 7).
  - VLM also answered one "not on label" question with a number (1/15).
  - OCR + LLM never invented a value. When it could not read the label, it left the field empty.

**Speed and cost** (Figure 5.3, `charts/cost_per_1000.png`).
- **Speed:** both methods answer in about 4 seconds (p50: VLM 4.1 s, OCR + LLM 4.3 s).
- **Cost per query:** VLM costs more, $1.09 against $0.76 per 1000 queries, because the image adds input tokens
  (1293 against 562 on average).
- **Cost per correct answer:** VLM is cheaper, $0.00114 against $0.00175, because it is right much more often.

**Choice.** We recommend VLM as the method for the app. It is clearly more accurate, it misses far fewer
allergens, and it costs less per correct answer. Its weakness is that it sometimes gives values that are not on
the label. This links back to heading 3 (Alternative Methods).

---

## 6. Gain and Value

**Who gains:** a shopper who must check a label quickly. Two groups gain most:
- **People with a food allergy**, who need to know whether a product contains or may contain an allergen.
- **People reading a label in a language they do not know.** 24 of our 58 test labels are not in Turkish
  (`summary.md`, "By label language").

**How we measured it (protocol §6):**
- 3 people who had not seen the labels answered the same 30 questions on 10 test photos by looking at the photo.
- A script chose the photos at random with a fixed seed. Each person got the questions in a different random order,
  after one practice question.
- The answering screen (`src/eval/human_baseline_app.py`) timed each answer, from the moment the photo and question
  appear until the answer is sent.
- Answers were scored with the same rules as the system (`src/eval/human_baseline.py`).

**Table 6.1 – Human vs system on the same 30 questions** (`gain.md`)

| | Person | OCR + LLM | VLM |
|---|---|---|---|
| Accuracy | 69.0 % (60/87) | 26.7 % (8/30) | **96.7 % (29/30)** |
| Accuracy without the 4 "may contain only" questions | 73.7 % (56/76) | 23.1 % (6/26) | **96.2 % (25/26)** |
| Mean time per question | 10.1 s | 4.4 s | **4.1 s** |
| Median time per question | 8.0 s | 5.0 s | 4.0 s |

The second row matters because of one rule difference:
- The system is told that "may contain X" means the answer to "Does it contain X?" is yes.
- The participants were not told this.
- So we also report accuracy without those 4 questions.

**Table 6.2 – Gain of the app (VLM)**

| Figure | Value | How it is calculated | Source |
|---|---|---|---|
| Time saved per question | **6.0 s** | mean human time − mean system time (`total_ms`) | `gain.md`, "Gain" |
| Speed-up | **2.5×** | mean human time ÷ mean system time | `gain.md`, "Gain" |
| Accuracy vs a person | **+27.7 pp** (+22.5 pp without the "may contain only" questions) | system accuracy − human accuracy, same questions | `gain.md`, "Gain" |
| Cost per query | **$0.00109** | mean of (input tokens × $0.30 + output tokens × $2.50) per 1M tokens | `summary.md`, section 3 |
| Cost per 1000 questions | **$1.09** | cost per query × 1000 | `summary.md`, section 3 |
| Cost per correct answer | **$0.00114** | total cost ÷ number of correct answers | `summary.md`, section 3 |
| Allergens missed | **21 of 282** (OCR + LLM: 147) | allergens on the label that the method did not report | `summary.md`, section 2 |

**Figure 6.1:** `charts/human_vs_system_time.png`.

**Where people went wrong.**
- People were good at nutrition questions: 92.9 % (39/42).
- They were weak at allergen questions: 47.6 % (20/42).
  - They often answered "?" to "Which allergens does it contain?". To answer it, a person has to search the whole
    ingredient list.
  - Some missed allergens that appear only under "may contain".
- VLM answered 93.3 % (14/15) of the same allergen questions correctly.
- So the largest gain for the user is not speed but **allergen safety**.

**Manual steps removed.** To answer "Does it contain gluten?", a person has to:
1. find the ingredient list;
2. translate it, if the label is in a foreign language;
3. scan it for every gluten source (wheat, barley, rye, oats);
4. check the "may contain" line.

The app replaces these four steps with two: take a photo and type the question.

For a nutrition question, a person has to find the nutrition table, then the per-100 g column, then the right row.

**Honest limits of these numbers.**
- **System time is model time only.** Taking the photo and typing the question are not included, and the person
  also needs time to read the answer.
- **The human group is small**: 3 people, 87 scored answers. The confidence intervals in `gain.md` are wide, for
  example 59–78 % for human accuracy.
- **Foreign-language labels did not slow our participants down.** The 34 answers on French and Italian labels took
  9.7 s on average, against 10.4 s on Turkish labels (`gain.json`, `by_language`). We cannot show a time gain for
  foreign labels with this group.
- **Costs use list prices.** The prices are Google's list prices for Gemini 3.5 Flash-Lite ($0.30 input,
  $2.50 output per 1M tokens), as checked on 1 December 2026 (`config/pricing.json`). The cost figures show the cost at these list prices.

---

## For the slides and the video (1:40–2:00)

**Results slide:**
- Figure 5.1, plus: "VLM 95.4 %, OCR + LLM 43.7 % on 174 test questions (McNemar p < 0.001)."

**Gain slide:**
- Figure 6.1, plus three numbers: 6.0 s saved per question (2.5× faster), $1.09 per 1000 questions, 21 of 282
  allergens missed (OCR + LLM: 147).

**Video narration** (about 20 seconds):
> "On our 58-photo test set, the vision-language model answered 95 percent of the questions correctly; OCR plus
> LLM answered 44 percent. A person needed 10 seconds per question; our system needs 4, two and a half times
> faster, at about one dollar per thousand questions. People got only half of the allergen questions right; the
> model got 93 percent. It can still invent values when part of a label is hidden, so allergic users should check
> the label for severe allergies."
