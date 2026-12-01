"""Evaluation: run methods on the data set and score them.   Owner: Evaluation

    python -m src.eval.run_eval --methods ocr_llm vlm --split test
    python -m src.eval.report results/raw/<run_id>.jsonl
    python -m src.eval.human_baseline score results/raw/<run_id>.jsonl     # human vs system (§6)
    python -m src.eval.charts results/reports/<run_id> [--gain .../gain.json]

Scoring rules: docs/EVALUATION_PROTOCOL.md
"""
