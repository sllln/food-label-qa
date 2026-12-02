from __future__ import annotations

import io
import os

import pytesseract
from PIL import Image, ImageOps
from dotenv import load_dotenv
from google import genai
from google.genai import types

from src.pipelines.base import Pipeline
from src.utils.metrics import RunContext
from src.schemas import PipelineOutput
from src.pipelines.prompts import LABEL_RULES

load_dotenv()


def correct_orientation(img):
    try:
        result = pytesseract.image_to_osd(
            img,
            output_type=pytesseract.Output.DICT
        )
        rotation = int(result.get("rotate", 0))

        if rotation in (90, 180, 270):
            return img.rotate(-rotation, expand=True)

    except (pytesseract.TesseractError,
            pytesseract.TesseractNotFoundError,
            ValueError, TypeError):
        pass

    return img


class OcrLlmPipeline(Pipeline):
    name = "ocr_llm"
    description = "OCR + LLM"
    ready = True

    def _run(self, image: bytes, mime_type: str,
             question: str, ctx: RunContext):

        with ctx.stage("preprocess"):
            img = Image.open(io.BytesIO(image))
            img = ImageOps.exif_transpose(img)
            img = ImageOps.grayscale(img)
            img = ImageOps.autocontrast(img)
            img = correct_orientation(img)

        with ctx.stage("ocr"):
            text = pytesseract.image_to_string(
                img, lang="tur+eng"
            )
            text = "\n".join(
                line.strip()
                for line in text.splitlines()
                if line.strip()
            )

        model_name = "gemini-3.5-flash-lite"

        client = genai.Client(
            api_key=os.environ["LLM_API_KEY"],
            http_options=types.HttpOptions(
                timeout=60000,
                retry_options=types.HttpRetryOptions(
                    attempts=1,
                    initial_delay=2.0,
                    max_delay=20.0,
                    http_status_codes=[429, 500, 502, 503, 504]
                )
            )
        )

        prompt = f"""
        {LABEL_RULES}

        Label text:
        {text}

        Question:
        {question}
        """

        with ctx.stage("llm"):
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=0,
                    response_mime_type="application/json",
                    response_json_schema=PipelineOutput.model_json_schema()
                )
            )

        usage = response.usage_metadata

        ctx.record_llm_call(
            model_name,
            (usage.prompt_token_count or 0) if usage else 0,
            (
                (usage.candidates_token_count or 0)
                + (getattr(usage, "thoughts_token_count", None) or 0)
            ) if usage else 0
        )

        return response.text
