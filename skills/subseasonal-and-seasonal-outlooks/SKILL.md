---
name: subseasonal-and-seasonal-outlooks
description: Retrieve and interpret subseasonal-to-seasonal (S2S) probabilistic outlooks, NOAA CPC GIS shapefiles (6-10 day, 8-14 day, Week 3-4, Monthly, and Seasonal tercile probabilities with Equal Chances EC handling), Madden-Julian Oscillation (MJO) RMM and OMI phase indices, NOAA CFSv2 GRIB2 archives via HTTP Range, and ECMWF SEAS5 portals. Use when distinguishing Equal Chances (EC) from Normal tercile forecasts or checking MJO index freshness.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Subseasonal and Seasonal Outlooks

Retrieve and verify multi-week and seasonal temperature/precipitation tercile outlooks (`NOAA CPC`), MJO tropical forcing indices (`OMI`, `RMM`), coupled dynamical model runs (`NOAA CFSv2`), and `ECMWF SEAS5` seasonal charts while preventing tercile probability misreadings and stale MJO index lookups.

## Overview

Subseasonal-to-seasonal (`S2S`, weeks 2–6) and seasonal (`1–13+ months`) outlooks express **probabilistic tercile shifts** (`Above`, `Below`, `Normal`, or **`EC` Equal Chances**) relative to climatological 30-year terciles rather than deterministic values. **`EC` (`Prob=33%`) means climatological 33.3/33.3/33.3% odds with no forecast tilt**, NOT "Near-Normal" weather (an `Normal` polygon explicitly favors the middle third, such as `36%`, whereas `EC` leaves extreme warm/cold or wet/dry outcomes equally likely). Additionally, public legacy MJO `RMM` mirror links frequently go stale or return `404` (`bom.gov.au` `rmm.74toRealtime.txt` stopped on `2024-02-24` and legacy CPC `CLIVAR`/`obs_data` links returned `404` on December 8, 2026), making tail-date verification against live `NOAA PSL OMI` essential. Cross-link [ensemble forecasts and probabilities](../ensemble-forecasts-and-probabilities/SKILL.md) for medium-range EPS and [climate normals and drought indices](../climate-normals-and-drought-indices/SKILL.md) for ENSO (`ONI`) baselines.

## When to Use

- Download and decode **NOAA CPC** 6–10 Day, 8–14 Day, Week 3–4, Monthly, and multi-lead Seasonal GIS Shapefile ZIPs (`610temp_latest.zip`, `seasprcp_latest.zip`).
- Verify MJO propagation phase (`1–8`) and amplitude (`>= 1.0` active vs `< 1.0` weak/inside unit circle) across **NOAA PSL `OMI`**, **CPC Daily MJO (`proj_norm_order.ascii`)**, and historical **BoM `RMM`** records.
- Subset coupled dynamical seasonal forecasts from **NOAA CFSv2** (`s3://noaa-cfs-pds` and `NOMADS`) via `.idx` byte-range GRIB2 requests, or route European seasonal forecasts to **ECMWF SEAS5** / **Copernicus CDS**.

## Prerequisites

