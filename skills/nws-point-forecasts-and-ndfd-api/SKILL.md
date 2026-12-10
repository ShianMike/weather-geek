---
name: nws-point-forecasts-and-ndfd-api
description: Retrieve and decode NOAA National Weather Service (NWS) point forecasts, quantitative NDFD gridpoints (forecastGridData), zone/county/marine GeoJSON boundaries, latest station observations, WFO office headlines, NBM/GFS MOS text guidance (NBH/NBS/NBE/NBX/MAV/MEX and post-Nov-3-2026 retired NAM MOS MET), and IEM BUFKIT sounding profiles. Use when resolving coordinates via api.weather.gov/points, expanding ISO-8601 duration grid series, resolving geometry-null UGC alerts via /zones, fetching NBM/MOS station guidance, or pulling BUFKIT vertical profiles.
metadata:
  source: self
  source_type: self
  risk: safe
---

# NWS Point Forecasts, NDFD Gridpoints, Zone Geometries, and MOS/BUFKIT Guidance

Retrieve official U.S. point forecasts, quantitative National Digital Forecast Database (NDFD) time series, forecast/county/fire/marine zone polygons, WFO office metadata and headlines, station observations, NBM/GFS MOS text guidance, and BUFKIT model forecast soundings.

## Overview

`https://api.weather.gov` maps any U.S. latitude/longitude to a 2.5 km NDFD grid cell (`{gridId}/{gridX},{gridY}`), 12-hour text forecasts (`/forecast`), hourly text forecasts (`/forecast/hourly`), raw quantitative grid values (`forecastGridData`), nearby surface stations (`/stations`), and forecast/county/fire/coastal/offshore zone polygons (`/zones/{type}/{ugc}`). Complementing the NWS API, **NOAA NOMADS** and **Iowa Environmental Mesonet (IEM)** expose operational **National Blend of Models (NBM)** and **GFS MOS** text/JSON station guidance (`NBH`, `NBS`, `NBE`, `NBX`, `MAV`, `MEX`), historical pre-retirement **NAM MOS (`MET`)** archives (retired **November 3, 2026** per `SCN26-47`), and **BUFKIT** forecast sounding profiles (`GFS`, `HRRR`, `NAM`, `RAP`).

## When to Use

- Resolve coordinates (`lat,lon`) to the responsible WFO (`cwa`), NDFD grid (`gridId`, `gridX`, `gridY`), forecast/county/fire zone URIs, and nearest radar (`radarStation`).
- Extract numeric NDFD time series (`temperature`, `probabilityOfPrecipitation`, `quantitativePrecipitation`, `windGust`, `hazards`, etc.) from `forecastGridData` with proper **ISO-8601 duration** expansion (`PT1H`, `PT6H`, `P4D`) and `wmoUnit:*` conversions.
- Fetch exact GeoJSON polygons from `/zones/{type}/{ugc}` when `/alerts/active` returns `geometry: null`.
- Pull `/stations/{id}/observations/latest` (checking `qualityControl` codes and `null` sensors), `/offices/{cwa}/headlines`, and `/glossary` definitions.
- Retrieve operational **NBM** (`NBH`, `NBS`, `NBE`, `NBX`) and **GFS MOS** (`MAV`, `MEX`) guidance or historical **NAM MOS** (`MET`), plus **BUFKIT** vertical forecast soundings.

For raw NWS warning/watch/discussion bulletins (`AFD`, `TOR`, `FFW`, `SWOMCD`, `FFGMPD`, `RVF` SHEF, `CLI`, `PFM`) and IEM AFOS/VTEC/SBW archives, see [NWS text products and discussions](../nws-text-products-and-discussions/SKILL.md); for full MTArchive/PSU raw `.buf` parsing, winter DGZ/Bourgouin/Cobb diagnostics, and Skew-T/overview plotting, see [BUFKIT forecast soundings](../bufkit-forecast-soundings/SKILL.md); for international CAP 1.2 alerts, see [weather alerts and warnings](../weather-alerts-and-warnings/SKILL.md); for radiosonde/Skew-T diagnostics, see [upper-air sounding analysis](../upper-air-sounding-analysis/SKILL.md); and for raw 3D GRIB2 model grids (`RRFS`, `REFS`, `GFS`, `HRRR`), see [weather model runs](../weather-model-runs/SKILL.md).

