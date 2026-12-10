# Contour bay catchment vege files (revised November–December 2026)

Wheat treatment descriptions for the Greenmount, Greenwood and Wallumbilla contour bay catchment studies (Southern Queensland small catchment data: https://github.com/David-Freebairn/Southern-Queensland-small-catchment-data; Zenodo https://doi.org/10.5281/zenodo.24772738).

Fallow residue in each file was refitted to the residue cover measured on those catchments, using one rule for all files: a non-increasing curve fitted to measured fallow cover by days since harvest. Green cover, root depth and planting day are as in the original files, and no multipliers are used. Old and new values, and the full joint calibration these files were used in, are in `calibration/joint_2026/` of the data repository.

| File | Site | Treatment |
|---|---|---|
| Greenmount_wheat_stubble_burnt.xlsx | Greenmount | Burnt |
| Greenmount_wheat_stubble_incorporated.xlsx | Greenmount | Incorporated |
| Greenmount_wheat_stubble_mulch.xlsx | Greenmount | Mulch |
| Greenmount_Wheat_zero_till.xlsx | Greenmount | Zero till |
| Greenwood_wheat_stubble_burnt.xlsx | Greenwood | Burnt |
| Greenwood_wheat_stubble_incorporated.xlsx | Greenwood | Incorporated |
| Greenwood_wheat_stubble_mulch.xlsx | Greenwood | Mulch |
| Greenwood_Wheat_zero_till.xlsx | Greenwood | Zero till |
| Wallumbilla_chisel.xlsx | Wallumbilla | Tilled (chisel/scarify) |
| Wallumbilla_Minimum_tillage.xlsx | Wallumbilla | Minimum tillage |

Current settings (Dec 2026): Greenmount and Greenwood share the same green cover and roots (roots to 1500 mm, held to day 320), sown on day 150 with 175 days to harvest. Wallumbilla keeps its own crop (sown on day 145, 150 days to harvest, roots to 1200 mm). All ten files use one transpiration efficiency, 34 kg/ha/mm, with harvest index 0.4 (Wallumbilla 0.35) and no-stress PAW fraction 0.75. The files are Excel versions of the .vege files and give identical simulations.
