"""
soil_to_xlsx.py — convert .soil / .xml soil files, and re-lay existing Excel soils, into the
standard Watbal2026 Excel soil format, and list them side by side.

Usage
    python soil_to_xlsx.py FILE_OR_FOLDER [MORE ...] [-o OUTPUT_FOLDER]

    python soil_to_xlsx.py "Deep_heavy_clay_PAWC_335.soil"
    python soil_to_xlsx.py old_soils/ -o converted/

For every .soil, .xml or Excel soil (.xlsx) file it writes:
  - <name>.xlsx in the layout of Soils/Watbal2026_soil_template.xlsx, with
      row 2   PAWC total (mm), calculated from FC - WP and the layer depths,
              beside the total stated in the source file and the profile depth;
      row 11  PAWC per layer as formulas, so it updates when you edit FC, WP or depths.
    Values are copied as they are. Optional settings the file does not set are left
    blank, so Watbal2026 applies the same defaults it would to the source file
    (AMC mode is written as howleaky, the model default).
And, once per run:
  - soil_summary.xlsx: one row per file with depth, layers, PAWC (calculated and
    stated), CN, Cona, U, K, slope, length, rill ratio and the four water limits,
    plus a column naming any other file with an identical profile or identical
    parameters, to make copy-and-paste duplicates easy to spot.

Needs openpyxl (pip install openpyxl).
"""
import argparse
import math
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import openpyxl
from openpyxl.styles import Font, PatternFill

HERE = Path(__file__).resolve().parent
# Template: beside this script (stand-alone kit) or in Soils/ (inside the Watbal2026 folder)
TEMPLATE = next((t for t in (HERE / "Watbal2026_soil_template.xlsx", HERE / "Soils" / "Watbal2026_soil_template.xlsx")
                 if t.exists()), HERE / "Watbal2026_soil_template.xlsx")

LAYER_ROWS = {"LayerDepth": 4, "InSituAirDryMoist": 5, "WiltingPoint": 6, "FieldCapacity": 7,
              "SatWaterCont": 8, "MaxDailyDrainRate": 9, "BulkDensity": 10}
SCALAR_ROWS = {"Stage1SoilEvap_U": 12, "Stage2SoilEvap_Cona": 13, "RunoffCurveNumber": 14,
               "RedInCNAtFullCover": 15, "USLE_K": 16, "FieldSlope": 17, "SlopeLength": 18,
               "USLE_P": 19, "MaxRedInCNDueToTill": 20, "RainToRemoveRough": 21,
               "SedDelivRatio": 22, "RillRatio": 23}
OPTIONAL_ROWS = {"AMCMode": 25, "SedCoverCoef": 26, "SedimentWinterFraction": 27,
                 "CoverWinterFraction": 28, "StormPeakDOY": 29, "CNReferenceWetness": 30,
                 "SuspSedConc_A": 31}
COLS = "BCDEFG"   # up to six layers


def _num(x):
    f = float(x)
    return int(f) if f.is_integer() else f


def read_source(path: Path) -> dict:
    """Read a .soil/.xml file into plain values (no model defaults applied)."""
    st = ET.parse(path).getroot().find("SoilType")
    if st is None:
        raise ValueError("no <SoilType> element")
    n = int(float(st.find("HorizonCount").text))
    if n > 6:
        raise ValueError(f"{n} layers; the Excel template holds at most 6")
    layers = {}
    for tag in list(LAYER_ROWS) + ["PAWC"]:
        el = st.find(tag)
        layers[tag] = [(_num(el.get(f"value{i + 1}")) if el is not None and el.get(f"value{i + 1}") is not None else None)
                       for i in range(n)]
    scal = {}
    for tag in list(SCALAR_ROWS) + list(OPTIONAL_ROWS):
        el = st.find(tag)
        if el is not None and el.text and el.text.strip():
            t = el.text.strip()
            try:
                scal[tag] = _num(t)
            except ValueError:
                scal[tag] = t
    return _finish(path, st.get("text") or path.stem, st.get("Description") or "",
                   (st.get("Comments") or "").replace("\r", ""), n, layers, scal)


