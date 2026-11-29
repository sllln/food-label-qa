"""Write the JSON Schemas to schemas/ (for prompts, structured-output APIs and the team).

Usage: python scripts/export_schema.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.schemas import GroundTruthRecord, PipelineOutput, QueryResponse, QuestionRecord  # noqa: E402

OUT = ROOT / "schemas"
MODELS = {
    "pipeline_output": PipelineOutput,
    "query_response": QueryResponse,
    "ground_truth_record": GroundTruthRecord,
    "question_record": QuestionRecord,
}

if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    for name, model in MODELS.items():
        path = OUT / f"{name}.schema.json"
        path.write_text(json.dumps(model.model_json_schema(), indent=2, ensure_ascii=False) + "\n",
                        encoding="utf-8")
        print("wrote", path.relative_to(ROOT))
