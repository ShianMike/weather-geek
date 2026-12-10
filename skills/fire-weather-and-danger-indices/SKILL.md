---
name: fire-weather-and-danger-indices
description: Retrieve and interpret official fire weather outlooks and fire danger rating systems, including NOAA SPC Fire Weather GeoJSON/Shapefiles (Wind/RH vs Dry Thunderstorm), Canadian Wildland Fire Information System (CWFIS) station FWI archives (FFMC, DMC, DC, ISI, BUI, FWI, CALCSTATUS, NULL overwintering), NIFC WFIGS interagency wildfire perimeters, USFS WFAS/NFDRS, and Copernicus EFFIS/GWIS. Use when separating synoptic fire weather risk from fuel moisture indices, snow-on-ground overwintering NULLs, or mapped wildfire perimeters.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Fire Weather and Danger Indices

Retrieve synoptic fire weather outlooks (`NOAA SPC`), Canadian Fire Weather Index (`CWFIS FWI`) fuel/spread component time series, and official incident fire perimeters (`NIFC WFIGS`) while separating atmospheric fire-spread risk from fuel-state indices, winter calculation flags, and active thermal detections.

## Overview

Wildland fire data span four non-interchangeable domains: **atmospheric fire weather outlooks** (`NOAA SPC` Wind/RH and Dry Thunderstorm tiers, NWS Red Flag Warnings `FW.W`), **fuel moisture and danger rating indices** (`Canadian FWI System` `FFMC`/`DMC`/`DC`/`ISI`/`BUI`/`FWI` and U.S. `NFDRS` `ERC`/`BI`/`KBDI`), **mapped suppression perimeters** (`NIFC WFIGS` GIS acres and containment `%`), and **satellite thermal detections/smoke** (`NASA FIRMS`, `OSPO HMS`, `HRRR-Smoke`). A winter station with snow on the ground (`SOG > 0`) stops accumulating fuel buildup codes (`DMC`/`DC`/`BUI`/`FWI`), leaving **`NULL`** fields in CWFIS CSVs (`CALCSTATUS=0` or negative error flags); reading `NULL` as zero or extrapolating summer fuel dryness breaks danger assessments. Cross-link [wildfire smoke and air quality](../wildfire-smoke-and-air-quality/SKILL.md) for smoke plumes/PM2.5, [weather outlooks](../weather-outlooks/SKILL.md) for convective/rainfall polygons, and [weather alerts and warnings](../weather-alerts-and-warnings/SKILL.md) for active Red Flag warnings (`FW.W`).

## When to Use

