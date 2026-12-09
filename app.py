"""
Waterbal2026 — entry point.

Defines the sidebar navigation explicitly (st.navigation), so the entry
script itself no longer appears as an "app" item in the sidebar.
"""
import streamlit as st

st.set_page_config(page_title="Waterbal2026", page_icon="💧", layout="wide")

pg = st.navigation([
    st.Page("pages/1_Setup_scenarios.py",      title="Setup scenarios",       icon="⚙️", default=True),
    st.Page("pages/2_Run_summaries.py",        title="Run summaries",         icon="📋"),
    st.Page("pages/3_Daily_diagnostics.py",    title="Daily diagnostics",     icon="📈"),
    st.Page("pages/4_Climate_summary.py",      title="Climate summary",       icon="📅"),
    st.Page("pages/5_Observed_vs_predicted.py", title="Observed vs predicted", icon="⚖️"),
])
pg.run()
