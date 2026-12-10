# Generic southern Queensland clay soils (December 2026)

These six generic soil files (Excel, this folder) are for users who have no runoff or erosion data of their own. They are built from three contour bay catchment studies: Greenmount, Greenwood (Acland) and Wallumbilla, 10 catchments, 1976–96. The logic and the cost of each choice are set out here, so nothing is tuned out of sight.

| File | Profile measured at | Depth | PAWC |
|---|---|---|---|
| Black_earth_SQ_tilled.xlsx / Black_earth_SQ_zero_till.xlsx | Greenmount | 1500 mm | 288 mm |
| Grey_clay_SQ_tilled.xlsx / Grey_clay_SQ_zero_till.xlsx | Greenwood | 1500 mm | 256 mm |
| Brown_sodosol_SQ_tilled.xlsx / Brown_sodosol_SQ_zero_till.xlsx | Wallumbilla | 1200 mm | 166 mm |

## What is measured and what is generic

The **soil water limits** (air dry, wilting point, field capacity, saturation, drainage) are measured at each site. Choose the profile whose depth and PAWC are closest to your soil, or replace the limits with your own.

**Everything else is generic**: the same in all six files, and taken from one fit to all three sites together.

| Parameter | Generic value | Where it comes from | Site-fitted values, for comparison |
|---|---|---|---|
| CN, tilled | 80 | Shared fit for pooled runoff P:O = 1 (79.7), rounded | 76.2, 82.5, 82.3 |
| CN, zero till | 87 | Tilled + 7: zero till runs off more than its cover alone suggests | Site offsets +7.2, +7.5 |
| CN reduction at full cover | 14.8 | Joint fit, all sites | — |
| U (stage 1 evaporation) | 0 | Not identifiable from these data; Cona absorbs it | — |
| Cona (stage 2 evaporation) | 7 | Shared value | 6.2–7.0 |
| K (erodibility) | 0.5 | Shared fit for pooled soil movement P:O = 1 (0.50–0.52) | 0.46, 0.57, 0.48 |
| Soil movement cover coefficient | 0.060 | Joint fit, all sites | — |
| Suspended sediment A | 12.4 g/L | Shared fit for pooled suspended load P:O = 1 | 10.8–14.7 |
| AMC | Uncapped (HowLeaky), CN at average wetness 0.25 | Model default | — |

The suspended sediment cover coefficient (0.038) is fixed in the engine. Management (burning, incorporation, mulch, zero till, crop) comes from the vege file, through green and residue cover. It is not tuned in the soil.

## What a user gives up

Below, the generic files are compared with site-fitted CN, K and A (Cona 7 in both), run through the model on the same data (v1.3.1 data package; Greenmount to 1986, Greenwood 1979–84, Wallumbilla 1983–96). P:O is predicted ÷ observed; NSE is on 3-day sums.

| | Greenmount | Greenwood | Wallumbilla | All sites |
|---|---|---|---|---|
| Runoff P:O (site-fitted → generic) | 1.00 → 1.28 | 1.00 → 0.81 | 1.00 → 0.88 | 1.00 → 1.02 |
| Runoff NSE | 0.76 → 0.75 | 0.82 → 0.78 | 0.65 → 0.65 | 0.76 → 0.74 |
| Soil movement P:O | 1.00 → 1.11 | 1.00 → 0.88 | 1.00 → 0.91 | 1.00 → 1.02 |
| Suspended load P:O | 1.00 → 1.31 | 1.00 → 0.93 | 1.00 → 0.73 | 1.00 → 1.00 |
| PAW RMSE (mm) | 41 → 41 | 28 → 27 | 39 → 39 | 36 → 36 |

- **Absolute runoff and loads** at a site can be out by about ±25%. Sediment is proportional to runoff, so a runoff bias carries straight into the loads.
- **Comparisons between practices hold.** Within a site, all treatments shift together. With the generic files, treatment runoff P:O was 1.19–1.33 at Greenmount, 0.75–0.85 at Greenwood and 0.86–0.90 at Wallumbilla.
- **Event timing and soil water** are essentially unaffected (NSE and PAW RMSE barely change).

## When to depart from the generic values

- **Slope and slope length:** always set them to your paddock. The values in the files are from the site the profile came from.
- **CN, if you have runoff data:** fit the CN only, and keep the other parameters generic. Runoff changes by 6–8% per CN unit at these sites, so ±3 units is about ±20–25% runoff. The zero-till file stays 7 units above the tilled one.
- **K and Cona:** site fitting gained little. Site K values differed by less than the data can separate.
- **Soil type alone is not a reason to change the CN.** The site CNs differ by up to 6 units, but three sites cannot separate soil from slope, rainfall or period. Earlier rainfall simulator work on contrasting Minnesota soils (glacial till clay loam and loess silt loam) found that infiltration, roughness and cover effects were alike across them (D. Freebairn, PhD, University of Minnesota; reference to add). Surface condition and cover outweigh parent material.
- **Brown sodosol zero till:** this one is guidance only. Wallumbilla's minimum tillage bays fitted at the tilled CN, and there was no zero-till treatment there.

## Provenance

- Data: Southern Queensland small catchment data, https://github.com/David-Freebairn/Southern-Queensland-small-catchment-data, doi:10.5281/zenodo.24772738.
- Site calibration: `calibration/refit_dec2026` in that repository.
- Each Excel file gives the same simulation as the .soil version it was made from (checked Dec 2026).
