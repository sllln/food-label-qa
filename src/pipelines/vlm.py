"""Method 2: Vision-language model.   Owner: VLM Engineer

image (+ question) -> VLM -> JSON

Fair comparison with OCR + LLM: same model (gemini-3.5-flash-lite), same
temperature (0), same rules (LABEL_RULES) and same JSON schema. The only
difference is that the model reads the photo itself instead of OCR text.
"""

from __future__ import annotations

import io
import os

from dotenv import load_dotenv
from google import genai
from google.genai import types
from PIL import Image, ImageOps

from src.pipelines.base import Pipeline
from src.pipelines.prompts import LABEL_RULES
from src.schemas import PipelineOutput
from src.utils.metrics import RunContext

load_dotenv()

MODEL_NAME = "gemini-3.5-flash-lite"
#: longest image side sent to the model; larger photos are scaled down
MAX_SIDE = 2048


def prepare_image(image: bytes) -> bytes:
    """Fix phone-photo rotation (EXIF), drop metadata, cap the size. Returns JPEG bytes."""
    img = Image.open(io.BytesIO(image))
    img = ImageOps.exif_transpose(img)
    img = img.convert("RGB")
    img.thumbnail((MAX_SIDE, MAX_SIDE))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=90)
    return buf.getvalue()


class EmptyResponseError(RuntimeError):
    """The model returned no text (e.g. blocked or stopped early)."""


def describe_empty_response(response) -> str:
    """Why the model returned no text: finish reason / block reason from the API."""
    parts = []
    feedback = getattr(response, "prompt_feedback", None)
    if feedback is not None and getattr(feedback, "block_reason", None):
        parts.append(f"prompt blocked: {feedback.block_reason}")
    for c in getattr(response, "candidates", None) or []:
        reason = getattr(c, "finish_reason", None)
        if reason:
            parts.append(f"finish_reason={getattr(reason, 'name', reason)}")
    if not getattr(response, "candidates", None):
        parts.append("no candidates")
    return "empty model response (" + (", ".join(parts) or "no reason given") + ")"


NO_COPY_NOTE = """
Do not copy long passages from the label word for word.
Set ingredients_text to null. Keep evidence short (at most 8 words).
"""


def model_json_schema() -> dict:
    """PipelineOutput schema sent to the model, without `ingredients_text`.

    Copying the printed ingredient list word for word makes Gemini stop the
    answer with RECITATION (often after ~60 s). The field is optional (null)
    and not scored, so the model is simply not asked for it.
    """
    schema = PipelineOutput.model_json_schema()
    extraction = schema["$defs"]["LabelExtraction"]
    extraction["properties"].pop("ingredients_text", None)
    if "required" in extraction:
        extraction["required"] = [f for f in extraction["required"] if f != "ingredients_text"]
    return schema


def build_prompt(question: str) -> str:
    return f"""
    {LABEL_RULES}

    The food label is in the attached photo.

    Question:
    {question}
    """


class VlmPipeline(Pipeline):
    name = "vlm"
    description = "VLM: the model reads the photo directly"
    ready = True

    def _run(self, image: bytes, mime_type: str, question: str, ctx: RunContext):
        with ctx.stage("preprocess"):
            jpeg = prepare_image(image)

        client = genai.Client(
            api_key=os.environ["LLM_API_KEY"],
            http_options=types.HttpOptions(
                timeout=60000,
                retry_options=types.HttpRetryOptions(
                    attempts=1,
                    initial_delay=2.0,
                    max_delay=20.0,
                    http_status_codes=[429, 500, 502, 503, 504],
                ),
            ),
        )

        # First try: same rules as OCR + LLM. If Gemini stops the answer because the
        # output would copy published text (RECITATION, common for Open Food Facts
        # products), try once more without copying the ingredient list.
        # Both calls are counted in latency and cost.
        prompts = [build_prompt(question), build_prompt(question) + NO_COPY_NOTE]
        for attempt, prompt in enumerate(prompts):
            with ctx.stage("vlm" if attempt == 0 else "vlm_retry"):
                response = client.models.generate_content(
                    model=MODEL_NAME,
                    contents=[
                        types.Part.from_bytes(data=jpeg, mime_type="image/jpeg"),
                        prompt,
                    ],
                    config=types.GenerateContentConfig(
                        temperature=0,
                        response_mime_type="application/json",
                        response_json_schema=model_json_schema(),
                    ),
                )

            usage = response.usage_metadata
            ctx.record_llm_call(
                MODEL_NAME,
                (usage.prompt_token_count or 0) if usage else 0,
                (
                    (usage.candidates_token_count or 0)
                    + (getattr(usage, "thoughts_token_count", None) or 0)
                ) if usage else 0,
            )

            if response.text:
                return response.text
            reason = describe_empty_response(response)
            if "RECITATION" not in reason:
                break

        raise EmptyResponseError(reason)
