"""FastAPI service.   Owner: Backend Developer

Run:  uvicorn src.api.main:app --reload
Docs: http://127.0.0.1:8000/docs
"""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile

from src.pipelines import UnknownMethodError, list_methods
from src.schemas import SCHEMA_VERSION, QueryResponse
from src.service import MethodNotReadyError, answer_question
from src.utils.images import InvalidImageError

try:  # load .env if python-dotenv is installed
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # pragma: no cover
    pass

LOG_FILE = Path(__file__).resolve().parents[2] / "logs" / "requests.jsonl"

app = FastAPI(
    title="Food Label QA",
    description="Ask questions about nutrition and allergen labels. "
    "Compares OCR + LLM with a vision-language model.",
    version=SCHEMA_VERSION,
)


def _log(resp: QueryResponse) -> None:
    """Append one line per request (no image data) for latency/cost analysis."""
    try:
        LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        with LOG_FILE.open("a", encoding="utf-8") as f:
            f.write(resp.model_dump_json(exclude={"raw_output"}) + "\n")
    except OSError:
        pass  # logging must never break a request


def _run(image: bytes, question: str, method: str, request_id: str) -> QueryResponse:
    try:
        resp = answer_question(image, question, method, request_id=request_id)
    except UnknownMethodError:
        raise HTTPException(404, f"unknown method '{method}'")
    except MethodNotReadyError as e:
        raise HTTPException(501, str(e))
    except (InvalidImageError, ValueError) as e:
        raise HTTPException(422, str(e))
    _log(resp)
    return resp


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "schema_version": SCHEMA_VERSION}


@app.get("/methods")
def methods() -> list[dict]:
    return list_methods()


@app.post("/query", response_model=QueryResponse)
async def query(
    image: UploadFile = File(..., description="Photo of the label (JPEG/PNG/WEBP)"),
    question: str = Form(..., examples=["100 gramda kaç kalori var?"]),
    method: str = Form("mock", description="One of GET /methods"),
) -> QueryResponse:
    data = await image.read()
    return _run(data, question, method, uuid.uuid4().hex)


@app.post("/compare", response_model=list[QueryResponse])
async def compare(
    image: UploadFile = File(...),
    question: str = Form(...),
    methods: Optional[str] = Form(
        None, description="Comma-separated, e.g. 'ocr_llm,vlm'. Default: all ready methods except mock"
    ),
) -> list[QueryResponse]:
    data = await image.read()
    if methods:
        names = [m.strip() for m in methods.split(",") if m.strip()]
    else:
        names = [m["name"] for m in list_methods() if m["ready"] and m["name"] != "mock"]
    if not names:
        raise HTTPException(501, "no real method is implemented yet; use method 'mock' on /query")
    request_id = uuid.uuid4().hex  # same id for all methods of one comparison
    return [_run(data, question, name, request_id) for name in names]
