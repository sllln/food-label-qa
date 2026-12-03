# OCR Engine Comparison

Date: December 1, 2026
Dataset: 20 development images

| Engine | Character Coverage | Average Time | Non-empty Results |
|---|---:|---:|---:|
| Tesseract | 74.37% | 0.80 s | 19/20 |
| EasyOCR | 74.66% | 17.63 s | 20/20 |
| PaddleOCR | 71.55% | 7.17 s | 20/20 |

## Selected Engine

Tesseract was selected because of its faster processing
time and comparable ingredient character coverage.

## Limitations

Character coverage is an approximate metric, not full
OCR accuracy. Only development images were evaluated.
Tesseract returned empty text for one image.

## LLM Configuration

Model: gemini-3.5-flash-lite
Temperature: 0
Output format: JSON
Timeout: 60 seconds
Attempts: 1

## Current API Status

Gemini 3.8 Flash returned HTTP 503 errors.
Gemini 3.5 Flash Lite was selected after successful
text, vision and JSON validation tests.

The OCR + LLM pipeline completed a real API test
successfully.

- Total processing time: 2.68 seconds
- Input tokens: 534
- Output tokens: 319
- Pipeline ready: True
- Unit and integration tests: 78 passed

Full dataset answer accuracy and API cost
remain to be evaluated.

## References

1. Smith, R. (2007). An Overview of the Tesseract OCR Engine.
   ICDAR, pp. 629-633.
   https://doi.org/10.1109/ICDAR.2007.4376991

2. Du, Y. et al. (2020). PP-OCR: A Practical Ultra Lightweight OCR System.
   https://arxiv.org/abs/2009.09941

3. Gemini Team (2024). Gemini 1.5: Unlocking multimodal
   understanding across millions of tokens of context.
   https://arxiv.org/abs/2403.05530

## Tesseract Configuration Experiments

Date: December 3, 2026

Dataset: 20 development images only.

All configurations used the same initial grayscale,
autocontrast and orientation correction preprocessing.

| Configuration | Non-empty Results | Average OCR Time | Average Characters |
|---|---:|---:|---:|
| Default | 19/20 | 0.75 s | 820.4 |
| PSM 6 | 20/20 | 0.78 s | 894.0 |
| PSM 11 | 20/20 | 0.76 s | 933.7 |
| 2x + PSM 6 | 20/20 | 2.05 s | 887.5 |
| 2x + PSM 11 | 20/20 | 2.02 s | 979.0 |
| Adaptive threshold + 2x + PSM 6 | 20/20 | 2.41 s | 1736.5 |

Character count measures extracted text volume,
not OCR correctness. Adaptive thresholding produced
substantial OCR noise.

## End-to-End Development Evaluation

Three configurations were evaluated on 60 questions.

| Metric | Default | PSM 11 | 2x + PSM 11 |
|---|---:|---:|---:|
| Overall accuracy | 68.3% | 70.0% | 63.3% |
| Nutrition question accuracy | 41.7% | 41.7% | 37.5% |
| Allergen question accuracy | 80.0% | 84.0% | 72.0% |
| Own-photo accuracy | 56.7% | 60.0% | 56.7% |
| Average OCR latency | 730 ms | 757 ms | 1996 ms |
| Average total latency | 4419 ms | 5192 ms | 7731 ms |

## Allergen and Nutrition Field Comparison

| Metric | Default | PSM 11 |
|---|---:|---:|
| Missed allergens | 10 | 12 |
| Nutrition field accuracy | 32.7% | 37.0% |
| Correct nutrition fields | 150/459 | 170/459 |
| Warning recall | 89.3% | 85.7% |
| Detected warnings | 75/84 | 72/84 |

PSM 11 improved nutrition field accuracy by 4.3
percentage points but increased missed allergens by 2.

One API connection error occurred during the PSM 11
evaluation, which limits direct comparison.

Decision (December 3, 2026): the default Tesseract mode is kept.
Missed allergens are the most safety-relevant error in this project,
and PSM 11 increased them from 10 to 12. The overall accuracy gain
(+1.7 points, one question out of 60) is within the variation seen
between repeated runs of the same configuration.

All 91 unit tests passed. The test split, VLM and
evaluation pipeline were not modified.
