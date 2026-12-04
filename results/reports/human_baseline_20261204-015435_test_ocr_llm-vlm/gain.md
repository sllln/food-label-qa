# Human baseline vs system – run `20261204-015435_test_ocr_llm-vlm`

- Items: 30 questions on 10 images from split **test** (seed 20261201, sources {'openfoodfacts': 4, 'own_photo': 6})
- Participants: 3 (K1, K2, S1) · scored answers: 87
- Rates: value [95 % Wilson CI] (k/n). Human answers are scored with the same rules as the system (`docs/EVALUATION_PROTOCOL.md` §2, §6).

## ⚠ Warnings

- Participant K1 has 29 of 30 questions scored (skipped or unfinished).
- Participant S1 has 28 of 30 questions scored (skipped or unfinished).

## Same questions: human vs system

| Metric | Human | ocr_llm | vlm |
|---|---|---|---|
| Accuracy | 69.0 % [59–78] (60/87) | 26.7 % [14–44] (8/30) | 96.7 % [83–99] (29/30) |
| Accuracy without the 4 may-contain-only questions | 73.7 % [63–82] (56/76) | 23.1 % [11–42] (6/26) | 96.2 % [81–99] (25/26) |
| Hallucination (unanswerable) | 66.7 % [21–94] (2/3) | 0.0 % [0–79] (0/1) | 0.0 % [0–79] (0/1) |
| Time per question, mean | 10.1 s | 4.4 s | 4.1 s |
| Time per question, median | 8.0 s | 5.0 s | 4.0 s |
| Cost per query (USD) | – | 0.000741 | 0.001107 |

May-contain-only questions (off_0015_q2, tr_0015_q2, tr_0019_q3, tr_0041_q3): yes/no questions about an allergen that the label lists only under "may contain". The expected answer is "yes" (§2.2). The system is told this rule; participants were not. Both accuracy rows are reported.

## Gain (R7)

| Gain | Formula | ocr_llm | vlm |
|---|---|---|---|
| Time saved per question | human mean time − system mean time | 5.7 s | 6.0 s |
| Speed-up | human mean time ÷ system mean time | 2.3× | 2.5× |
| Accuracy difference | system accuracy − human accuracy | -42.3 pp | +27.7 pp |
| Accuracy difference without may-contain-only questions | same, without the may-contain-only questions | -50.6 pp | +22.5 pp |

System time is model time only (`total_ms`); taking the photo and typing the question are not included. Human time runs from the moment the image and question appear until the answer is sent.

## Accuracy by question category

| Category | Human | ocr_llm | vlm |
|---|---|---|---|
| allergen | 47.6 % [33–62] (20/42) | 33.3 % [15–58] (5/15) | 93.3 % [70–99] (14/15) |
| nutrition | 92.9 % [81–98] (39/42) | 14.3 % [4–40] (2/14) | 100.0 % [78–100] (14/14) |
| unanswerable | 33.3 % [6–79] (1/3) | 100.0 % [21–100] (1/1) | 100.0 % [21–100] (1/1) |

## By label language (accuracy, mean time)

| Label language | Human | ocr_llm | vlm |
|---|---|---|---|
| fr | 72 % (18/25), 10.0 s | 33 % (3/9) ⚠, 4.1 s | 100 % (9/9) ⚠, 3.8 s |
| it | 56 % (5/9) ⚠, 8.9 s | 33 % (1/3) ⚠, 4.0 s | 100 % (3/3) ⚠, 5.9 s |
| tr | 70 % (37/53), 10.4 s | 22 % (4/18), 4.7 s | 94 % (17/18), 3.9 s |

⚠ = fewer than 10 answers: too few to conclude.

## Per participant

| Participant | Accuracy | Mean time | Median time |
|---|---|---|---|
| K1 | 69.0 % [51–83] (20/29) | 10.1 s | 8.4 s |
| K2 | 70.0 % [52–83] (21/30) | 7.7 s | 5.8 s |
| S1 | 67.9 % [49–82] (19/28) | 12.6 s | 10.6 s |
