---
name: urban-heat-island-and-energy-weather
description: Diagnose urban heat island (UHI) nocturnal/daytime intensity using NOAA RTMA 2.5 km analyses plus uncertainty (2dvarerr) and paired urban-rural ASOS stations, compare NOAA CPC population-, gas-, and electricity-weighted daily HDD/CDD, and verify NCEI multi-base degree-day normals. Use when quantifying cooling/heating energy load, nocturnal heat retention, or urban microclimate bias.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Urban Heat Island and Energy Weather

Quantify nocturnal urban heat islands (`ΔT_min` vs. `ΔT_max`), `2.5 km` mesoscale temperature uncertainty (`RTMA`), and energy-sector degree-day demand (`CPC` weighted `HDD`/`CDD` and multi-base `NCEI` normals).

## Overview

Urban asphalt, building thermal mass, and anthropogenic heat amplify nighttime minima far more than daytime maxima, inflating **Cooling Degree Days (`CDD`)** and health risks while dampening winter **Heating Degree Days (`HDD`)**. Combining [**NOAA CPC Weighted Daily Degree Days**](https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/cdus/degree_days/) (population, natural gas, electric, oil, and state weights), [**NOAA NCEI 1991–2020 Multi-Base Normals**](https://www.ncei.noaa.gov/data/normals-daily/1991-2020/access/), [**NOAA RTMA `2.5 km`**](https://nomads.ncep.noaa.gov/pub/data/nccf/com/rtma/prod/) analysis + analysis-error grids, and paired urban–rural [**IEM ASOS**](https://mesonet.agron.iastate.edu/request/download.phtml) stations exposes both physical microclimate contrast and metric sensitivity (`base 65 °F` vs `18 °C`/`22 °C`). Pair human biometeorology with [heat stress and biometeorology](../heat-stress-and-biometeorology/SKILL.md), normals/drought context with [climate normals and drought indices](../climate-normals-and-drought-indices/SKILL.md), boundary-layer winds with [boundary layer and wind energy](../boundary-layer-and-wind-energy/SKILL.md), and `GOES-19` `LST` skin temperature with [satellite fire, LST, and AOD](../satellite-fire-lst-and-aod/SKILL.md).

## When to Use

- Compare **Population-**, **UtilityGas-**, and **Electricity-weighted** daily `HDD`/`CDD` across CONUS and states in [CPC 2026 Weighted Degree Days](https://ftp.cpc.ncep.noaa.gov/htdocs/degree_days/weighted/daily_data/2026/).
- Retrieve `DLY-HTDD-BASE40/45/50/55/57/60/65` and `DLY-CLDD-BASE40/50/60/65/70/72` daily normals from [NCEI Daily Normals CSVs](https://www.ncei.noaa.gov/data/normals-daily/1991-2020/access/).
- Evaluate `2.5 km` urban–rural `2 m` air temperature contrast paired with analysis error (`2dvarerr_ndfd`) in **NOAA `RTMA`** GRIB2.
- Quantify summer nocturnal UHI intensity (`ΔT_min` vs `ΔT_max`) and degree-day sensitivity from paired urban vs. rural ASOS/AWOS stations.

## Prerequisites

- Python packages: `requests`, `numpy`, `cfgrib`, `eccodes` (`csv`, `math`).
- Review [UHI and energy weather sources](references/uhi-energy-sources.md) and standalone Python helpers in [UHI and energy recipes](references/uhi-energy-recipes.md) for RTMA file naming, CPC column weights, and NCEI flags.

## Instructions

1. **Distinguish CPC degree-day weightings rather than equating population with energy fuel demand.**
   - [CPC Weighted Degree Day files](https://ftp.cpc.ncep.noaa.gov/htdocs/degree_days/weighted/daily_data/2026/) are **pipe-delimited (`|`)**, `base 65 °F` (`341` daily columns on Dec 8, running through `2026-12-06`). Because residential natural-gas heating concentrates in northern states while electric heating dominates the South, CONUS Dec 6 HDD differed markedly across weights: **`UtilityGas = 16`**, **`Population = 14`**, **`Electricity = 9`**.
2. **Decode NCEI multi-base daily normals in decimal `°F-days` with flag checks.**
   - In [`USW00094728.csv`](https://www.ncei.noaa.gov/data/normals-daily/1991-2020/access/USW00094728.csv) (`366` rows), `DLY-HTDD-NORMAL` (`base 65 °F`) and alternate bases (`40`–`72 °F`) are already scaled in decimal `°F-days` (NOT `0.1` tenths like raw GHCND tenths!), with `meas_flag = 'X'` indicating an exact climatological zero (`'S'` standard).
3. **Pair `RTMA` `2dvaranl_ndfd.grb2_wexp` with `2dvarerr_ndfd.grb2_wexp` — and separate `2 m` from `10 m` datasets.**
   - Use **`.grb2_wexp`** + `.idx` on [NOMADS `rtma/prod/`](https://nomads.ncep.noaa.gov/pub/data/nccf/com/rtma/prod/) (AWS `s3://noaa-rtma-pds` lists `.gif` graphics first).
   - `RTMA` CONUS grids measure **`(1597, 2345)`**; bundling `:TMP:2 m above ground:` with `:UGRD:10 m above ground:` splits `cfgrib.open_datasets()` into **two datasets** (`t2m` is not in the `u10/v10` dataset — search `next(ds for ds in dsets if "t2m" in ds)`). Compare `|T_urban - T_rural|` against the quadrature sum of `2dvarerr` (`±1.02–1.63 K`) before claiming weak daytime UHI differences (`+3.90 °C` NYC vs. rural morning exceeds error bars; `-0.45 °C` PHX morning desert inversion lies inside noise).
4. **Separate nocturnal canopy UHI (`ΔT_min`) from daytime (`ΔT_max`) and normalize station selection.**
   - Pair same-elevation, non-coastal urban vs. rural ASOS stations (`KNYC` Central Park vs. `KMGJ` Montgomery NY in July 2026) after screening `'M'`/`'T'` strings and verifying consistent local daily reporting boundaries (`tz=America/New_York`). Keep `base 65 °F` (`18.33 °C`) distinct from European `18.0 °C` or `22.0 °C` `CDD` baselines.

## Example

**Request:** Quantify CONUS December 6, 2026 CPC fuel-weighted HDDs, verify NYC Central Park multi-base normals, test December 8 `12Z` RTMA `2.5 km` UHI + error bars, and measure July 2026 nocturnal UHI & `CDD` sensitivity between NYC (`KNYC`) and rural Hudson Valley (`KMGJ`).

- **CPC Weighted Daily Degree Days (`20260101–20261206`):** Dec 6 CONUS HDD measured **`16`** (`UtilityGas`, `11,336 B`), **`14`** (`Population`, `11,293 B`), and **`9`** (`Electricity`, `11,217 B`); CONUS `Population` `CDD` was `1` (`10,649 B`).
- **NCEI Daily Normals (`USW00094728.csv`, `668,038 B`, `366` rows):** Dec 8 NYC `HTDD-NORMAL` = **`23.9`**, `BASE60 = 18.9`, `BASE55 = 14.1` (`CLDD-NORMAL = 0.0`, `meas_flag='X'`); Jul 15 `CLDD-NORMAL` = **`12.8`**, `BASE70 = 7.9`, `BASE72 = 6.1`.
- **RTMA `12Z` Dec 8 (`(1597, 2345)`, `anl 17.79 MB`, `err 4.21 MB`):** NYC `+4.71 °C (±1.02 K, 3.32 m/s)` vs rural `MGJ` `+0.81 °C (±1.23 K, 3.41 m/s)` = **`+3.90 °C`** UHI; Phoenix `+8.17 °C (±1.21 K)` vs rural Casa Grande `+8.62 °C (±1.63 K)` = **`-0.45 °C`** (within error).
- **Paired July 2026 ASOS UHI (`429,911 B`, `10,554` rows, `30` days):** `NYC` (`Tmin 69.87 °F`, `Tmax 83.13 °F`) vs `MGJ` (`Tmin 62.23 °F`, `Tmax 82.90 °F`) yielded nocturnal UHI **`ΔT_min = +7.64 °F (+4.24 °C)`** vs daytime **`ΔT_max = +0.23 °F (+0.13 °C)`**, elevating `CDD65` by **`+51%`** (`345.1` vs `228.5 °F-d`; `CDD18C 201.7` vs `136.6 °C-d`; `CDD22C 87.5` vs `48.7 °C-d`). See [UHI and energy sources](references/uhi-energy-sources.md) for object checksums and replay details, and [UHI and energy recipes](references/uhi-energy-recipes.md) for standalone Python CPC degree-day, NCEI normal, RTMA `anl`/`err`, and ASOS `ΔT_min` helpers.

## Limitations

- Single-park urban stations (`KNYC` inside vegetated Central Park) can actually be slightly cooler than surrounding dense street canyons while still retaining strong nocturnal heat vs. exurban rural valleys (`KMGJ`); distinguish canopy air temperature (`T2m`) from satellite land-surface skin temperature (`LSTC`).
- Coastal urban sites (`BOS`, `SFO`) mix **sea-breeze damping** with UHI signals, confounding simple inland minus city temperature differences.
