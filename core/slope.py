"""
core/slope.py
=============
Editable field slope (%) and slope length (m).

Slope and slope length come from the soil file but can be edited in the app.
They enter the model only through the USLE LS factor, which scales erosion
(sediment, t/ha); runoff and the water balance are unaffected.

Each soil shows its file values until the user edits them. An edit is
remembered for that soil (by file name) in results/slope_edits.json, so it
survives page changes, browser reloads and app restarts, and is shared by
Setup scenarios and Daily diagnostics. "Use file values" forgets the edit.

The stored edits, not Streamlit's widget memory, are the source of truth:
the widgets are re-seeded from them on every run, so nothing depends on how
a given Streamlit version keeps widget state across pages.
"""
import copy
import json
from pathlib import Path

import streamlit as st

_EDITS_FILE = Path(__file__).resolve().parent.parent / "results" / "slope_edits.json"
_EDITS_KEY  = "_slope_edits"    # session copy of the edits {soil file name: [S, L]}


def _edits() -> dict:
    if _EDITS_KEY not in st.session_state:
        try:
            d = json.loads(_EDITS_FILE.read_text())
            d = {k: [float(v[0]), float(v[1])] for k, v in d.items()}
        except Exception:
            d = {}
        st.session_state[_EDITS_KEY] = d
    return st.session_state[_EDITS_KEY]


def _save_edits():
    try:
        _EDITS_FILE.parent.mkdir(exist_ok=True)
        _EDITS_FILE.write_text(json.dumps(_edits(), indent=2))
    except Exception:
        pass   # read-only deploy: edits still kept for this session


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


def current_slope(path) -> tuple[float, float]:
    """(S, L) to use for this soil: the user's edit if any, else the file."""
    f_s, f_l, _ = _file_vals(path)
    e = _edits().get(Path(path).name)
    return (e[0], e[1]) if e else (f_s, f_l)


def is_edited(path) -> bool:
    return Path(path).name in _edits()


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


def slope_inputs(soil_path, key: str) -> tuple[float, float]:
    """
    Draw the slope and slope-length inputs for one soil file and return
    (slope %, slope length m) to use for it.
    """
    f_slope, f_len, rill = _file_vals(soil_path)
    name = Path(soil_path).name
    cur_s, cur_l = current_slope(soil_path)
    wk_s, wk_l = f"{key}_slope", f"{key}_len"

    # Re-seed widgets from the stored values on every run.
    st.session_state[wk_s] = float(cur_s)
    st.session_state[wk_l] = float(cur_l)

    def _changed():
        s_, l_ = st.session_state.get(wk_s), st.session_state.get(wk_l)
        if s_ is None or l_ is None:
            return
        if abs(s_ - f_slope) < 1e-9 and abs(l_ - f_len) < 1e-9:
            _edits().pop(name, None)
        else:
            _edits()[name] = [float(s_), float(l_)]
        _save_edits()

    def _reset():
        _edits().pop(name, None)
        _save_edits()

    st.markdown("**Slope (S) and slope length (L)** "
                "<span style='color:#888;font-size:0.85rem;'>"
                "· affect erosion and sediment</span>", unsafe_allow_html=True)
    c1, c2, c3 = st.columns([1, 1, 1], vertical_alignment="bottom")
    with c1:
        slope = st.number_input(
            "Slope, S (%)", min_value=0.0, max_value=100.0, step=0.5,
            format="%.1f", key=wk_s, on_change=_changed,
            help="Field slope. Enters the USLE LS factor, which scales erosion.",
        )
    with c2:
        length = st.number_input(
            "Slope length, L (m)", min_value=1.0, max_value=2000.0, step=5.0,
            format="%.0f", key=wk_l, on_change=_changed,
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
