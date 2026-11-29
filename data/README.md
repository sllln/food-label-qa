# Data   (Owner: Data Engineer)

```
data/
  images/                 label photos (tr_0001.jpg, off_0001.jpg, ...)
  ground_truth.jsonl      one line per image  -> GroundTruthRecord in src/schemas.py
  questions.jsonl         one line per question -> QuestionRecord in src/schemas.py
```

The `*.example.jsonl` files show the format only; their values are made up.

Check the files with:

```
python scripts/validate_data.py
```

## Annotation rules

- Write values **exactly as printed**, per 100 g (or 100 ml). Not per serving.
- A value that is not on the label is `null`. Do not calculate it (e.g. kJ -> kcal).
- `allergens` = what the product **contains** (ingredient list, bold text, "içerir").
- `may_contain` = precautionary statements only ("eser miktarda içerebilir", "may contain").
- Allergen names: one of the 14 values in `Allergen` (gluten, milk, tree_nuts, ...).
- `split`: about 15 images `dev` (prompt tuning allowed), the rest `test` (no tuning on it).
- `hard_case_tags`: glare, curved, small_font, blurry, rotated, multilingual, ...

## Question categories

| category | example | expected.answer_type |
|---|---|---|
| nutrition | "100 gramda kaç kalori var?" | number (+ unit) |
| allergen | "Gluten içeriyor mu?" | boolean |
| allergen | "Hangi alerjenleri içeriyor?" | list |
| unanswerable | "Kaç mg kafein var?" (not on label) | not_on_label |

## Sources (fill in)

| Source | Licence | Images | How selected |
|---|---|---|---|
| Open Food Facts – nutrient-detection-layout (Hugging Face) | CC-BY-SA | | |
| Own photos (team) | own | | |
