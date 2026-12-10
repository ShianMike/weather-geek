---
name: ocean-currents-and-marine-heatwaves
description: Retrieve and decode global 1/12-degree ocean currents and temperatures (NOAA RTOFS tripolar grids), coral bleaching Degree Heating Weeks and Virtual Stations (NOAA Coral Reef Watch v3.1 & CoastWatch ERDDAP), monthly RLR tide-gauge sea-level trends (PSMSL 7000 mm datum offset), and hourly tide series (UHSLC). Use when handling curvilinear 2D tripolar Latitude/Longitude coordinates, RLR 7000 mm baselines, or Coral Reef Watch alert tiers.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Ocean Currents and Marine Heatwaves

Retrieve, decode, and interpret global ocean circulation forecasts, coral thermal stress and bleaching alerts, and multi-century sea-level gauge series while preserving curvilinear grid coordinates, datum conventions, and quality flags.

## Overview

Oceanographic circulation, marine heatwave monitoring, and sea-level trend archives require careful coordinate and reference handling. **NOAA RTOFS Global (`1/12°`)** distributes `u_velocity`/`v_velocity` currents and `sst`/`sss` on a **`3298 × 4500` tripolar curvilinear `(Y, X)` grid** with 2D `Latitude` and `Longitude` coordinate arrays, **NOAA Coral Reef Watch (CRW v3.1)** publishes global `5 km` `degree_heating_week` NetCDF4 grids and daily Virtual Station text series (`BAA` 0–5 alert tiers), **PSMSL RLR** stores monthly mean sea level with a **`7000 mm` arbitrary datum offset**, and **UHSLC** distributes hourly Fast Delivery tide-gauge CSVs. Pair wave spectra and coastal storm surge with [ocean waves and storm surge](../ocean-waves-and-storm-surge/SKILL.md) and NDBC/Argo telemetry with [marine buoy and tide observations](../marine-buoy-and-tide-observations/SKILL.md).

## When to Use

- Extract surface ocean current speed (`hypot(u_velocity, v_velocity)`) and direction, SST, salinity, or mixed-layer depth from NOAA RTOFS 2D surface NetCDF files.
- Assess marine heatwave intensity (`SSTA`), `HotSpot >= 1 °C` accumulation, `DHW` (`°C-weeks`), and Bleaching Alert Area (`BAA`) levels using NOAA Coral Reef Watch `5 km` daily NetCDF4 grids or Virtual Stations.
- Compute multi-decadal relative sea-level rise (`mm/yr`) from PSMSL Revised Local Reference (RLR) stations or extreme hourly sea-level excursions from UHSLC stations.

## Prerequisites

