# AI Usage Log

Add a row **every time** an AI tool is used for code, text, design, literature search,
slides or the video script. This table becomes the AI Usage Statement in the report
(heading 9) and the AI usage slide. Missing or undeclared AI use → grade at most 50.

Rules from the project brief:
- Verify every reference the AI suggests (a non-existent or misquoted paper = fabricated → 0).
- Never use a number from an AI answer; measure it ourselves.
- Do not paste personal or confidential data into AI tools.
- Fill "How the output was checked" honestly; write `TODO` until it is really checked.

| Date | Tool | What it was used for | Part of the project | Team member(s) | How the output was checked |
|---|---|---|---|---|---|
| 2026-11-28 | Claude | Proposed the team role split and the Excel role entries | Excel registration, report heading 8 | Leader | Compared with the project brief requirements; agreed with the team: TODO |
| 2026-11-28 | Claude | Searched for public datasets (Open Food Facts nutrient-detection-layout on Hugging Face) | Data, `data/README.md` | Leader | Dataset page opened and checked by the Data Engineer on 2026-11-30 |
| 2026-11-28 | Claude | Suggested candidate papers (LayoutLMv3, Donut, Pix2Struct, PP-OCR, LLaVA, Qwen2-VL) | Report heading 2 | Leader | Not yet verified; each paper to be opened on Google Scholar/arXiv by the model engineers: TODO |
| 2026-11-28 | Claude | Generated the first version of the repository skeleton: shared JSON schema, FastAPI service, pipeline base class, mock pipeline, data validation script, tests, README | `src/`, `scripts/`, `tests/`, `README.md` | Leader (Backend) | Ran all 22 tests locally (pass); tried `/health`, `/methods`, `/query` in Swagger UI; code reviewed: TODO |
| 2026-11-28 | Claude | Feedback on the project title | Report title page | Leader | Final title chosen by the team |
| 2026-11-29 | Claude | Generated this checklist and AI usage log template | `docs/` | Leader | Checklist compared with the project brief sections 4, 8, 10, 11, 12 |
| 2026-11-30 | Claude | Data tooling and process: reviewed the Data Engineer plan; wrote the OFF candidate download/selection scripts; wrote the photo conversion command that strips EXIF/GPS; suggested the stratified random draw of dev images; checked the dataset page | `src/data/`, `data/images/`, `data/off_selection.csv` | Zülal | Ran the scripts and checked outputs by eye; verified no EXIF left; reviewed the 40 candidates myself; opened the HF page myself (CC-BY-SA-3.0, test split 199 rows) |
| 2026-11-30 | Claude | Drafted ground-truth records and questions for the 20 dev images by reading the label photos | `data/ground_truth.jsonl`, `data/questions.jsonl` | Zülal | Every value compared with the photo by me; corrected tr_0010 note; `validate_data.py` OK |