- Download NOAA **SPC Fire Weather** Day 1/2 Wind-RH (`day1fw_windrh.lyr.geojson`) and Dry Thunderstorm (`day1fw_dryt.lyr.geojson`) GeoJSON feeds or dated Shapefile ZIP archives (including when NOAA's ArcGIS `SPC_firewx/MapServer` returns `502`).
- Fetch **Canadian CWFIS** station inventories (`cwfis_allstn2026.csv`) and daily station FWI CSVs (`downloads/fwi_obs/current/cwfis_fwi_<YYYYMMDD>.csv`), inspecting `CALCSTATUS`, `SOG` (snow on ground), and `NULL` fields.
- Query **NIFC WFIGS Interagency Fire Perimeters Current** ArcGIS FeatureServer (`poly_GISAcres`, `attr_PercentContained`, epoch-ms discovery timestamps).
- Route European/global FWI (`EFFIS` / `GWIS`) and U.S. NFDRS fuel indices (`USFS WFAS`).

## Prerequisites

- Standard HTTP client (`urllib.request`, `json`, `csv`, `zipfile`) + `pyshp` (`shapefile`) for SPC `-shp.zip` layers.
- Check [fire weather and danger sources](references/fire-danger-sources.md), standalone Python helpers in [fire index recipes](references/fire-index-recipes.md), and [NOAA SPC Fire Weather](https://www.spc.noaa.gov/products/fire_wx/).

## Instructions

1. **Separate meteorological risk, fuel-moisture codes, incident perimeters, and smoke/heat.**
   - **Synoptic fire-weather atmosphere (`SPC`):** Separate `Wind & RH` (`Elevated` `DN=5`, `Critical` `DN=8`, `Extremely Critical` `DN=10`) from `Dry Thunderstorm` (`Isolated` / `Scattered` Dry Ltg) polygons.
   - **Canadian FWI System components (`CWFIS`):** Track distinct timescales cleanly: **`FFMC`** (fine surface litter hourly-to-daily), **`DMC`** (medium duff ~12-day lag), **`DC`** (deep organic drought ~52-day lag), **`ISI`** (wind + `FFMC` spread rate), **`BUI`** (`DMC` + `DC` fuel availability), and **`FWI`** (overall frontal fire intensity).
   - **Incident perimeters (`NIFC WFIGS`):** Record geometry area (`poly_GISAcres`) and suppression status (`attr_PercentContained`) separately from satellite FRP thermal points or burned severity.
2. **Fetch NOAA SPC Fire Weather GeoJSON / Shapefile ZIP directly.**
   - Query [SPC Fire Weather Portal](https://www.spc.noaa.gov/products/fire_wx/), `day1fw_windrh.lyr.geojson`, `day1fw_dryt.lyr.geojson`, or dated Shapefile packages (`.../products/fire_wx/<YYYY>/<YYMMDD>_1200_day1firewx-shp.zip`). Notice the bare GeoJSON URL uses `day1fw_windrh.lyr.geojson` / `day1fw_dryt.lyr.geojson` (not `day1otlk_fire.lyr.geojson`, which returns `404`, and `SPC_firewx/MapServer?f=json`, which returned `HTTP 502` on December 8, 2026). Both `"No Areas"` GeoJSON layers carry `DN=0` with valid `VALID_ISO` / `EXPIRE_ISO` metadata.
3. **Decode CWFIS FWI station CSVs and honor `CALCSTATUS` / `SOG` rules.**
   - Inspect [CWFIS Datamart](https://cwfis.cfs.nrcan.gc.ca/datamart) and [FWI Obs Directory](https://cwfis.cfs.nrcan.gc.ca/downloads/fwi_obs/), downloading station metadata (`cwfis_allstn2026.csv`, `2,839` rows) and daily reports under [CWFIS Current FWI CSVs](https://cwfis.cfs.nrcan.gc.ca/downloads/fwi_obs/current/).
   - Notice CWFIS `current/` CSVs can duplicate the header row on lines 1 and 2 (`NAME,AGENCY,AES,...`) and use literal `NULL` strings when snow depth (`SOG > 0`) or overwintering suspends index calculation (`CALCSTATUS=0` or `-3`). Strip duplicate header lines and parse `NULL` as `None` / `NaN`.
4. **Query NIFC WFIGS Fire Perimeters and route EFFIS / GWIS / WFAS.**
   - Query `WFIGS_Interagency_Perimeters_Current/FeatureServer/0/query` (convert `attr_FireDiscoveryDateTime` epoch milliseconds to UTC ISO timestamps; verify whether closed `100%`-contained incidents from earlier months remain in the `Current` view).
   - For Europe and global gridded FWI/ERA5 datasets, check [Copernicus EFFIS](https://effis.jrc.ec.europa.eu/) / [Copernicus EMS Forest Fires](https://forest-fire.emergency.copernicus.eu/) and [GWIS](https://gwis.jrc.ec.europa.eu/), and use [USFS WFAS](https://www.wfas.net/) for U.S. NFDRS indices (`ERC`, `BI`, `KBDI`). (Note legacy `cds.climate.copernicus.eu/datasets/cems-fire-historical-v1` returned `404` and `predictiveservices.nifc.gov` returned `URLError` on Dec 8, 2026.)

## Example

**Request:** Verify NOAA SPC Day 1 Fire Weather GeoJSON/Shapefile schemas, decode a Canadian CWFIS station FWI CSV (`2025-07-09`) plus the 2026 station table, and inspect active/current NIFC WFIGS fire perimeters on December 8, 2026.

1. **SPC Day 1 Fire Weather (`Dec 8, 2026 12Z` cycle):**
   - `day1fw_windrh.lyr.geojson` & `day1fw_dryt.lyr.geojson` (`448 B` each, `SHA-256 887bacfe...`): `DN=0`, `LABEL="No Areas"`, `VALID_ISO="2026-12-08T12:00:00+00:00"`, `EXPIRE_ISO="2026-12-09T12:00:00+00:00"`, `FORECASTER="Elizalde-Garcia"`.
   - `261208_1200_day1firewx-shp.zip` (`2,560 B`, `SHA-256 fbd73574...`): bundled both `firewx_day1_20261208_1200.shp` (`Wind/RH`) and `firewx_day1_20261208_1200_dryltg.shp` (`Dry Thunderstorm`).
2. **CWFIS Datamart (`cwfis_allstn2026.csv` & `current/cwfis_fwi_20250709.csv`):**
   - `cwfis_allstn2026.csv` (`559,546 B`, `SHA-256 8b9f5afb...`, **`2,839`** stations including `CWDR` Discovery Island `MSC`).
   - `cwfis_fwi_20250709.csv` (`373,715 B`, `SHA-256 6df22326...`, `1,928` data rows after 2 header lines): **`ARGENTIA (AUT)` (`8400104` / WMO `71807`)** reported `TEMP=12.8 °C`, `RH=95%`, `WS=25.5`, `SOG=44.46`, `FFMC=36.0`, `DMC=2.3`, `DC=26.5`, and **`BUI=NULL`, `ISI=NULL`, `FWI=NULL`, `DSR=NULL`** (`CALCSTATUS=0`)!
3. **NIFC WFIGS (`WFIGS_Interagency_Perimeters_Current`, `2,798 B`, `SHA-256 ae4ff870...`):**
   - Sampled `10` perimeters: `Willow` (`7,258.59 acres`, `100%`, `US-CO`), `Aspen Acres` (`102,003.46 acres`, `96%`, `US-CO`), `Crosswhite` (`355,064.56 acres`, `100%`, `US-OR`).

See [fire index recipes](references/fire-index-recipes.md) for standalone Python CWFIS `NULL`/`CALCSTATUS` parsing, Van Wagner FWI, Fosberg FFWI, Haines Index, and SPC Fire Weather GeoJSON lookup implementations.

## Limitations

- Quiet seasonal intervals (`DN=0` `"No Areas"`) do not test `Elevated`/`Critical`/`Extreme` multi-polygon clipping; validate multi-tier polygon parsing against active spring/summer Plains or Southwest U.S. fire dates.
- CWFIS `current/` stations halt or set `NULL` across `DMC`/`DC`/`BUI`/`FWI`/`DSR` whenever snow-on-ground (`SOG`) or overwintering applies; duplicate CSV header lines also break naive single-header parsers unless deduplicated.
- On December 8, 2026, `SPC_firewx/MapServer?f=json` returned `HTTP 502`, `cds.climate.copernicus.eu/datasets/cems-fire-historical-v1` returned `404`, and `www.predictiveservices.nifc.gov` returned `URLError`.
