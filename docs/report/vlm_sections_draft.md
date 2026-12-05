# Report draft: VLM parts of heading 2 (and later 3 and 5.2)

Owner: Begüm (VLM). Status: **headings 2, 3 and 5.2 ready**; test-set numbers filled from `results/reports/20261204-015435_test_ocr_llm-vlm/summary.md` (174 questions, 58 images).

Rules for this file:
- Every source below was opened on arXiv by Begüm (title, authors, venue, abstract checked; see `docs/AI_USAGE.md`, 2026-12-02).
- No numbers from the papers are used except where the abstract states them.
- Zelal's OCR + LLM sources (Tesseract, PP-OCR, LayoutLMv3, Gemini 1.5) are listed in `docs/ocr_comparison.md`; do not number them twice when the sections are merged.

---

## 2. Literature Review – OCR-free and vision-language models

> Goes after Zelal's part on OCR-based pipelines. Numbering [V1]–[V5] is temporary; renumber when merged.

**Limits of the OCR-first design.** Most document understanding systems first run an OCR engine and then reason over its text output. Kim et al. [V1] name three weaknesses of this design: the extra compute cost of OCR, OCR models that do not transfer well to new languages or document types, and OCR errors that pass unchanged into every later step. Food labels show all three: they are multilingual (our development set alone has Turkish, French, German and Spanish labels), printed in small fonts on curved or shiny packaging, and a single misread digit changes a nutrition value. To avoid these problems, [V1] proposes Donut, a Transformer that reads the document image directly and outputs structured text such as JSON, without any OCR step.

**Learning to read from pixels.** Pix2Struct [V2] follows the same OCR-free idea at a larger scale. It is pretrained to turn masked screenshots of web pages into simplified HTML, a task that, according to the authors, covers OCR, language modelling and image captioning at the same time. One pretrained model then reaches strong results on documents, illustrations, user interfaces and natural images. Both [V1] and [V2] show that reading text and understanding layout can be learned end to end, which is the assumption behind our VLM method.

**General-purpose vision-language models.** LLaVA [V3] connects a pretrained vision encoder to a large language model and trains the combined model end to end on instruction-following data, so that it can answer free-form questions about an image. This vision encoder + LLM design is common in open-source VLMs, and it shows the general idea our VLM method relies on: one model that sees the image and answers the question in natural language. Qwen2-VL [V4] is an open-weight model family (2B, 8B and 72B parameters) whose main idea is dynamic resolution: images of different sizes are turned into a different number of visual tokens instead of being resized to one fixed size. This matters for food labels, where the important text is often very small. Because its weights are open, Qwen2-VL can run locally, which would keep photos on the user's device; we discuss it as the open-source alternative in heading 3 (listed, not measured).

**How well do VLMs read text?** Liu et al. [V5] built OCRBench, a benchmark of 29 datasets that tests the OCR ability of large multimodal models, including GPT-4V and Gemini, on text recognition, scene-text and document question answering and key information extraction. They report that these models are strong on many text tasks but still weak on multilingual and handwritten text and on text without semantic meaning, i.e. text the model cannot guess from context. This is relevant to nutrition tables, which are mostly numbers and units that the model cannot infer from context, so exact-value errors are possible even when the answer looks fluent. In our development runs we saw one error of this kind (the kJ value of a curved bottle label given as kcal); the failure example for heading 7 will be taken from the test-set run.

**Relation to our work.** [V1] and [V2] motivate the question of whether the OCR step is needed at all; [V3] and [V4] describe the type of model we use and our open-source alternative; [V5] explains why a VLM should still be measured on exact values rather than assumed to read perfectly. Unlike these papers, we do not train a model: we compare two ready-made pipelines (OCR + LLM vs. VLM) that use the **same** Gemini model, so that the difference in results can be attributed to the OCR step.

### References (VLM part)

- [V1] G. Kim, T. Hong, M. Yim, J. Nam, J. Park, J. Yim, W. Hwang, S. Yun, D. Han, S. Park. *OCR-free Document Understanding Transformer.* ECCV 2022. arXiv:2111.15664. https://arxiv.org/abs/2111.15664
- [V2] K. Lee, M. Joshi, I. Turc, H. Hu, F. Liu, J. Eisenschlos, U. Khandelwal, P. Shaw, M.-W. Chang, K. Toutanova. *Pix2Struct: Screenshot Parsing as Pretraining for Visual Language Understanding.* ICML 2023 (PMLR 202). arXiv:2210.03347. https://arxiv.org/abs/2210.03347
- [V3] H. Liu, C. Li, Q. Wu, Y. J. Lee. *Visual Instruction Tuning.* NeurIPS 2023. arXiv:2304.08485. https://arxiv.org/abs/2304.08485
- [V4] P. Wang, S. Bai, S. Tan, et al. *Qwen2-VL: Enhancing Vision-Language Model's Perception of the World at Any Resolution.* arXiv preprint, 2024. arXiv:2409.12191. https://arxiv.org/abs/2409.12191
- [V5] Y. Liu, Z. Li, M. Huang, B. Yang, W. Yu, C. Li, X. Yin, C.-L. Liu, L. Jin, X. Bai. *OCRBench: On the Hidden Mystery of OCR in Large Multimodal Models.* Science China Information Sciences, 67, 220102 (2024). DOI 10.1007/s11432-024-4235-6. arXiv:2305.07895. https://arxiv.org/abs/2305.07895

---

## 3. Alternative Methods (draft – to be merged with Zelal's part)

> All numbers come from the final test-set run, `results/reports/20261204-015435_test_ocr_llm-vlm/summary.md` (174 questions on 58 images). Nothing is taken from the dev run, from memory or from a model card. Method C was not measured.