- Python packages: `requests`, `netCDF4`, `numpy`.
- Review [ocean currents, CRW, and sea-level sources](references/ocean-currents-crw-sources.md), standalone Python helpers in [ocean currents and CRW recipes](references/ocean-currents-crw-recipes.md), and the [NOAA Coral Reef Watch 5 km product page](https://coralreefwatch.noaa.gov/product/5km/index.php).

## Instructions

1. **Handle NOAA RTOFS tripolar curvilinear grids properly.**
   - Locate live `rtofs.<YYYYMMDD>/` surface files (`rtofs_glo_2ds_n000_prog.nc` for `u_velocity`/`v_velocity`/`sst`/`sss` and `rtofs_glo_2ds_n000_diag.nc` for `ssh`/`mld`) on [NOAA NOMADS RTOFS](https://nomads.ncep.noaa.gov/pub/data/nccf/com/rtofs/prod/) or `s3://noaa-nws-rtofs-pds` (check S3 prefix population if switching from NOMADS on an active cycle).
   - Never treat `(Y, X)` indices as regular lat/lon axes: read 2D `Latitude[Y, X]` and `Longitude[Y, X]` arrays (`3298 × 4500`), mask land `_FillValue`, and compute scalar surface current magnitude `hypot(u_velocity, v_velocity)` (`m/s`, `× 1.94384` for `kt`).
2. **Decode Coral Reef Watch v3.1 `5 km` DHW and Virtual Stations.**
   - List daily global `5 km` grids (`3600 × 7200`) under `https://www.star.nesdis.noaa.gov/pub/sod/mecb/crw/data/5km/v3.1_op/nc/v1.0/daily/dhw/<YYYY>/` (`units='degree_Celsius_weeks'`), identifying Bleaching Warning (`DHW >= 4`) and Alert Level 2 (`DHW >= 8`) ocean pixels cleanly.
   - Fetch Virtual Station `.txt` logs (`https://coralreefwatch.noaa.gov/product/vs/data/<station>.txt`) for `SST@90th_HS`, `SSTA@90th_HS`, `DHW_from_90th_HS>1`, and `BAA_7day_max` (`0` No Stress through `5` Mortality Likely). When querying `coastwatch.pfeg.noaa.gov` ERDDAP, test from Linux/ if Windows hosts time out.
3. **Preserve PSMSL RLR datum rules and UHSLC missing codes.**
   - Parse PSMSL RLR `;`-delimited records (`decimal_year; height_mm; missing_days; flags`), filtering `-99999` and checking `flags != '000'`. **Never interpret raw RLR values (~7000 mm) as height above mean sea level**: PSMSL adds `~7000 mm` to prevent negative numbers, so report relative differences or linear trends (`mm/yr`) after accounting for datum stability.
   - On UHSLC Fast Delivery hourly CSVs (`YYYY,MM,DD,HH,level_mm`), convert `-32767` to `NaN`, and check [UHSLC Data](https://uhslc.soest.hawaii.edu/data/) when Research Quality (`rq`) QC'd archives are required over Fast Delivery (`fast`).

## Example

**Request:** Verify live NOAA RTOFS surface currents, CRW `5 km` global DHW + Florida Keys VS history, PSMSL New York sea-level trend, and UHSLC Honolulu hourly levels on December 8, 2026.

1. **NOAA RTOFS (`rtofs.20261208/rtofs_glo_2ds_n000_prog.nc`, `156,074,538 B`, SHA-256 `4a61a1cc...`):**
   - Tripolar `(Y=3298, X=4500)` grid (`Latitude`/`Longitude` `(3298, 4500)`): `8,956,636` valid ocean cells with max surface speed **`3.183 m/s` (`6.19 kt`)**.
2. **NOAA Coral Reef Watch (`ct5km_dhw_v3.1_20261207.nc`, `5,161,638 B`, SHA-256 `fea534d3...` & `florida_keys.txt`):**
   - Global `(3600, 7200)` `5 km` grid (`13,341,725` valid pixels): peaked at `98.76 °C-weeks` with `2,021,565` pixels `>= 4` and `1,214,384` `>= 8`. Florida Keys VS (`15,315` rows `1985-01-01..2026-12-06`) logged `1,568` `BAA >= 2` days (`2026-12-06`: `DHW=2.6200`, `BAA=0`). CoastWatch ERDDAP returned `HTTP 200` on the tested Linux host while timing out locally on Windows.
3. **PSMSL The Battery (`12.rlrdata`, `53,040 B`, SHA-256 `bbe8cf7b...`):**
   - `2,040` rows (`1856–2025`, `190` `-99999` missing, `0` flagged): mean rose from `6,715.9 mm` (`1860–1889`) to `7,138.6 mm` (`1995–2024`, **`+422.7 mm`**), linear trend **`2.961 mm/yr`** relative to the RLR datum.
4. **UHSLC Honolulu (`h057.csv`, `18,752,608 B`, SHA-256 `1f9a38bd...`):**
   - `1,067,966` hourly rows (`1905-01-01..2026-10-31`, `14,209` `-32767` missing), valid range `457–2,182 mm`.

See [ocean currents and CRW recipes](references/ocean-currents-crw-recipes.md) for executable Python RTOFS tripolar `(Y, X)` indexing, CRW `DHW` (`>= 4`/`>= 8`) classification, and PSMSL `7000 mm` RLR trend calculation helpers.

## Limitations

- `s3://noaa-nws-rtofs-pds` cycle prefixes can lag or organize differently from NOMADS `rtofs.YYYYMMDD/` during active runs; verify `diag`/`prog` file presence before assuming S3 mirror parity.
- PSMSL RLR heights measure **relative sea-level change** (ocean steric/dynamic height + local vertical land motion such as subsidence or glacial isostatic adjustment), not geocentric sea-surface height alone.
- `coastwatch.pfeg.noaa.gov` ERDDAP timed out locally on Windows while returning `HTTP 200`; download static CRW v3.1 NetCDF files from STAR or run ERDDAP queries from Linux/.
