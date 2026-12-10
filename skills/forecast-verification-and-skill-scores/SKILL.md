---
name: forecast-verification-and-skill-scores
description: Compute and verify weather forecast skill scores across NOAA NHC official tropical cyclone error archives, Google Research WeatherBench 2 benchmark scorecards, NOAA EMC/WPC verification, ECMWF scores, NCAR METplus, and paired NWP forecast-vs-analysis GRIB2 checks. Use when enforcing cos(lat) area weighting on regular lat-lon grids, distinguishing continuous RMSE/MAE/ACC from categorical POD/FAR/CSI/ETS, or filtering NHC -9999.0 sentinels.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Forecast Verification and Skill Scores

Retrieve official forecast verification archives, ML/NWP benchmark scorecards, and paired forecast-vs-analysis grids to compute mathematically sound continuous, categorical, and probabilistic verification statistics.

## Overview

Quantitative forecast evaluation fails when mismatched valid times, missing-value sentinels, or unweighted regular lat-lon averages distort headline scores. **NOAA NHC** publishes historical Atlantic and Pacific official track (`nm`) and intensity (`kt`) error records (`-9999.0` sentinel, extratropical/dissipation stages excluded), **WeatherBench 2** distributes ERA5 and HRES-referenced NetCDF scorecards across lead times and pressure levels, and **paired NWP checks** verify any GRIB2 forecast against its matching valid-time analysis (`00h`). Pair with [weather model runs](../weather-model-runs/SKILL.md), [ensemble forecasts and probabilities](../ensemble-forecasts-and-probabilities/SKILL.md), and [tropical cyclone tracks](../tropical-cyclone-tracks/SKILL.md).

## When to Use

- Compute historical NHC `OFCL` vs. `BCD5` tropical cyclone track and intensity errors by decade or lead time.
- Inspect WeatherBench 2 `.nc` scorecards comparing NWP (`hres_vs_era5`) and ML weather models (`graphcast_vs_era5`) at standard pressure levels (`500 hPa` `geopotential` in `m² s⁻²`).
- Run custom continuous (`Bias`, `MAE`, `RMSE`) or 2×2 categorical (`POD`, `FAR`, `CSI`, `ETS`, `FBIAS`) verification on paired GFS/IFS GRIB2 forecast vs. analysis slices.
- Route operational multi-model verification charts through NOAA EMC, WPC, ECMWF, or NCAR METplus.

## Prerequisites

- Python packages: `requests`, `cfgrib`, `eccodes`, `netCDF4`, `numpy`.
- Review [verification sources and benchmarks](references/verification-sources.md), [standalone verification math (weighted RMSE/ACC, Brier/BSS, FSS, contingency)](references/verification-math.md), and [Google WeatherBench 2](https://sites.research.google/weatherbench/).

## Instructions

1. **Align verification pairs on identical valid time, grid geometry, and variable definition.**
   - Match a `24h` forecast initialized at `D-1 00Z` (`f024`) strictly to the `D 00Z` analysis (`f000`) or station observation window at the same `validTime`.
   - When comparing **WeatherBench 2** geopotential (`z500` in `m² s⁻²`) with GFS/IFS geopotential height (`HGT`/`gh` in `gpm`), convert `gpm = m² s⁻² / 9.80665`. Always check NetCDF dimension order (`('region', 'lead_time', 'level')` in WeatherBench 2 scorecards) before indexing.
2. **Apply `cos(lat)` area weighting on regular latitude-longitude grids.**
   - Equal-degree spacing converges at the poles. Multiply error and squared-error arrays by `cos(deg2rad(lat))` before computing global or regional `Bias`, `MAE`, `RMSE`, or `ACC`; never report unweighted grid-point means on global lat-lon grids as area averages.
3. **Filter verification archives cleanly and state exclusion rules.**
   - On **NOAA NHC** verification files (`1970-present_OFCL_v_BCD5_ind_ATL_TI_errors_noTDs.txt`), strip the multi-line header noting intensity bounds (`34–200 kt`) and excluded stages (`extratropical`, `dissipation`), cast `'-9999.0'` to `NaN` per lead (`012h`–`168h`), and take `abs(err)` when summarizing intensity error amplitude (`I01` is signed).
4. **Select metrics matched to the variable class and explain caveats.**
   - **Continuous (`TMP`, `HGT`):** Report `Bias`, `MAE`, `RMSE`, and spatial/temporal `ACC`.
   - **2×2 Categorical / Thresholds (`< 5400 gpm`, `precip > threshold`):** Report `Hits`, `False Alarms`, `Misses`, `Correct Negatives`, `POD`, `FAR`, `CSI`, `ETS` (Equitable Threat Score removes random-chance hits), and `FBIAS`; note high-resolution double-penalty risk (recommend neighborhood FSS in [NCAR METplus](https://metplus.readthedocs.io/en/latest/) for convective precipitation).

## Example

**Request:** Quantify NHC `48h`/`72h` track error improvement from the 1990s to 2020–2025, extract WeatherBench 2 `GraphCast` vs. `HRES` `z500` RMSE, and verify GFS `20261207/00Z f024` vs. `20261208/00Z f000` with and without `cos(lat)` weighting (+ local WeatherBench 2 check).

1. **NHC `OFCL` Atlantic Errors (`4,143,427 B`, `13,278` rows, SHA-256 `733acad5...`):**
   - Mean `48h` track error fell from **`157.21 nm`** (`n=1,471`, 1990–1999) to **`55.20 nm`** (`n=1,125`, 2020–2025); `72h` fell from **`233.54 nm`** to **`86.47 nm`**; mean `48h` `|intensity|` error fell from **`16.24 kt`** to **`10.89 kt`**.
2. **WeatherBench 2 (`1440×721`, `2020`, `global`):**
   - `graphcast_vs_era5_1440x721_2020.nc` (`1,436,484 B`, SHA-256 `8373adf4...`) scored `z500` RMSE = `41.16`, `125.81`, `276.07`, `734.10 m² s⁻²` (`4.20`, `12.83`, `28.15`, `74.86 gpm`) and `t2m` = `0.632`, `0.943`, `1.358`, `2.648 K` at `24h/72h/120h/240h`, outperforming `hres_vs_era5_1440x721_2020.nc` (`1,469,120 B`: `48.56`, `139.01`, `307.56`, `805.16 m² s⁻²` and `1.136`, `1.366`, `1.729`, `2.847 K`).
3. **Paired GFS `0.25°` (`24h` `2m TMP` & `500 hPa HGT` valid `2026-12-08 00Z`):**
   - Unweighted `2m TMP` RMSE was **`0.8625 K`** (`Bias = -0.0397 K`) vs. **`cos(lat)` weighted `0.6207 K`** (`Bias = -0.0027 K`), proving polar weighting distortion without `cos(lat)`. `500 hPa HGT` weighted RMSE was `5.3091 gpm` (`< 5400 gpm` mask: `POD=0.99641`, `FAR=0.00192`, `CSI=0.99451`, `ETS=0.99055`, `FBIAS=0.99833`).

## Limitations

- Single-cycle model-vs-own-analysis verification (`f024` vs. `f000`) measures short-range forecast drift against a single NWP center's analysis; cross-center truth requires ERA5, WeatherBench 2 scorecards, or independent station/radiosonde observations.
- NHC summary statistics in `.txt` error files exclude tropical depressions (`WS < 34 kt`) and extratropical/dissipation stages per the file header.
- Grid-point `RMSE` and `CSI` penalize small timing or phase displacements of sharp convective features twice (double penalty); use neighborhood verification (`FSS`) or object-based methods (`MODE` in METplus) for storm-scale QPF.
