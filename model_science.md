# Watbal2026 science summary (Dec 2026)

Dec 8, 2026 · @David

## Overview

Watbal2026 is a Python reimplementation of the PERFECT/HowLeaky daily soil water balance model. The science was substantially revised during 2026 through calibration against three long-term Queensland dryland cropping catchments: Greenmount (black earth, 1976–89), Greenwood/Acland (grey clay, 1977–84), and Wallumbilla (brown sodosol, 1979–96). Ten treatment catchments, 75 treatment-years.

This document summarises the model science as of December 2026 — what changed from the original PERFECT/HowLeaky port and why, with the supporting evidence.

## Runoff

**Antecedent moisture condition (AMC) — uncapped HowLeaky form (default)** The original port used PERFECT’s capped AMC, in which the CN retention S is bounded at the CN2 value, so the CN barely varies with wetness. This was replaced with the continuous HowLeaky form: `S = Smax(CN1) × (1 − sumh2o)`, where sumh2o is the depth-weighted relative wetness of all layers excluding the bottom. Calibration at all three sites showed the uncapped form fits observed runoff clearly better (pooled 3-day NSE 0.67 → 0.75). This is now the default for all soils.

**CN entered as bare-soil value at average wetness**\
The CN entered in the soil file is now the bare-soil CN at average profile wetness (\~0.25), converted internally to CN1 for use in the HowLeaky AMC equation. Site values range 76–83 (tilled). Previously CN2 was used directly.

**CN reduction with cover**\
A linear reduction of `cn_red` units from bare CN2 to full cover, shared across all three sites at 14.8 units. This was 15/15/10 in the original files.

**Zero-till soils**\
Zero-till surfaces run off more than cover alone suggests (less roughness, reduced macroporosity compared with freshly tilled soil). This is handled by a separate soil file with CN approximately 5–6 units higher. It is documented guidance, not an engine parameter.

**Soil cracking removed** The cracking routine ran regardless of the soil file switch and silently routed 112–227 mm/yr to the subsoil, breaking the water balance. After refitting, cracking on buys +0.011 NSE at the cost of worse PAW RMSE (+0.8 mm) and one additional parameter. Removed on parsimony and PAW grounds. `<SoilCrack>` is now ignored.

## Soil evaporation

**Ritchie two-stage evaporation (unchanged in structure)**\
Stage 1 runs at the potential rate until a cumulative U mm has evaporated since last wetting; stage 2 is proportional to the square root of time (coefficient Cona). Layer 1 (0–10 cm) evaporates to air-dry; layer 2 (10–30 cm) to halfway between air-dry and wilting point.

**U = 0 for all site soils** The original files used U = 5–6 mm. Sensitivity analysis (24 Nov) showed U is not identifiable from runoff or profile PAW: U = 0, 2.5 and 5 gave statistically indistinguishable results (ΔNSE ±0.006, ΔPAW RMSE < 0.5 mm), with Cona absorbing the difference. U = 0 removes a parameter at no cost and is now the standard for all 2026 site soils. Library soils retain their existing U values.

**Cona refitted per site** Fitted Cona values are 6.0–8.3 mm·day⁻½, higher than the original 4–6. The increase is partly explained by the removal of cracking (which previously provided fast drainage pathways) and the correction of a stage-2 reset bug.

**Stage-2 reset bug fixed** With U = 0, the days-since-wetting counter was never properly reset after rain, so stage-2 evaporation was running at close to potential rate every day regardless of recent rain. The reset is now taken from the cumulative stage-2 total since last wetting.

**Layer geometry** All nine variants tested (layer 1 from 5 to 20 cm, layer 2 to 20–45 cm) differed by less than 0.014 NSE and 0.8 mm PAW RMSE after refitting — the geometry is not identifiable from these data. The 0–10 / 10–30 cm standard is justified by matching the gravimetric sampling depths, not by fit.

