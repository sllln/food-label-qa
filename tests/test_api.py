import io

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient  # noqa: E402
from PIL import Image  # noqa: E402

from src.api import main  # noqa: E402


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "LOG_FILE", tmp_path / "requests.jsonl")
    return TestClient(main.app)


def _png():
    buf = io.BytesIO()
    Image.new("RGB", (40, 30), "white").save(buf, format="PNG")
    return ("label.png", buf.getvalue(), "image/png")


def test_health_and_methods(client):
    assert client.get("/health").json()["status"] == "ok"
    assert {m["name"] for m in client.get("/methods").json()} >= {"mock", "ocr_llm", "vlm"}


def test_query_mock(client):
    r = client.post("/query", files={"image": _png()},
                    data={"question": "Gluten içeriyor mu?", "method": "mock"})
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] and body["output"]["answer"]["value"] is True
    assert main.LOG_FILE.exists()


def test_query_errors(client, monkeypatch):
    from src.pipelines.vlm import VlmPipeline
    monkeypatch.setattr(VlmPipeline, "ready", False)
    assert client.post("/query", files={"image": _png()},
                       data={"question": "x", "method": "nope"}).status_code == 404
    assert client.post("/query", files={"image": _png()},
                       data={"question": "x", "method": "vlm"}).status_code == 501
    assert client.post("/query", files={"image": ("a.png", b"xx", "image/png")},
                       data={"question": "x", "method": "mock"}).status_code == 422


def test_compare_without_real_methods(client, monkeypatch):
    from src.pipelines.ocr_llm import OcrLlmPipeline
    from src.pipelines.vlm import VlmPipeline
    monkeypatch.setattr(OcrLlmPipeline, "ready", False)
    monkeypatch.setattr(VlmPipeline, "ready", False)
    r = client.post("/compare", files={"image": _png()}, data={"question": "x"})
    assert r.status_code == 501
