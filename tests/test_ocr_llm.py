from pathlib import Path
from PIL import Image
import pytesseract
import pytest
from unittest.mock import patch, MagicMock

from src.pipelines.ocr_llm import OcrLlmPipeline, correct_orientation


def test_ocr_llm_mock(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "test-key")

    response = MagicMock()
    response.text = '{"extraction": {}, "answer": {"answer_type": "not_on_label", "text": "Yok"}}'
    response.usage_metadata.prompt_token_count = 100
    response.usage_metadata.candidates_token_count = 20
    response.usage_metadata.thoughts_token_count = 5

    with patch(
        "src.pipelines.ocr_llm.pytesseract.image_to_string",
        return_value="Product: Milk"
    ), patch(
        "src.pipelines.ocr_llm.pytesseract.image_to_osd",
        return_value={"rotate": 0}
    ), patch("src.pipelines.ocr_llm.genai.Client") as client:
        client.return_value.models.generate_content.return_value = response

        result = OcrLlmPipeline().run(
            Path("data/images/tr_0010.jpg").read_bytes(),
            "image/jpeg",
            "What is the product name?"
        )

        assert result.ok, result.error
        assert result.output is not None
        assert result.metrics.input_tokens == 100
        assert result.metrics.output_tokens == 25

        client.return_value.models.generate_content.assert_called_once()


@pytest.mark.parametrize("angle", [90, 180, 270])
def test_orientation_rotation(angle):
    img = Image.new("L", (40, 20))
    img.putpixel((0, 0), 255)

    with patch(
        "src.pipelines.ocr_llm.pytesseract.image_to_osd",
        return_value={"rotate": angle}
    ):
        result = correct_orientation(img)

    expected = img.rotate(-angle, expand=True)
    assert result.size == expected.size
    assert result.tobytes() == expected.tobytes()


def test_orientation_already_correct():
    img = Image.new("L", (40, 20))

    with patch(
        "src.pipelines.ocr_llm.pytesseract.image_to_osd",
        return_value={"rotate": 0}
    ):
        assert correct_orientation(img) is img


def test_orientation_detection_failure():
    img = Image.new("L", (40, 20))

    with patch(
        "src.pipelines.ocr_llm.pytesseract.image_to_osd",
        side_effect=pytesseract.TesseractError(
            1, "Too few characters"
        )
    ):
        assert correct_orientation(img) is img
