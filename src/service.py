"""Entry point used by both the API and the evaluation scripts.

Evaluation should call `answer_question` directly (no HTTP), so that the
numbers in the report come from exactly the same code as the demo.
"""

from __future__ import annotations

from typing import Optional

from src.pipelines import get_pipeline
from src.schemas import QueryResponse
from src.utils.images import validate_image


class MethodNotReadyError(RuntimeError):
    pass


def answer_question(
    image: bytes, question: str, method: str, request_id: Optional[str] = None
) -> QueryResponse:
    """Validate input, run one method, return the full response with metrics.

    Raises InvalidImageError, UnknownMethodError, MethodNotReadyError or ValueError
    for bad input; model failures are returned inside the response (ok=False).
    """
    question = (question or "").strip()
    if not question:
        raise ValueError("question is empty")
    if len(question) > 500:
        raise ValueError("question is longer than 500 characters")
    mime = validate_image(image)
    pipeline = get_pipeline(method)
    if not pipeline.ready:
        raise MethodNotReadyError(f"method '{method}' is not implemented yet")
    return pipeline.run(image, mime, question, request_id=request_id)
