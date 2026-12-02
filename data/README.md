# Data   (Owner: Data Engineer)

```
data/
  images/                 label photos (off_0001.jpg ..., tr_0001.jpg ...)
  ground_truth.jsonl      one line per image  -> GroundTruthRecord in src/schemas.py
  questions.jsonl         one line per question -> QuestionRecord in src/schemas.py
  off_review.txt          review log of the 40 Open Food Facts candidates (selected / rejected + reason)
  off_selection.csv       image_id -> OFF candidate file, barcode, source_url
```

The `*.example.jsonl` files show the format only; their values are made up.

Check the files with:

```
python scripts/validate_data.py
```

## Splits

| split | images | use |
|---|---|---|
| `dev` | 20 (10 OFF + 10 own photos) | prompt tuning allowed |
| `test` | 58 (22 OFF + 36 own photos) | **frozen** – no prompt tuning, no changes after the freeze |

Run `python scripts/validate_data.py` for the current counts.

## Annotation rules

1. Write values **exactly as printed**, per 100 g (or 100 ml). Never use the per-portion column.
2. A value that is not printed is `null`. Do not calculate it (e.g. kJ -> kcal).
3. `0` means "printed as 0"; `null` means "not on the label" **or not visible in the photo**
   (cut off, under glare, under a wrapper band). The reason is written in `notes`.
4. Values printed with `<` (e.g. "<0,5 g"): enter the number after `<` and start `notes` with
   `lt: field1, field2` (e.g. `lt: salt_g, sugars_g`). Extra notes follow after ` | `.
   No questions are asked about these fields.
5. `allergens` = what the product **contains** (ingredient list, bold text, "içerir").
6. `may_contain` = precautionary statements only ("eser miktarda içerebilir", "may contain",
   "produced in a facility that uses ...").
7. An allergen that is both contained and in the precautionary statement goes **only** in `allergens`.
8. If the ingredient list is not visible or not readable, `ingredients_text` is `null`;
   the evaluation then excludes the image from allergen scoring.
9. Yes/no question "X içeriyor mu?": the answer is `true` if X is contained **or** in the
   precautionary statement (for an allergic user both mean "do not eat").
   The list question "Hangi alerjenleri içeriyor?" lists only contained allergens.
10. Allergen names: one of the 14 values in `Allergen` (Türk Gıda Kodeksi Gıda Etiketleme ve
    Tüketicileri Bilgilendirme Yönetmeliği, Ek-1; same 14 as EU 1169/2011 Annex II).
11. Misaligned tables (values printed half/one row away from their labels): each value is matched
    to its own row; the reading is checked with the energy formula (fat×9 + carb×4 + protein×4 + fibre×2)
    and noted in `notes`.

`hard_case_tags`: glare, curved, small_font, blurry, rotated, multilingual, creased,
misaligned_table, partially_hidden, white_on_dark, multiple_columns, faded, low_contrast, multiple_labels.

## Question categories

| category | example | expected.answer_type |
|---|---|---|
| nutrition | "100 gramda kaç kalori var?" | number (+ unit) |
| allergen | "Gluten içeriyor mu?" | boolean |
| allergen | "Hangi alerjenleri içeriyor?" | list |
| unanswerable | "Kaç mg kafein var?" (not on label) | not_on_label |

## Sources

| Source | Licence | Images | How selected |
|---|---|---|---|
| Open Food Facts – `nutrient-detection-layout`, test split (Hugging Face) | Dataset: CC-BY-SA-3.0. Images: CC-BY-SA (Open Food Facts). Product data: ODbL. | 32 | Of 199 test-split images, the 40 whose OCR tokens contain an ingredient keyword were reviewed by eye; 32 kept (readable table with a 100 g/100 ml column), 8 rejected (reasons in `off_review.txt`). Dev: stratified random draw (7 readable + 3 hard, seed 42); the other 22 are test. Source URL and barcode per image in `ground_truth.jsonl`. |
| Own photos (team, Nov–Dec 2026) | own | 46 | Products photographed at home and in a supermarket; unreadable photos and duplicates removed; 2–3 photos kept aside for the demo (not in the data set). EXIF/GPS removed. |
