"""Shared styles and session helpers."""
import streamlit as st


def apply_styles():
    # One heading scale for every page: page title (h1) > section (h2/h3).
    st.markdown("""
    <style>
    .block-container { padding-top: 1rem; }
    h1 { font-size: 1.6rem !important; }
    h2 { font-size: 1.25rem !important; }
    h3 { font-size: 1.1rem !important; }
    h1, h2, h3 { white-space: nowrap !important; overflow: visible !important; }
    .stAlert { font-size: 0.9rem; }
    </style>
    """, unsafe_allow_html=True)


def load_station():
    """Return the currently selected station dict from session state, or None."""
    return st.session_state.get("we_station")


def set_station(info: dict):
    st.session_state["we_station"] = info
