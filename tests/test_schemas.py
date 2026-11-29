import pytest
from pydantic import ValidationError

from src.schemas import Allergen, Answer, AnswerType, LabelExtraction, PipelineOutput
from src.utils.json_parsing import PipelineOutputError, parse_pipeline_output

VALID = """
```json
{"extraction": {"reference_unit": "100g",
                "nutrition": {"energy_kcal": 250, "salt_g": 0.3},
                "allergens": ["Süt", "wheat", "milk"],
                "may_contain": ["fındık"]},
 "answer": {"answer_type": "boolean", "value": true, "text": "Evet, gluten içeriyor."}}
```
"""


def test_parse_valid_output_with_fences_and_synonyms():
    out = parse_pipeline_output(VALID)
    assert out.extraction.allergens == [Allergen.milk, Allergen.gluten]  # dedup + order kept
    assert out.extraction.may_contain == [Allergen.tree_nuts]
    assert out.extraction.nutrition.energy_kcal == 250
    assert out.extraction.nutrition.fat_g is None
    assert out.answer.value is True


def test_unknown_allergen_is_a_schema_error():
    with pytest.raises(ValidationError):
        LabelExtraction(allergens=["chocolate"])


def test_extra_fields_rejected():
    with pytest.raises(PipelineOutputError):
        parse_pipeline_output('{"extraction": {"foo": 1}, "answer": '
                              '{"answer_type": "text", "value": "x", "text": "x"}}')


def test_invalid_json():
    with pytest.raises(PipelineOutputError) as e:
        parse_pipeline_output("Sorry, I cannot read this label.")
    assert e.value.raw.startswith("Sorry")


@pytest.mark.parametrize(
    "atype,value,ok",
    [
        (AnswerType.number, 12.5, True),
        (AnswerType.number, True, False),
        (AnswerType.boolean, False, True),
        (AnswerType.boolean, "yes", False),
        (AnswerType.list, ["milk"], True),
        (AnswerType.not_on_label, None, True),
        (AnswerType.not_on_label, 0, False),
    ],
)
def test_answer_value_matches_type(atype, value, ok):
    if ok:
        Answer(answer_type=atype, value=value, text="t")
    else:
        with pytest.raises(ValidationError):
            Answer(answer_type=atype, value=value, text="t")


def test_negative_nutrition_rejected():
    with pytest.raises(ValidationError):
        PipelineOutput.model_validate(
            {"extraction": {"nutrition": {"fat_g": -1}},
             "answer": {"answer_type": "not_on_label", "text": "-"}}
        )