XLSX_LABELS = [  # (tag, test on the lower-case label in column A); first matching row wins
    ("HorizonCount", lambda t: "number" in t and "horizon" in t),
    ("LayerDepth", lambda t: "layer" in t and "depth" in t),
    ("InSituAirDryMoist", lambda t: "air" in t and "dry" in t),
    ("WiltingPoint", lambda t: "wilting" in t),
    ("FieldCapacity", lambda t: "field" in t and "capacity" in t),
    ("SatWaterCont", lambda t: t.startswith("sat")),
    ("MaxDailyDrainRate", lambda t: "drain" in t and "deliv" not in t),
    ("BulkDensity", lambda t: "bulk" in t),
    ("PAWC", lambda t: t.startswith("pawc") and "total" not in t),
    ("Stage1SoilEvap_U", lambda t: "stage 1" in t),
    ("Stage2SoilEvap_Cona", lambda t: "stage 2" in t or "cona" in t),
    ("RunoffCurveNumber", lambda t: "curve number" in t),
    ("RedInCNAtFullCover", lambda t: "cn reduction" in t and "till" not in t),
    ("USLE_K", lambda t: "erodib" in t),
    ("FieldSlope", lambda t: "slope" in t and "length" not in t),
    ("SlopeLength", lambda t: "slope" in t and "length" in t),
    ("USLE_P", lambda t: "practice" in t or t.startswith("p factor")),
    ("MaxRedInCNDueToTill", lambda t: "cn" in t and "till" in t),
    ("RainToRemoveRough", lambda t: "rough" in t),
    ("SedDelivRatio", lambda t: "deliv" in t),
    ("RillRatio", lambda t: "rill" in t),
    ("AMCMode", lambda t: "amc" in t),
    ("SedCoverCoef", lambda t: "sediment" in t and "cover" in t and "coef" in t),
    ("SedimentWinterFraction", lambda t: "sediment" in t and "winter" in t),
    ("CoverWinterFraction", lambda t: "cover" in t and "winter" in t and "sediment" not in t),
    ("StormPeakDOY", lambda t: "storm" in t),
    ("CNReferenceWetness", lambda t: "reference" in t and "wet" in t),
    ("SuspSedConc_A", lambda t: "suspended" in t),
]


def read_source_xlsx(path: Path) -> dict:
    """Read an Excel soil (Watbal2026 template layout, any version) into plain values."""
    wb = openpyxl.load_workbook(path, data_only=True)
    ws = wb.active
    for w in wb.worksheets:
        if "soil" in w.title.lower() or "descr" in w.title.lower():
            ws = w
            break
    rows, name, comments, description = {}, None, "", ""
    for r in range(1, ws.max_row + 1):
        a = ws.cell(r, 1).value
        if a is None:
            continue
        t = str(a).strip().lower()
        if name is None and ("soil name" in t or t == "name"):
            v = ws.cell(r, 2).value
            name = v.strip() if isinstance(v, str) and v.strip() else None
            d = ws.cell(r, 8).value
            description = d.strip() if isinstance(d, str) else ""
            continue
        if t == "notes":
            v = ws.cell(r, 8).value or ws.cell(r, 2).value
            comments = str(v) if v else ""
            continue
        for tag, test in XLSX_LABELS:
            if tag not in rows and test(t):
                rows[tag] = r
                break
    if "HorizonCount" not in rows or "LayerDepth" not in rows:
        raise ValueError("not an Excel soil file (no 'Number of Horizons' / 'Layer Depth' rows)")
    n = int(float(ws.cell(rows["HorizonCount"], 2).value))
    if n > 6:
        raise ValueError(f"{n} layers; the Excel template holds at most 6")

    def row_vals(tag):
        if tag not in rows:
            return [None] * n
        vals = [ws.cell(rows[tag], c).value for c in range(2, 8)]
        out = [_num(v) if isinstance(v, (int, float)) else None for v in vals][:n]
        return out + [None] * (n - len(out))

    layers = {tag: row_vals(tag) for tag in list(LAYER_ROWS) + ["PAWC"]}
    for tag in ("LayerDepth", "WiltingPoint", "FieldCapacity", "SatWaterCont"):
        if any(v is None for v in layers[tag]):
            raise ValueError(f"missing values in the {tag} row")
    scal = {}
    for tag in list(SCALAR_ROWS) + list(OPTIONAL_ROWS):
        if tag in rows:
            v = ws.cell(rows[tag], 2).value
            if isinstance(v, (int, float)):
                scal[tag] = _num(v)
            elif isinstance(v, str) and v.strip():
                scal[tag] = v.strip()
    return _finish(path, name or path.stem, description, comments, n, layers, scal)


def _finish(path, name, description, comments, n, layers, scal):
    depth = layers["LayerDepth"]
    thick = [depth[0]] + [depth[i] - depth[i - 1] for i in range(1, n)]
    pawc = [(fc - wp) * t / 100.0 for fc, wp, t in zip(layers["FieldCapacity"], layers["WiltingPoint"], thick)]
    stated = layers["PAWC"]
    return dict(path=path, name=name, description=description, comments=comments, n=n, layers=layers,
                scalars=scal, pawc_layers=pawc, pawc_total=sum(pawc),
                pawc_stated=(sum(v for v in stated if v is not None) if any(v is not None for v in stated) else None),
                depth=depth[-1])


