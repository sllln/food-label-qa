"""Shared data contract for the whole project.

Every pipeline (OCR+LLM, VLM, ...) returns a `PipelineOutput`.
The ground-truth file uses the same `LabelExtraction` model, so evaluation
can compare predictions and ground truth field by field.

Change this file only after telling the team: the data set, both pipelines,
the API, the UI and the evaluation code all depend on it.
"""

from __future__ import annotations

import re

from datetime import datetime, timezone
from enum import Enum
from typing import Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

SCHEMA_VERSION = "1.0"


# ---------------------------------------------------------------------------
# Allergens: the 14 allergens that must be declared on EU and Turkish labels
# ---------------------------------------------------------------------------


class Allergen(str, Enum):
    gluten = "gluten"  # cereals containing gluten: wheat, rye, barley, oats...
    crustaceans = "crustaceans"
    eggs = "eggs"
    fish = "fish"
    peanuts = "peanuts"
    soybeans = "soybeans"
    milk = "milk"  # includes lactose
    tree_nuts = "tree_nuts"  # hazelnut, almond, walnut, pistachio...
    celery = "celery"
    mustard = "mustard"
    sesame = "sesame"
    sulphites = "sulphites"
    lupin = "lupin"
    molluscs = "molluscs"


# Lower-case synonyms (English and Turkish) mapped to the canonical value.
# Models sometimes answer "wheat" or "süt" instead of the enum value.
ALLERGEN_SYNONYMS: dict[str, Allergen] = {
    # gluten
    "gluten": Allergen.gluten, "wheat": Allergen.gluten, "rye": Allergen.gluten,
    "barley": Allergen.gluten, "oats": Allergen.gluten, "oat": Allergen.gluten,
    "cereals containing gluten": Allergen.gluten, "buğday": Allergen.gluten,
    "arpa": Allergen.gluten, "çavdar": Allergen.gluten, "yulaf": Allergen.gluten,
    "glüten": Allergen.gluten,
    # crustaceans
    "crustaceans": Allergen.crustaceans, "crustacean": Allergen.crustaceans,
    "kabuklu deniz ürünleri": Allergen.crustaceans, "karides": Allergen.crustaceans,
    # eggs
    "eggs": Allergen.eggs, "egg": Allergen.eggs, "yumurta": Allergen.eggs,
    # fish
    "fish": Allergen.fish, "balık": Allergen.fish,
    # peanuts
    "peanuts": Allergen.peanuts, "peanut": Allergen.peanuts,
    "yer fıstığı": Allergen.peanuts, "yerfıstığı": Allergen.peanuts,
    # soy
    "soybeans": Allergen.soybeans, "soybean": Allergen.soybeans, "soy": Allergen.soybeans,
    "soya": Allergen.soybeans, "soya fasulyesi": Allergen.soybeans,
    # milk
    "milk": Allergen.milk, "lactose": Allergen.milk, "dairy": Allergen.milk,
    "süt": Allergen.milk, "laktoz": Allergen.milk, "süt ürünleri": Allergen.milk,
    "süt ürünü": Allergen.milk,
    # tree nuts
    "tree_nuts": Allergen.tree_nuts, "tree nuts": Allergen.tree_nuts, "nuts": Allergen.tree_nuts,
    "hazelnut": Allergen.tree_nuts, "almond": Allergen.tree_nuts, "walnut": Allergen.tree_nuts,
    "pistachio": Allergen.tree_nuts, "cashew": Allergen.tree_nuts,
    "sert kabuklu meyveler": Allergen.tree_nuts, "kabuklu yemişler": Allergen.tree_nuts,
    "fındık": Allergen.tree_nuts, "badem": Allergen.tree_nuts, "ceviz": Allergen.tree_nuts,
    "antep fıstığı": Allergen.tree_nuts, "kaju": Allergen.tree_nuts,
    "kaju fıstığı": Allergen.tree_nuts,
    # celery
    "celery": Allergen.celery, "kereviz": Allergen.celery,
    # mustard
    "mustard": Allergen.mustard, "hardal": Allergen.mustard,
    # sesame
    "sesame": Allergen.sesame, "susam": Allergen.sesame,
    # sulphites
    "sulphites": Allergen.sulphites, "sulfites": Allergen.sulphites,
    "sulphite": Allergen.sulphites, "sulfite": Allergen.sulphites,
    "sulphur dioxide": Allergen.sulphites, "sülfit": Allergen.sulphites,
    "sülfitler": Allergen.sulphites, "kükürt dioksit": Allergen.sulphites,
    # official EU name of the group (Regulation 1169/2011, Annex II)
    "sulphur dioxide and sulphites": Allergen.sulphites, "sulfur dioxide and sulfites": Allergen.sulphites,
    "kükürt dioksit ve sülfitler": Allergen.sulphites,
    # lupin
    "lupin": Allergen.lupin, "acı bakla": Allergen.lupin,
    # molluscs
    "molluscs": Allergen.molluscs, "mollusks": Allergen.molluscs, "mollusc": Allergen.molluscs,
    "yumuşakçalar": Allergen.molluscs, "yumuşakça": Allergen.molluscs,
}


