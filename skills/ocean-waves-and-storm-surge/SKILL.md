---
name: ocean-waves-and-storm-surge
description: Retrieve and decode gridded ocean wave spectra forecasts (NOAA GFS-Wave via GRIB2 byte-range), global storm surge and total water levels (NOAA STOFS-2D-Global NetCDF), and daily global sea surface temperatures (NOAA OISST v2.1 CDR NetCDF4), plus NHC tropical surge guidance. Use when distinguishing total water level from surge residual, converting OISST 0-360 longitudes, or masking land/dry vertices.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Ocean Waves and Storm Surge

Retrieve gridded ocean wave heights, hydrodynamic storm-surge water levels, and daily SST climate data records while preserving fill/dry-node masks, `0–360°` longitude grids, and combined vs. surge-only water level variables.

## Overview

Oceanic and coastal forecast requests involve distinct physical products: wind-wave/swell spectra (`GFS-Wave` `HTSGW` & `SWELL` on ocean-only GRIB2 bitmaps), hydrodynamic water-level forecasts (`STOFS-2D-Global` `cwl` combined water level vs `swl` non-tidal surge residual vs `htp` harmonic tide on unstructured ADCIRC station/mesh outputs), and L4 gap-filled Sea Surface Temperature (`OISST v2.1` daily NetCDF4 with preliminary vs final CDR tags). For in-situ coastal tide gauge verification (`MLLW`/`NAVD`) and NDBC wave buoys, pair with [marine buoy and tide observations](../marine-buoy-and-tide-observations/SKILL.md).

## When to Use

- Extract gridded significant wave height (`HTSGW`) or primary swell (`SWELL`) fields from NOAA **GFS-Wave** via `.idx` HTTP Range requests.
- Download and decode **NOAA STOFS-2D-Global** station (`points.cwl.nc`, `points.swl.nc`, `points.htp.nc`) or regional GRIB2 storm surge and total water levels.
- Retrieve daily global `0.25°` Sea Surface Temperature and SST anomalies from **NOAA OISST v2.1** (`_preliminary.nc` vs final CDR).
- Locate official NOAA **NHC Storm Surge** (`SLOSH` / `P-Surge`) advisories for landfalling tropical cyclones.

## Prerequisites

