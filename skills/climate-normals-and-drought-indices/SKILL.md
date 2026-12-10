---
name: climate-normals-and-drought-indices
description: Retrieve and interpret 30-year climate normals (NOAA NCEI 1991-2020 U.S. & WMO Climate Normals), drought classifications (U.S. Drought Monitor GeoJSON/services and Copernicus EDO), and official teleconnection indices (NOAA CPC ONI and NAO). Use when establishing a 30-year climatological baseline, checking NCEI completeness flags, decoding D0-D4 drought polygons, or verifying ENSO/NAO phases.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Climate Normals and Drought Indices

Retrieve standardized 30-year climate baselines, regional drought classifications, and monthly/seasonal teleconnection indices while preserving base periods, completeness flags, and sentinel values.

## Overview

Anomaly claims and drought assessments fail when baseline periods (`1991–2020` vs `1981–2010` vs `1971–2000`), units, or special NCEI/CPC flag values go unchecked. This skill connects agents to NOAA NCEI's 1991–2020 station normal CSVs, U.S. Drought Monitor (`usdm_current.json`) polygons, Copernicus European Drought Observatory (EDO), and NOAA Climate Prediction Center (CPC) ASCII teleconnection tables (`ONI` and `NAO`).

## When to Use

- Compute departure from normal against NOAA NCEI's official 1991–2020 monthly/daily/annual U.S. or WMO Climate Normals.
- Inspect NCEI completeness codes (`C`, `S`, `R`, `P`, `Q`) and special markers (`-7777`, `-9999`) before trusting a station climatology.
- Retrieve active U.S. Drought Monitor (`D0`–`D4`) polygon boundaries or route European drought monitoring to Copernicus EDO.
- Retrieve daily/monthly station series, **ThreadEx** stitched city records (`OKCthr`), 1991–2020 normals, and gridded PRISM point estimates programmatically via **NOAA RCC ACIS** (`https://data.rcc-acis.org/` — backend for NWS **NOWData**).
- Fetch current or historical ENSO (`ONI` 3-month running Niño 3.4 anomaly) or `NAO` monthly teleconnection index values from NOAA CPC.

## Prerequisites

