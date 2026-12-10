---
name: marine-buoy-and-tide-observations
description: Retrieve and verify marine buoy meteorology, wave spectra, coastal water levels, harmonic tide predictions, and ocean profiles from NOAA NDBC, NOAA CO-OPS, Argo GDAC, and Copernicus Marine. Use when converting water-level datums (MLLW vs NAVD), computing storm surge residuals, handling NDBC missing-value sentinels, or decoding Argo CTD flags.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Marine Buoy and Tide Observations

Retrieve buoy wave/meteorological records, coastal water levels and tide predictions, and ocean CTD profiles while preserving datums, missing-value sentinels, and quality flags.

## Overview

Marine observations split across coastal tide gauges referenced to vertical datums (`MLLW`, `MSL`, `NAVD`), moored buoys and C-MAN stations (`NDBC`) with distinct real-time vs. historical missing-value encodings, and autonomous deep-ocean profiling floats (`Argo`). Mixing datums, failing to filter NDBC numeric sentinels in historical archives, or confusing Argo real-time vs. delayed-mode arrays creates silent errors.

## When to Use

- Fetch live (`realtime2`) or yearly archive (`historical/stdmet`) buoy wind, pressure, air/sea temperature, and wave height/period/direction from NOAA NDBC.
- Retrieve NOAA CO-OPS `water_level` observations and harmonic `predictions`, convert between `MLLW` and `NAVD`, verify `q` (`p` vs `v`) status, or compute non-tidal surge residuals.
- Download and decode open-ocean `PRES` (`dbar`), `TEMP` (`°C`), and `PSAL` (`PSU`) profiles from Argo GDAC NetCDF files.
- Route European/global multi-platform in-situ marine queries to Copernicus Marine In Situ TAC.

## Prerequisites

