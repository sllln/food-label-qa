"""Method 2: Vision-language model.   Owner: VLM Engineer

image (+ question) -> VLM -> JSON

TODO (owner):
  1. Commercial VLM from the SAME family as the OCR+LLM pipeline's LLM, temperature 0.
  2. Optional third method: an open-source VLM (e.g. via Ollama) as a second
     class here, e.g. `OpenSourceVlmPipeline` with name = "vlm_open", and register it
     in src/pipelines/__init__.py.
  3. Wrap the call in ctx.stage("vlm") and call ctx.record_llm_call(...).
  4. Return the raw JSON string (base class validates it), then set ready = True.
  5. Add your extra packages to requirements.txt and your API key name to .env.example.
"""

from __future__ import annotations

from src.pipelines.base import Pipeline
from src.utils.metrics import RunContext


class VlmPipeline(Pipeline):
    name = "vlm"
    description = "VLM: the model reads the photo directly"
    ready = False

    def _run(self, image: bytes, mime_type: str, question: str, ctx: RunContext):
        # with ctx.stage("vlm"): raw = ...
        # ctx.record_llm_call(model_name, input_tokens, output_tokens)
        # return raw
        raise NotImplementedError("VLM pipeline is not implemented yet")