def normalize_allergen(value: object) -> Allergen:
    """Map an allergen string (any case, EN or TR synonym) to the enum.

    Raises ValueError for unknown names, so an invalid model answer is counted
    as a schema failure instead of being silently dropped.
    """
    if isinstance(value, Allergen):
        return value
    if not isinstance(value, str):
        raise ValueError(f"allergen must be a string, got {type(value).__name__}")
    key = value.strip().lower().replace("İ", "i")
    if key in ALLERGEN_SYNONYMS:
        return ALLERGEN_SYNONYMS[key]
    # A name with a detail in brackets, e.g. "Sert kabuklu meyveler (kaju fıstığı)" or
    # "eggs (eser miktarda)": the name outside the brackets decides; if that is not
    # known, the text inside the brackets is tried.
    m = re.fullmatch(r"(.*?)\s*\((.*)\)\s*", key)
    if m:
        for part in (m.group(1), m.group(2)):
            part = part.strip()
            if part in ALLERGEN_SYNONYMS:
                return ALLERGEN_SYNONYMS[part]
    raise ValueError(f"unknown allergen: {value!r}")


def _normalize_allergen_list(values: object) -> list[Allergen]:
    if values is None:
        return []
    if not isinstance(values, list):
        raise ValueError("allergen fields must be lists")
    out: list[Allergen] = []
    for v in values:
        a = normalize_allergen(v)
        if a not in out:  # keep order, drop duplicates
            out.append(a)
    return out


# ---------------------------------------------------------------------------
# What the label says
# ---------------------------------------------------------------------------

_NUM = dict(default=None, ge=0)


class Nutrition(BaseModel):
    """Values per 100 g (or per 100 ml for drinks), exactly as printed.

    Use null when the value is not on the label. Never compute a value that
    is not printed (e.g. do not convert kJ to kcal).
    """

    model_config = ConfigDict(extra="forbid")

    energy_kcal: Optional[float] = Field(**_NUM, description="Energy in kcal per 100 g/ml")
    energy_kj: Optional[float] = Field(**_NUM, description="Energy in kJ per 100 g/ml")
    fat_g: Optional[float] = Field(**_NUM, description="Total fat (yağ), g")
    saturated_fat_g: Optional[float] = Field(**_NUM, description="Saturated fat (doymuş yağ), g")
    carbohydrate_g: Optional[float] = Field(**_NUM, description="Carbohydrate (karbonhidrat), g")
    sugars_g: Optional[float] = Field(**_NUM, description="Sugars (şekerler), g")
    fiber_g: Optional[float] = Field(**_NUM, description="Fibre (lif), g")
    protein_g: Optional[float] = Field(**_NUM, description="Protein, g")
    salt_g: Optional[float] = Field(**_NUM, description="Salt (tuz), g")


class LabelExtraction(BaseModel):
    """Everything we read from one label photo. Also the ground-truth format."""

    model_config = ConfigDict(extra="forbid")

    reference_unit: Optional[Literal["100g", "100ml"]] = Field(
        default=None, description="Whether the nutrition table is per 100 g or per 100 ml"
    )
    nutrition: Nutrition = Field(default_factory=Nutrition)
    allergens: list[Allergen] = Field(
        default_factory=list,
        description="Allergens the product CONTAINS (ingredients, bold text, 'içerir').",
    )
    may_contain: list[Allergen] = Field(
        default_factory=list,
        description="Precautionary traces only: 'may contain', 'eser miktarda içerebilir'.",
    )
    ingredients_text: Optional[str] = Field(
        default=None, description="Ingredient list as printed, or null if not visible"
    )
    label_language: Optional[str] = Field(
        default=None, description="ISO 639-1 code of the main label language, e.g. 'tr', 'en'"
    )

    @field_validator("allergens", "may_contain", mode="before")
    @classmethod
    def _normalize_allergens(cls, v: object) -> list[Allergen]:
        return _normalize_allergen_list(v)


