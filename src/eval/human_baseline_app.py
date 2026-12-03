"""Human baseline answering screen (protocol §6).   Owner: Evaluation

    streamlit run src/eval/human_baseline_app.py

One participant per browser session. The timer for a question starts when its
image and question are shown and stops when the answer is sent. Every answer is
written at once to results/human_baseline/answers_<code>.csv.
"""

from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:  # streamlit puts only this file's folder on the path
    sys.path.insert(0, str(ROOT))

import streamlit as st  # noqa: E402

from src.eval.human_baseline import (  # noqa: E402
    ANSWER_HINT,
    ITEMS_PATH,
    append_answer,
    participant_order,
    participants_done,
)
from src.eval.run_eval import DEFAULT_DATA, load_jsonl  # noqa: E402

st.set_page_config(page_title="Etiket okuma testi", layout="wide")
ss = st.session_state

if not ITEMS_PATH.exists():
    st.error("Soru seçimi yok. Önce: `python -m src.eval.human_baseline select --split test`")
    st.stop()


@st.cache_data
def load_data() -> tuple[dict, dict, dict]:
    items = json.loads(ITEMS_PATH.read_text(encoding="utf-8"))
    qs = {q["question_id"]: q for q in load_jsonl(DEFAULT_DATA / "questions.jsonl")}
    gts = {g["image_id"]: g for g in load_jsonl(DEFAULT_DATA / "ground_truth.jsonl")}
    return items, qs, gts


items, qs, gts = load_data()

# --- start screen ------------------------------------------------------------
if "participant" not in ss:
    st.title("Gıda etiketi okuma testi")
    st.markdown(
        f"""
Ekranda bir ürün etiketinin fotoğrafı ve bir soru göreceksin. Etikete bakarak cevabı yaz ve **Enter**'a bas.
Toplam {len(items['question_ids']) + 1} soru var; ilki deneme sorusu, sayılmaz.

- Normalde bir etikete nasıl bakıyorsan öyle bak: hem hızlı hem doğru olmaya çalış.
- Süre, soru ekrana geldiği anda başlar ve cevabı gönderdiğinde biter.
- {ANSWER_HINT}
- Ürünü tanıyorsan ya da fotoğrafını sen çektiysen **Atla** düğmesine bas.

Adın kaydedilmez; yalnızca sana verilen katılımcı kodu (ör. `P1`) yazılır.
"""
    )
    code = st.text_input("Katılımcı kodu").strip().upper()
    if st.button("Başla", type="primary", disabled=not code):
        if code in participants_done():
            st.error(f"{code} kodu daha önce kullanıldı. Her katılımcıya yeni bir kod ver.")
        else:
            ss.participant = code
            ss.order = participant_order(items, code)
            ss.step = 0
            ss.session_started = datetime.now(timezone.utc).isoformat()
            st.rerun()
    st.stop()

# --- questions ---------------------------------------------------------------
step = ss.step
if step >= len(ss.order):
    st.success("Bitti, teşekkürler! Bu pencereyi kapatabilirsin.")
    st.stop()

qid = ss.order[step]
q = qs[qid]
gt = gts[q["image_id"]]
practice = step == 0
timer_key = f"t{step}"
if timer_key not in ss:
    ss[timer_key] = time.perf_counter()

st.progress(step / len(ss.order), text=f"Soru {step + 1} / {len(ss.order)}" + (" · deneme" if practice else ""))
left, right = st.columns([3, 2])
with left:
    st.image((DEFAULT_DATA / gt["file"]).read_bytes(), width="stretch")
with right:
    st.markdown(f"## {q['question']}")
    st.caption(ANSWER_HINT)
    with st.form(f"form{step}", clear_on_submit=True):
        answer = st.text_input("Cevabın", key=f"answer{step}")
        sent = st.form_submit_button("Gönder", type="primary")
    skipped = st.button("Atla (bu ürünü tanıyorum / fotoğrafını ben çektim)")

if sent and not answer.strip():
    st.warning("Cevap boş. Etikette yazmıyorsa `?` yaz.")
elif sent or skipped:
    ms = (time.perf_counter() - ss[timer_key]) * 1000
    append_answer({
        "participant": ss.participant, "session_started": ss.session_started, "order": step,
        "question_id": qid, "image_id": q["image_id"], "practice": practice, "skipped": bool(skipped),
        "answer_text": "" if skipped else answer.strip(), "ms": round(ms),
        "recorded_at": datetime.now(timezone.utc).isoformat(),
    })
    ss.step += 1
    st.rerun()
