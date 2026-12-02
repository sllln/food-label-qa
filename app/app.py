"""Streamlit UI for Food Label QA.   Owner: Frontend

Run (in a second terminal, while the API is running):
    streamlit run app/app.py

The UI never calls a model itself. It only sends the photo and the question
to the FastAPI service (src/api/) and shows the JSON answer it gets back.
The JSON format is defined in src/schemas.py (QueryResponse).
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

# Example questions shown as grey placeholder text in the question box.
# They cover what the system extracts (src/schemas.py): nutrition values per 100 g,
# allergens the product contains, "may contain" warnings and the ingredient list.
EXAMPLE_QUESTIONS = [
    "100 gramda kaç kalori var?",
    "100 gramda kaç gram şeker var?",
    "100 gramda kaç gram protein var?",
    "100 gramda kaç gram yağ var?",
    "100 gramda kaç gram doymuş yağ var?",
    "100 gramda kaç gram karbonhidrat var?",
    "100 gramda kaç gram lif var?",
    "100 gramda kaç gram tuz var?",
    "Gluten içeriyor mu?",
    "Süt içeriyor mu?",
    "Yumurta içeriyor mu?",
    "Hangi alerjenleri içeriyor?",
    "Eser miktarda fındık içerebilir mi?",
    "İçindekiler listesinde neler var?",
]

# Turkish display names. Keys must match src/schemas.py.
METHOD_NAMES = {
    "mock": "Mock (sahte cevap, yalnızca geliştirme)",
    "ocr_llm": "OCR + LLM",
    "vlm": "VLM (görüntü-dil modeli)",
}
NUTRITION_NAMES = {
    "energy_kcal": "Enerji (kcal)",
    "energy_kj": "Enerji (kJ)",
    "fat_g": "Yağ (g)",
    "saturated_fat_g": "Doymuş yağ (g)",
    "carbohydrate_g": "Karbonhidrat (g)",
    "sugars_g": "Şekerler (g)",
    "fiber_g": "Lif (g)",
    "protein_g": "Protein (g)",
    "salt_g": "Tuz (g)",
}
ALLERGEN_NAMES = {
    "gluten": "Gluten",
    "crustaceans": "Kabuklu deniz ürünleri",
    "eggs": "Yumurta",
    "fish": "Balık",
    "peanuts": "Yer fıstığı",
    "soybeans": "Soya",
    "milk": "Süt",
    "tree_nuts": "Sert kabuklu yemişler",
    "celery": "Kereviz",
    "mustard": "Hardal",
    "sesame": "Susam",
    "sulphites": "Sülfitler",
    "lupin": "Acı bakla (lupin)",
    "molluscs": "Yumuşakçalar",
}
ANSWER_TYPE_NAMES = {
    "number": "Sayı",
    "boolean": "Evet / Hayır",
    "list": "Liste",
    "text": "Metin",
    "not_on_label": "Etikette yok",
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
    return f"{ms / 1000:.1f} sn"


def fmt_cost(cost: float | None) -> str:
    """null cost means the model's price is not in config/pricing.json."""
    if cost is None:
        return "bilinmiyor"
    if cost == 0:
        return "$0"
    return f"${cost:.6f}".rstrip("0").rstrip(".")


def fmt_value(answer: dict) -> str:
    """The machine-readable answer value, e.g. '500 kcal', 'Evet', 'Gluten, Süt'."""
    v = answer.get("value")
    if v is None:
        return "—"
    if isinstance(v, bool):
        return "Evet" if v else "Hayır"
    if isinstance(v, (int, float)):
        unit = answer.get("unit")
        return fmt_number(v) + (f" {unit}" if unit else "")
    if isinstance(v, list):
        return ", ".join(ALLERGEN_NAMES.get(str(x), str(x)) for x in v) or "—"
    return str(v)


# ---------------------------------------------------------------------------
# Talking to the API
# ---------------------------------------------------------------------------


