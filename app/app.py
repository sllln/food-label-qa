"""Streamlit UI for Food Label QA.   Owner: Frontend

Run everything with one command (API + UI):
    python run.py
or only the UI, while the API is running in another terminal:
    streamlit run app/app.py

The UI never calls a model itself. It only sends the photo and the question
to the FastAPI service (src/api/) and shows the JSON answer it gets back.
The JSON format is defined in src/schemas.py (QueryResponse).
The UI text is in English; questions can be asked in English or Turkish and the
answer comes back in the language of the question.
"""

from __future__ import annotations

import os
import random
import re

import pandas as pd
import requests
import streamlit as st
from dotenv import load_dotenv

# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------

load_dotenv()  # read settings from .env if the file exists
API_URL = os.getenv("API_URL", "http://127.0.0.1:8000").rstrip("/")
# The mock method gives fake answers. It is hidden unless SHOW_MOCK=true is set in
# .env, so that it never appears by mistake in the demo, the video or the slides.
SHOW_MOCK = os.getenv("SHOW_MOCK", "false").strip().lower() in ("1", "true", "yes")
TIMEOUT_S = 120  # per method; real models can take several seconds

# Example questions (English / Turkish) shown as grey placeholder text in the
# question box. They cover what the system extracts (src/schemas.py): nutrition
# values per 100 g, allergens, "may contain" warnings and the ingredient list.
EXAMPLE_QUESTIONS = [
    ("How many calories are in 100 g?", "100 gramda kaç kalori var?"),
    ("How much sugar is in 100 g?", "100 gramda kaç gram şeker var?"),
    ("How much protein is in 100 g?", "100 gramda kaç gram protein var?"),
    ("How much fat is in 100 g?", "100 gramda kaç gram yağ var?"),
    ("How much saturated fat is in 100 g?", "100 gramda kaç gram doymuş yağ var?"),
    ("How many carbohydrates are in 100 g?", "100 gramda kaç gram karbonhidrat var?"),
    ("How much fibre is in 100 g?", "100 gramda kaç gram lif var?"),
    ("How much salt is in 100 g?", "100 gramda kaç gram tuz var?"),
    ("Does it contain gluten?", "Gluten içeriyor mu?"),
    ("Does it contain milk?", "Süt içeriyor mu?"),
    ("Does it contain eggs?", "Yumurta içeriyor mu?"),
    ("Which allergens does it contain?", "Hangi alerjenleri içeriyor?"),
    ("May it contain traces of hazelnut?", "Eser miktarda fındık içerebilir mi?"),
    ("What are the ingredients?", "İçindekiler listesinde neler var?"),
]

# Display names. Keys must match src/schemas.py.
METHOD_NAMES = {
    "mock": "Mock (fake answers, development only)",
    "ocr_llm": "OCR + LLM",
    "vlm": "VLM (vision-language model)",
}
NUTRITION_NAMES = {
    "energy_kcal": "Energy (kcal)",
    "energy_kj": "Energy (kJ)",
    "fat_g": "Fat (g)",
    "saturated_fat_g": "Saturated fat (g)",
    "carbohydrate_g": "Carbohydrate (g)",
    "sugars_g": "Sugars (g)",
    "fiber_g": "Fibre (g)",
    "protein_g": "Protein (g)",
    "salt_g": "Salt (g)",
}
ALLERGEN_NAMES = {
    "gluten": "Gluten",
    "crustaceans": "Crustaceans",
    "eggs": "Eggs",
    "fish": "Fish",
    "peanuts": "Peanuts",
    "soybeans": "Soybeans",
    "milk": "Milk",
    "tree_nuts": "Tree nuts",
    "celery": "Celery",
    "mustard": "Mustard",
    "sesame": "Sesame",
    "sulphites": "Sulphites",
    "lupin": "Lupin",
    "molluscs": "Molluscs",
}
ANSWER_TYPE_NAMES = {
    "number": "Number",
    "boolean": "Yes / No",
    "list": "List",
    "text": "Text",
    "not_on_label": "Not on the label",
}