- `eccodes` / `cfgrib` for GFS-Wave GRIB2 messages and `netCDF4` / `numpy` for STOFS and OISST NetCDF4 files.
- See [wave, surge, and SST sources](references/wave-surge-sources.md), standalone Python helpers in [wave and surge recipes](references/wave-surge-recipes.md), and [NOAA STOFS-2D AWS registry](https://registry.opendata.aws/noaa-gestofs/).

## Instructions

1. **Resolve variable, product tier, and datum/longitude conventions.**
   - **Wave spectra vs. surge vs. SST:** Keep `HTSGW` (total combined wind-sea + swell significant wave height, `m`) separate from partitioned `SWELL`; keep **STOFS `cwl`** (combined total water level including tide + surge + subtidal anomaly) separate from **`swl`** (non-tidal surge residual) and **`htp`** (astronomical harmonic tide).
   - Check grid/datum traps early: OISST uses `0.125°..359.875°` longitudes and `1971–2000` climatology baselines for `anom`; STOFS `points.cwl.nc` leaves inline `datum=None` on `zeta` (`units='m'`).
2. **Subset NOAA GFS-Wave via `.idx` HTTP Range requests.**
   - Query `https://noaa-gfs-bdp-pds.s3.amazonaws.com/?list-type=2&prefix=gfs.YYYYMMDD/HH/wave/gridded/` using the exact domain prefix (e.g., `gfswave.t00z.global.0p25.f000` or `arctic.9km` — `arctic.9km` sorts alphabetically ahead of `global.0p25`).
   - Match `:HTSGW:surface:` (`swh`) and `:SWELL:1 in sequence:` (`shts`), fetch via HTTP `Range`, and filter `missingValue` (`9999`) land/sea-ice pixels before computing wave maxima.
3. **Decode NOAA STOFS-2D-Global station/field NetCDF carefully.**
   - List `https://noaa-gestofs-pds.s3.amazonaws.com/?list-type=2&prefix=stofs_2d_glo.YYYYMMDD/` — full triangular mesh outputs (`fcst1.222.nc`, `pressfc.nc`) reach `10–12+ GB`; download `stofs_2d_glo.tHHz.points.cwl.nc` (~`25 MB`, `1,687` stations) or `points.swl.nc` / `points.htp.nc` / `surf.61.nc` for fast point water-level checks.
   - Mask dry/sentinel vertices (`_FillValue=-99999.0`, `dry_Value=-99999.0`, and extreme unmasked artifacts near `-99998.8` or `> 20 m`) and verify against [NOAA CO-OPS](https://api.tidesandcurrents.noaa.gov/api/prod/) gauge observations when citing coastal flood elevations.
4. **Retrieve NOAA OISST v2.1 CDR (`_preliminary` vs. final) and NHC surge guidance.**
   - List `https://noaa-cdr-sea-surface-temp-optimum-interpolation-pds.s3.amazonaws.com/?list-type=2&prefix=data/v2.1/avhrr/YYYYMM/`. Record whether files carry **`_preliminary.nc`** (~14-day interim latency window) vs finalized CDR filenames.
   - Unpack `sst` and `anom` (`(1, 1, 720, 1440)` in `°C`) cleanly over valid ocean cells (`~691,150 / 1,036,800`), shifting `lon > 180` if joining to `[-180, 180]` grids. Route tropical cyclone storm-surge probability graphics to [NHC Storm Surge](https://www.nhc.noaa.gov/surge/).

## Example

**Request:** Verify global wave heights (`GFS-Wave`), ADCIRC water-level points (`STOFS-2D-Global`), and `0.25°` SST (`OISST v2.1`) for Dec 5–8, 2026.

1. **GFS-Wave (`2026-12-08 00Z f000`):**
   - `gfswave.t00z.global.0p25.f000.grib2` `HTSGW` Range `3051706–3481235` (`429,530 bytes`, `HTTP 206`): `(721, 1440)` global grid, valid ocean `HTSGW` **`0.000` to `12.230 m`**.
   - `gfswave.t00z.arctic.9km.f000.grib2` (`1006×1006`): `HTSGW` `0.000–8.450 m` (`255,636` ocean cells) & `SWELL` (`shts`) `0.050–7.080 m` (`mv=9999`).
2. **STOFS-2D-Global (`2026-12-08 00Z`):**
   - `stofs_2d_glo.t00z.points.cwl.nc` (`25,231,796 bytes`, `1860 × 1687`, `units='m'`): normal percentiles `p0.1 = -2.711 m` to `p99.9 = +3.736 m`, with unmasked boundary/dry outliers spanning `-99998.800` to `137.242 m`.
3. **OISST v2.1 (`2026-12-05_preliminary.nc`):**
   - `1,555,674 bytes` (`SHA-256 3acdb5f3...`), `(1, 1, 720, 1440)`, `lon=[0.125, 359.875]`: `691,150` ocean cells, **`sst = -1.80` to `+32.42 °C`**, **`anom = -7.63` to `+8.18 °C`**.

See [wave and surge recipes](references/wave-surge-recipes.md) for executable Python GFS-Wave `HTSGW`/`SWELL` `.idx` selectors, STOFS-2D `points.cwl.nc` dry/outlier masking and `cwl - htp` decomposition, and OISST `0–360°` longitude rolling.

## Limitations

- STOFS-2D-Global full-mesh NetCDF files (`10+ GB`) are impractical for interactive single-turn downloads; prefer `points.*.nc` (`~25 MB`) or regional GRIB2 domains (`alaska`, `conus.east`, `conus.west`).
- STOFS `points.cwl.nc` does not declare a datum attribute inline (`datum=None`) and requires filtering out `-99999.0` dry/fill sentinels and unmasked coastal boundary extremes before reporting maxima.
- Recent 14 days of NOAA OISST v2.1 carry `_preliminary.nc` status and are subject to minor adjustment upon final CDR release.
