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
| 2026-11-28 | Claude | Searched for public datasets (Open Food Facts nutrient-detection-layout on Hugging Face) | Data, `data/README.md` | Leader | Dataset pages to be opened and checked by the Data Engineer: TODO |
| 2026-11-28 | Claude | Suggested candidate papers (LayoutLMv3, Donut, Pix2Struct, PP-OCR, LLaVA, Qwen2-VL) | Report heading 2 | Leader | Not yet verified; each paper to be opened on Google Scholar/arXiv by the model engineers: TODO |
| 2026-11-28 | Claude | Generated the first version of the repository skeleton: shared JSON schema, FastAPI service, pipeline base class, mock pipeline, data validation script, tests, README | `src/`, `scripts/`, `tests/`, `README.md` | Leader (Backend) | Ran all 22 tests locally (pass); tried `/health`, `/methods`, `/query` in Swagger UI; code reviewed: TODO |
| 2026-11-28 | Claude | Feedback on the project title | Report title page | Leader | Final title chosen by the team |
| 2026-11-29 | Claude | Generated this checklist and AI usage log template | `docs/` | Leader | Checklist compared with the project brief sections 4, 8, 10, 11, 12 |
| 2026-11-30 | Claude | Drafted the evaluation protocol: scoring rules (tolerance, answer types, allergen P/R/F1, hallucination), latency/cost measurement rules, human baseline protocol, open questions | `docs/EVALUATION_PROTOCOL.md`, report headings 5–6 | Kemal (Evaluation) | Rules to be read line by line by Kemal and approved by the leader before any test-set run: TODO |
