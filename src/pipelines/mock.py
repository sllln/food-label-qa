"""Fake pipeline that returns a fixed, schema-valid answer without calling any model.

It lets the UI and the API be built and tested before the real pipelines
exist. Its numbers are NOT results and must never appear in the report.
"""

from __future__ import annotations

from src.pipelines.base import Pipeline
from src.schemas import (
    Allergen,
    Answer,
    AnswerType,
    LabelExtraction,
    Nutrition,
    PipelineOutput,
)
from src.utils.metrics import RunContext

_EXTRACTION = LabelExtraction(
    reference_unit="100g",
    nutrition=Nutrition(energy_kcal=500, fat_g=25, sugars_g=30, protein_g=6, salt_g=0.5),
    allergens=[Allergen.gluten, Allergen.milk],
    may_contain=[Allergen.tree_nuts],
    ingredients_text="MOCK: buğday unu, şeker, süt tozu ...",
    label_language="tr",
)


class MockPipeline(Pipeline):
    name = "mock"
    description = "Fake answers for UI/API development - not a real method"
    ready = True

    def _run(self, image: bytes, mime_type: str, question: str, ctx: RunContext):
        q = question.lower()
        with ctx.stage("mock"):
            if any(k in q for k in ("kalori", "calorie", "kcal", "enerji", "energy")):
                answer = Answer(
                    answer_type=AnswerType.number, value=500.0, unit="kcal",
                    text="MOCK: 100 g'da 500 kcal var.", evidence="Enerji 500 kcal",
                )
            elif any(k in q for k in ("gluten", "glüten", "içeriyor mu", "contain")):
                answer = Answer(
                    answer_type=AnswerType.boolean, value=True,
                    text="MOCK: Evet, gluten içeriyor.", evidence="buğday unu",
                )
            elif "alerjen" in q or "allergen" in q:
                answer = Answer(
                    answer_type=AnswerType.list, value=["gluten", "milk"],
                    text="MOCK: Gluten ve süt içeriyor; fındık içerebilir.",
                )
            else:
                answer = Answer(
                    answer_type=AnswerType.not_on_label, value=None,
                    text="MOCK: Bu bilgi etikette yok.",
                )
        return PipelineOutput(extraction=_EXTRACTION, answer=answer)