def error_message(r: requests.Response) -> str:
    """Turn an HTTP error from the API into one readable line."""
    if r.status_code == 501:
        prefix = "Bu yöntem henüz hazır değil"
    elif r.status_code == 422:
        prefix = "Geçersiz girdi"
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
        return {"error": f"API'ye bağlanılamadı ({API_URL}). API çalışıyor mu?"}
    except requests.Timeout:
        return {"error": f"API {timeout:.0f} saniye içinde cevap vermedi."}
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
        f"Değer: {md(fmt_value(answer))} · "
        f"Tür: {ANSWER_TYPE_NAMES.get(answer['answer_type'], answer['answer_type'])}"
    )
    if answer.get("evidence"):
        st.markdown(f"**Etiketteki dayanak:** “{md(answer['evidence'])}”")
    else:
        st.caption("Etiketteki dayanak belirtilmedi.")


def show_extraction(extraction: dict) -> None:
    unit = {"100g": "100 g başına", "100ml": "100 ml başına"}.get(
        extraction.get("reference_unit"), "birim belirtilmemiş"
    )
    st.markdown(f"**Besin değerleri** ({unit})")
    nutrition = extraction.get("nutrition") or {}
    rows = [
        {"Besin öğesi": label, "Değer": "—" if nutrition.get(key) is None
         else fmt_number(nutrition[key])}
        for key, label in NUTRITION_NAMES.items()
    ]
    st.table(pd.DataFrame(rows).set_index("Besin öğesi"))
    st.caption("— : etikette yok ya da fotoğrafta okunamadı")

    st.markdown("**Alerjenler**")
    contains = extraction.get("allergens") or []
    may_contain = extraction.get("may_contain") or []
    if not contains and not may_contain:
        st.caption("Etikette alerjen bilgisi bulunamadı.")
    else:
        # Red = the product contains it; orange = only a "may contain" warning.
        badges = [f":red-badge[İçerir: {md(ALLERGEN_NAMES.get(a, a))}]" for a in contains]
        badges += [f":orange-badge[İçerebilir: {md(ALLERGEN_NAMES.get(a, a))}]" for a in may_contain]
        st.markdown(" ".join(badges))

    if extraction.get("ingredients_text"):
        with st.expander("İçindekiler (etiketten okunan)"):
            st.write(md(extraction["ingredients_text"]))


def show_metrics(metrics: dict, compact: bool = False) -> None:
    """Latency, tokens and cost. Compact (comparison columns): the big numbers are
    already in the comparison table, so only the details are shown."""
    if not compact:
        c1, c2, c3 = st.columns(3)
        c1.metric("Süre", fmt_ms(metrics["total_ms"]))
        c2.metric("Token (giriş / çıkış)", f"{metrics['input_tokens']} / {metrics['output_tokens']}")
        c3.metric("Maliyet", fmt_cost(metrics.get("cost_usd")),
                  help="'bilinmiyor': modelin fiyatı config/pricing.json dosyasında yok.")
    stages = " · ".join(f"{md(s['name'])} {fmt_ms(s['ms'])}" for s in metrics.get("stages", []))
    if stages:
        st.caption(f"Adımlar: {stages}")
    models = sorted({c["model"] for c in metrics.get("llm_calls", [])})
    if models:
        st.caption(f"Model: {md(', '.join(models))}")


def show_response(body: dict, compact: bool = False) -> None:
    """Everything about one method's answer: answer card, label data, metrics, raw JSON."""
    if body["method"] == "mock":
        st.warning("MOCK cevabı: sahte ve sabittir, gerçek bir sonuç değildir.")
    if body["ok"]:
        show_answer(body)
        show_extraction(body["output"]["extraction"])
    else:
        st.error(f"Yöntem geçerli bir cevap üretemedi: {md(body.get('error'))}")
        if body.get("raw_output"):
            with st.expander("Modelin ham çıktısı"):
                st.code(body["raw_output"])
    show_metrics(body["metrics"], compact)
    with st.expander("Ham JSON cevabı"):
        st.json(body)