| | A. OCR + LLM | B. Commercial VLM | C. Open-source VLM |
|---|---|---|---|
| Pipeline | Tesseract OCR → text → Gemini | Photo → Gemini | Photo → Qwen2-VL (local) |
| Model | `gemini-3.5-flash-lite` (Google, cloud API) | `gemini-3.5-flash-lite` (Google, cloud API) | Qwen2-VL, smallest open-weight size (2B) [V4] |
| Accuracy (all questions) | 43.7 % (76/174) | 95.4 % (166/174) | not measured |
| Allergen warning recall (contains ∪ may contain) | 49.4 % (267/540) | 96.7 % (522/540) | not measured |
| Fabricated nutrition values (field not on label) | 0.0 % (0/135) | 31.1 % (42/135) | not measured |
| Latency p50 / p95 | 4.3 s / 7.3 s | 4.1 s / 6.5 s | not measured; depends on local hardware |
| Cost per query / per 1000 queries | 0.000763 USD / 0.76 USD | 0.001091 USD / 1.09 USD | no API cost; needs a GPU or a strong laptop |
| Privacy | Photo stays local, **label text** is sent to Google | **Photo** is sent to Google | Nothing leaves the device |
| Engineering effort | Highest: OCR install, image pre-processing, orientation fix, OCR language packs | Lowest: one API call | Medium: model download, local serving, hardware |
| Failure points | OCR misreads pass to the LLM [V1]; curved / rotated photos | Misreads not visible as a separate step; invents values for fields that are not on the label; RECITATION stops (see 5.2) | Smaller model, weaker on small text and rare languages (expected; not measured) |

**Why the same model in A and B.** Both methods call the same Gemini model with the same instructions (`LABEL_RULES`), the same output schema (`model_json_schema()` in `src/pipelines/prompts.py`) and temperature 0. The only difference is whether the model receives OCR text or the photo, so a difference in results can be attributed to the OCR step and not to a stronger or weaker language model.

**Why a commercial model for the main comparison.** We chose Gemini (`gemini-3.5-flash-lite`) mainly because the same model accepts both text and images: this is what lets methods A and B use one model, so the comparison isolates the OCR step. It also needs no GPU, answers fast enough for a live demo (p50 4.1 s on the test set) and costs about 0.001 USD per query (1.09 USD per 1000 queries), with prices taken from Google's official pricing page (`config/pricing.json`). The trade-off is privacy: in method B the photo, and in method A the label text, is sent to Google. This is why the open-source alternative C (Qwen2-VL) stays in the comparison: it could run on the user's own device, at the cost of local hardware and, we expect, lower accuracy on small text.

---

## 5.2 Implementation – VLM method (Begüm)

**Code.** `src/pipelines/vlm.py`, class `VlmPipeline` (method name `vlm`). Like every method it extends the shared `Pipeline` base class, so timing, token counting, cost and JSON validation are done the same way for both methods.

**Steps.**
1. *Pre-processing* (`prepare_image`): the photo is rotated according to its EXIF orientation (phone photos), converted to RGB, scaled down so the longest side is at most 2048 px, and saved as JPEG. Saving a new JPEG also drops the photo's metadata (e.g. location).
2. *Model call*: the image and a text prompt (`LABEL_RULES` + the user's question) are sent to `gemini-3.5-flash-lite` through the `google-genai` SDK, with temperature 0, JSON output and the shared response schema. Timeout 60 s.
3. *Validation*: the base class parses the JSON and checks it against `PipelineOutput` (`src/schemas.py`); allergen synonyms such as "susam" or "yumurta" are mapped to the 14 standard allergen names.
4. *Measurement*: each stage is timed (`preprocess`, `vlm`, `parse`) and the input/output tokens of every call are recorded; cost is computed from `config/pricing.json`.

**Problem found during development: RECITATION.** In the first real runs, some questions returned no answer at all (0 output tokens). Gemini's finish reason was `RECITATION`: the API stops an answer when the output would repeat published text word for word. Our schema asked the model to copy the printed ingredient list into `ingredients_text`, and the Open Food Facts products in our data are published online. In some runs the stop came after ~2 s, in another only after ~50–60 s, so it also distorted latency.
- *Fix*: the schema sent to the model leaves out `ingredients_text` (shared function `model_json_schema()`; the field is optional and not scored). As a safety net, if a RECITATION stop still happens, the pipeline retries once with an instruction not to copy long passages; both calls are counted in latency and cost.
- *Effect* (same 3 dev questions, Begüm's computer, 2 Dec): without any fix 1/3 and 0/3 answered in two runs; with only the retry, 3/3 answered but two questions took ~54 s and ~61 s; with the schema fix, 3/3 answered in ~1.7 s each and no retry was needed. The same schema is used by OCR + LLM so the comparison stays fair.

**Development results (dev set, not final).** On the 20-image dev set (60 questions) the VLM method answered 59/60 correctly; the one error was a kJ value given as kcal on a curved bottle label (`tr_0004`). Source: `results/raw/20261202-232119_dev_vlm.jsonl`. These numbers are for development only. On the test set (174 questions) the VLM method reached 95.4 % accuracy (166/174) against 43.7 % for OCR + LLM; the full results are in heading 5. Its main weakness there: when a nutrition field is missing from the label, it invented a value in 42 of 135 cases (31.1 %), and it answered one of 15 unanswerable questions with a number (tr_0044, 401 kcal) (`results/reports/20261204-015435_test_ocr_llm-vlm/summary.md`).

**Tests.** `tests/test_vlm.py` (mocked model): image and prompt are sent correctly, token usage is recorded, invalid JSON is reported as a failure instead of crashing, EXIF rotation and resizing work, RECITATION triggers exactly one retry, and the schema sent to the model does not ask for `ingredients_text`.