- `pyshp` (`shapefile`) + `zipfile` for CPC GIS `.zip` packages (`seasprcp_latest.zip` bundles 14 separate lead shapefiles plus KMLs); `eccodes` / `cfgrib` + `numpy` for CFSv2 GRIB2 messages.
- Review [subseasonal and seasonal sources](references/s2s-outlook-sources.md), standalone Python helpers in [S2S outlook recipes](references/s2s-outlook-recipes.md), and [NOAA CPC Long-Range Outlooks](https://www.cpc.ncep.noaa.gov/products/predictions/long_range/).

## Instructions

1. **Resolve lead window, tercile semantics, and CRS before parsing CPC GIS outlooks.**
   - Inspect [CPC 6–10 Day](https://www.cpc.ncep.noaa.gov/products/predictions/610day/), [CPC 8–14 Day](https://www.cpc.ncep.noaa.gov/products/predictions/814day/), [CPC Week 3–4](https://www.cpc.ncep.noaa.gov/products/predictions/WK34/), [CPC Long-Range Seasonal](https://www.cpc.ncep.noaa.gov/products/predictions/long_range/), and the [CPC GIS archive directory](https://ftp.cpc.ncep.noaa.gov/GIS/us_tempprcpfcst/).
   - Notice multi-lead seasonal packages such as `seasprcp_latest.zip` (`50.7 MB`) contain **multiple** named shapefiles (`lead1_DJF_prcp.shp` through `lead13_DJF_prcp.shp` and `lead14_Dec_prcp.shp`). Explicitly select the requested `lead<N>_<SEAS>_*.shp` rather than opening the first alphabetical member (`lead10_SON_*`), and inspect `.prj` (`GCS_North_American_1983`).
   - Distinguish `Cat == 'Normal'` (`Near-Normal` favored tercile) from `Cat == 'EC'` (`Equal Chances`, `Prob=33.0%` climatological unshifted terciles).
2. **Verify MJO index recency and missing-value codes.**
   - Always inspect the trailing dates of any fetched MJO file before computing recent composites: on December 8, 2026, legacy **BoM `rmm.74toRealtime.txt`** ended on `2024-02-24` (and legacy CPC `CLIVAR`/`obs_data` RMM links returned `404`), whereas **[NOAA PSL OMI](https://psl.noaa.gov/mjo/mjoindex/omi.1x.txt)** extended into `2026-06-24` and **[CPC `proj_norm_order.ascii`](https://www.cpc.ncep.noaa.gov/products/precip/CWlink/daily_mjo_index/proj_norm_order.ascii)** extended through `2026` (using `*****` for future forecast/missing slots and `999`/`1.E36` in historical RMM files).
3. **Subset NOAA CFSv2 GRIB2 and route ECMWF SEAS5.**
   - Query `https://noaa-cfs-pds.s3.amazonaws.com/` (`cfs.<YYYYMMDD>/<HH>/6hrly_grib_01/` or `monthly_grib_01/`) or [NOMADS CFS](https://nomads.ncep.noaa.gov/pub/data/nccf/com/cfs/prod/), inspect `.grb2.idx` lines (for example `:TMP:2 m above ground:anl:`), fetch HTTP `Range` (`206`), and decode global T126 Gaussian grids (`384 × 190`).
   - Route European multi-system seasonal charts and GRIB downloads to [ECMWF SEAS5 2 m Temperature Charts](https://charts.ecmwf.int/products/seasonal_system5_standard_2mtm) and [Copernicus CDS Seasonal Single Levels](https://cds.climate.copernicus.eu/datasets/seasonal-monthly-single-levels) (free CDS registration required).
4. **Report complete S2S provenance:** State `Fcst_Date` (issuance), `Start_Date`–`End_Date` or `Valid_Seas`, selected lead file (`lead1_DJF_prcp.shp`), tercile `Cat` + `Prob%` (`EC` vs `Normal`), MJO index name and trailing valid date, or CFSv2 cycle/member byte range and SHA-256.

## Example

**Request:** Decode NOAA CPC 6–10 Day temperature and Seasonal Lead-1 precipitation shapefiles, audit active MJO files, and subset a live NOAA CFSv2 `2 m` temperature message on December 8, 2026.

1. **CPC `610temp_latest.zip` (`3,358,288 B`, `SHA-256 ce516e88...`, `GCS_North_American_1983`):**
   - `25` polygons (`Fcst_Date=2026-12-07`, valid `2026-12-13` to `2026-12-17`): `Above: 14`, `Below: 8`, `Normal: 3` (`Prob=36.0%` on `Normal`, `33.0%+` on `Below`).
2. **CPC `seasprcp_latest.zip` (`50,717,058 B`, `SHA-256 c8ce0067...`, `14` lead shapefiles):**
   - Explicitly decoded `lead1_DJF_prcp.shp` (`DJF 2026-2027`, issued `2026-11-19`): `21` shapes (`Above: 8`, `Below: 9`, **`EC: 4` with `Prob=33.0%`**); contrast `lead10_SON_prcp.shp` (`SON 2027`, `7` shapes: `EC: 4`, `Below: 1`, `Above: 2`).
3. **MJO Freshness Audit:**
   - `bom.gov.au/climate/mjo/graphics/rmm.74toRealtime.txt` (`2,597,997 B`, `18,166` rows, `290` `999` rows) trailed off at **`2024-02-24`** (`RMM1=-0.00315`, `RMM2=0.12846`, `phase=7`, `amplitude=0.12850`).
   - `psl.noaa.gov/mjo/mjoindex/omi.1x.txt` (`452,893 B`, `12,959` rows) extended to **`2026-06-24`** (`amplitude=0.40105`), and CPC `proj_norm_order.ascii` (`354,323 B`, `3,579` lines) reached **`2026`** with `*****` placeholders.
4. **NOAA CFSv2 GRIB2 (`cfs.20261208/00/6hrly_grib_01/flxf2026120800.01.2026120800.grb2`):**
   - Parsed `.idx` line `37:2027315:d=2026120800:TMP:2 m above ground:anl:`, fetched `Range: bytes=2027315-2109607` (`82,293 B`, `HTTP 206`, `SHA-256 31a5adc1...`).
   - Decoded via `eccodes`: Gaussian `(384 × 190)` grid, `shortName='2t'`, `units='K'`, `min=233.811 K`, `max=313.957 K`.

See [S2S outlook recipes](references/s2s-outlook-recipes.md) for standalone Python CPC `EC` vs `Normal` tercile decoding, `omi.1x.txt` `(PC2, -PC1)` MJO phase rotation, frozen BoM RMM staleness checks, and CFSv2 `.idx` range parsing.

## Limitations

- Tercile shifts (`Above`/`Below`/`Normal`) specify departure probabilities for multi-week or 3-month means relative to a 30-year climatology and never predict daily weather extremes or rainfall totals on a specific date.
- Public static RMM endpoints (`bom.gov.au` ending `2024-02-24`, `psl.noaa.gov` `romi.1x.txt` ending `2023-08-23`, and `404` on CPC legacy `CLIVAR`/`obs_data` paths) frequently go unmaintained; always inspect trailing dates before automating diagnostics.
- Programmatic ECMWF SEAS5 / CDS `seasonal-monthly-single-levels` downloads require free Copernicus CDS credentials.