def show_comparison_table(responses: list[dict]) -> None:
    """One row per method: the numbers the research question is about."""
    rows = []
    for b in responses:
        m = b["metrics"]
        rows.append({
            "Yöntem": method_name(b["method"]),
            "Cevap": b["output"]["answer"]["text"] if b["ok"] else "HATA: " + str(b.get("error")),
            "Süre": fmt_ms(m["total_ms"]),
            "Token (giriş / çıkış)": f"{m['input_tokens']} / {m['output_tokens']}",
            "Maliyet": fmt_cost(m.get("cost_usd")),
        })
    st.table(pd.DataFrame(rows).set_index("Yöntem"))


# ---------------------------------------------------------------------------
# Page
# ---------------------------------------------------------------------------

st.set_page_config(page_title="Food Label QA", page_icon="🥫")
st.title("Food Label QA")
st.caption("Gıda etiketinin fotoğrafını yükleyin ve etiketle ilgili bir soru sorun.")

# Which methods can be used right now?
try:
    all_methods = get_methods()
except requests.RequestException:
    st.error(f"API'ye bağlanılamadı ({API_URL}). API çalışıyor mu?")
    st.button("Tekrar dene")  # any click re-runs the page
    st.stop()

usable = [m["name"] for m in all_methods if m["ready"] and (SHOW_MOCK or m["name"] != "mock")]
not_ready = [m["name"] for m in all_methods if not m["ready"]]

image = st.file_uploader("Etiket fotoğrafı", type=["jpg", "jpeg", "png", "webp"])
if image:
    try:
        st.image(image, width=300)
    except Exception:  # noqa: BLE001 - a broken file must not crash the page
        st.warning("Bu dosya önizlenemiyor; geçerli bir resim olmayabilir.")

# An answer belongs to one photo: drop it when the photo is removed or replaced.
if image is None or st.session_state.get("result_image_id") != image.file_id:
    st.session_state.pop("result", None)

mode = st.radio("Mod", ["Tek yöntem", "Karşılaştır"], horizontal=True)
if not usable:
    st.warning("Şu anda kullanılabilecek bir yöntem yok.")
    if any(m["name"] == "mock" and m["ready"] for m in all_methods):
        st.caption("Geliştirme için sahte yöntemi açmak: .env dosyasına SHOW_MOCK=true yazın.")
    chosen: list[str] = []
elif mode == "Tek yöntem":
    chosen = [st.selectbox("Yöntem", usable, format_func=method_name)]
else:
    default = [m for m in usable if m != "mock"] or usable
    chosen = st.multiselect("Karşılaştırılacak yöntemler", usable, default=default,
                            format_func=method_name)
if not_ready:
    st.caption("Henüz hazır değil: " + ", ".join(md(method_name(m)) for m in not_ready))

# Pick one example per browser session: it changes when the page is reloaded,
# but not on every click (Streamlit re-runs this script after each interaction).
if "example_question" not in st.session_state:
    st.session_state["example_question"] = random.choice(EXAMPLE_QUESTIONS)

# A form lets the user press Enter in the question box instead of clicking "Sor".
with st.form("ask_form", border=False):
    question = st.text_input(
        "Sorunuz", placeholder=f"Örn: {st.session_state['example_question']}"
    )
    submitted = st.form_submit_button("Sor", type="primary")

if submitted:
    warning = None
    if not image:
        warning = "Lütfen önce bir fotoğraf yükleyin."
    elif not question.strip():
        warning = "Lütfen bir soru yazın."
    elif not chosen:
        warning = "Lütfen en az bir yöntem seçin."
    if warning:
        st.session_state.pop("result", None)  # do not show an old answer under a warning
        st.warning(warning)
    else:
        with st.spinner("Cevap bekleniyor..."):
            if mode == "Tek yöntem":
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
        st.subheader("Karşılaştırma")
        show_comparison_table(result["responses"])
        for col, body in zip(st.columns(len(result["responses"])), result["responses"]):
            with col:
                st.subheader(method_name(body["method"]))
                show_response(body, compact=True)