# ---------------------------------------------------------------------------
# Small formatting helpers
# ---------------------------------------------------------------------------


def md(text: object) -> str:
    """Escape text from the API/model so Streamlit shows it as plain text, not Markdown."""
    return re.sub(r"([\\`*_{}\[\]()#+\-.!|<>$~:])", r"\\\1", str(text))


def method_name(name: str) -> str:
    return METHOD_NAMES.get(name, name)


def fmt_number(x: float) -> str:
    """500.0 -> '500', 0.5 -> '0.5' (decimal point, same as the data and the report)."""
    return f"{x:g}"


def fmt_ms(ms: float) -> str:
    if ms < 1:
        return "<1 ms"
    if ms < 1000:
        return f"{ms:.0f} ms"
    return f"{ms / 1000:.1f} s"


def fmt_cost(cost: float | None) -> str:
    """null cost means the model's price is not in config/pricing.json."""
    if cost is None:
        return "unknown"
    if cost == 0:
        return "$0"
    return f"${cost:.6f}".rstrip("0").rstrip(".")


def fmt_value(answer: dict) -> str:
    """The machine-readable answer value, e.g. '500 kcal', 'Yes', 'Gluten, Milk'."""
    v = answer.get("value")
    if v is None:
        return "—"
    if isinstance(v, bool):
        return "Yes" if v else "No"
    if isinstance(v, (int, float)):
        unit = answer.get("unit")
        return fmt_number(v) + (f" {unit}" if unit else "")
    if isinstance(v, list):
        return ", ".join(ALLERGEN_NAMES.get(str(x), str(x)) for x in v) or "—"
    return str(v)


def error_hint(error: str) -> str | None:
    """A short "what to do" line for setup problems that are easy to fix."""
    if "LLM_API_KEY" in error or "api key" in error.lower():
        return "Hint: put your Gemini API key in LLM_API_KEY in .env, then restart the app."
    if "tesseract" in error.lower():
        return ("Hint: install Tesseract with Turkish and English language data "
                "(see README), then restart the app.")
    return None


# ---------------------------------------------------------------------------
# Talking to the API
# ---------------------------------------------------------------------------


def error_message(r: requests.Response) -> str:
    """Turn an HTTP error from the API into one readable line."""
    if r.status_code == 501:
        prefix = "This method is not ready yet"
    elif r.status_code == 422:
        prefix = "Invalid input"
    else:
        prefix = f"HTTP {r.status_code}"
    try:
        detail = r.json().get("detail", r.text)
    except ValueError:  # the body is not JSON (e.g. a crash page)
        return f"{prefix}: {r.text[:200]}"
    if isinstance(detail, list):  # FastAPI 422 validation errors are a list
        detail = "; ".join(str(d.get("msg", d)) for d in detail)
    return f"{prefix}: {detail}"


def get_methods() -> list[dict]:
    """GET /methods -> [{name, description, ready, error}]. Raises on connection problems."""
    r = requests.get(f"{API_URL}/methods", timeout=10)
    r.raise_for_status()
    return r.json()


def post_image(path: str, image, data: dict, timeout: float) -> dict:
    """Send the photo + form fields. Returns {"responses": [...]} or {"error": "..."}."""
    files = {"image": (image.name, image.getvalue(), image.type)}
    try:
        r = requests.post(f"{API_URL}{path}", files=files, data=data, timeout=timeout)
    except requests.ConnectionError:
        return {"error": f"Could not reach the API ({API_URL}). Is it running?"}
    except requests.Timeout:
        return {"error": f"The API did not answer within {timeout:.0f} seconds."}
    if r.status_code != 200:
        return {"error": error_message(r)}
    body = r.json()
    return {"responses": body if isinstance(body, list) else [body]}


def ask_one(image, question: str, method: str) -> dict:
    return post_image("/query", image, {"question": question, "method": method}, TIMEOUT_S)


