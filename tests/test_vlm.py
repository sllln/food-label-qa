import io
from pathlib import Path
from unittest.mock import MagicMock, patch

from PIL import Image

from src.pipelines.prompts import model_json_schema
from src.pipelines.vlm import MAX_SIDE, VlmPipeline, prepare_image


def _fake_response(text: str) -> MagicMock:
    response = MagicMock()
    response.text = text
    response.usage_metadata.prompt_token_count = 1300
    response.usage_metadata.candidates_token_count = 40
    response.usage_metadata.thoughts_token_count = 10
    return response


def test_vlm_sends_image_and_records_usage(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    raw = '{"extraction": {}, "answer": {"answer_type": "boolean", "value": true, "text": "Evet"}}'

    with patch("src.pipelines.vlm.genai.Client") as client:
        client.return_value.models.generate_content.return_value = _fake_response(raw)

        result = VlmPipeline().run(
            Path("data/images/tr_0010.jpg").read_bytes(),
            "image/jpeg",
            "Gluten içeriyor mu?",
        )

    assert result.ok, result.error
    assert result.method == "vlm"
    assert result.output.answer.value is True
    assert result.metrics.input_tokens == 1300
    assert result.metrics.output_tokens == 50
    assert [s.name for s in result.metrics.stages][:2] == ["preprocess", "vlm"]

    kwargs = client.return_value.models.generate_content.call_args.kwargs
    assert kwargs["model"] == "gemini-3.5-flash-lite"
    assert kwargs["config"].temperature == 0
    image_part, prompt = kwargs["contents"]
    assert image_part.inline_data.mime_type == "image/jpeg"
    assert "Gluten içeriyor mu?" in prompt
    assert kwargs["config"].response_json_schema == model_json_schema()


def test_vlm_invalid_json_is_reported_not_raised(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    with patch("src.pipelines.vlm.genai.Client") as client:
        client.return_value.models.generate_content.return_value = _fake_response("not json")
        result = VlmPipeline().run(
            Path("data/images/tr_0010.jpg").read_bytes(), "image/jpeg", "Kaç kalori?"
        )
    assert not result.ok
    assert result.error
    assert result.metrics.input_tokens == 1300


def test_prepare_image_fixes_rotation_and_caps_size():
    img = Image.new("RGB", (4000, 1000), "white")
    exif = Image.Exif()
    exif[0x0112] = 6  # orientation: rotate 90 degrees
    buf = io.BytesIO()
    img.save(buf, format="JPEG", exif=exif)

    out = Image.open(io.BytesIO(prepare_image(buf.getvalue())))
    assert out.format == "JPEG"
    assert out.size[1] > out.size[0]  # portrait after EXIF rotation
    assert max(out.size) == MAX_SIDE
    assert not out.getexif().get(0x0112)


def _empty_response(reason: str) -> MagicMock:
    response = _fake_response(None)
    candidate = MagicMock()
    candidate.finish_reason.name = reason
    response.candidates = [candidate]
    response.prompt_feedback = None
    return response


def test_vlm_retries_once_after_recitation(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    raw = '{"extraction": {}, "answer": {"answer_type": "list", "value": ["gluten"], "text": "Gluten"}}'
    with patch("src.pipelines.vlm.genai.Client") as client:
        client.return_value.models.generate_content.side_effect = [
            _empty_response("RECITATION"), _fake_response(raw)]
        result = VlmPipeline().run(
            Path("data/images/tr_0010.jpg").read_bytes(), "image/jpeg", "Hangi alerjenler var?"
        )
    assert result.ok, result.error
    assert [s.name for s in result.metrics.stages][:3] == ["preprocess", "vlm", "vlm_retry"]
    assert len(result.metrics.llm_calls) == 2  # both calls counted in cost
    second_prompt = client.return_value.models.generate_content.call_args_list[1].kwargs["contents"][1]
    assert "ingredients_text to null" in second_prompt


def test_vlm_empty_response_reports_reason(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    with patch("src.pipelines.vlm.genai.Client") as client:
        client.return_value.models.generate_content.side_effect = [
            _empty_response("RECITATION"), _empty_response("RECITATION")]
        result = VlmPipeline().run(
            Path("data/images/tr_0010.jpg").read_bytes(), "image/jpeg", "Alerjen var mı?"
        )
    assert not result.ok
    assert "finish_reason=RECITATION" in result.error
    assert result.metrics.input_tokens == 2600
    assert client.return_value.models.generate_content.call_count == 2


def test_model_schema_does_not_ask_for_ingredient_list():
    props = model_json_schema()["$defs"]["LabelExtraction"]["properties"]
    assert "ingredients_text" not in props
    assert {"nutrition", "allergens", "may_contain"} <= set(props)
