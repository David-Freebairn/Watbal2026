"""
core/slope.py
=============
Editable field slope (%) and slope length (m).

Slope and slope length come from the soil file but can be edited in the app.
They enter the model only through the USLE LS factor, which scales erosion
(sediment, t/ha); runoff and the water balance are unaffected.

The edit boxes follow the selected soil file until the user changes them:
picking a different soil reloads that file's values. The edited values are
shared between Setup scenarios and Daily diagnostics.
"""
import copy
from pathlib import Path

import streamlit as st

_VAL_KEY = "_slope_pct_val"     # stored values (survive page changes)
_LEN_KEY = "_slope_len_val"
_SRC_KEY = "_slope_src"         # soil file the stored values came from


def _load_profile(path: Path):
    ext = path.suffix.lower()
    if ext in (".soil", ".xml"):
        from core.soil_xml import read_soil_xml
        return read_soil_xml(path)
    if ext in (".xlsx", ".xls"):
        from core.soil_excel import read_soil_excel
        return read_soil_excel(path)
    from core.soil import read_prm
    return read_prm(path)


@st.cache_data(show_spinner=False)
def _file_slope_cached(path_str: str, mtime: float):
    p = _load_profile(Path(path_str))
    return (float(p.slope_pct), float(p.slope_length),
            float(getattr(p, "rill_ratio", 1.0) or 1.0))


def _file_vals(path):
    path = Path(path)
    try:
        return _file_slope_cached(str(path), path.stat().st_mtime)
    except Exception:
        return 3.0, 100.0, 1.0


def file_slope(path) -> tuple[float, float]:
    """(slope %, slope length m) as written in the soil file."""
    return _file_vals(path)[:2]


def ls_factor(slope_pct, slope_len, rill_ratio=1.0) -> float:
    """USLE LS factor exactly as the model computes it."""
    from core.waterbalance import calc_ls_factor
    return float(calc_ls_factor(slope_pct, slope_len, rill_ratio))


def profile_ls(profile) -> float:
    return ls_factor(profile.slope_pct, profile.slope_length,
                     getattr(profile, "rill_ratio", 1.0) or 1.0)


def apply_slope(profile, slope_pct: float, slope_len: float):
    """Return a copy of profile with slope and slope length replaced."""
    p = copy.copy(profile)
    p.slope_pct = float(slope_pct)
    p.slope_length = float(slope_len)
    return p


def slope_inputs(soil_path, key: str, follow: bool = True) -> tuple[float, float]:
    """
    Draw the slope and slope-length inputs for one soil file and return
    (slope %, slope length m).

    follow=True: values reload from the file whenever soil_path changes
    (follow-until-customised; a new soil is a new paddock).
    """
    f_slope, f_len, rill = _file_vals(soil_path)
    src = str(soil_path)
    wk_s, wk_l = f"{key}_slope", f"{key}_len"

    if follow and st.session_state.get(_SRC_KEY) != src:
        st.session_state[_VAL_KEY] = f_slope
        st.session_state[_LEN_KEY] = f_len
        st.session_state[_SRC_KEY] = src
        st.session_state.pop(wk_s, None)
        st.session_state.pop(wk_l, None)

    # Seed the widgets from the stored values (widget state is dropped
    # when the user visits another page).
    if wk_s not in st.session_state:
        st.session_state[wk_s] = float(st.session_state.get(_VAL_KEY, f_slope))
    if wk_l not in st.session_state:
        st.session_state[wk_l] = float(st.session_state.get(_LEN_KEY, f_len))

    def _reset():
        st.session_state[wk_s] = f_slope
        st.session_state[wk_l] = f_len

    st.markdown("**Slope (S) and slope length (L)** "
                "<span style='color:#888;font-size:0.85rem;'>"
                "· affect erosion and sediment</span>", unsafe_allow_html=True)
    c1, c2, c3 = st.columns([1, 1, 1], vertical_alignment="bottom")
    with c1:
        slope = st.number_input(
            "Slope, S (%)", min_value=0.0, max_value=100.0, step=0.5,
            format="%.1f", key=wk_s,
            help="Field slope. Enters the USLE LS factor, which scales erosion.",
        )
    with c2:
        length = st.number_input(
            "Slope length, L (m)", min_value=1.0, max_value=2000.0, step=5.0,
            format="%.0f", key=wk_l,
            help="Slope length. Enters the USLE LS factor, which scales erosion.",
        )
    edited = abs(slope - f_slope) > 1e-9 or abs(length - f_len) > 1e-9
    ls = ls_factor(slope, length, rill)
    with c3:
        rill_txt = f" × rill ratio {rill:g}" if abs(rill - 1.0) > 1e-9 else ""
        tip = ("USLE slope length-gradient factor (McCool et al. 1987, as in "
               f"PERFECT){rill_txt}. Erosion scales in proportion to LS.")
        st.markdown(
            f"<div title='{tip}' style='border:1px solid rgba(49,51,63,0.2);"
            "border-radius:0.5rem;height:2.5rem;display:flex;align-items:center;"
            "justify-content:center;font-size:1.05rem;cursor:help;'>"
            f"<b>LS&nbsp;=&nbsp;{ls:.2f}</b></div>",
            unsafe_allow_html=True,
        )

    st.session_state[_VAL_KEY] = slope
    st.session_state[_LEN_KEY] = length
    if edited:
        f_ls = ls_factor(f_slope, f_len, rill)
        n1, n2 = st.columns([4, 1], vertical_alignment="center")
        with n1:
            st.caption(f"✏️ Edited — soil file has {f_slope:g}% × {f_len:g} m "
                       f"(LS = {f_ls:.2f}).")
        with n2:
            st.button("↺ Use file values", key=f"{key}_reset", on_click=_reset,
                      type="tertiary", width="stretch")
    return float(slope), float(length)