def ask_compare(image, question: str, methods: list[str]) -> dict:
    data = {"question": question, "methods": ",".join(methods)}
    return post_image("/compare", image, data, TIMEOUT_S * len(methods))


# ---------------------------------------------------------------------------
# Showing one QueryResponse
# ---------------------------------------------------------------------------


def show_answer(body: dict) -> None:
    answer = body["output"]["answer"]
    box = st.info if answer["answer_type"] == "not_on_label" else st.success
    box(f"**{md(answer['text'])}**")
    st.caption(
        f"Value: {md(fmt_value(answer))} · "
        f"Type: {ANSWER_TYPE_NAMES.get(answer['answer_type'], answer['answer_type'])}"
    )
    if answer.get("evidence"):
        st.markdown(f"**Evidence on the label:** “{md(answer['evidence'])}”")
    else:
        st.caption("No evidence given.")


def show_extraction(extraction: dict) -> None:
    unit = {"100g": "per 100 g", "100ml": "per 100 ml"}.get(
        extraction.get("reference_unit"), "unit not given"
    )
    st.markdown(f"**Nutrition values** ({unit})")
    nutrition = extraction.get("nutrition") or {}
    rows = [
        {"Nutrient": label, "Value": "—" if nutrition.get(key) is None
         else fmt_number(nutrition[key])}
        for key, label in NUTRITION_NAMES.items()
    ]
    st.table(pd.DataFrame(rows).set_index("Nutrient"))
    st.caption("— : not on the label or not readable in the photo")

    st.markdown("**Allergens**")
    contains = extraction.get("allergens") or []
    may_contain = extraction.get("may_contain") or []
    if not contains and not may_contain:
        st.caption("No allergen information found on the label.")
    else:
        # Red = the product contains it; orange = only a "may contain" warning.
        badges = [f":red-badge[Contains: {md(ALLERGEN_NAMES.get(a, a))}]" for a in contains]
        badges += [f":orange-badge[May contain: {md(ALLERGEN_NAMES.get(a, a))}]"
                   for a in may_contain]
        st.markdown(" ".join(badges))

    if extraction.get("ingredients_text"):
        with st.expander("Ingredients (as read from the label)"):
            st.write(md(extraction["ingredients_text"]))


def show_metrics(metrics: dict, compact: bool = False) -> None:
    """Latency, tokens and cost. Compact (comparison columns): the big numbers are
    already in the comparison table, so only the details are shown."""
    if not compact:
        c1, c2, c3 = st.columns(3)
        c1.metric("Latency", fmt_ms(metrics["total_ms"]))
        c2.metric("Tokens (in / out)", f"{metrics['input_tokens']} / {metrics['output_tokens']}")
        c3.metric("Cost", fmt_cost(metrics.get("cost_usd")),
                  help="'unknown': the model's price is not in config/pricing.json.")
    stages = " · ".join(f"{md(s['name'])} {fmt_ms(s['ms'])}" for s in metrics.get("stages", []))
    if stages:
        st.caption(f"Steps: {stages}")
    models = sorted({c["model"] for c in metrics.get("llm_calls", [])})
    if models:
        st.caption(f"Model: {md(', '.join(models))}")


def show_response(body: dict, compact: bool = False) -> None:
    """Everything about one method's answer: answer card, label data, metrics, raw JSON."""
    if body["method"] == "mock":
        st.warning("MOCK answer: fake and fixed, not a real result.")
    if body["ok"]:
        show_answer(body)
        show_extraction(body["output"]["extraction"])
    else:
        st.error(f"The method did not return a valid answer: {md(body.get('error'))}")
        hint = error_hint(str(body.get("error")))
        if hint:
            st.caption(hint)
        if body.get("raw_output"):
            with st.expander("Raw model output"):
                st.code(body["raw_output"])
    show_metrics(body["metrics"], compact)
    with st.expander("Raw JSON response"):
        st.json(body)