def read_any(path: Path) -> dict:
    return read_source_xlsx(path) if path.suffix.lower() == ".xlsx" else read_source(path)


def write_xlsx(s: dict, out: Path) -> None:
    wb = openpyxl.load_workbook(TEMPLATE)
    ws = wb.active
    n = s["n"]
    note_style = ws["H4"]._style

    ws["B1"] = s["name"]
    ws["C1"] = None
    ws["H1"] = s["description"]

    # Row 2: the check line
    ws["A2"] = "PAWC total (mm), calculated"
    ws["A2"].font = Font(bold=True)
    parts = [f"(B7-B6)*B4/100"] + [f"({c}7-{c}6)*({c}4-{p}4)/100" for p, c in zip(COLS, COLS[1:n])]
    ws["B2"] = "=" + "+".join(parts)
    ws["B2"].font = Font(bold=True)
    ws["B2"].fill = PatternFill("solid", fgColor="FFF2CC")
    ws["B2"].number_format = "0"
    stated = s["pawc_stated"]
    ws["C2"] = "file states" if stated is not None else None
    ws["D2"] = stated
    ws["E2"] = "depth (mm)"
    ws["F2"] = s["depth"]
    ws["H2"] = (f"Calculated from FC - WP and layer thickness ({s['pawc_total']:.1f} mm when converted)."
                + (f" The source file states {stated:g} mm." if stated is not None else ""))
    ws["H2"]._style = note_style

    ws["B3"] = n
    for tag, r in LAYER_ROWS.items():
        for i in range(6):
            ws.cell(r, 2 + i).value = s["layers"][tag][i] if i < n else None
    # Row 11: PAWC per layer as formulas
    for i in range(6):
        c = COLS[i]
        if i < n:
            thick = f"{c}4" if i == 0 else f"({c}4-{COLS[i - 1]}4)"
            ws[f"{c}11"] = f"=({c}7-{c}6)*{thick}/100"
            ws[f"{c}11"].number_format = "0.0"
        else:
            ws[f"{c}11"] = None
    ws["H11"] = "mm, calculated from FC - WP and layer thickness"

    for tag, r in SCALAR_ROWS.items():
        ws.cell(r, 2).value = s["scalars"].get(tag)
    for tag, r in OPTIONAL_ROWS.items():
        v = s["scalars"].get(tag)
        if tag == "AMCMode" and v is None:
            v = "howleaky"
        if r >= 30 and ws.cell(r, 1).value is None:   # older templates lack these rows
            ws.cell(r, 1).value = {"CNReferenceWetness": "CN reference wetness",
                                   "SuspSedConc_A": "Suspended sediment concentration A"}[tag]
            ws.cell(r, 1)._style = ws["A29"]._style
        ws.cell(r, 2).value = v
    if "SedCoverCoef" not in s["scalars"]:
        ws["H26"] = "Blank = PERFECT soil movement curve (as in the source file)"
    if "SuspSedConc_A" not in s["scalars"]:
        ws["H31"] = "g/L, bare soil. Blank = no suspended sediment (as in the source file)"

    ws["A33"] = "Notes"
    ws["A33"]._style = ws["A29"]._style
    prev = s["comments"]
    tag = f"Converted from {s['path'].name}."
    ws["H33"] = prev if prev.startswith("Converted from") else (tag + " " + prev).strip()
    ws["H33"]._style = ws["H29"]._style

    # Chart helper block (M20:Q25) and axes
    for i in range(6):
        r, c = 20 + i, COLS[i]
        if i < n:
            ws[f"M{r}"] = f"={c}4*-1"
            for cc, rr in zip("NOPQ", (5, 6, 7, 8)):
                ws[f"{cc}{r}"] = f"={c}{rr}"
        else:
            for cc in "MNOPQ":
                ws[f"{cc}{r}"] = None
    if ws._charts:
        ch = ws._charts[0]
        sat = max(v for v in s["layers"]["SatWaterCont"] if v is not None)
        ch.x_axis.scaling.min = 0
        ch.x_axis.scaling.max = min(80, 10 * math.ceil((sat + 5) / 10))
        ch.y_axis.scaling.min = -300 * math.ceil((s["depth"] + 150) / 300)
        try:
            ch.title.tx.strRef.strCache.pt[0].v = s["name"]
        except Exception:
            pass
    wb.save(out)