## Prerequisites

- HTTP client (`requests`) sending a descriptive **`User-Agent`** header (required by `api.weather.gov`).
- Target coordinates rounded to **4 decimal places** (`35.2226,-97.4395`; `api.weather.gov` redirects excess precision) and/or 4-character ICAO station (`KOKC`, `KDSM`, `KOUN`).
- Review schema details, `wmoUnit:*` tables, zone prefixes, and MOS/BUFKIT rules in [NDFD, zones, and MOS guide](references/ndfd-and-mos-guide.md), and standalone Python parsers/validators in [NDFD, ACIS, and MOS Python recipes](references/ndfd-point-recipes.md).

## Instructions

1. **Resolve the point via `/points/{lat:.4f},{lon:.4f}` (`Accept: application/geo+json`).**
   - Extract `properties.cwa`, `gridId`, `gridX`, `gridY`, `forecastZone`, `county`, `fireWeatherZone`, `radarStation`, `forecast`, `forecastHourly`, `forecastGridData`, and `observationStations`.
   - Call `/offices/{cwa}` and `/offices/{cwa}/headlines` for active WFO news/summary headlines (may return empty `@graph` when no news headline is posted), and `https://mesonet.agron.iastate.edu/api/1/nws/centers_for_point.json?lon=...&lat=...` when you also need the responsible **RFC** and **CWSU**.
2. **Decode quantitative `forecastGridData` vs. `/forecast` & `/forecast/hourly`.**
   - Use `/forecast` (`14` 12-h periods) or `/forecast/hourly` (`156` hourly periods) for pre-formatted NWS narrative/display values (`°F`, `shortForecast`).
   - Use **`forecastGridData`** (`/gridpoints/{gridId}/{gridX},{gridY}`) for exact numeric series: expand every entry's `validTime` (`<ISO8601_start>/<ISO8601_duration>`, e.g., `2026-12-09T00:00:00+00:00/PT1H`, `PT6H`, or `P4D`) across the interval it spans, convert **`wmoUnit:*`** units explicitly (`degC`, `km_h-1`, `mm`, `percent`), and guard against `null` values (`value is None`).
3. **Resolve zone polygons via `/zones/{type}/{ugc}` and verify latest station obs.**
   - Fetch `forecastZone` (`/zones/forecast/{zoneId}`), `county` (`/zones/county/{fips}`), and `fireWeatherZone` (`/zones/fire/{zoneId}`) directly from the URLs in `/points`.
   - For marine alerts (`geometry: null`), test `/zones/coastal/{ugc}` (e.g. `GMZ755`, `PZZ251`) and `/zones/offshore/{ugc}` (`GMZ040`); `/zones/forecast/{ugc}` and `/zones/marine/{ugc}` also resolve standard coastal zones (`PZZ251`), whereas non-polygon marine synopsis zones (`GMZ700`) return `HTTP 404`.
   - Query `/stations/{stationId}/observations/latest` and check each property's `qualityControl` flag (`'V'` verified vs `'Z'` missing/unchecked) before rejecting `None` fields (`barometricPressure`, `windGust`, `precipitationLastHour` are often `None` on routine automated reports).