- Standard HTTP client (`urllib.request`) plus `gzip` and `netCDF4` / `numpy` for historical NDBC `.txt.gz` files and Argo NetCDF profiles.
- Reference [marine observation sources](references/marine-sources.md), standalone Python helpers in [marine observation recipes](references/marine-recipes.md), [ocean waves and storm surge](../ocean-waves-and-storm-surge/SKILL.md) (for gridded GFS-Wave, STOFS-2D surge, and OISST v2.1), and [NDBC measurement & flag definitions](https://www.ndbc.noaa.gov/faq/measdes.shtml).

## Instructions

1. **Resolve station/float identifier, platform status, and vertical datum.**
   - **Buoys (NDBC):** Check active `station_table.txt` / `latest_obs.txt` before assuming a historic station ID still publishes in `realtime2/` (decommissioned or offline buoys return HTTP `404` under `realtime2/` even when multi-year archives exist).
   - **Tide gauges (CO-OPS):** Explicitly declare the requested datum (`MLLW`, `MSL`, `MHHW`, or `NAVD` — note the CO-OPS query parameter is `datum=NAVD`, not `NAVD88`). Never compare coastal water heights across gauges or inundation maps without verifying datum equality.
   - **Argo floats:** Use the geographic multi-profile directories (`geo/<basin>/YYYY/MM/YYYYMMDD_prof.nc`) for recent synoptic regional profiles, or inspect individual float DAC directories for full life histories (very old floats may omit salinity `PSAL`).
2. **Fetch records with exact feed-specific endpoints.**
   - **NOAA NDBC:** Fetch `https://www.ndbc.noaa.gov/data/realtime2/<STN>.txt` (~45-day rolling feed) or `https://www.ndbc.noaa.gov/data/historical/stdmet/<STN>h<YYYY>.txt.gz` for annual standard meteorological records.
   - **NOAA CO-OPS:** Query [CO-OPS Data API](https://api.tidesandcurrents.noaa.gov/api/prod/) (`datagetter?station=<ID>&product=water_level&datum=<DATUM>&time_zone=gmt&units=metric&format=json`) alongside `product=predictions` for tidal baseline removal.
   - **Argo GDAC:** Fetch without credentials from [Ifremer GDAC](https://data-argo.ifremer.fr/) (see [Argo GDAC access](https://argo.ucsd.edu/data/data-from-gdacs/)).
3. **Apply missing-value sentinels, unit conversions, and QC flags.**
   - **NDBC real-time vs. historical sentinels:** `realtime2` encodes missing fields as **`MM`**, whereas `historical/stdmet` uses numeric sentinels (`99.00` for wave height/period/tide, `999` for wind/wave direction, `99.0` for visibility/pressure tendency — note also `VIS` units `nmi` in `realtime2` vs `mi` in older historical headers). Parse both two-line `#` headers (`#YY ...` and `#yr ...`).
   - **CO-OPS QC:** Inspect `q` (`'p'` preliminary 6-minute telemetry vs `'v'` quality-controlled verified data) and `f` comma-separated flag bitfields (`1,0,0,0` vs `0,0,0,0`). Align `time_zone=gmt`, `datum`, and `units` before computing `residual = observed - prediction`.
   - **Argo NetCDF:** Inspect `DATA_MODE` (`'R'` real-time, `'A'` real-time adjusted, `'D'` delayed-mode QC), read `PRES_QC` / `TEMP_QC` / `PSAL_QC` (`'1'` = good, `'2'` = probably good), and convert `JULD` (days since `1950-01-01 00:00:00Z`). Prefer `*_ADJUSTED` variables when `DATA_MODE` is `'A'` or `'D'`.
4. **Route Copernicus requests and report gaps.**
   - [Copernicus Marine Service](https://marine.copernicus.eu/) distributes global NRT and reprocessed In Situ TAC NetCDF collections but requires free account authentication; keep NDBC, CO-OPS, and Argo as anonymous routes when coverage permits.

## Example

**Request:** Check live buoy wind/waves, verify `MLLW` vs `NAVD` offset and surge residual at The Battery, NY, and inspect a live Atlantic Argo CTD profile on December 8, 2026.

1. **NDBC (`44013` Boston & historical `2024`):**
   - `44013.txt` (`604,044 bytes`, `6,426` lines): at `2026-12-08 13:20 UTC`, `WDIR=260°`, `WSPD=8.0 m/s`, `WVHT=0.9 m`, `WTMP=10.2 °C`, `PRES=1018.6 hPa`, `VIS/PTDY/TIDE = MM` (note inactive `41002.txt` returned `404`).
   - `44013h2024.txt.gz` (`794,978 bytes`, `52,667` lines): row `2024-01-01 00:00 UTC` recorded missing waves as `WVHT=99.00 DPD=99.00 APD=99.00 MWD=999`.
2. **CO-OPS (`8518750`, The Battery):**
   - At `2026-12-08 13:48 GMT`: `water_level(MLLW) = 1.454 m` (`q='p'`, `f='1,0,0,0'`) vs `water_level(NAVD) = 0.608 m` -> datum difference `MLLW - NAVD = +0.846 m`; `predictions(MLLW) = 1.382 m` -> non-tidal residual `+0.072 m`.
   - Verified check on `2024-01-01 00:00 GMT` returned `0.589 m` (`q='v'`, `f='0,0,0,0'`).
3. **Argo (`geo/atlantic_ocean/2026/12/20261208_prof.nc`):**
   - `4,882,944 bytes`, `51` profiles (`28` `'R'`, `23` `'A'`); profile `0` (`platform=2904124`, `lat=25.045`, `lon=-95.428`): `PRES[0]=1.00 dbar`, `TEMP[0]=24.501 °C`, `PSAL[0]=36.751 PSU`, `TEMP_QC='111111'`, `PSAL_QC='111111'`.

See [marine observation recipes](references/marine-recipes.md) for executable Python NDBC `MM`/`99.00`/`999` parsing, spectral $H_{m0}$ integration, CO-OPS `MLLW - NAVD` residuals, and Argo `QC='1'` filtering.

## Limitations

- NDBC `realtime2` only hosts active stations over roughly a 45-day rolling window; historical missing sentinels (`99.00`/`999`/`99.0`) will silently corrupt means or maxima if left unmasked.
- CO-OPS recent 6-minute observations (`q='p'`) can contain unedited spikes or inferred (`f='1,...'`) values until monthly/annual verification (`q='v'`) completes.
- Copernicus Marine In Situ TAC requires authenticated credentials not present in anonymous runs.