## Crop water use and yield

**Green cover drives transpiration (not total cover)**\
Potential transpiration is `ep = pan × green`. Previously it used total cover (green + residue component), which inflated transpiration and over-dried the profile. Residue intercepts radiation but does not transpire.

**No-stress PAW threshold raised: 0.2 → 0.75**\
The original value allowed the crop to transpire at potential rate down to 20% of PAWC with no stress. At 0.75 the crop begins to stress earlier, reducing transpiration and improving end-of-crop PAW predictions.

**Root extraction limit (kl) — added then removed**\
A per-layer maximum daily extraction rate was added in October to fix end-of-crop PAW underprediction. It was removed after the no-stress threshold change and the vege file corrections proved sufficient at two of three sites. Not in the current engine.

**Crop season defined by planting day + days to harvest** Previously the crop ended when green cover reached zero, which interacted with the cover curve shape and caused inconsistencies. Now harvest is at a fixed number of days after planting (150 days at Wallumbilla, 175 at Greenmount and Greenwood).

**Vege file residue curves refitted to measured cover**\
Fallow residue in the original templates was unrealistically high for high-residue treatments (Greenwood zero till 75–85% vs \~55% measured). All ten site files were refitted using a non-increasing isotonic fit to measured fallow cover by days since harvest.

**TUE unified at 34 kg/ha/mm**\
Original values were 30 (Greenmount, Greenwood) and 25 (Wallumbilla). A single value of 34 was fitted to 72 seasonal yields (pooled P:O 0.92, r 0.63). Site P:O: Greenmount 1.10, Greenwood 0.61, Wallumbilla 1.07. David: “one value that best fits all three sites; live with the site error.” Harvest indices unchanged (0.40 at Greenmount/Greenwood, 0.35 at Wallumbilla).

## Erosion and sediment

**Exponential sediment–cover curve**\
PERFECT uses a piecewise quadratic sediment concentration curve. Event analysis shows this curve flattens too fast with cover, underpredicting by 2–3× at 50–70% cover. Watbal2026 replaces it with the optional exponential form:

`conc = 16.52 · exp(−0.060 · cover%) · LS · K · runoff/10`

The exponential form is consistent with RUSLE’s surface-cover subfactor. The cover coefficient 0.060 is shared across all three sites (December refit).

**Suspended sediment**\
Modelled as `A · exp(−0.038 · cover%) · Q/100` for runoff > 1 mm, with a bare-soil concentration A set in the soil file (`<SuspSedConc_A>`; site fits Greenmount 12.5, Greenwood 10.8, Wallumbilla 14.9 g/L; generic 12.4). Computed in the engine and given in the daily output as `susp_sed` (t/ha).

**K fitted per site**\
The USLE erodibility K is fitted to observed soil movement P:O = 1 at each site: Greenmount 0.60, Greenwood 0.46, Wallumbilla 0.48 (December 2026 refit values).

**Seasonal sediment factor** An optional winter/summer erosivity split (`<SedimentWinterFraction>`) was tested but proved inconsistent between sites (0.015 vs 0.31), indicating it is an intensity proxy rather than a true seasonality effect. Off by default.

**Event data alignment** The December 2026 refit used regenerated event data aligned to the SILO climate file. Multi-day events were re-split by climate rain share; a small number of whole-event date shifts were applied where the booked day had little climate rain. This improved daily runoff NSE pooled from 0.55 to 0.72, with no change to annual statistics or parameters.

## Engine corrections

Several faults in the original port were found and fixed during calibration:

- **Water balance closure:** when combined evapotranspiration overdrew a layer, the layer was reset to its floor, creating spurious water. The overdraw is now trimmed. Balance closes to \~1×10⁻¹³ mm/day.
- **Saturation overflow:** excess water above saturation in `infiltrate_and_drain` was silently clipped (water vanished). It is now routed back as surface runoff.
- **Stage-2 evaporation reset:** described under Soil evaporation above.
- **Soil cracking water loss:** described under Runoff above.
- **Crop harvest detection:** when fallow weed cover was included in calibration tests, the cover-based harvest trigger fired early. Switching to planting day + fixed duration resolved this.

