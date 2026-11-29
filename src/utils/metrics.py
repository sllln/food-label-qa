"""Timing and cost bookkeeping shared by all pipelines."""

from __future__ import annotations

import json
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator, Optional

from src.schemas import LLMCall, RunMetrics, StageTiming

PRICING_FILE = Path(__file__).resolve().parents[2] / "config" / "pricing.json"


def load_prices(path: Path = PRICING_FILE) -> dict[str, dict]:
    """Read config/pricing.json -> {model_name: {"input": usd_per_1m, "output": usd_per_1m}}."""
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return data.get("models", {})


def call_cost_usd(
    model: str, input_tokens: int, output_tokens: int, prices: Optional[dict] = None
) -> Optional[float]:
    """Cost of one call in USD, or None if the price is unknown.

    Prices are USD per 1M tokens and must be copied from the provider's
    official pricing page (with the date) - never guessed.
    """
    prices = load_prices() if prices is None else prices
    p = prices.get(model)
    if not p or p.get("input") is None or p.get("output") is None:
        return None
    return (input_tokens * p["input"] + output_tokens * p["output"]) / 1_000_000


class RunContext:
    """Passed to each pipeline run. Records stage timings and LLM calls.

    Usage inside a pipeline:

        with ctx.stage("ocr"):
            text = run_ocr(image)
        with ctx.stage("llm"):
            resp = client.generate(...)
        ctx.record_llm_call("gemini-x", resp.input_tokens, resp.output_tokens)
    """

    def __init__(self, prices: Optional[dict] = None) -> None:
        self._prices = load_prices() if prices is None else prices
        self._start = time.perf_counter()
        self.stages: list[StageTiming] = []
        self.llm_calls: list[LLMCall] = []

    @contextmanager
    def stage(self, name: str) -> Iterator[None]:
        t0 = time.perf_counter()
        try:
            yield
        finally:
            self.stages.append(StageTiming(name=name, ms=(time.perf_counter() - t0) * 1000))

    def record_llm_call(self, model: str, input_tokens: int, output_tokens: int) -> LLMCall:
        call = LLMCall(
            model=model,
            input_tokens=int(input_tokens or 0),
            output_tokens=int(output_tokens or 0),
            cost_usd=call_cost_usd(model, input_tokens or 0, output_tokens or 0, self._prices),
        )
        self.llm_calls.append(call)
        return call

    def finish(self) -> RunMetrics:
        costs = [c.cost_usd for c in self.llm_calls]
        total_cost = None if any(c is None for c in costs) else float(sum(costs))
        return RunMetrics(
            total_ms=(time.perf_counter() - self._start) * 1000,
            stages=list(self.stages),
            llm_calls=list(self.llm_calls),
            input_tokens=sum(c.input_tokens for c in self.llm_calls),
            output_tokens=sum(c.output_tokens for c in self.llm_calls),
            cost_usd=total_cost if self.llm_calls else 0.0,
        )