4. **Retrieve NBM/GFS MOS guidance and BUFKIT profiles (accounting for Nov 3, 2026 `NAM MOS` retirement).**
   - **Live NBM & GFS MOS:** Fetch NOMADS raw text (`nomads.ncep.noaa.gov/pub/data/nccf/com/blend/prod/blend.YYYYMMDD/HH/text/blend_nb{h,s,e,x}tx.tHHz` and `gfs_mos/prod/gfs_mos.YYYYMMDD/mdl_gfsmav.tHHz`, `mdl_gfsmex.tHHz`), IEM AFOS (`MAVOKC`, `MEXOKC`, `NBHOKC`, `NBSOKC`, `NBEOKC`), or IEM JSON `/api/1/mos.json?station=KOKC&model=GFS|NBS`. Watch for `-88` ceiling/cloud-base sentinels (`cig=-88`, `lcb=-88` = unlimited/clear in `NBS`).
   - **Retired `NAM MOS` (`MET`):** Following NOAA `SCN26-47` (**November 3, 2026**), `nomads.ncep.noaa.gov/pub/data/nccf/com/nam_mos/prod/` and IEM `mos.json?model=NAM` in December 2026 return `HTTP 404`; query `mos.json?station=KOKC&model=NAM&runtime=2024-05-06T12:00Z` for pre-retirement records.
   - **BUFKIT soundings:** Query `https://mesonet.agron.iastate.edu/api/1/nws/bufkit.json?station={ICAO}&model={GFS|HRRR|NAM|RAP}` and read **`profiles`** (`levels` list with `PRES`, `TMPC`, `DWPC`, `DRCT`, `SKNT`, `HGHT`, `OMEG`), noting `source.url` points to raw MTArchive `.buf` files.

## Example

Verified (December 9, 2026; exact URLs, SHA-256 checksums, and replay in [verified point samples](references/verified-point-samples.md), and Python expansion/MOS helpers in [NDFD, ACIS, and MOS Python recipes](references/ndfd-point-recipes.md)):

1. **Norman, OK (`/points/35.2226,-97.4395` -> `OUN/100,83`):**
   - Resolved `cwa='OUN'`, `radarStation='KTLX'`, `/forecast` (`14` periods, `Today 56 °F Sunny`), `/forecast/hourly` (`156` periods), and `forecastGridData` (`276,598 B`, `temperature` `158` `wmoUnit:degC` steps `8.333 °C`, `probabilityOfPrecipitation` `12` steps incl. `P4D`, `quantitativePrecipitation` `34` `PT6H` steps, `windGust` `118` `wmoUnit:km_h-1` steps, `hazards` `0` active).
   - Decoded `/stations/KOUN/observations/latest` (`temperature=2 °C`, `qualityControl='V'`; `barometricPressure=None`, `qualityControl='Z'`), zones `/zones/forecast/OKZ029`, `/zones/county/OKC027`, `/zones/fire/OKZ029`, marine `/zones/coastal/GMZ755` & `/zones/offshore/GMZ040`, `/offices/TSA/headlines` (`1` Dec 5–6 tornado headline), and `/glossary` (`3,183` terms).
2. **NBM/MOS & BUFKIT (`KOKC` & `KDSM`):**
   - Verified NOMADS `blend_nbhtx.t06z` (`HTTP 206` range), `gfs_mos.20261209/` (`mdl_gfsmav.t06z`, `mdl_gfsmex.t00z`), `nam_mos/prod/` **`HTTP 404`**; IEM `/api/1/mos.json` (`KOKC GFS` `21` steps, `NBS` `23` steps with `cig=-88`, `NAM 2024-05-06` `21` steps `HTTP 200` vs `NAM 2026-12-08` **`HTTP 404`**); and IEM `bufkit.json` (`KDSM GFS` `62` levels, `KOKC HRRR` `50` levels).

## Limitations

- `MAV`, `MEX`, `MET`, `NBH`, `NBS`, `NBE`, and `NBX` are **not** indexed under `api.weather.gov/products/types`, and `tgftp.nws.noaa.gov/SL.us008001/DF.an/DC.mos/` returned `HTTP 403` — use NOMADS `blend/prod/` + `gfs_mos/prod/` or IEM AFOS/`mos.json` instead.
- `api.weather.gov` redirects non-4-decimal coordinates and rejects marine synopsis zone IDs (`GMZ700`) with `HTTP 404`; always check `Content-Type` (`application/geo+json` vs `application/problem+json`).
- Historical `MAVOKC`/`NBHOKC`/`METSC1` AFOS lookups returned `0` hits on `2024-05-06`; use IEM `/api/1/mos.json` for historical decoded MOS tables.
