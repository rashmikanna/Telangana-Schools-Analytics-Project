"""The 'Ask the data' chat assistant: a floating button on every page that opens a chat pop-up.

The logic (question -> checked pandas query -> plain answer) lives in src/assistant/ask.py.
"""
from __future__ import annotations
import os
import pandas as pd
import streamlit as st
from common import load, load_panel, selected_year, years
from theme import hbar, chart, icon, CATEGORICAL
from src.assistant.ask import ask, gemini, tables_for, Answer

EXAMPLES = [
    "Which 5 districts have the most single-teacher government schools?",
    "How many government schools in Adilabad have girls but no working girls' washroom?",
    "Which mandals in Kumuram Bheem Asifabad have the most high-risk schools?",
    "Compare the pupil-teacher ratio in rural and urban schools.",
    "How many students study in schools without electricity?",
    "Which districts cut single-teacher schools the most since 2017-18?",
]


def _secret(name: str, default: str = "") -> str:
    try:
        v = st.secrets.get(name, "")
    except Exception:                       # no secrets file
        v = ""
    return v or os.environ.get(name, default)


def _answer(question: str, year: str, model: str) -> Answer:
    """Answers are remembered for the session so a repeated question costs nothing; failed ones are not, so asking again retries."""
    memo = st.session_state.setdefault("answers", {})
    if (question, year) in memo:
        return memo[(question, year)]
    f, d, _ = load(year)
    a = ask(question, tables_for(f, d, load_panel()), gemini(_secret("GEMINI_API_KEY"), model), year, years())
    if not a.error:
        memo[(question, year)] = a
    return a


def _tidy(r):
    """Readable column names: 'girls_affected' -> 'Girls affected'."""
    nice = lambda c: str(c).replace("_", " ").strip().capitalize() if isinstance(c, str) else c
    if isinstance(r, pd.DataFrame):
        r = r.rename(columns=nice)
        r.index.name = nice(r.index.name) if r.index.name else r.index.name
    elif isinstance(r, pd.Series):
        r = r.rename(nice(r.name) if r.name else r.name)
        r.index.name = nice(r.index.name) if r.index.name else r.index.name
    return r


def _show(a: Answer, year: str):
    st.markdown(a.text)
    r = _tidy(a.result)
    s = None
    if isinstance(r, pd.Series) and pd.api.types.is_numeric_dtype(r):
        s = r
    elif isinstance(r, pd.DataFrame) and not r.empty:
        nums = r.select_dtypes("number").columns
        if len(nums) == 1:
            s = r.set_index(r.columns[0])[nums[0]] if r.columns[0] not in nums else r[nums[0]]
    if s is not None and 1 < len(s) <= 20:
        s = s.astype(float)
        chart(hbar(s.sort_values(ascending=False), str(s.name or "Value"), CATEGORICAL[0],
                   ",.0f" if (s.dropna() % 1 == 0).all() else ".1f", height=30 * len(s) + 30))
    elif isinstance(r, (pd.DataFrame, pd.Series)) and len(r):
        st.dataframe(r.head(40), width="stretch")
    with st.expander("How this was worked out"):
        if a.explanation:
            st.markdown(a.explanation)
        if a.code:
            st.code(a.code, language="python", wrap_lines=True)
        if a.error:
            st.caption(f"Problem: {a.error}")
        st.caption(f"Data year: {year}" + (" (simulated)" if year != years()[0] else ""))


@st.dialog("Ask AI", width="large", icon=":material/forum:")
def _chat():
    year = selected_year()
    if not _secret("GEMINI_API_KEY"):
        st.markdown("""<div class='explain'>The assistant uses Google's Gemini model and needs a free API key:
<ol style='margin:8px 0 4px 18px'><li>Get a key at <b>aistudio.google.com/apikey</b>.</li>
<li>Create <code>.streamlit/secrets.toml</code> with the line <code>GEMINI_API_KEY = "your-key"</code>.</li>
<li>Restart the app.</li></ol>The key is never pushed to GitHub (<code>secrets.toml</code> is in <code>.gitignore</code>).</div>""",
                    unsafe_allow_html=True)
        return
    sim = " (simulated)" if year != years()[0] else ""
    st.markdown(f"""<div class='askhero'><div class='ico'>{icon('chat', '#ffffff', 24)}</div><div><b>Ask a question in plain English</b>
<span>I look it up in the {year}{sim} school records with a real query, then explain the answer. Open
<i>How this was worked out</i> under any answer to see the exact calculation.</span></div></div>""", unsafe_allow_html=True)
    chat = st.session_state.setdefault("chat", [])
    for q, a in chat:
        with st.chat_message("user", avatar=":material/person:"):
            st.markdown(q)
        with st.chat_message("assistant", avatar=":material/forum:"):
            _show(a, year)
    pick = None
    if not chat:
        st.markdown("<div class='asklabel'>Try one of these</div>", unsafe_allow_html=True)
        cols = st.columns(2)
        for i, ex in enumerate(EXAMPLES):
            if cols[i % 2].button(ex, key=f"ex_{i}", width="stretch"):
                pick = ex
    with st.form("ask_form", clear_on_submit=True, border=False):
        c = st.columns([6, 1.2])
        q = c[0].text_input("Your question", placeholder="Type a question, e.g. Which districts have the most schools without a library?",
                            label_visibility="collapsed")
        sent = c[1].form_submit_button("Ask", type="primary", icon=":material/send:", width="stretch")
    question = (q.strip() if sent and q.strip() else None) or pick
    if question and (not chat or chat[-1][0] != question or chat[-1][1].error):
        with st.spinner("Looking it up in the school records…"):
            a = _answer(question, year, _secret("GEMINI_MODEL", "gemini-3.6-flash"))
        chat.append((question, a))
        st.rerun(scope="fragment")
    if chat and st.button("Start a new chat", icon=":material/refresh:", type="tertiary"):
        st.session_state.chat = []
        st.rerun(scope="fragment")


def assistant_button():
    """Floating 'Ask AI' button, bottom-right on every page."""
    with st.container(key="askfab"):
        if st.button("Ask AI", icon=":material/forum:", type="primary", help="Ask a question in plain English"):
            _chat()
