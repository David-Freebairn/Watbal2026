# Watbal2026 — Water Balance Model Environment

A Python/Streamlit reimplementation of the PERFECT/HowLeaky soil water balance model for dryland cropping research in semi-arid Australia.

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/streamlit-1.46+-red.svg)](https://streamlit.io/)

---

## Overview

Watbal2026 simulates daily soil water balance for dryland cropping systems, enabling comparison of water balance components, runoff, drainage, and crop yield across different soils, vegetation types, and climates.

It is intended as a research and teaching tool — not a replacement for HowLeaky — but aims to reproduce its core water balance physics faithfully enough for practical use.

**Key features:**
- Daily water balance: runoff, soil evaporation, transpiration, drainage
- SILO climate data (Australian Bureau of Meteorology) or local P51 files
- Excel-format soil and vegetation files compatible with HowLeaky's input structure
- Legacy HowLeaky `.soil` (XML) and `.vege` file support
- Annual and daily output summaries with interactive charts
- Multi-scenario comparison (multiple soils × vegetation combinations)
- Erosion (PERFECT soil movement, with editable slope and slope length) and crop yield estimation
- Monthly chart exports (PNG) labelled with climate, soil, vegetation, slope and run time
- SILO station search and browse list limited to stations with ≥50% observed rainfall; reliability map of all stations

---

## What has changed from PERFECT and HowLeaky?

Watbal2026 keeps the daily soil water balance structure of PERFECT and HowLeaky, but simplifies it wherever data does not support a parameter. A change was kept if it removed a parameter without noticeably worsening the fit to measured runoff, soil water, erosion, suspended sediment loss or wheat yield. The model was calibrated against data from fourteen contour-bay catchments — five at Greenmount, five at Greenwood and four at Wallumbilla, though not all fourteen were used in every analysis — comprising 529 daily catchment-events from 188 storm events over 17, 7 and 17 years.

- **Runoff:** a curve number (CN) is entered as a familiar bare-soil value. The moisture adjustment is applied with runoff responsive to profile water content. Total cover reduces CN. An adjustment in CN for zero-till (+5) is described by its own soil file.
- **Soil cracking:** removed as a function as it was not functional in explaining soil water dynamics.
- **Soil evaporation:** stage 1 evaporation (U) is set to zero and stage 2 (Cona) is sufficient. Top layer depth intervals (0–10 and 10–30 cm) match standard soil sampling depths, and differing configurations had minor influence on evaporation.
- **Crop water use:** transpiration is driven by green cover only. The root extraction factor (kl) is removed, and water stress begins once plant-available water falls below 75% of capacity. Yield is derived from transpiration (T) × water use efficiency (WUE) × harvest index (HI).
- **Erosion:** soil movement and sediment loss use an exponential relationship between cover and a soil constant, soil erodibility (K) and a slope–slope length term (LS).
- **Water balance:** closes every day, removing previous errors.

---

## Installation

```bash
git clone https://github.com/David-Freebairn/Watbal2026
cd Watbal2026
pip install -r requirements.txt
streamlit run app.py
```

**Requirements:** Python 3.11+, see `requirements.txt`

---

## Usage

The sidebar has five pages.

### Setup scenarios
1. **Select climate** — either
   - **SILO station**: search by name, browse the station table, or pick from the reliability map (green ≥90% observed, amber 50–89%, red <50%). Stations with <50% observed rainfall are left out of the search results and the table; the table hides once a station is chosen ("Change station" brings it back). Data download automatically and are cached; or
   - **Local P51 file** from the `Climate files/` folder.

   Then set the start and end years.
2. **Select scenarios** — **Single** (one soil × one vegetation) or **Multiple** (any combination).
   - **Slope (S) and slope length (L)** start at the soil file's values and can be edited; the resulting **LS** factor is shown. Edits are remembered per soil (`results/slope_edits.json`) until "Use file values" is pressed. In Multiple mode one S and L can be applied to all soils.
3. **Run** — a monthly water balance chart and annual table. The chart title carries climate, soil, vegetation, slope and LS; the PNG export adds the run date and time. Annual, monthly, summary and daily CSVs can be downloaded. In Multiple mode, a summary table (click a row for its chart) and CSV/Excel downloads; results are also saved to Run summaries.

### Other pages
- **Run summaries** — browse, compare and download saved multi-scenario results
- **Daily diagnostics** — interactive daily traces of a single simulation
- **Climate summary** — monthly climate averages
- **Observed vs predicted** — compare any two variables (O vs P, two model outputs or two observed series) as time series, cumulative totals and a scatter, with n, P:O, r², NSE and RMSE. Observed events default to the contour-bay sites (`data/three_site_events.csv`); predicted values come from the current Daily diagnostics run, saved daily CSVs in `results/`, or an uploaded daily CSV

---

## Input Files

### Soil files

**Excel format** (recommended, `.xlsx`) — place in `Soils/` folder:

| Row | Parameter | Units |
|-----|-----------|-------|
| Soil name | — | — |
| Number of Horizons | count | — |
| Layer Depth (Cumulative) | mm | to bottom of each layer |
| Air dry moisture (AD) | %Vol | |
| Wilting point (WP) | %Vol | lower limit for transpiration |
| Field capacity (FC) | %Vol | drainage upper limit |
| Sat. water content (Sat) | %Vol | |
| Max. drainage from layer | mm/day | hydraulic conductivity |
| Stage 1 evap. (U) | mm | Stage 1 soil evap limit (0 = skip Stage 1) |
| Stage 2 evap. (Cona) | mm/day^0.5 | controls Stage 2 drying rate |
| Runoff Curve Number (CN) | CN units | bare soil |
| CN reduction cover | CN units | reduction at 100% cover |
| Erodibility (K) | metric | USLE K factor |
| Field Slope (S) | % | |
| Slope Length (L) | m | |

**HowLeaky XML format** (`.soil`) — also supported.

### Vegetation files

**Excel format** (recommended, `.xlsx`) — place in `Vegetation descriptions/` folder:

The schedule defines green cover %, residue cover %, and root depth (mm) for up to 14 time points per year. Values are linearly interpolated between points.

| Parameter | Units | Notes |
|-----------|-------|-------|
| Plant day | Julian day | |
| Days to harvest | days | |
| Transpiration efficiency (TUE) | kg/ha/mm | dry matter per mm transpiration |
| Harvest index (HI) | fraction | yield = transpiration × TUE × HI / 1000 |
| PAW no-stress threshold | fraction | transpiration reduces below this PAWC fraction |
| Green cover multiplier | — | scales schedule values for calibration |
| Residue cover multiplier | — | |
| Root depth multiplier | — | |

**HowLeaky `.vege` format** — also supported.

### Climate files

**P51 format** — place in `Climate files/` folder. Standard SILO P51 export format.

**SILO API** — downloads automatically; requires internet connection.

---

## Model Science

### Water Balance

Daily water balance equation:

```
ΔSW = Rain − Runoff − Soil_Evap − Transpiration − Drainage
```

The balance closes every day; the error (reported under the annual table) is effectively zero (< 1e-10 mm).

### Runoff (SCS Curve Number)

Runoff uses the SCS curve number method with antecedent moisture condition (AMC) adjustment:

```
S  = S(CN2) − sumh20 × (S(CN2) − S(CN3))
Ia = 0.2 × S
Q  = (Rain − Ia)² / (Rain − Ia + S)   when Rain > Ia
```

Where `sumh20` is a layer-weighted soil wetness index (0=dry, 1=saturated):

```
sumh20 = Σ wf[i] × max(sw[i]−LL[i], 0) / (SAT[i]−LL[i])
wf[i]  = 1.016 × (exp(−4.16×d_top/d_max) − exp(−4.16×d_bot/d_max))
```

The CN entered is the familiar bare-soil value. Retention moves between the AMC I and AMC III values as the profile wets and dries — uncapped, as in HowLeaky (the default since November 2026). The older capped behaviour, where a dry profile cannot reduce runoff below the CN2 value, is available per soil with `<AMCMode>capped</AMCMode>`.

CN is reduced by total cover (residue + (1 − residue) × green) using the cover reduction parameter from the soil file (14.8 for the site soils). Zero till is described by its own soil file with a higher CN (about +5), not by a tillage routine.

### Soil Evaporation

Ritchie (1972) two-stage model:

- **Stage 1** (energy limited): evaporates at potential rate until `sse1 = U`
- **Stage 2** (diffusion limited): `Es = Cona × sqrt(t) − sse2`

U = 0 (the setting for the site soils) skips Stage 1 and goes directly to the Stage 2 drying curve. Tests on the contour-bay catchments found U = 0, 2.5 and 5 mm indistinguishable once Cona was refitted, so U = 0 removes a parameter at no cost.

Potential soil evaporation: `eos = pan_evap × (1 − total_cover × 0.87)`

### Transpiration

Two-step calculation:

**Step 1 — Profile stress factor:**
```
PAW_ratio = PAW_in_root_zone / max_PAW_in_root_zone
stress    = min(1.0, PAW_ratio / sw_prop_no_stress)
ep_actual = ep_potential × stress
```
This reduces potential transpiration as the whole profile dries below the stress threshold, preventing unrealistic complete depletion before crop maturity.

**Step 2 — Layer distribution** (HowLeaky algorithm):
```
density[i] = 1.0                          for layers ≤ 300mm
           = 1.0 − 0.5 × (depth−300) / (RootDepth−300)   for deeper layers
supply[i]  = min(1.0, MCFC[i] / sw_prop_no_stress)
LayerT[i]  = density[i] × supply[i] × ep_actual
```
Scaled down if total demand exceeds `ep_actual`.

**Potential transpiration:** `ep = pan_evap × green_cover`

Root depth is held at the seasonal maximum while green cover > 1%, preventing premature transpiration cutoff before harvest.

### Drainage

Rate-limited using HowLeaky's swcon approach:
```
swcon = 2 × ksat / (SAT−DUL + ksat)
drain = min(swcon × excess_above_DUL, ksat)
```
Drainage only occurs when a layer exceeds DUL. Water cascades to the next layer. Saturation overflow backs up through layers to the surface.

### Erosion (PERFECT soil movement)

```
conc = 16.52 × exp(−c × cover%)              (exponential option; c = <SedCoverCoef>, 0.057 for site soils)
     or PERFECT piecewise curve in cover%     (when no coefficient is given)
soil movement (t/ha) = conc × K × LS × P × Runoff / 10      (days with runoff > 1 mm)
```

LS is the USLE slope length–gradient factor (McCool et al. 1987, as in PERFECT), from slope (%) and slope length (m), optionally scaled by the rill ratio. Slope and slope length come from the soil file and can be edited in the app; they affect erosion only, not runoff or the water balance.

### Yield

```
dry_matter += TUE × transpiration   (daily)
yield = HI × dry_matter / 1000      (t/ha, at harvest)
```

---

## Calibration Guidance

### CN (Curve Number)
The CN controls runoff generation. CN2 is the soil's bare-soil runoff potential under normal antecedent moisture:
- Black Earth (Vertosol): 78–85
- Red soil (Chromosol): 70–78
- Sandy soil: 60–70

Observed 10-year mean runoff ≈ 8–12% of annual rainfall for dryland cropping in SE Queensland.

### PAW no-stress threshold
Controls how quickly transpiration reduces as the profile dries:
- `0.0` — no reduction; profile completely depleted each season (not realistic)
- `0.2` — stress starts at 20% PAWC (HowLeaky default)
- `0.3–0.5` — water metered more gradually
- `0.75` — used for all the contour-bay catchment runs

### U (Stage 1 evap limit)
- `0 mm` — the Watbal2026 setting for site soils (see above)
- `4–6 mm` — HowLeaky/library soil values, still accepted

### Cona (Stage 2 evap coefficient)
- About `6–8` fitted for the contour-bay catchment soils (HowLeaky library values are often 3.5–4.5)
- Higher values → faster Stage 2 drying

---

## Validation Status

The first port (2025) was checked against HowLeaky V6 outputs and observed runoff/erosion data from the Greenmount trial (1976–1993), Darling Downs, Queensland. The table records that check; the current, recalibrated configuration is described under *Benchmark data* below.

| Component | Watbal2026 | HowLeaky | Observed |
|-----------|-----------|----------|----------|
| Rainfall | 681 mm/yr | 718 mm/yr | 718 mm/yr |
| Runoff (CN80) | ~53 mm/yr | 51 mm/yr | 53 mm/yr |
| Soil evaporation | 374 mm/yr | 397 mm/yr | — |
| Transpiration | 241 mm/yr | 273 mm/yr | — |
| Drainage | 8 mm/yr | 8 mm/yr | — |
| Erosion | ~30 t/ha/yr | 33 t/ha/yr | 34 t/ha/yr |
| Balance error | 0.00 mm/yr | — | — |

*Note: at the time, Watbal2026 needed CN80 to match HowLeaky's CN83 because its AMC adjustment was capped; the uncapped default now follows HowLeaky.*

### Benchmark data: Greenmount, Greenwood and Wallumbilla (December 2026)

The site soil files (`Soils/*_2026*.soil`) and crop files (`Vegetation descriptions/Contour bay catchments 2026/`) are calibrated against the contour bay catchment records published as:

> Freebairn, D.M. and Wockner, G.H. (2026). *Queensland contour bay catchment benchmark data: Greenmount, Greenwood and Wallumbilla* [Data set]. Zenodo. https://doi.org/10.5281/zenodo.24772738 (all versions; version 1.3.1: https://doi.org/10.5281/zenodo.24851074)

Data repository: https://github.com/David-Freebairn/Southern-Queensland-small-catchment-data. Its `calibration/refit_dec2026/` holds the fitted parameters, the statistics and the scripts that run Watbal2026 on the three sites (daily runoff NSE 0.73, monthly 0.80, PAW RMSE 36 mm across the three sites).

---

## Source References

- **Contour bay catchment benchmark data** (Greenmount, Greenwood, Wallumbilla): [doi:10.5281/zenodo.24772738](https://doi.org/10.5281/zenodo.24772738)
- **HowLeaky-Core** (C# source): [github.com/HowLeaky/HowLeaky-Core](https://github.com/HowLeaky/HowLeaky-Core)
- **HowLeaky Manual V5** (2018): algorithm descriptions and equations
- **SILO climate database**: [www.longpaddock.qld.gov.au/silo](https://www.longpaddock.qld.gov.au/silo/)
- **Ritchie (1972)**: Two-stage soil evaporation model
- **USDA SCS (1972)**: Curve Number runoff method
- **CREAMS (1980)**: CN1 polynomial for antecedent moisture adjustment

---

## Project Structure

```
Watbal2026/
├── app.py                     ← Entry point: page navigation, favicon and sidebar logo
├── pages/
│   ├── 1_Setup_scenarios.py   ← Climate, scenarios, slope, run and results
│   ├── 2_Run_summaries.py     ← Browse and compare saved results
│   ├── 3_Daily_diagnostics.py ← Interactive daily traces
│   ├── 4_Climate_summary.py   ← Monthly climate averages
│   └── 5_Observed_vs_predicted.py ← O vs P time series, cumulative, scatter, stats
├── core/
│   ├── waterbalance.py        ← Daily water balance engine
│   ├── run_simulation.py      ← Simulation runner and statistics
│   ├── slope.py               ← Editable slope / slope length and LS
│   ├── styles.py              ← Shared page styling and station state
│   ├── soil_xml.py            ← HowLeaky .soil XML reader
│   ├── soil_excel.py          ← Excel soil file reader
│   ├── vege.py                ← HowLeaky .vege file reader
│   ├── cover_excel.py         ← Excel vegetation cover reader
│   ├── read_p51.py            ← P51 climate file reader
│   ├── silo.py                ← SILO API client and cache
│   ├── reliability.py         ← SILO station reliability lookup
│   ├── input_summaries.py     ← Soil/vege summary charts
│   └── compare.py             ← Pairing and statistics for Observed vs predicted
├── assets/
│   ├── watbal_icon.png        ← App icon (favicon, sidebar)
│   └── watbal_header.png      ← Header illustration
├── data/
│   ├── silo_reliability.csv   ← Station reliability data
│   └── three_site_events.csv  ← Observed events, Greenmount/Greenwood/Wallumbilla
├── check_soils.py             ← Flags site soils that depart from the standard configuration
├── Climate files/             ← Local P51 climate files
├── Soils/                     ← Soil description files
├── Vegetation descriptions/   ← Vegetation cover files
└── results/                   ← Saved simulation outputs and app state (not for GitHub)
```

---

## Known Differences from HowLeaky

1. **CN value** — entered as a familiar bare-soil value; with the uncapped AMC default, runoff follows HowLeaky's moisture response. Zero till uses its own soil file with a higher CN.
2. **Transpiration** — driven by green cover only; no root extraction factor (kl). The `PAW no-stress threshold` (0.75 in the catchment runs) controls late-season drawdown.
3. **Soil cracking** — removed (Oct 2026). Tested on the ten contour bay catchments (Nov 2026): after refitting, runoff NSE +0.01 and soil water RMSE +0.8 mm, for one more parameter. The `<SoilCrack>` and `<MaxInfiltIntoCracks>` elements are no longer in the soil files and are ignored if present.
4. **Irrigation** — not implemented.
5. **Tillage** — no tillage routine; describe zero till with its own soil file (CN about +5).
6. **Stage 1 evaporation** — U = 0 for the site soils.

---

## Licence

Open source — see LICENSE file.

## Author

David Freebairn — Agricultural scientist, Queensland, Australia.

Developed with assistance from Claude (Anthropic).