- Standard HTTP client (`urllib.request` / `requests`) supporting both `GET` and JSON `POST` (for ACIS), plus Python `csv` (`csv.DictReader`) and `json`. Never parse NCEI CSV files with naive string splitting because station names contain internal commas inside quotes.
- Review [climate and drought sources](references/climate-drought-sources.md), standalone Python helpers in [climate and drought recipes](references/climate-drought-recipes.md), and [NCEI U.S. Climate Normals docs](https://www.ncei.noaa.gov/products/land-based-station/us-climate-normals).

## Instructions

1. **Declare the baseline period and variable definition.**
   - Explicitly record the reference period (e.g., `1991–2020`), variable units (`°F` / `inches` in standard NCEI U.S. CSVs vs `°C` / `mm` in metric/WMO collections), and whether the request needs a **single station normal**, **spatial drought tier (`D0`–`D4`)**, or **basin-wide teleconnection index (`ONI`/`NAO`)**.
2. **Fetch and safely parse NCEI 1991–2020 Climate Normals.**
   - Access NCEI monthly normals directly via `https://www.ncei.noaa.gov/data/normals-monthly/1991-2020/access/<STATION_ID>.csv` (note legacy third-party AWS registry landing links return `404`; pull from `ncei.noaa.gov/data/` or [NCEI WMO Climate Normals](https://www.ncei.noaa.gov/products/wmo-climate-normals) for non-U.S. stations).
   - Parse using `csv.DictReader` to handle quoted names with commas (`"NEW YORK CNTRL PK TWR, NY US"`) and strip whitespace from right-aligned numeric values.
   - Check `comp_flag_<VAR>` (`C` complete, `S` standard, `R` representative, `P` provisional, `Q` pseudo-normal) and trap special flags (`-7777` non-zero value below rounding threshold / trace; `-9999` missing/unavailable) before computing averages or differences.
3. **Decode U.S. Drought Monitor (`D0`–`D4`) and European EDO drought products.**
   - Fetch [USDM Current GeoJSON](https://droughtmonitor.unl.edu/data/json/usdm_current.json) or inspect [USDM GIS](https://droughtmonitor.unl.edu/DmData/GISData.aspx) / [USDM Web Services](https://droughtmonitor.unl.edu/DmData/DataDownload/WebServiceInfo.aspx).
   - Check how intensity categories `DM=0..4` (`D0` Abnormally Dry through `D4` Exceptional Drought) are nested vs disjoint in the selected product before calculating affected area percentages (`usdm_current.json` returns `5` dissolved multi-polygon features labeled `DM: 0..4`). Note `D0` denotes abnormally dry conditions rather than formal drought (`D1+`).
   - For Europe, use [Copernicus EDO](https://drought.emergency.copernicus.eu/) (`SPI`, Soil Moisture Anomaly, and Combined Drought Indicator `CDI`).
4. **Verify NOAA CPC teleconnection indices (`ONI` and `NAO`) & RCC ACIS (`NOWData` / `ThreadEx`).**
   - Fetch `https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt` (`SEAS YR TOTAL ANOM` — 3-month running ERSST.v5 SST mean and anomaly relative to centered 30-year base periods).
   - Fetch `https://www.cpc.ncep.noaa.gov/products/precip/CWlink/pna/norm.nao.monthly.b5001.current.ascii.table` (monthly standardized `1950`–present table). Allow incomplete column counts on the final active year (`11` months prior to December release) and mask `-99.90` if encountered.
   - **NOAA RCC ACIS (`https://data.rcc-acis.org/`):** Use `POST /StnMeta` (`{"sids": "OKCthr"}`), `POST /StnData` (`{"sid": "OKCthr", "sdate": "...", "edate": "...", "elems": [{"name": "maxt"}, {"name": "mint"}, {"name": "pcpn"}, {"name": "pcpn", "normal": "1"}]}` — returns string values preserving `'T'` trace and `'M'` missing alongside 1991–2020 normals), and `POST /GridData` (`{"loc": "lon,lat", ..., "grid": "21", "elems": ["pcpn"]}` for ACIS PRISM grid `21`).

## Example

**Request:** Verify NYC Central Park 1991–2020 normals, current U.S. Drought Monitor categories, and latest 2026 CPC `ONI` & `NAO` indices on December 8, 2026.

1. **NCEI Normals (`USW00094728.csv`, `41,702 bytes`, `12` rows):**
   - January (`DATE='01'`, `NAME='NEW YORK CNTRL PK TWR, NY US'`): `MLY-TAVG-NORMAL = 33.7 °F` (`flag='S'`), `MLY-PRCP-NORMAL = 3.64 in` (`flag='S'`).
   - July (`DATE='07'`): `MLY-TAVG-NORMAL = 77.5 °F` (`flag='S'`), `MLY-PRCP-NORMAL = 4.60 in` (`flag='S'`).
2. **USDM (`usdm_current.json`, `15,336,065 bytes`):**
   - Decoded `5` multipolygon features covering `DM` categories `{0: 1, 1: 1, 2: 1, 3: 1, 4: 1}`.
3. **NOAA CPC Indices:**
   - `oni.ascii.txt` (`23,075 bytes`, `923` lines): latest 3-month seasons `ASO 2026 TOTAL=29.28 ANOM=2.51` and **`SON 2026 TOTAL=29.44 ANOM=2.73`**.
   - `norm.nao.monthly.b5001.current.ascii.table` (`6,933 bytes`, `78` lines): `2026` contained Jan–Nov (`-0.36` through `0.19` in Nov; Dec pending year-end update).

4. **NOAA RCC ACIS (`OKCthr` ThreadEx & PRISM `grid=21`, Dec 9, 2026):**
   - `POST /StnMeta` (`94 B`): `uid=32814`, `'Oklahoma City Area'`, `sids=['OKCthr 9']`.
   - `POST /StnData` (`497 B`, May 1–10, 2024): `'2024-05-03'` returned `maxt='79'`, `mint='61'`, `pcpn='T'` (trace), `normal='0.16'`.
   - `POST /GridData` (`52 B`, `grid='21'` at `-97.4395, 35.2226`): `'2024-05-06': 0.04 in`, `'2024-05-07': 0.37 in`.

See [climate and drought recipes](references/climate-drought-recipes.md) for standalone Python NCEI `-7777`/`-9999` CSV parsing, USDM cumulative-to-disjoint conversion, and calendar-stratified `SPI`/`SPEI` calculation helpers.

## Limitations

- Standard `normals-monthly/1991-2020/access/` CSVs contain U.S. GHCN-Daily stations and legacy U.S. customary units (`°F`, `in`), not WMO global metric summaries.
- USDM `usdm_current.json` encodes national dissolved multipolygons without explicit inline shapefile date metadata in `properties`; check the weekly Thursday release timestamp on [droughtmonitor.unl.edu](https://droughtmonitor.unl.edu/) or GIS XML/API statistics endpoints for historical snapshots.
- CPC `oni.ascii.txt` uses evolving centered 30-year ERSST.v5 base periods to remove long-term warming trends from operational ENSO monitoring; do not treat `ONI` anomalies as raw anomalies relative to 1991–2020 without noting CPC's shifting base methodology.
