"""Base class every method (OCR+LLM, VLM, ...) implements.

A pipeline only writes `_run`. Timing, cost, JSON validation and error
handling are done here, so all methods are measured the same way.
"""

from __future__ import annotations

import uuid
from abc import ABC, abstractmethod
from typing import Optional, Union

from src.schemas import PipelineOutput, QueryResponse
from src.utils.json_parsing import PipelineOutputError, parse_pipeline_output
from src.utils.metrics import RunContext


class Pipeline(ABC):
    #: short id used in the API and in result tables, e.g. "ocr_llm"
    name: str = "base"
    #: one line shown in the UI
    description: str = ""
    #: set to True when the pipeline is implemented and can be called
    ready: bool = False

    @abstractmethod
    def _run(
        self, image: bytes, mime_type: str, question: str, ctx: RunContext
    ) -> Union[PipelineOutput, str]:
        """Answer `question` about the label in `image`.

        Return either a PipelineOutput or the raw model text (a JSON string);
        raw text is parsed and validated by `run`.
        Use `ctx.stage(...)` around each step and `ctx.record_llm_call(...)`
        after every model call.
        """

    def run(
        self,
        image: bytes,
        mime_type: str,
        question: str,
        request_id: Optional[str] = None,
        prices: Optional[dict] = None,
    ) -> QueryResponse:
        ctx = RunContext(prices=prices)
        rid = request_id or uuid.uuid4().hex
        output: Optional[PipelineOutput] = None
        error: Optional[str] = None
        raw: Optional[str] = None
        try:
            result = self._run(image, mime_type, question, ctx)
            if isinstance(result, PipelineOutput):
                output = result
            else:
                with ctx.stage("parse"):
                    output = parse_pipeline_output(result)
        except PipelineOutputError as e:
            error, raw = str(e), e.raw
        except Exception as e:  # noqa: BLE001 - one failed request must not crash the server
            error = f"{type(e).__name__}: {e}"
        return QueryResponse(
            request_id=rid,
            method=self.name,
            question=question,
            ok=output is not None,
            output=output,
            error=error,
            raw_output=raw,
            metrics=ctx.finish(),
        )