def write_summary(soils: list, out: Path) -> None:
    def key_profile(s):
        L = s["layers"]
        return tuple(tuple(L[t]) for t in ("LayerDepth", "InSituAirDryMoist", "WiltingPoint", "FieldCapacity", "SatWaterCont"))

    def key_params(s):
        return tuple(s["scalars"].get(t) for t in SCALAR_ROWS)

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Soils"
    head = ["File", "Soil name", "Layers", "Depth (mm)", "PAWC calculated (mm)", "PAWC stated (mm)",
            "CN", "Cona", "U", "CN reduction", "K", "Slope (%)", "Slope length (m)", "Rill ratio",
            "Depths (mm)", "Air dry (%)", "WP (%)", "FC (%)", "SAT (%)",
            "Same profile as", "Same parameters as"]
    ws.append(head)
    for c in ws[1]:
        c.font = Font(bold=True)
        c.fill = PatternFill("solid", fgColor="F3F3F3")
    flag = PatternFill("solid", fgColor="FCE4D6")
    for s in soils:
        sc, L = s["scalars"], s["layers"]
        same_prof = [o["path"].name for o in soils if o is not s and key_profile(o) == key_profile(s)]
        same_par = [o["path"].name for o in soils if o is not s and key_params(o) == key_params(s)]
        fmt = lambda v: ", ".join(f"{x:g}" for x in v if x is not None)
        ws.append([s["path"].name, s["name"], s["n"], s["depth"], round(s["pawc_total"], 1), s["pawc_stated"],
                   sc.get("RunoffCurveNumber"), sc.get("Stage2SoilEvap_Cona"), sc.get("Stage1SoilEvap_U"),
                   sc.get("RedInCNAtFullCover"), sc.get("USLE_K"), sc.get("FieldSlope"), sc.get("SlopeLength"),
                   sc.get("RillRatio"), fmt(L["LayerDepth"]), fmt(L["InSituAirDryMoist"]), fmt(L["WiltingPoint"]),
                   fmt(L["FieldCapacity"]), fmt(L["SatWaterCont"]), "; ".join(same_prof), "; ".join(same_par)])
        r = ws.max_row
        if same_prof:
            ws.cell(r, 20).fill = flag
        if same_par:
            ws.cell(r, 21).fill = flag
        if s["pawc_stated"] is not None and abs(s["pawc_stated"] - s["pawc_total"]) > 1:
            ws.cell(r, 6).fill = flag
    for col, w in zip("ABCDEFGHIJKLMNOPQRSTU", (34, 30, 7, 10, 12, 12, 6, 6, 5, 10, 6, 8, 10, 8, 22, 16, 16, 16, 16, 30, 30)):
        ws.column_dimensions[col].width = w
    ws.freeze_panes = "C2"
    wb.save(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Convert .soil/.xml soil files to Watbal2026 Excel soils and summarise them.")
    ap.add_argument("inputs", nargs="+", help=".soil, .xml or .xlsx soil files, or folders holding them")
    ap.add_argument("-o", "--out", help="output folder (default: next to each input file)")
    a = ap.parse_args(argv)
    if not TEMPLATE.exists():
        sys.exit(f"Template not found: {TEMPLATE}")
    files = []
    for x in a.inputs:
        p = Path(x)
        files += sorted([*p.glob("*.soil"), *p.glob("*.xml"), *p.glob("*.xlsx")]) if p.is_dir() else [p]
    files = [f for f in files if not f.name.startswith("~$") and f.name not in ("soil_summary.xlsx", TEMPLATE.name)]
    if not files:
        sys.exit("No .soil, .xml or .xlsx files found.")
    soils, written = [], set()
    for f in files:
        try:
            s = read_any(f)
        except Exception as e:
            print(f"SKIP {f.name}: {e}")
            continue
        out_dir = Path(a.out) if a.out else f.parent
        out_dir.mkdir(parents=True, exist_ok=True)
        target = out_dir / (f.stem + ".xlsx")
        if target.resolve() == f.resolve():
            target = out_dir / (f.stem + " (reformatted).xlsx")
        if target in written:
            target = out_dir / f"{f.stem} (from {f.suffix.lstrip('.')}).xlsx"
        written.add(target)
        write_xlsx(s, target)
        stated = f"  (file states {s['pawc_stated']:g})" if s["pawc_stated"] is not None else ""
        print(f"{f.name:45s} -> {target.name}   PAWC {s['pawc_total']:6.1f} mm{stated}   depth {s['depth']:g} mm")
        soils.append(s)
    if soils:
        out_dir = Path(a.out) if a.out else soils[0]["path"].parent
        write_summary(soils, out_dir / "soil_summary.xlsx")
        print(f"Summary: {out_dir / 'soil_summary.xlsx'}")


if __name__ == "__main__":
    main()
