from pathlib import Path
from unittest.mock import patch, MagicMock

from src.pipelines.ocr_llm import OcrLlmPipeline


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
