"""Entry point: `streamlit run app/Home.py`. Sets up the page, sidebar and navigation."""
from pathlib import Path
import streamlit as st
from theme import CSS
from common import years, is_simulated
from assistant_ui import assistant_button

st.set_page_config(page_title="TS Edu-Analytics", page_icon=str(Path(__file__).parent / "assets" / "favicon.png"), layout="wide")
st.markdown(CSS, unsafe_allow_html=True)
st.logo(str(Path(__file__).parent / "assets" / "logo.svg"), size="large")

nav = st.navigation([
    st.Page("views/overview.py", title="Overview", icon=":material/dashboard:", default=True),
    st.Page("views/findings.py", title="Key findings", icon=":material/lightbulb:"),
    st.Page("views/trends.py", title="Trends", icon=":material/show_chart:"),
    st.Page("views/districts.py", title="District reports", icon=":material/map:"),
    st.Page("views/school_search.py", title="School search", icon=":material/search:"),
    st.Page("views/risk.py", title="At-risk schools", icon=":material/warning:"),
    st.Page("views/verification.py", title="Data verification", icon=":material/fact_check:"),
])
with st.sidebar:
    ys = years()
    st.selectbox("Data year", ys, index=0, key="year",          # starts on the real 2017-18 data
                 format_func=lambda y: f"{y}  ·  simulated" if is_simulated(y) else f"{y}  ·  real data")
    st.markdown("<div class='sidefoot'><b>About the data</b>2017-18 is real DISE data for 42,834 schools (OpenCity.in, public domain), "
                "shown under today's 33 districts. School-level data after that is not public, so later years are simulated from it "
                "to show how yearly updates work.</div>", unsafe_allow_html=True)
assistant_button()
nav.run()
