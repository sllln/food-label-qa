# Food Label QA – OCR + LLM vs. VLM

SWE015 Final Project · Topic 4 – Multimodal LLM Application

Upload a photo of the nutrition / allergen label on a food package, ask a question
("100 gramda kaç kalori var?", "Gluten içeriyor mu?") and get a structured JSON answer.
We compare two methods on the same test set – accuracy, latency and cost:

1. **OCR + LLM** – read the text with OCR, then ask a text-only LLM.
2. **VLM** – give the photo directly to a vision-language model.

## Setup

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # then fill in API keys
```

### Tesseract OCR installation

Tesseract must be installed separately from the Python packages.

#### Windows

1. Download the Windows installer from:
   https://github.com/UB-Mannheim/tesseract/wiki
2. Install Tesseract with Turkish and English language data.
3. Add `C:\Program Files\Tesseract-OCR` to the PATH
   (Start → "Edit environment variables for your account" → `Path` → Edit → New).
4. Close **all** terminals and VS Code windows completely, then open them again.
   A terminal that was already open does not see the new PATH.

If `tesseract --version` still says "not recognized", the PATH entry is missing
or points to the wrong folder: check that `tesseract.exe` is inside the folder
you added, and repeat step 4.

If Turkish language data is missing, download `tur.traineddata`
from https://github.com/tesseract-ocr/tessdata and place it
in the Tesseract `tessdata` directory.

#### macOS

```bash
brew install tesseract tesseract-lang
```

#### Ubuntu / Debian

```bash
sudo apt install tesseract-ocr tesseract-ocr-tur tesseract-ocr-eng
```

#### Verify installation

```bash
tesseract --version
tesseract --list-langs
```

Both `tur` and `eng` must appear in the language list.

Set `LLM_API_KEY` in your local `.env` file before
running the OCR + LLM pipeline.

## Run

```bash
python run.py
```

This starts the API and the UI together and opens the UI in the browser
(http://localhost:8501). Press `Ctrl+C` to stop both. Run it from the repository root
with the virtual environment activated, after setting `LLM_API_KEY` in `.env`.

- API documentation (try the endpoints by hand): http://127.0.0.1:8000/docs
- After changing `.env`, stop the app and start it again.
- For development, the two parts can also be started separately, in two terminals:
  `uvicorn src.api.main:app --reload` and `streamlit run app/app.py`.

## Tests

```bash
pytest
python scripts/validate_data.py --example
```

## Project structure
```
run.py                starts the API and the UI with one command
app/app.py            Streamlit UI (talks to the API over HTTP)
src/
  schemas.py          shared data contract (PipelineOutput, ground truth, API response)
  service.py          answer_question(): used by the API AND by evaluation
  api/main.py         FastAPI: /health, /methods, /query, /compare
  pipelines/
    base.py           Pipeline base class: timing, cost, JSON validation
    mock.py           fake answers for UI development (not a result!)
    ocr_llm.py        method 1 (implemented)
    vlm.py            method 2 (Gemini reads the photo directly)
  utils/              metrics (latency, tokens, cost), JSON parsing, image checks
config/pricing.json   model prices (USD / 1M tokens) with source and date
data/                 test set – see data/README.md
schemas/              generated JSON Schemas (python scripts/export_schema.py)
scripts/              validate_data.py, export_schema.py
tests/
```

## Contract for pipeline owners

```python
class MyPipeline(Pipeline):
    name = "my_method"; description = "..."; ready = True

    def _run(self, image: bytes, mime_type: str, question: str, ctx: RunContext):
        with ctx.stage("ocr"):
            ...
        with ctx.stage("llm"):
            raw = ...                       # model's JSON text
        ctx.record_llm_call(model_id, input_tokens, output_tokens)
        return raw                          # base class validates against PipelineOutput
```

Then add one line to `REGISTRY` in `src/pipelines/__init__.py`.
The JSON the model must return is `schemas/pipeline_output.schema.json`.

## API

`POST /query` (multipart): `image`, `question`, `method` → `QueryResponse`

```json
{
  "request_id": "…", "method": "vlm", "question": "Gluten içeriyor mu?", "ok": true,
  "output": {
    "extraction": {"reference_unit": "100g", "nutrition": {"energy_kcal": 500, "...": null},
                   "allergens": ["gluten", "milk"], "may_contain": ["tree_nuts"],
                   "ingredients_text": "…", "label_language": "tr"},
    "answer": {"answer_type": "boolean", "value": true, "unit": null,
               "text": "Evet, gluten içeriyor.", "evidence": "buğday unu"}
  },
  "error": null,
  "metrics": {"total_ms": 0, "stages": [{"name": "vlm", "ms": 0}],
              "llm_calls": [{"model": "…", "input_tokens": 0, "output_tokens": 0, "cost_usd": 0}],
              "input_tokens": 0, "output_tokens": 0, "cost_usd": 0}
}
```

`POST /compare`: same input, runs several methods (default: all ready ones except `mock`)
and returns a list – used by the UI's side-by-side view.

## Rules

- No API keys in the repo: use `.env` (ignored by git).
- No model weights in the repo: link to Hugging Face Hub instead.
- Every number in the report comes from our own runs. Prices in `config/pricing.json`
  are copied from official pages with the date.