def show_comparison_table(responses: list[dict]) -> None:
    """One row per method: the numbers the research question is about."""
    rows = []
    for b in responses:
        m = b["metrics"]
        rows.append({
            "Method": method_name(b["method"]),
            "Answer": b["output"]["answer"]["text"] if b["ok"] else "ERROR: " + str(b.get("error")),
            "Latency": fmt_ms(m["total_ms"]),
            "Tokens (in / out)": f"{m['input_tokens']} / {m['output_tokens']}",
            "Cost": fmt_cost(m.get("cost_usd")),
        })
    st.table(pd.DataFrame(rows).set_index("Method"))


# ---------------------------------------------------------------------------
# Page
# ---------------------------------------------------------------------------

st.set_page_config(page_title="Food Label QA", page_icon="🥫")
st.title("Food Label QA")
st.caption("Upload a photo of a food label and ask a question about it, in English or Turkish.")

# Which methods can be used right now?
try:
    all_methods = get_methods()
except requests.RequestException:
    st.error(f"Could not reach the API ({API_URL}). Is it running?")
    st.button("Try again")  # any click re-runs the page
    st.stop()

usable = [m["name"] for m in all_methods if m["ready"] and (SHOW_MOCK or m["name"] != "mock")]
not_ready = [m["name"] for m in all_methods if not m["ready"]]

image = st.file_uploader("Label photo", type=["jpg", "jpeg", "png", "webp"])
if image:
    try:
        st.image(image, width=300)
    except Exception:  # noqa: BLE001 - a broken file must not crash the page
        st.warning("This file cannot be previewed; it may not be a valid image.")

# An answer belongs to one photo: drop it when the photo is removed or replaced.
if image is None or st.session_state.get("result_image_id") != image.file_id:
    st.session_state.pop("result", None)

mode = st.radio("Mode", ["Single method", "Compare"], horizontal=True)
if not usable:
    st.warning("No method is available right now.")
    if any(m["name"] == "mock" and m["ready"] for m in all_methods):
        st.caption("To show the fake method while developing, set SHOW_MOCK=true in .env.")
    chosen: list[str] = []
elif mode == "Single method":
    chosen = [st.selectbox("Method", usable, format_func=method_name)]
else:
    default = [m for m in usable if m != "mock"] or usable
    chosen = st.multiselect("Methods to compare", usable, default=default,
                            format_func=method_name)
if not_ready:
    st.caption("Not ready yet: " + ", ".join(md(method_name(m)) for m in not_ready))

# Pick one example per browser session: it changes when the page is reloaded,
# but not on every click (Streamlit re-runs this script after each interaction).
if "example_question" not in st.session_state:
    st.session_state["example_question"] = random.choice(EXAMPLE_QUESTIONS)

# A form lets the user press Enter in the question box instead of clicking "Ask".
with st.form("ask_form", border=False):
    en, tr = st.session_state["example_question"]
    question = st.text_input("Your question", placeholder=f"e.g. {en} / {tr}")
    submitted = st.form_submit_button("Ask", type="primary")

if submitted:
    warning = None
    if not image:
        warning = "Please upload a photo first."
    elif not question.strip():
        warning = "Please type a question."
    elif not chosen:
        warning = "Please select at least one method."
    if warning:
        st.session_state.pop("result", None)  # do not show an old answer under a warning
        st.warning(warning)
    else:
        with st.spinner("Waiting for the answer..."):
            if mode == "Single method":
                result = ask_one(image, question.strip(), chosen[0])
            else:
                result = ask_compare(image, question.strip(), chosen)
        # Keep the result in session_state so it stays on screen after reruns.
        st.session_state["result"] = result
        st.session_state["result_image_id"] = image.file_id

result = st.session_state.get("result")
if result:
    if "error" in result:
        st.error(md(result["error"]))
    elif len(result["responses"]) == 1:
        st.subheader(method_name(result["responses"][0]["method"]))
        show_response(result["responses"][0])
    else:
        st.subheader("Comparison")
        show_comparison_table(result["responses"])
        for col, body in zip(st.columns(len(result["responses"])), result["responses"]):
            with col:
                st.subheader(method_name(body["method"]))
                show_response(body, compact=True)
