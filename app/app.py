"""Streamlit UI for Food Label QA.   Owner: Frontend

Run (in a second terminal, while the API is running):
    streamlit run app/app.py

The UI never calls a model itself. It only sends the photo and the question
to the FastAPI service (src/api/) and shows the JSON answer it gets back.
"""

from __future__ import annotations

import os
import random

import requests
import streamlit as st
from dotenv import load_dotenv

load_dotenv()  # read API_URL from .env if the file exists
API_URL = os.getenv("API_URL", "http://127.0.0.1:8000").rstrip("/")
METHOD = "mock"  # only the fake method exists for now; real methods come later
TIMEOUT_S = 120  # real models can take several seconds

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


def error_message(r: requests.Response) -> str:
    """Turn an HTTP error from the API into one readable line."""
    try:
        detail = r.json().get("detail", r.text)
    except ValueError:  # the body is not JSON (e.g. a crash page)
        return f"HTTP {r.status_code}: {r.text[:200]}"
    if isinstance(detail, list):  # FastAPI 422 validation errors are a list
        detail = "; ".join(str(d.get("msg", d)) for d in detail)
    return f"HTTP {r.status_code}: {detail}"


def ask_api(image, question: str) -> dict:
    """Send one request to POST /query. Returns {"body": ...} or {"error": ...}."""
    files = {"image": (image.name, image.getvalue(), image.type)}
    data = {"question": question, "method": METHOD}
    try:
        r = requests.post(f"{API_URL}/query", files=files, data=data, timeout=TIMEOUT_S)
    except requests.ConnectionError:
        return {"error": f"API'ye bağlanılamadı ({API_URL}). API çalışıyor mu?"}
    except requests.Timeout:
        return {"error": f"API {TIMEOUT_S} saniye içinde cevap vermedi."}
    if r.status_code != 200:
        return {"error": error_message(r)}
    return {"body": r.json()}


st.set_page_config(page_title="Food Label QA", page_icon="🥫")
st.title("Food Label QA")
st.caption("Gıda etiketinin fotoğrafını yükleyin ve etiketle ilgili bir soru sorun.")

image = st.file_uploader("Etiket fotoğrafı", type=["jpg", "jpeg", "png", "webp"])
if image:
    try:
        st.image(image, width=300)
    except Exception:  # noqa: BLE001 - a broken file must not crash the page
        st.warning("Bu dosya önizlenemiyor; geçerli bir resim olmayabilir.")

# An answer belongs to one photo: drop it when the photo is removed or replaced.
if image is None or st.session_state.get("result_image_id") != image.file_id:
    st.session_state.pop("result", None)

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
    if not image:
        st.session_state.pop("result", None)  # do not show an old answer under a warning
        st.warning("Lütfen önce bir fotoğraf yükleyin.")
    elif not question.strip():
        st.session_state.pop("result", None)
        st.warning("Lütfen bir soru yazın.")
    else:
        with st.spinner("Cevap bekleniyor..."):
            # Keep the result in session_state so it stays on screen after reruns.
            st.session_state["result"] = ask_api(image, question.strip())
            st.session_state["result_image_id"] = image.file_id

result = st.session_state.get("result")
if result:
    if "error" in result:
        st.error(result["error"])
    else:
        body = result["body"]
        if body["ok"]:
            st.success(body["output"]["answer"]["text"])
        else:
            st.error(f"Yöntem cevap üretemedi: {body['error']}")
        st.caption(f"Yöntem: {body['method']} · Süre: {body['metrics']['total_ms']:.0f} ms")
        with st.expander("Ham JSON cevabı"):
            st.json(body)