# Evaluation results – `20261204-015435_test_ocr_llm-vlm`

- Split: **test** · questions: 174 · images: 58
- Methods: ocr_llm, vlm
- Run started: 2026-12-03T22:54:42.602128+00:00 · commit `7c1f838e26` · data `705be6e8df71f0dc` · macOS-15.8.3-arm64-arm-64bit
- Rates: value [95 % Wilson CI] (k/n). Scoring rules: `docs/EVALUATION_PROTOCOL.md`.

## ⚠ Warnings

- 21 calls needed retries after transient errors (§5.4).

## 1. Main results

| Metric | ocr_llm | vlm |
|---|---|---|
| Accuracy (all questions) | 43.7 % [37–51] (76/174) | 95.4 % [91–98] (166/174) |
| Accuracy (valid answers only) | 43.7 % [37–51] (76/174) | 95.4 % [91–98] (166/174) |
| Valid JSON rate | 100.0 % [98–100] (174/174) | 100.0 % [98–100] (174/174) |
| Hallucination (unanswerable questions) | 0.0 % [0–20] (0/15) | 6.7 % [1–30] (1/15) |
| List answers, mean F1 | 0.49 | 0.97 |

## 2. Label extraction

| Metric | ocr_llm | vlm |
|---|---|---|
| Nutrition field accuracy | 23.6 % [21–26] (325/1380) | 97.5 % [97–98] (1346/1380) |
| Fabricated field values | 0.0 % [0–3] (0/135) | 31.1 % [24–39] (42/135) |
| Reference unit (100g/100ml) | 64.9 % [58–72] (113/174) | 100.0 % [98–100] (174/174) |
| Allergens P / R / F1 | 0.94 / 0.48 / 0.63 | 0.95 / 0.93 / 0.94 |
| May contain P / R / F1 | 0.86 / 0.45 / 0.59 | 0.90 / 0.92 / 0.91 |
| **Missed allergens (count)** | 147 | 21 |
| Warning recall (contains ∪ may contain) | 49.4 % [45–54] (267/540) | 96.7 % [95–98] (522/540) |
| Images whose answers disagree on the extraction (§7.7) | 29 of 58 | 24 of 58 |

### Accuracy per nutrition field

| Field | ocr_llm | vlm |
|---|---|---|
| energy_kcal | 31 % (n=171), fabricated 0 | 99 % (n=171), fabricated 3 |
| energy_kj | 35 % (n=147), fabricated 0 | 99 % (n=147), fabricated 3 |
| fat_g | 25 % (n=159), fabricated 0 | 99 % (n=159), fabricated 3 |
| saturated_fat_g | 17 % (n=162), fabricated 0 | 98 % (n=162), fabricated 3 |
| carbohydrate_g | 22 % (n=162), fabricated 0 | 98 % (n=162), fabricated 6 |
| sugars_g | 22 % (n=159), fabricated 0 | 98 % (n=159), fabricated 6 |
| fiber_g | 12 % (n=99), fabricated 0 | 90 % (n=99), fabricated 9 |
| protein_g | 22 % (n=156), fabricated 0 | 96 % (n=156), fabricated 6 |
| salt_g | 22 % (n=165), fabricated 0 | 98 % (n=165), fabricated 3 |

## 3. Speed and cost

| Metric | ocr_llm | vlm |
|---|---|---|
| Latency p50 (ms) | 4287 | 4088 |
| Latency p95 (ms) | 7303 | 6530 |
| Latency mean (ms) | 4365 | 4039 |
| Stage means (ms) | preprocess 475, ocr 794, llm 3087, parse 0 | preprocess 71, vlm 3959, parse 0 |
| Cost per query (USD) | 0.000763 | 0.001091 |
| Cost per 1000 queries (USD) | 0.763 | 1.091 |
| Cost per correct answer (USD) | 0.001747 | 0.001143 |
| Tokens in / out (mean) | 562 / 238 | 1293 / 281 |

### Retries after temporary API errors (§5.4)

| Metric | ocr_llm | vlm |
|---|---|---|
| Calls that needed a retry | 12 of 174 | 9 of 174 |
| Retries in total | 15 | 10 |
| Still failed after all retries | 0 | 0 |
| Reasons | 429 rate limit / quota: 9, 503 unavailable / overloaded: 6 | 503 unavailable / overloaded: 5, 429 rate limit / quota: 5 |

Retried calls are timed on their final attempt only; a call that still failed counts as wrong.

## 4. Is the accuracy difference significant? (McNemar, same questions)

| A | B | Questions | Only A right | Only B right | p-value |
|---|---|---|---|---|---|
| ocr_llm | vlm | 174 | 3 | 93 | 0.000 |

## 5. Accuracy by group

### By question category

| category | ocr_llm | vlm |
|---|---|---|
| allergen | 50.6 % (42/83) | 96.4 % (80/83) |
| nutrition | 25.0 % (19/76) | 94.7 % (72/76) |
| unanswerable | 100.0 % (15/15) | 93.3 % (14/15) |

### By image source

| source | ocr_llm | vlm |
|---|---|---|
| openfoodfacts | 56.1 % (37/66) | 98.5 % (65/66) |
| own_photo | 36.1 % (39/108) | 93.5 % (101/108) |

### By label language

| label_language | ocr_llm | vlm |
|---|---|---|
| ca ⚠ n<10 | 66.7 % (2/3) | 100.0 % (3/3) |
| de ⚠ n<10 | 33.3 % (1/3) | 100.0 % (3/3) |
| en ⚠ n<10 | 66.7 % (2/3) | 66.7 % (2/3) |
| es ⚠ n<10 | 77.8 % (7/9) | 100.0 % (9/9) |
| fr | 52.9 % (27/51) | 98.0 % (50/51) |
| it ⚠ n<10 | 33.3 % (1/3) | 100.0 % (3/3) |
| tr | 35.3 % (36/102) | 94.1 % (96/102) |

### By hard-case tag

| hard_case | ocr_llm | vlm |
|---|---|---|
| (none) | 83.3 % (10/12) | 100.0 % (12/12) |
| blurry ⚠ n<10 | 33.3 % (3/9) | 100.0 % (9/9) |
| creased | 33.3 % (9/27) | 96.3 % (26/27) |
| curved | 38.9 % (21/54) | 94.4 % (51/54) |
| faded ⚠ n<10 | 100.0 % (3/3) | 100.0 % (3/3) |
| glare | 37.2 % (29/78) | 94.9 % (74/78) |
| low_contrast ⚠ n<10 | 0.0 % (0/3) | 100.0 % (3/3) |
| misaligned_table | 50.0 % (12/24) | 87.5 % (21/24) |
| multilingual | 46.7 % (28/60) | 93.3 % (56/60) |
| multiple_columns ⚠ n<10 | 22.2 % (2/9) | 100.0 % (9/9) |
| multiple_labels ⚠ n<10 | 0.0 % (0/3) | 100.0 % (3/3) |
| partially_hidden | 47.6 % (10/21) | 95.2 % (20/21) |
| rotated | 42.9 % (9/21) | 85.7 % (18/21) |
| small_font | 29.4 % (15/51) | 98.0 % (50/51) |
| white_on_dark | 50.0 % (6/12) | 100.0 % (12/12) |

### By special groups (may_contain_only: §2.2)

| special | ocr_llm | vlm |
|---|---|---|
| may_contain_only | 53.3 % (8/15) | 100.0 % (15/15) |
