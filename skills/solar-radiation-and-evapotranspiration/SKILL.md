---
name: solar-radiation-and-evapotranspiration
description: Retrieve and verify solar irradiance, UV index, soil moisture, and agrometeorological time series from NASA POWER API, NOAA SURFRAD ground radiometers, NOAA CPC UV index bulletins, and NREL NSRDB references. Use when checking CERES solar latency fills (-999.0), converting kW-hr/m2/day to MJ/m2/day or W/m2, or verifying point soil/radiation observations.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Solar Radiation and Evapotranspiration

Retrieve satellite-derived solar irradiance and agrometeorological time series alongside ground radiation references while separating satellite radiation lag fills (`-999.0`) from assimilation meteorology (`MERRA-2`) and enforcing irradiance unit conversions.

## Overview

Agrometeorological and solar-energy requests frequently mix assimilated surface meteorology (`T2M`, `PRECTOTCORR`, `GWETTOP` soil wetness from NASA MERRA-2, typically updated within 2–3 days) with satellite top-of-atmosphere/surface radiation (`ALLSKY_SFC_SW_DWN`, `CLRSKY_SFC_SW_DWN`, and `ALLSKY_SFC_UV_INDEX` from CERES SYN1deg, which lag behind by ~4–10+ days and return **`-999.0` fill values** in trailing days!). Separating valid days per variable and preserving `kW-hr/m²/day` (`× 3.6 = MJ/m²/day` or `× 41.667 = daily mean W/m²`) avoids silently poisoning averages or ET formulas.

## When to Use

- Query daily/hourly point solar irradiance (`ALLSKY_SFC_SW_DWN`, `CLRSKY_SFC_SW_DWN`), UV index, temperature, precipitation, and top-layer soil wetness (`GWETTOP`) via the keyless **NASA POWER API**.
- Locate high-accuracy 1-minute ground pyranometer/pyrheliometer benchmarks (**NOAA SURFRAD**) for downwelling global horizontal (`GHI`) and direct normal irradiance (`DNI`).
- Check official NOAA **CPC UV Index** forecasts or route U.S. solar resource engineering requests (**NREL NSRDB**) cleanly.

## Prerequisites

- Standard HTTP JSON client (`urllib.request`, `json`); no API key needed for NASA POWER or NOAA SURFRAD HTTP directories.
- Check [solar and agrometeorological sources](references/solar-agro-sources.md), standalone Python helpers in [solar and ET0 recipes](references/solar-agro-recipes.md), and [NASA POWER API docs](https://power.larc.nasa.gov/docs/services/api/).

## Instructions

1. **Resolve variable definition, energy units, and latency horizon.**
   - Distinguish **daily radiant exposure** (`kW-hr/m²/day` or `MJ/m²/day`: `1 kW-hr/m²/day = 3.6 MJ/m²/day`) from **instantaneous irradiance flux** (`W/m²`: daily mean `W/m² ≈ kW-hr/m²/day × 1000 / 24`).
   - Distinguish total global horizontal irradiance (`ALLSKY_SFC_SW_DWN`) from clear-sky baseline (`CLRSKY_SFC_SW_DWN`), surface `PM`/UV (`ALLSKY_SFC_UV_INDEX`, reported in **`W m-2 x 40`**), and root/surface soil wetness (`GWETTOP`, `0–1` dimensionless saturation fraction).
2. **Fetch NASA POWER point series and filter per-variable `-999.0` fills.**
   - Query `https://power.larc.nasa.gov/api/temporal/daily/point?parameters=<PARAMS>&community=<RE|AG|SB>&longitude=<LON>&latitude=<LAT>&start=<YYYYMMDD>&end=<YYYYMMDD>&format=JSON`.
   - Always inspect `header.fill_value` (`-999.0`) and `parameters.<VAR>.units`, filtering **`== fill_value` independently for each variable** because `T2M` / `PRECTOTCORR` / `GWETTOP` publish days ahead of `ALLSKY_SFC_SW_DWN`, and `CLRSKY_SFC_SW_DWN` / `UV_INDEX` can lag even further.
3. **Check ground pyranometer benchmarks (`SURFRAD`) and UV/NSRDB availability.**
   - Check [NOAA SURFRAD](https://gml.noaa.gov/grad/surfrad/) and its [HTTP data root](https://gml.noaa.gov/aftp/data/radiation/surfrad/) (`200`), inspecting exact station folder slugs before fetching `.dat` files (subpath probes can experience remote resets).
   - Consult [NOAA CPC UV Index](https://www.cpc.ncep.noaa.gov/products/stratosphere/uv_index/) for U.S. UV advisories. Note that `nsrdb.nrel.gov` failed host connection checks (`URLError`) during our December 8, 2026 probe; verify NREL Developer API connectivity from the user's environment before promising NSRDB retrieval.
4. **Report per-variable valid date bounds cleanly.**
   - Never treat `-999.0` tail values as zero nighttime irradiance or zero precipitation; report exact last-valid date per parameter and `header.fill_value`.

## Example

**Request:** Check solar radiation, UV index, air temperature, precipitation, and top-layer soil wetness for Boulder, CO (`40.01°N, -105.27°W`) over `2026-11-25` to `2026-12-05` via NASA POWER API (Dec 8, 2026).

1. **Returned Payload (`2,110 bytes`, `SHA-256 f531c4f5...`, elevation `1801.15 m`, `fill_value=-999.0`):**
   - **Assimilation Meteorology (11/11 valid days through Dec 5):** `T2M = -0.31 °C`, `PRECTOTCORR = 1.78 mm/day`, `GWETTOP = 0.34` (dimensionless `'1'`).
   - **Satellite Shortwave (`ALLSKY_SFC_SW_DWN`, `kW-hr/m^2/day`):** `7/11` valid days (`Nov 25–Dec 1`, Dec 1 = **`1.7412 kWh/m²/day`** = `6.268 MJ/m²/day`); `Dec 2–5` held `-999.0`.
   - **Clear-Sky & UV (`CLRSKY_SFC_SW_DWN`, `ALLSKY_SFC_UV_INDEX` `W m-2 x 40`):** `0/11` valid days across this recent window (all `-999.0` due to longer CERES product processing lag).

See [solar and ET0 recipes](references/solar-agro-recipes.md) for standalone Python NASA POWER `-999.0` masking, SURFRAD 48-column SW/LW closure parsing, and FAO-56 Penman-Monteith `ET₀` calculations.

## Limitations

- NASA POWER near-real-time solar radiation parameters (`ALLSKY`/`CLRSKY`/`UV`) trail MERRA-2 meteorology by several days to two weeks (`-999.0` fill); extend the lookback end date back 2+ weeks when complete CERES radiation windows are needed.
- `POWER` operates on ~`0.5° × 0.625°` (MERRA-2) / `1.0°` (CERES) coarse cells rather than single-field pyranometer microclimates; check SURFRAD ground stations when site-specific horizon/shading matters.
- Direct subpath retrieval inside `gml.noaa.gov/aftp/data/radiation/surfrad/` experienced a connection reset (`RemoteDisconnected`) on our probe, and `nsrdb.nrel.gov` returned `URLError`.
