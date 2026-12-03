"""Turn raw model text into a validated PipelineOutput.

Both the OCR+LLM and the VLM pipeline should use this, so that "valid JSON"
means the same thing for every method (it is one of our metrics).
"""

from __future__ import annotations

import json
import re

from pydantic import ValidationError

from src.schemas import PipelineOutput


class PipelineOutputError(ValueError):
    """The model output is not valid JSON or does not match the schema."""

    def __init__(self, message: str, raw: str) -> None:
        super().__init__(message)
        self.raw = raw


_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)


def _extract_json_object(text: str) -> str:
    s = _FENCE.sub("", text.strip())
    start, end = s.find("{"), s.rfind("}")
    if start == -1 or end == -1 or end < start:
        raise ValueError("no JSON object found")
    return s[start : end + 1]


def parse_pipeline_output(raw: str | None) -> PipelineOutput:
    if raw is None or not raw.strip():
        raise PipelineOutputError("empty model response (the model returned no text)", raw or "")
    try:
        data = json.loads(_extract_json_object(raw))
    except (ValueError, json.JSONDecodeError) as e:
        raise PipelineOutputError(f"invalid JSON: {e}", raw) from e
    try:
        return PipelineOutput.model_validate(data)
    except ValidationError as e:
        raise PipelineOutputError(f"schema mismatch: {e}", raw) from e
