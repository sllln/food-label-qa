"""Method 1: OCR + LLM.   Owner: OCR + LLM Engineer

image -> preprocess -> OCR -> text cleanup -> LLM (text only) -> JSON

TODO (owner):
  1. Pick the OCR engine (PaddleOCR / Tesseract 'tur' / EasyOCR) on the dev split.
  2. Use the SAME LLM family as the VLM pipeline, temperature 0, JSON output.
  3. Wrap each step in ctx.stage(...) and call ctx.record_llm_call(...) after the LLM call.
  4. Return the raw JSON string from the LLM (base class validates it), then set ready = True.
  5. Add your extra packages to requirements.txt and your API key name to .env.example.
"""

from __future__ import annotations

from src.pipelines.base import Pipeline
from src.utils.metrics import RunContext


class OcrLlmPipeline(Pipeline):
    name = "ocr_llm"
    description = "OCR + LLM: read the text first, then ask a text-only LLM"
    ready = False

    def _run(self, image: bytes, mime_type: str, question: str, ctx: RunContext):
        # with ctx.stage("preprocess"): ...
        # with ctx.stage("ocr"): text = ...
        # with ctx.stage("llm"): raw = ...
        # ctx.record_llm_call(model_name, input_tokens, output_tokens)
        # return raw
        raise NotImplementedError("OCR + LLM pipeline is not implemented yet")
