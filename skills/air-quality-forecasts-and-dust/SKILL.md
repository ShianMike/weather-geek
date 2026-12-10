---
name: air-quality-forecasts-and-dust
description: Retrieve and decode NOAA NCEP UFS-AQM Grid 227 raw and bias-corrected ozone/PM2.5 GRIB2 fields via ecCodes (avoiding cfgrib OutOfBoundsTimedelta), NOAA GEFS-Aerosols 0.25° AOD/dust/PM fields, Canada ECCC AQHI OGC API, and FMI Air Quality WFS, and compute 2024 Revised U.S. EPA PM2.5 AQI breakpoints (<= 9.0 Good). Use when forecasting criteria pollutants, Saharan/regional dust transport, or multi-pollutant AQI/AQHI alerts.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Air Quality Forecasts and Dust

Decode operational air quality and aerosol forecast grids (`NOAA UFS-AQM`, `GEFS-Aerosols`), regional health indices (`ECCC AQHI`, `FMI WFS`), and revised **2024 U.S. EPA AQI** breakpoints cleanly.

## Overview

Smoke plumes are only one component of surface air-quality forecasting. Operational chemical weather workflows combine CONUS `5 km` **`NOAA UFS-AQM`** (raw vs. `_bc` bias-corrected `8-hr O₃` and `24-hr PM₂.₅`), global `0.25°` **`NOAA GEFS-Aerosols`** (`550 nm` multi-species `AOD`, `Dust dry`, `Sulphate`, `PMTF`, `PMTC`, `COLMD`), **`ECCC AQHI`** JSON observations/forecasts, **`FMI` Air Quality WFS**, and updated [**U.S. EPA 2024 AQI breakpoints**](https://www.airnow.gov/aqi/aqi-basics/) (which tightened the `PM₂.₅` `Good` upper cutoff from `12.0` to **`9.0 µg m⁻³`**). Pair near-real-time smoke plumes and satellite fire counts with [wildfire smoke and air quality](../wildfire-smoke-and-air-quality/SKILL.md), greenhouse/ozone baselines with [atmospheric composition and ozone](../atmospheric-composition-and-ozone/SKILL.md), and general GRIB2 offset mechanics with [weather model runs](../weather-model-runs/SKILL.md).

## When to Use

- Decode NOAA NCEP [`aqm/prod/`](https://nomads.ncep.noaa.gov/pub/data/nccf/com/aqm/prod/) Grid `227` (`CONUS`, `(1025, 1473)`), comparing raw vs. `_bc` bias-corrected `ave_24hr_pm25` and `ave_8hr_o3`.
- Classify U.S. grid cells under the **May 2024 Revised EPA PM₂.₅ AQI** thresholds (`0.0–9.0` Good, `9.1–35.4` Moderate, `35.5–55.4` USG, truncated to `0.1 µg m⁻³`) and `8-hr O₃` (`0–54 ppb` Good, truncated to `1 ppb`).
- Extract global aerosol optical depth (`340 nm–11 µm`), speciated `Dust dry`, and surface `PM2.5`/`PM10` (`PMTF`/`PMTC`) from [`noaa-gefs-pds`](https://registry.opendata.aws/noaa-gefs/) `chem/pgrb2ap25/`.
- Retrieve Canadian [`aqhi-observations-realtime`](https://api.weather.gc.ca/collections/aqhi-observations-realtime/items?limit=100&f=json) / `aqhi-forecasts-realtime` (`1–10+`) and Finnish [`FMI AQ WFS`](https://opendata.fmi.fi/wfs?service=WFS&version=2.0.0&request=getFeature&storedquery_id=fmi::observations::airquality::hourly::simple&place=Helsinki) timeseries.

## Prerequisites

- Python packages: `requests`, `eccodes`, `numpy` (`xml.etree.ElementTree`, `json`).
- Review [air quality and dust sources](references/aq-dust-sources.md) for GRIB2 decoder traps and `.idx` selectors, and [air quality and dust Python recipes](references/aq-dust-recipes.md) for executed 2024 EPA AQI, `UFS-AQM`, `GEFS-Aerosols`, `ECCC AQHI`, and `FMI WFS` helpers.

## Instructions

1. **Decode `UFS-AQM` with `eccodes`, NOT default `cfgrib.open_datasets()`.**
   - `cfgrib` fails on NCEP AQM Grid `227` statistical `PDT 4.8` time headers with `OutOfBoundsTimedelta: Cannot convert -7730941046400 seconds to timedelta64[ns] without overflow`. Read messages directly using **`eccodes.codes_grib_new_from_file()`**, mask **`missingValue = 9999.0`**, and reshape `(Nj=1025, Ni=1473)`.
   - Pair raw (`ave_24hr_pm25`, `ave_8hr_o3`) against **`_bc`** bias-corrected companions (only Grid `227` CONUS carries `_bc`; Grid `198` Alaska and `196` Hawaii distribute raw).
2. **Apply exact EPA AQI truncation before binning `PM₂.₅` and `O₃`.**
   - Truncate `24-hr PM₂.₅` (`(10**-6 g) m**-3` = `µg m⁻³`) to **`0.1 µg m⁻³`** (`math.floor(x * 10) / 10`): `<= 9.0` is `Good` (formerly `<= 12.0` pre-May 2024), `9.1–35.4` is `Moderate`, `35.5–55.4` is `Unhealthy for Sensitive Groups`. Truncate `8-hr O₃` (`ppb`) to integers (`<= 54` `Good`, `55–70` `Moderate`).
3. **Select `GEFS-Aerosols` records via `.idx` substrings rather than `shortName` alone.**
   - `gefs.YYYYMMDD/HH/chem/pgrb2ap25/gefs.chem.tHHz.a2d_0p25.fFFF.grib2` stores `32` records on `(721, 1440)`. In `eccodes`, all `AOTK` spectral/species records map to `shortName='unknown'`, `units='unknown'`. Parse the accompanying `.idx` (`aerosol=Total aerosol` vs `Dust dry` vs `Sulphate dry`, `aerosol_wavelength >=5.45e-07,<=5.65e-07` for `550 nm`) BEFORE merging byte ranges. `PMTF` (`<2.5 µm`) and `PMTC` (`<10 µm`) carry `(10**-6 g) m**-3` (`µg m⁻³`).
4. **Normalize `ECCC AQHI` nulls and `FMI AQ WFS` `'NaN'` string gaps.**
   - Filter `None` properties in ECCC GeoJSON and inspect explicit `'NaN'` strings in FMI `BsWfsElement` responses (an entire station/window in `PM25_PT1H_avg` / `AQINDEX_PT1H_avg` can report `'NaN'` when continuous monitors are offline).

## Example

**Request:** Decode December 8, 2026 `06Z` NOAA UFS-AQM raw vs. `_bc` CONUS forecasts under 2024 EPA AQI breakpoints, inspect GEFS-Aerosols `00Z` global dust & AOD, and check ECCC AQHI and FMI AQ feeds.

- **UFS-AQM `06Z` (`ave_24hr_pm25` `3.24 MB` vs. `_bc` `3.51 MB`, `3` msgs `(1025, 1473)`):** `msg0` had `1,379,864` valid cells (`9999.0` domain mask): raw median `3.12 µg m⁻³` (`max 166.41`) vs `_bc` median `2.93 µg m⁻³` (`max 166.60`, mean shift `-0.27 µg m⁻³`). Under the **2024 PM₂.₅ AQI**, `1,361,194` cells were `Good` (`<= 9.0`), `18,630` `Moderate` (`9.1–35.4`), and `40` `USG+`, with **`10,944` cells (`0.79%`) reclassified** from legacy `Good` into `Moderate` (`9.1–12.0`). `ave_8hr_o3_bc` (`75.68 MB`, `65` msgs) reached `56.41 ppb` in `msg0` (`13` cells `> 54 ppb`) and `84.57 ppb` across the full cycle.
- **GEFS-Aerosols `00Z f000` (`13.71 MB` `Range`, `17` records, `(721, 1440)`):** `550 nm` Total AOD spanned `0.0035–1.944` (`p50=0.0630`), `Dust dry` `550 nm` AOD peaked at `1.175`, `Sulphate dry` peaked at `1.712`, and surface `Dust` reached **`390.6 µg m⁻³`** (`PM₂.₅`) and **`1,829 µg m⁻³`** (`PM₁₀`; Total `PM₁₀ max = 1,831 µg m⁻³`).
- **Canada & Finland:** ECCC `aqhi-observations-realtime` (`59,949 B`, SHA-256 `9da4a70a7740...`) returned `100 / 100` valid indices (`1.0–5.0`, `Grand Falls - Windsor = 1.91`); FMI Helsinki AQ WFS (`155,665 B`, SHA-256 `440142fb92ce...`, `250` elements across `10` species) returned `'NaN'` strings across that sample slice (`250 / 250`). See [AQ and dust sources](references/aq-dust-sources.md) for object keys and decoding checks, and [AQ and dust Python recipes](references/aq-dust-recipes.md) for runnable parsers and AQI classifiers.

## Limitations

- `GEFS-Aerosols` omits gas-phase `O₃`/`NO₂` (`a2d_0p25` covers aerosol optical properties and mass concentrations only), whereas `UFS-AQM` covers regional CONUS/AK/HI only.
- U.S. `AQS` / `AirNow` surface monitors require an API key ([AirNow API](https://airnowapi.org/)) for ground verification of `UFS-AQM` `_bc` forecasts; EEA Air Quality Index (`airindex.eea.europa.eu`) returned `HTTP 503` during Wave 12 planning probes.
