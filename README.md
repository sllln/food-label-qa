# Food Label QA – OCR + LLM vs. VLM

SWE015 Final Project · Topic 4 – Multimodal LLM Application · Group 12 (team12)

Upload a photo of the nutrition or allergen label on a food package, ask a question in
Turkish or English ("100 gramda kaç kalori var?", "Does it contain gluten?") and get a
structured JSON answer together with the label text it is based on, its latency and its
cost. We compare two methods that use the same model (`gemini-3.5-flash-lite`), the same
instructions and the same output schema:

1. **OCR + LLM** – Tesseract reads the label text on the local computer; the text and the
   question are sent to Gemini.
2. **VLM** – the photo itself and the question are sent to Gemini.

## Results (final test run)

58 label photos, 174 questions, run once on 4 Dec 2026 (re-scored on 5 Dec after a fix in
allergen-name matching, without new API calls).

| Metric | OCR + LLM | VLM |
|---|---|---|
| Answer accuracy | 43.7 % (76/174) | **95.4 % (166/174)** |
| Nutrition field accuracy | 23.6 % | **97.5 %** |
| Allergen warnings caught (recall) | 49.4 % | **96.7 %** |
| Invented nutrition values (field not on the label) | **0 / 135** | 42 / 135 |
| Latency p50 | 4.3 s | **4.1 s** |
| Cost per 1000 queries | **USD 0.76** | USD 1.09 |

The difference in accuracy is significant (McNemar, p < 0.001). Against three people
answering the same 30 questions by looking at the photo, the VLM is 2.5× faster (4.1 s vs
10.1 s per question).

Full results: `results/reports/20261204-015435_test_ocr_llm-vlm/summary.md` (with
`per_question.csv`, `failures.csv` and charts) and
`results/reports/human_baseline_20261204-015435_test_ocr_llm-vlm/gain.md`.

## Setup

Python 3.12 is recommended.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # Windows: copy .env.example .env
```

Then open `.env` and set `LLM_API_KEY` to a Gemini API key (Google AI Studio). Both methods
use this key.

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

## Run

```bash
python run.py
```

This starts the API and the UI together and opens the UI in the browser
(http://localhost:8501). Press `Ctrl+C` to stop both. Run it from the repository root
with the virtual environment activated, after setting `LLM_API_KEY` in `.env`.

- API documentation (try the endpoints by hand): http://127.0.0.1:8000/docs
- After changing `.env`, stop the app and start it again.
- The two parts can also be started separately, in two terminals:
  `uvicorn src.api.main:app --reload` and `streamlit run app/app.py`.

## Tests

```bash
pytest
python scripts/validate_data.py          # checks data/ground_truth.jsonl and data/questions.jsonl
```

The tests use mocked models and need no API key.

## Reproduce the evaluation

The scoring rules are fixed in `docs/EVALUATION_PROTOCOL.md`. Running and scoring are
separate: the run saves every raw answer, and all scores are computed from those saved
answers.

```bash
# 1. Run both methods on the test set (348 API calls; needs LLM_API_KEY)
python -m src.eval.run_eval --methods ocr_llm vlm --split test

# 2. Score the saved answers and write the report and charts
python -m src.eval.report results/raw/<run_id>.jsonl
python -m src.eval.charts results/reports/<run_id> --gain results/reports/human_baseline_<run_id>/gain.json

# 3. Human baseline: pick the items once, let each participant answer, then score
python -m src.eval.human_baseline select --split test
streamlit run src/eval/human_baseline_app.py
python -m src.eval.human_baseline score results/raw/<run_id>.jsonl
```

Model outputs vary slightly from run to run even at temperature 0, so a new run gives
numbers close to, but not exactly the same as, the ones above.
The raw answers of the final test run are included, so the reported numbers can be re-scored without an API key: `python -m src.eval.report results/raw/20261204-015435_test_ocr_llm-vlm.jsonl`

## Project structure

```
run.py                 starts the API and the UI with one command
app/app.py             Streamlit UI (talks to the API over HTTP)
src/
  schemas.py           shared data contract (output schema, ground truth, API response)
  service.py           answer_question(): used by the API and by the evaluation
  api/main.py          FastAPI: /health, /methods, /query, /compare
  pipelines/
    base.py            Pipeline base class: timing, tokens, cost, JSON validation
    prompts.py         shared instructions and output schema for both methods
    ocr_llm.py         method 1: pre-processing + Tesseract OCR + Gemini
    vlm.py             method 2: pre-processing + Gemini with the photo
    mock.py            fake answers for tests and UI development (hidden in the app)
  eval/                evaluation runner, scoring, report, charts, human baseline
  data/                scripts used to build the data set
  utils/               metrics (latency, tokens, cost), JSON parsing, image checks
config/pricing.json    model prices (USD per 1M tokens) with source and date
data/                  78 label photos, ground truth and questions – see data/README.md
results/               evaluation reports, charts and human-baseline answers
docs/
  EVALUATION_PROTOCOL.md   scoring rules, fixed before the test run
  ocr_comparison.md        OCR engine and Tesseract configuration experiments
  AI_USAGE.md              full log of AI tool use (one entry per use)
schemas/               generated JSON Schemas (python scripts/export_schema.py)
scripts/               validate_data.py, export_schema.py
tests/                 unit tests (mocked models)
```

## API

`POST /query` (multipart): `image`, `question`, `method` → `QueryResponse`

```json
{
  "request_id": "…", "method": "vlm", "question": "Gluten içeriyor mu?", "ok": true,
  "output": {
    "extraction": {"reference_unit": "100g", "nutrition": {"energy_kcal": 500, "...": null},
                   "allergens": ["gluten", "milk"], "may_contain": ["tree_nuts"],
                   "ingredients_text": null, "label_language": "tr"},
    "answer": {"answer_type": "boolean", "value": true, "unit": null,
               "text": "Evet, gluten içeriyor.", "evidence": "buğday unu"}
  },
  "error": null,
  "metrics": {"total_ms": 0, "stages": [{"name": "vlm", "ms": 0}],
              "llm_calls": [{"model": "…", "input_tokens": 0, "output_tokens": 0, "cost_usd": 0}],
              "input_tokens": 0, "output_tokens": 0, "cost_usd": 0}
}
```

`POST /compare`: same input; runs several methods (default: all ready methods except
`mock`) and returns a list. The UI uses it for the side-by-side view.

## Notes

- No API keys in the repository: keys live in `.env`, which git ignores.
- No model weights in the repository: both methods call the Gemini API.
- Every number in the report comes from our own runs; prices in `config/pricing.json` are
  copied from Google's official pricing page with the date.