## Site parameters and performance

### Calibrated parameters (old PERFECT → new Watbal2026)

| Site | CN (tilled) | U (mm) | Cona | K | TUE |
| --- | --- | --- | --- | --- | --- |
| Greenmount | 83 → 76.9 | 4 → 0 | 4 → 6.82 | unchanged | 30 → 34 |
| Greenwood | 83 → 82.6 | 4 → 0 | 4 → 8.33 | unchanged | 25 → 34 |
| Wallumbilla | 83 → 80.5 | 4 → 0 | 4 → 6.08 | refitted | 30 → 34 |

All CN values are entered for tilled conditions; zero till uses its own soil file with CN about 7 units higher. The CN reduction at full cover is 14.8 at all sites. The December 2026 refit on realigned event data nudged Cona at Greenwood from 8.33 to 6.41 and made small CN adjustments at all sites.

### Pooled model performance (all sites, all years)

| Metric | Original PERFECT | Watbal2026 v1.0 | Watbal2026 v1.1 (Dec 2026 data) |
| --- | --- | --- | --- |
| Runoff P:O | 1.22 | 0.99 | 0.99 |
| Daily runoff NSE | 0.46 | 0.67 | 0.72 |
| 3-day runoff NSE | 0.67 | 0.75 | 0.78 |
| Soil movement P:O | 1.23 | 0.99 | — |
| Soil movement NSE | — | — | 0.56 |
| Profile PAW RMSE (mm) | 52 | 51 | 36 |

The jump from v1.0 to v1.1 data reflects the event-sheet realignment (align\_to\_climate.py) rather than any model change.

## Generic soils for new users

Six generic southern Queensland clay soil files (Excel files in `Soils/Contour bay catchments 2026`) are for users with no runoff or erosion data. The soil water limits are measured profiles (black earth, grey clay, brown sodosol). All other parameters are shared values from one fit to the three catchments: CN 80 tilled / 87 zero till, K 0.5, Cona 7, U 0, CN reduction 14.8, sediment cover coefficient 0.060 and suspended concentration A 12.4 g/L. Management enters only through the vege file.

Against site-fitted values, the generic set keeps pooled runoff, soil movement and suspended load P:O at 1.00–1.02, with 3-day runoff NSE 0.74 against 0.76. Site runoff P:O ranges from 0.81 to 1.28, and treatment differences within a site are kept. The derivation, the costs and when to depart from the generic values are in `Soils/Contour bay catchments 2026/README.md`.

## Open issues

- **In-crop evaporation too high.** Greenwood under-predicts profile PAW mid-season. Soil evaporation under a closed canopy is likely overestimated; the Ritchie U/Cona framework does not reduce stage-1 rate with cover.
- **Greenwood yield and PAW under-prediction.** The grey clay site consistently ends seasons drier and with lower yield than observed. May be linked to the evaporation issue above, or to the kl removal reducing simulated root access in deep clay.
- **Soil library files not updated.** Default U and layer settings in the bundled soil files still reflect the old PERFECT values; users who load a library profile will get wrong parameters.
- **Rainfall intensity term not tested.** Event sheets record I30 (or peak rate), which PERFECT uses in the sediment concentration equation. This term has not been tested in Watbal2026 — all current calibration used event-mean rate.
- **Greenmount December 1978 refit needed.** One event in December 1978 appears to have a date-alignment problem that survived the automated realignment; it should be manually checked and the site refit if the correction changes the event.
- **Bootstrap CIs on erosion NSE not yet computed.** Confidence intervals were calculated for runoff and PAW metrics; the equivalent analysis for soil movement NSE has not been done.
