import io

import pytest
from PIL import Image

from src.pipelines import UnknownMethodError, get_pipeline, list_methods
from src.pipelines.base import Pipeline
from src.service import MethodNotReadyError, answer_question
from src.utils.images import InvalidImageError
from src.utils.metrics import RunContext, call_cost_usd


def png_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (40, 30), "white").save(buf, format="PNG")
    return buf.getvalue()


def test_mock_answers_calorie_question():
    r = answer_question(png_bytes(), "100 gramda kaç kalori var?", "mock")
    assert r.ok and r.output.answer.answer_type == "number"
    assert r.metrics.total_ms >= 0 and r.metrics.stages[0].name == "mock"
    assert r.metrics.cost_usd == 0.0


def test_pipeline_readiness(monkeypatch):
    assert get_pipeline("ocr_llm").ready is True
    assert get_pipeline("vlm").ready is True

    names = {m["name"]: m["ready"] for m in list_methods()}
    assert names == {"mock": True, "ocr_llm": True, "vlm": True}

    from src.pipelines.vlm import VlmPipeline
    monkeypatch.setattr(VlmPipeline, "ready", False)
    with pytest.raises(MethodNotReadyError):
        answer_question(png_bytes(), "Gluten içeriyor mu?", "vlm")


def test_bad_inputs():
    with pytest.raises(InvalidImageError):
        answer_question(b"not an image", "soru", "mock")
    with pytest.raises(ValueError):
        answer_question(png_bytes(), "   ", "mock")
    with pytest.raises(UnknownMethodError):
        get_pipeline("nope")


class _RawJsonPipeline(Pipeline):
    """Behaves like a real pipeline: records a call and returns raw model text."""

    name, ready = "fake", True

    def __init__(self, raw: str):
        self.raw = raw

    def _run(self, image, mime_type, question, ctx: RunContext):
        with ctx.stage("llm"):
            pass
        ctx.record_llm_call("m", 1000, 200)
        return self.raw


PRICES = {"m": {"input": 1.0, "output": 4.0}}


def test_raw_json_is_parsed_and_costed():
    raw = '{"extraction": {}, "answer": {"answer_type": "not_on_label", "text": "Yok"}}'
    r = _RawJsonPipeline(raw).run(png_bytes(), "image/png", "q", prices=PRICES)
    assert r.ok
    assert r.metrics.input_tokens == 1000 and r.metrics.output_tokens == 200
    assert r.metrics.cost_usd == pytest.approx((1000 * 1.0 + 200 * 4.0) / 1e6)
    assert [s.name for s in r.metrics.stages] == ["llm", "parse"]


def test_invalid_model_output_is_reported_not_raised():
    r = _RawJsonPipeline("I think it has 250 kcal").run(png_bytes(), "image/png", "q", prices=PRICES)
    assert not r.ok and r.output is None
    assert "invalid JSON" in r.error and r.raw_output.startswith("I think")


def test_unknown_price_gives_null_cost():
    assert call_cost_usd("unknown-model", 10, 10, prices={}) is None
    r = _RawJsonPipeline("{}").run(png_bytes(), "image/png", "q", prices={})
    assert r.metrics.cost_usd is None



def test_empty_model_output_is_reported_clearly():
    for raw in (None, "", "   "):
        r = _RawJsonPipeline(raw).run(png_bytes(), "image/png", "q", prices=PRICES)
        assert not r.ok
        assert "empty model response" in r.error