# ---------------------------------------------------------------------------
# The answer to the user's question
# ---------------------------------------------------------------------------


class AnswerType(str, Enum):
    number = "number"  # "100 gramda kaç kalori var?" -> 250
    boolean = "boolean"  # "Gluten içeriyor mu?" -> true
    list = "list"  # "Hangi alerjenleri içeriyor?" -> ["milk", "gluten"]
    text = "text"  # free text answer
    not_on_label = "not_on_label"  # the label does not contain the information


class Answer(BaseModel):
    model_config = ConfigDict(extra="forbid")

    answer_type: AnswerType
    value: Union[bool, float, list[str], str, None] = Field(
        default=None,
        description="number -> float, boolean -> true/false, list -> list of strings, "
        "text -> string, not_on_label -> null",
    )
    unit: Optional[str] = Field(default=None, description="Unit for numbers: kcal, kJ, g, mg")
    text: str = Field(description="Short answer for the user, in the language of the question")
    evidence: Optional[str] = Field(
        default=None, description="The label text the answer is based on"
    )

    @model_validator(mode="after")
    def _value_matches_type(self) -> "Answer":
        t, v = self.answer_type, self.value
        if t == AnswerType.number and (isinstance(v, bool) or not isinstance(v, (int, float))):
            raise ValueError("answer_type 'number' needs a numeric value")
        if t == AnswerType.boolean and not isinstance(v, bool):
            raise ValueError("answer_type 'boolean' needs true/false")
        if t == AnswerType.list and not isinstance(v, list):
            raise ValueError("answer_type 'list' needs a list")
        if t == AnswerType.text and not isinstance(v, str):
            raise ValueError("answer_type 'text' needs a string")
        if t == AnswerType.not_on_label and v is not None:
            raise ValueError("answer_type 'not_on_label' needs value null")
        return self


class PipelineOutput(BaseModel):
    """What every pipeline must produce. This is the JSON the LLM/VLM returns."""

    model_config = ConfigDict(extra="forbid")

    extraction: LabelExtraction
    answer: Answer


# ---------------------------------------------------------------------------
# Run metrics and API response
# ---------------------------------------------------------------------------


class StageTiming(BaseModel):
    name: str  # e.g. "preprocess", "ocr", "llm", "vlm"
    ms: float


class LLMCall(BaseModel):
    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: Optional[float] = Field(
        default=None, description="null when the model's price is not in config/pricing.json"
    )


class RunMetrics(BaseModel):
    total_ms: float
    stages: list[StageTiming] = Field(default_factory=list)
    llm_calls: list[LLMCall] = Field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: Optional[float] = Field(
        default=None, description="Sum of call costs; null if any call has an unknown price"
    )


class QueryResponse(BaseModel):
    schema_version: str = SCHEMA_VERSION
    request_id: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    method: str
    question: str
    ok: bool = Field(description="True when the pipeline returned valid output")
    output: Optional[PipelineOutput] = None
    error: Optional[str] = None
    raw_output: Optional[str] = Field(
        default=None, description="Raw model text when it could not be parsed (for debugging)"
    )
    metrics: RunMetrics


# ---------------------------------------------------------------------------
# Data set records (data/ground_truth.jsonl and data/questions.jsonl)
# ---------------------------------------------------------------------------


class GroundTruthRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    image_id: str
    file: str = Field(description="Path relative to data/, e.g. images/tr_0001.jpg")
    source: Literal["openfoodfacts", "own_photo"]
    source_url: Optional[str] = None
    barcode: Optional[str] = None
    split: Literal["dev", "test"]
    hard_case_tags: list[str] = Field(
        default_factory=list, description="e.g. glare, curved, small_font, blurry, rotated"
    )
    label: LabelExtraction
    notes: Optional[str] = None


class ExpectedAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid")

    answer_type: AnswerType
    value: Union[bool, float, list[str], str, None] = None
    unit: Optional[str] = None


class QuestionRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question_id: str
    image_id: str
    question: str
    language: Literal["tr", "en"] = "tr"
    category: Literal["nutrition", "allergen", "ingredients", "unanswerable", "other"]
    expected: ExpectedAnswer


def pipeline_output_json_schema() -> dict:
    """JSON Schema of PipelineOutput, for prompts and structured-output APIs."""
    return PipelineOutput.model_json_schema()
