---
name: climate-projections-and-cmip6
description: Retrieve and verify downscaled climate projections (NASA NEX-GDDP-CMIP6 S3), native CMIP6 Zarr archives (AWS s3://cmip6-pds), and NOAA Atlas 14 precipitation frequency IDF estimates (PFDS CSV API). Use when handling _v2.0.nc bias-corrected file revisions, non-standard noleap/360_day calendars, or PDS (ARI) vs AMS (AEP) extreme rainfall duration tables and Pacific Northwest coverage gaps.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Climate Projections and CMIP6

Discover, decode, and compare CMIP6 future climate scenarios and extreme precipitation frequency estimates while preventing version mix-ups (`_v2.0.nc`), calendar-length distortions (`noleap`/`360_day`), single-year cherry-picking, and partial-duration vs. annual-maximum frequency mismatches.

## Overview

Long-range climate design queries bridge global Earth system model projections and stationary historical intensity-duration-frequency (IDF) baselines. **NASA NEX-GDDP-CMIP6** provides bias-corrected, `0.25°` daily CMIP6 downscaling (`tasmax`, `tasmin`, `pr`, etc.) on AWS S3, **AWS `cmip6-pds`** serves native CMIP6 Zarr archives indexed by `pangeo-cmip6.csv`, and **NOAA Atlas 14 PFDS** delivers U.S. precipitation frequency depths and intensities by duration and return period (`fe_text.csv` / `fe_text_mean.csv`). Pair observed historical baselines with [reanalysis and gridded climate datasets](../reanalysis-and-gridded-climate-datasets/SKILL.md) and 1991–2020 station baselines in [climate normals and drought indices](../climate-normals-and-drought-indices/SKILL.md).

## When to Use

- Download annual `0.25°` daily CMIP6 SSP projections (`SSP1-2.6`, `SSP2-4.5`, `SSP3-7.0`, `SSP5-8.5`) from `s3://nex-gddp-cmip6` and aggregate 20–30 year climatological deltas relative to a historical baseline.
- Locate native CMIP6 multi-model Zarr stores via `s3://cmip6-pds/pangeo-cmip6.csv`.
- Retrieve NOAA Atlas 14 point precipitation frequency depth (`inches`/`mm`) or intensity (`in/hr`) tables across `5-min` to `60-day` durations and compare Partial Duration Series (`PDS` ARI) vs. Annual Maximum Series (`AMS` AEP).

## Prerequisites

- Python packages: `requests`, `netCDF4`, `numpy` (`zarr` / `xarray` for native `cmip6-pds` Zarr access).
- Review [CMIP6 and extreme rainfall sources](references/cmip6-idf-sources.md), standalone Python helpers in [CMIP6 and IDF recipes](references/cmip6-idf-recipes.md), and [NOAA Atlas 14 PFDS](https://hdsc.nws.noaa.gov/pfds/).

## Instructions

1. **Enforce NEX-GDDP-CMIP6 versioning, units, and calendar checks.**
   - List `https://nex-gddp-cmip6.s3-us-west-2.amazonaws.com/?list-type=2&prefix=NEX-GDDP-CMIP6/<MODEL>/<SSP>/<MEMBER>/<VAR>/` before constructing download keys: BOTH unversioned `.nc` and revised `_v2.0.nc` files coexist in the same prefix. Always prefer `_v2.0.nc` when present.
   - Read `time.calendar`: models vary between `proleptic_gregorian`/`standard` (`365`/`366` days), `noleap` (`365` days), and `360_day` (`360` days, for example `UKESM1-0-LL`). Normalize annual day counts or seasonal windows using each model's native calendar rather than assuming 365 days.
   - Check units (`tasmax` in `K` -> `K - 273.15` for `°C`; `pr` in `kg m⁻² s⁻¹` -> `× 86400` for `mm day⁻¹`) and longitudes (`[0.125..359.875]`). Aggregate across >= 20–30 years and multiple GCMs instead of citing a single model-year as a climate trend.
2. **Navigate `s3://cmip6-pds` using its master catalog.**
   - Search `https://cmip6-pds.s3.amazonaws.com/pangeo-cmip6.csv` (`83.97 MB`, supports HTTP `206` reads) to resolve exact `zstore` URIs (`s3://cmip6-pds/CMIP6/<activity>/<institution>/<source>/<experiment>/<member>/<table>/<var>/<grid>/<version>/`).
3. **Fetch NOAA Atlas 14 PFDS CSV tables accurately and flag coverage gaps.**
   - Use `https://hdsc.nws.noaa.gov/cgi-bin/hdsc/new/fe_text.csv?lat=<LAT>&lon=<LON>&data=<depth|intensity>&units=<english|metric>&series=pds` for **PDS (ARI)**. Note that `fe_text.csv` returns `Content-Type: text/html` and prepends metadata header lines before the `PRECIPITATION FREQUENCY ESTIMATES` block.
   - For **AMS (AEP)** estimates, use `fe_text_mean.csv?...&series=ams` (querying `fe_text.csv?...&series=ams` returns `<b>ERROR input type</b>`, and combining `&series=pds&type=ams` returns HTTP `500`). Remember `PDS > AMS` at short return periods (`2-yr` / `1/2 AEP`) and converges at `>= 100-yr`.
   - Check for `Error 3.0: Selected location is not within a project area` (Washington, Oregon, Idaho, Montana, and Wyoming await NOAA Atlas 15).

## Example

**Request:** Compare `NEX-GDDP-CMIP6` model calendars (`ACCESS-CM2` vs. `UKESM1-0-LL`) and retrieve Boulder, CO (`40.015, -105.2705`) NOAA Atlas 14 PDS vs. AMS `24-hr` precipitation depths on December 8, 2026 (+ local verify).

1. **NEX-GDDP-CMIP6 (`s3://nex-gddp-cmip6`):**
   - Prefix listing confirmed coexisting `..._2015.nc` (`244,371,963 B`) and `..._2015_v2.0.nc` (`247,692,873 B`, SHA-256 `8ea2dd26...`).
   - `ACCESS-CM2` `ssp245` `r1i1p1f1` `tasmax` `2015_v2.0.nc` decoded `(365, 600, 1440)` (`units='K'`, `calendar='proleptic_gregorian'`), yielding `(39.875°N, 254.875°E)` annual mean `291.33 K` (`18.18 °C`) and max `35.14 °C`; `UKESM1-0-LL` `2015_v2.0.nc` (`244,307,225 B`, SHA-256 `6ff817ba...`) decoded `calendar='360_day'` (`360` time steps).
2. **CMIP6-PDS:** HTTP `Range` (`206`) on `pangeo-cmip6.csv` (`83,974,211 B`) verified `CMIP6/ScenarioMIP/...` Zarr paths.
3. **NOAA Atlas 14 (`Volume 8 Version 2`, `40.015, -105.2705`):**
   - **PDS (`fe_text.csv`, `4,169 B`, SHA-256 `5b0fc251...`):** `24-hr` = **`2.06 in`** (`2-yr`), **`3.25 in`** (`10-yr`), **`5.49 in`** (`100-yr`), **`8.21 in`** (`1000-yr`); `60-min` intensity (`fe_text.csv?data=intensity`, `4,497 B`) = `0.773`, `1.29`, `2.43`, and `4.01 in/hr`.
   - **AMS (`fe_text_mean.csv`, `1,536 B`, SHA-256 `79e44909...`):** `24-hr` = **`1.87 in`** (`1/2 AEP`), **`3.21 in`** (`1/10`), converging to **`5.49 in`** (`1/100`) and **`8.21 in`** (`1/1000`).
   - **Seattle test (`47.6062, -122.3321`):** returned `Error 3.0: Selected location is not within a project area`.

See [CMIP6 and IDF recipes](references/cmip6-idf-recipes.md) for standalone Python `_v2.0.nc` key deduplication, `cftime` `360_day` vs `proleptic_gregorian` normalization, Pangeo CMIP6 filtering, and Atlas 14 PDS/AMS CSV parsing.

## Limitations

- Single-year NEX-GDDP-CMIP6 samples illustrate file schema only; engineering or policy projections require multi-decadal averages (`>= 20–30 yr`) and multi-GCM ensemble spreads.
- NOAA Atlas 14 excludes the five Pacific Northwest states (WA, OR, ID, MT, WY), assumes historical climate stationarity (addressed by the upcoming NOAA Atlas 15), and throws `<b>ERROR input type</b>` if `series=ams` is passed to `fe_text.csv` instead of `fe_text_mean.csv`.
- Browser-hosted climate portals such as the IPCC WGI Interactive Atlas returned `HTTP 403` to automated scripted GET requests; use `s3://nex-gddp-cmip6` and `s3://cmip6-pds` for reproducible machine pipelines.
