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
