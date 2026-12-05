# Evaluation results – `20261203-153947_dev_ocr_llm-vlm`

- Split: **dev** · questions: 60 · images: 20
- Methods: ocr_llm, vlm
- Run started: 2026-12-03T12:39:48.361151+00:00 · commit `fde32f2b4e` · data `705be6e8df71f0dc` · macOS-15.8.3-arm64-arm-64bit
- Rates: value [95 % Wilson CI] (k/n). Scoring rules: `docs/EVALUATION_PROTOCOL.md`.

## ⚠ Warnings

- Split is 'dev', not 'test': not for final results.
- 13 calls needed retries after transient errors (§5.4).

## 1. Main results

| Metric | ocr_llm | vlm |
|---|---|---|
| Accuracy (all questions) | 71.7 % [59–81] (43/60) | 98.3 % [91–100] (59/60) |
| Accuracy (valid answers only) | 71.7 % [59–81] (43/60) | 98.3 % [91–100] (59/60) |
| Valid JSON rate | 100.0 % [94–100] (60/60) | 100.0 % [94–100] (60/60) |
| Hallucination (unanswerable questions) | 0.0 % [0–26] (0/11) | 0.0 % [0–26] (0/11) |
| List answers, mean F1 | 0.85 | 0.98 |

## 2. Label extraction

| Metric | ocr_llm | vlm |
|---|---|---|
| Nutrition field accuracy | 32.5 % [28–37] (149/459) | 98.9 % [97–100] (454/459) |
| Fabricated field values | 0.0 % [0–5] (0/69) | 7.2 % [3–16] (5/69) |
| Reference unit (100g/100ml) | 68.3 % [56–79] (41/60) | 100.0 % [94–100] (60/60) |
| Allergens P / R / F1 | 0.95 / 0.80 / 0.87 | 0.98 / 1.00 / 0.99 |
| May contain P / R / F1 | 1.00 / 0.97 / 0.99 | 1.00 / 0.97 / 0.99 |
| **Missed allergens (count)** | 9 | 0 |
| Warning recall (contains ∪ may contain) | 89.3 % [81–94] (75/84) | 100.0 % [96–100] (84/84) |
| Images whose answers disagree on the extraction (§7.7) | 10 of 20 | 3 of 20 |

### Accuracy per nutrition field

| Field | ocr_llm | vlm |
|---|---|---|
| energy_kcal | 50 % (n=60), fabricated 0 | 98 % (n=60), fabricated 0 |
| energy_kj | 50 % (n=54), fabricated 0 | 100 % (n=54), fabricated 0 |
| fat_g | 21 % (n=57), fabricated 0 | 100 % (n=57), fabricated 0 |
| saturated_fat_g | 22 % (n=51), fabricated 0 | 100 % (n=51), fabricated 3 |
| carbohydrate_g | 25 % (n=60), fabricated 0 | 100 % (n=60), fabricated 0 |
| sugars_g | 22 % (n=54), fabricated 0 | 100 % (n=54), fabricated 0 |
| fiber_g | 50 % (n=12), fabricated 0 | 100 % (n=12), fabricated 2 |
| protein_g | 37 % (n=57), fabricated 0 | 96 % (n=57), fabricated 0 |
| salt_g | 28 % (n=54), fabricated 0 | 96 % (n=54), fabricated 0 |

## 3. Speed and cost

| Metric | ocr_llm | vlm |
|---|---|---|
| Latency p50 (ms) | 2814 | 2650 |
| Latency p95 (ms) | 6174 | 5494 |
| Latency mean (ms) | 3286 | 3152 |
| Stage means (ms) | preprocess 483, ocr 748, llm 2046, parse 0 | preprocess 67, vlm 3075, parse 0 |
| Cost per query (USD) | 0.000762 | 0.001041 |
| Cost per 1000 queries (USD) | 0.762 | 1.041 |
| Cost per correct answer (USD) | 0.001063 | 0.001058 |
| Tokens in / out (mean) | 537 / 240 | 1297 / 261 |

### Retries after temporary API errors (§5.4)

| Metric | ocr_llm | vlm |
|---|---|---|
| Calls that needed a retry | 5 of 60 | 8 of 60 |
| Retries in total | 6 | 11 |
| Still failed after all retries | 0 | 0 |
| Reasons | not recorded (older run) | not recorded (older run) |

Retried calls are timed on their final attempt only; a call that still failed counts as wrong.

## 4. Is the accuracy difference significant? (McNemar, same questions)

| A | B | Questions | Only A right | Only B right | p-value |
|---|---|---|---|---|---|
| ocr_llm | vlm | 60 | 1 | 17 | 0.000 |

## 5. Accuracy by group

### By question category

| category | ocr_llm | vlm |
|---|---|---|
| allergen | 88.0 % (22/25) | 96.0 % (24/25) |
| nutrition | 41.7 % (10/24) | 100.0 % (24/24) |
| unanswerable | 100.0 % (11/11) | 100.0 % (11/11) |

### By image source

| source | ocr_llm | vlm |
|---|---|---|
| openfoodfacts | 83.3 % (25/30) | 96.7 % (29/30) |
| own_photo | 60.0 % (18/30) | 100.0 % (30/30) |

### By label language

| label_language | ocr_llm | vlm |
|---|---|---|
| de ⚠ n<10 | 100.0 % (3/3) | 100.0 % (3/3) |
| es ⚠ n<10 | 66.7 % (2/3) | 100.0 % (3/3) |
| fr | 83.3 % (20/24) | 95.8 % (23/24) |
| tr | 60.0 % (18/30) | 100.0 % (30/30) |

### By hard-case tag

| hard_case | ocr_llm | vlm |
|---|---|---|
| (none) | 91.7 % (11/12) | 100.0 % (12/12) |
| blurry ⚠ n<10 | 55.6 % (5/9) | 100.0 % (9/9) |
| curved | 56.7 % (17/30) | 100.0 % (30/30) |
| faded ⚠ n<10 | 100.0 % (3/3) | 100.0 % (3/3) |
| glare | 50.0 % (6/12) | 100.0 % (12/12) |
| misaligned_table ⚠ n<10 | 33.3 % (1/3) | 100.0 % (3/3) |
| multilingual ⚠ n<10 | 77.8 % (7/9) | 100.0 % (9/9) |
| partially_hidden ⚠ n<10 | 33.3 % (1/3) | 100.0 % (3/3) |
| rotated ⚠ n<10 | 66.7 % (4/6) | 83.3 % (5/6) |
| small_font ⚠ n<10 | 55.6 % (5/9) | 100.0 % (9/9) |
