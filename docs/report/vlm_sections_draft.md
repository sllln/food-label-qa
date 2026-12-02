# Report draft: VLM parts of heading 2 (and later 3 and 5.2)

Owner: Begüm (VLM). Status: **heading 2 draft ready for review**; headings 3 and 5.2 to follow.

Rules for this file:
- Every source below was opened on arXiv by Begüm (title, authors, venue, abstract checked; see `docs/AI_USAGE.md`, 2026-12-02).
- No numbers from the papers are used except where the abstract states them.
- Zelal's OCR + LLM sources (Tesseract, PP-OCR, LayoutLMv3, Gemini 1.5) are listed in `docs/ocr_comparison.md`; do not number them twice when the sections are merged.

---

## 2. Literature Review – OCR-free and vision-language models

> Goes after Zelal's part on OCR-based pipelines. Numbering [V1]–[V5] is temporary; renumber when merged.

**Limits of the OCR-first design.** Most document understanding systems first run an OCR engine and then reason over its text output. Kim et al. [V1] name three weaknesses of this design: the extra compute cost of OCR, OCR models that do not transfer well to new languages or document types, and OCR errors that pass unchanged into every later step. Food labels show all three: they are multilingual (our development set alone has Turkish, French, German and Spanish labels), printed in small fonts on curved or shiny packaging, and a single misread digit changes a nutrition value. To avoid these problems, [V1] proposes Donut, a Transformer that reads the document image directly and outputs structured text such as JSON, without any OCR step.

**Learning to read from pixels.** Pix2Struct [V2] follows the same OCR-free idea at a larger scale. It is pretrained to turn masked screenshots of web pages into simplified HTML, a task that, according to the authors, covers OCR, language modelling and image captioning at the same time. One pretrained model then reaches strong results on documents, illustrations, user interfaces and natural images. Both [V1] and [V2] show that reading text and understanding layout can be learned end to end, which is the assumption behind our VLM method.

**General-purpose vision-language models.** LLaVA [V3] connects a pretrained vision encoder to a large language model and trains the combined model end to end on instruction-following data, so that it can answer free-form questions about an image. This vision encoder + LLM design is common in open-source VLMs, and it shows the general idea our VLM method relies on: one model that sees the image and answers the question in natural language. Qwen2-VL [V4] is an open-weight model family (2B, 8B and 72B parameters) whose main idea is dynamic resolution: images of different sizes are turned into a different number of visual tokens instead of being resized to one fixed size. This matters for food labels, where the important text is often very small. Because its weights are open, Qwen2-VL can run locally, which would keep photos on the user's device; we discuss it as the open-source alternative in heading 3 (**TODO: confirm with Zelal whether it is only listed or also measured**).

**How well do VLMs read text?** Liu et al. [V5] built OCRBench, a benchmark of 29 datasets that tests the OCR ability of large multimodal models, including GPT-4V and Gemini, on text recognition, scene-text and document question answering and key information extraction. They report that these models are strong on many text tasks but still weak on multilingual and handwritten text and on text without semantic meaning, i.e. text the model cannot guess from context. This is relevant to nutrition tables, which are mostly numbers and units that the model cannot infer from context, so exact-value errors are possible even when the answer looks fluent. In our development runs we saw one error of this kind (the kJ value of a curved bottle label given as kcal); the failure example for heading 7 will be taken from the test-set run.

**Relation to our work.** [V1] and [V2] motivate the question of whether the OCR step is needed at all; [V3] and [V4] describe the type of model we use and our open-source alternative; [V5] explains why a VLM should still be measured on exact values rather than assumed to read perfectly. Unlike these papers, we do not train a model: we compare two ready-made pipelines (OCR + LLM vs. VLM) that use the **same** Gemini model, so that the difference in results can be attributed to the OCR step.

### References (VLM part)

- [V1] G. Kim, T. Hong, M. Yim, J. Nam, J. Park, J. Yim, W. Hwang, S. Yun, D. Han, S. Park. *OCR-free Document Understanding Transformer.* ECCV 2022. arXiv:2111.15664. https://arxiv.org/abs/2111.15664
- [V2] K. Lee, M. Joshi, I. Turc, H. Hu, F. Liu, J. Eisenschlos, U. Khandelwal, P. Shaw, M.-W. Chang, K. Toutanova. *Pix2Struct: Screenshot Parsing as Pretraining for Visual Language Understanding.* ICML 2023 (PMLR 202). arXiv:2210.03347. https://arxiv.org/abs/2210.03347
- [V3] H. Liu, C. Li, Q. Wu, Y. J. Lee. *Visual Instruction Tuning.* NeurIPS 2023. arXiv:2304.08485. https://arxiv.org/abs/2304.08485
- [V4] P. Wang, S. Bai, S. Tan, et al. *Qwen2-VL: Enhancing Vision-Language Model's Perception of the World at Any Resolution.* arXiv preprint, 2024. arXiv:2409.12191. https://arxiv.org/abs/2409.12191
- [V5] Y. Liu, Z. Li, M. Huang, B. Yang, W. Yu, C. Li, X. Yin, C.-L. Liu, L. Jin, X. Bai. *OCRBench: On the Hidden Mystery of OCR in Large Multimodal Models.* arXiv:2305.07895; journal version DOI 10.1007/s11432-024-4235-6 (**TODO Begüm: open the DOI and write the journal name and year here**). https://arxiv.org/abs/2305.07895
