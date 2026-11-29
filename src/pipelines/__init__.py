"""Registry of available methods.

To add a method: write a Pipeline subclass and add one line to REGISTRY.
Modules are imported lazily, so a missing package in one pipeline
(e.g. paddleocr not installed) does not break the others.
"""

from __future__ import annotations

import importlib
from functools import lru_cache

from src.pipelines.base import Pipeline

REGISTRY: dict[str, str] = {
    "mock": "src.pipelines.mock:MockPipeline",
    "ocr_llm": "src.pipelines.ocr_llm:OcrLlmPipeline",
    "vlm": "src.pipelines.vlm:VlmPipeline",
}


class UnknownMethodError(KeyError):
    pass


@lru_cache(maxsize=None)
def get_pipeline(name: str) -> Pipeline:
    if name not in REGISTRY:
        raise UnknownMethodError(name)
    module_name, cls_name = REGISTRY[name].split(":")
    cls = getattr(importlib.import_module(module_name), cls_name)
    return cls()


def list_methods() -> list[dict]:
    """[{name, description, ready, error}] for every registered method."""
    out = []
    for name in REGISTRY:
        try:
            p = get_pipeline(name)
            out.append({"name": name, "description": p.description, "ready": p.ready, "error": None})
        except Exception as e:  # noqa: BLE001
            out.append({"name": name, "description": "", "ready": False,
                        "error": f"{type(e).__name__}: {e}"})
    return out
