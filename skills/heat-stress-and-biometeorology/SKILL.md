---
name: heat-stress-and-biometeorology
description: Retrieve and compare thermal comfort and heat/cold stress metrics including NOAA National Blend of Models (NBM) Apparent Temperature via GRIB2 HTTP Range, NWS HeatRisk, Heat Index and Wind Chill definitions, and Copernicus ERA5-HEAT UTCI. Use when separating shaded Heat Index, wind chill, direct-sun WBGT, HeatRisk 0-4 categories, and physiological UTCI.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Heat Stress and Biometeorology

Retrieve gridded apparent temperature forecasts (`NOAA NBM`), locate heat-warning frameworks (`NWS HeatRisk`, `UTCI`), and separate shaded empirical indices (`Heat Index`, `Wind Chill`) from full radiant/solar-load thermal stress metrics (`WBGT`, `UTCI`).

## Overview

Heat and cold stress indices are frequently conflated despite major physical differences: standard **NWS Heat Index** assumes **light wind in shade** and ignores solar radiation, **NOAA NBM `APTMP`** switches between Heat Index (warm) and Wind Chill (cold) across the temperature range, **Wet-Bulb Globe Temperature (`WBGT`)** incorporates direct solar load (`globe temperature`) and wind, **NWS `HeatRisk` (`0–4`)** calibrates against local historical daily mortality/heat-illness percentiles and overnight recovery, and **Copernicus `UTCI`** models human physiological thermoregulation including mean radiant temperature. Always report which index and exposure assumption (`sunlit` vs `shaded`, `°C`/`°F` vs categorical `0–4`) applies.

## When to Use

- Extract CONUS 2.5 km gridded **Apparent Temperature (`APTMP`, `aptmp`)** and 2 m air temperature (`TMP`, `2t`) from NOAA **NBM (`blend`)** GRIB2 files via `.idx` byte-range requests.
- Distinguish shaded NWS Heat Index / Wind Chill formulas from direct-sun `WBGT`, climatological `HeatRisk`, and physiological `UTCI`.
- Locate global historical **UTCI** (`ERA5-HEAT`) datasets on Copernicus Climate Data Store (`CDS`).

## Prerequisites

- `eccodes` / `cfgrib` + `numpy` for reading NOAA NBM GRIB2 messages; free CDS credentials (`cdsapi`) if fetching historical UTCI archives.
- Check [heat stress and biometeorology sources](references/heat-stress-sources.md), standalone Python helpers in [heat stress recipes](references/heat-stress-recipes.md), and [NWS Heat Index guidance](https://www.weather.gov/safety/heat-index).

## Instructions

1. **Resolve thermal metric, exposure assumptions, and units.**
   - Identify whether the user needs: (a) empirical **Apparent Temperature** (`NBM APTMP` = Wind Chill in cold regimes, Heat Index in warm regimes, `K` -> `°C`/`°F`), (b) solar-inclusive **WBGT**, (c) local percentile **HeatRisk** (`0` None to `4` Extreme, not a temperature), or (d) physiological **UTCI** (`ERA5-HEAT`).
   - Flag explicitly when shaded air temperature/RH differs sharply from wind chill in cold blasts (`-11 °C` offset observed on Dec 8, 2026) or sunlit globe temperatures in heat waves.
2. **Subset NOAA NBM (`blend`) via `.idx` HTTP Range requests.**
   - Use **AWS `https://noaa-nbm-grib2-pds.s3.amazonaws.com/`** (`blend.YYYYMMDD/HH/core/`) or **NOAA NOMADS** (`https://nomads.ncep.noaa.gov/pub/data/nccf/com/blend/prod/`); note the distinct bucket name **`noaa-nbm-grib2-pds`** for `.grib2` + `.idx` vs generic landing links (`noaa-nbm-pds` core paths returned empty during direct prefix probes).
   - Inspect `blend.tHHz.core.fFFF.co.grib2.idx` (`co` = CONUS `2345×1597` Lambert grid), match `:APTMP:2 m above ground:` and `:TMP:2 m above ground:` (note `WBGT` does not appear directly in standard `.core` files), fetch only their byte offsets via HTTP `Range` (`206`), and decode `K` -> `°C` / `°F`.
3. **Check NWS HeatRisk, Wind Chill, & Heat Index guidance.**
   - Consult [NOAA WPC HeatRisk](https://www.wpc.ncep.noaa.gov/heatrisk/) for 7-day local risk tiers (`0–4`) accounting for consecutive warm nights and seasonal acclimation.
   - Reference [NWS Heat Index](https://www.weather.gov/safety/heat-index) (`>= 80 °F` / `>= 40% RH`) and [NWS Cold Wind Chill Chart](https://www.weather.gov/safety/cold-wind-chill-chart) (`<= 50 °F` & `> 3 mph` wind) so empirical regressions are never extrapolated outside their calibrated validity domain.
4. **Route global historical biometeorology to Copernicus UTCI (`ERA5-HEAT`).**
   - For historical physiological thermal comfort (`1940–present` global `0.25°` NetCDF/GRIB incorporating ERA5 mean radiant temperature, humidity, and 10 m wind), use [Copernicus Derived UTCI Historical](https://cds.climate.copernicus.eu/datasets/derived-utci-historical) (free CDS registration required).

## Example

**Request:** Compare NOAA NBM CONUS `2 m` Apparent Temperature (`APTMP`) against `2 m` Air Temperature (`TMP`) for `2026-12-08 12Z f001` (valid `13Z`).

1. **Discovered & Subsetted NBM `.idx` (`blend.t12z.core.f001.co.grib2.idx`, `154` lines; confirmed on both `NOMADS` & AWS `noaa-nbm-grib2-pds`):**
   - `:APTMP:2 m above ground:` (`Range: 0-2273300`, **`2,273,301 bytes`**, `206`, `SHA-256 dda960e9...`).
   - `:TMP:2 m above ground:` (`Range: 127826091-129880035`, **`2,053,945 bytes`**, `206`, `SHA-256 8e7511a8...`).
2. **Decoded Comparison (`2345 × 1597` CONUS grid):**
   - `2 m` Air Temperature (`2t`): `250.20` to `301.10 K` (**`-22.95` to `+27.95 °C`**).
   - `2 m` Apparent Temperature (`aptmp`): `239.20` to `304.40 K` (**`-33.95` to `+31.25 °C`**) — capturing **`11.0 °C` wind-chill cooling** across northern winter air masses and **`+3.3 °C` apparent warming** across warm/humid southern zones!

See [heat stress recipes](references/heat-stress-recipes.md) for standalone Python NWS Rothfusz Heat Index, NWS Wind Chill, Stull (2011) wet-bulb, simplified vs. outdoor WBGT, UTCI, and NBM `APTMP`/`TMP` `.idx` helpers.

## Limitations

- Standard NBM `.core` GRIB2 files include `APTMP` (`Heat Index` / `Wind Chill` blend) rather than solar-exposed `WBGT` grids.
- NWS HeatRisk categories (`0–4`) depend on local health percentiles and cannot be derived deterministically from a raw `T`/`RH` grid alone.
- Historical global UTCI grids (`derived-utci-historical`) require an authenticated Copernicus CDS client configuration.
