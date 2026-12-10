---
name: river-gauges-and-flood-forecasts
description: Discover, retrieve, and reconcile river stage/discharge observations and hydrologic forecasts across NOAA NWPS, USGS NWIS and OGC Water Data API, NOAA National Water Model (NWM), ECCC Hydrometric OGC API, UK Environment Agency Flood API, and Copernicus GloFAS. Use when matching gauge IDs to NWM reach_id, reconciling kcfs/ft3s/m3s units, checking stage datums, or navigating the USGS OGC migration.
metadata:
  source: self
  source_type: self
  risk: safe
---

# River Gauges and Flood Forecasts

Retrieve and cross-walk river stage, streamflow, flood categories, and continental hydrologic routing forecasts across U.S., Canadian, UK, and global providers.

## Overview

Hydrologic analysis often requires linking an observed gauge height (`ft` or `mASD` above a site-specific stage datum) and observed discharge (`ft³/s` or `m³/s`) to an NWS river forecast point (`lid` / `stageflow` in **`kcfs`**) or a gridded hydrologic routing reach (`NWM` `feature_id` in packed `m³/s`). Cross-walking identifiers explicitly and keeping gauge stage datums, unit conversions, and provisional/approved flags separate prevents factor-of-1,000 (`kcfs` vs `cfs`) or `35.315×` (`m³/s` vs `cfs`) errors.

## When to Use

- Look up U.S. observed river stage/discharge and NWS river forecast hydrographs via NOAA NWPS (`lid` or `usgsId`) and USGS NWIS / OGC API.
- Cross-walk a gauge (`usgsId` / `lid`) to its NOAA National Water Model (NWM) `reachId` / `feature_id` and extract `channel_rt` streamflow NetCDF forecasts from AWS S3.
- Retrieve real-time Canadian hydrometric stations via ECCC OGC API or UK river levels/flood alerts via the UK Environment Agency API.
- Route global or European ensemble flood forecast requests to Copernicus GloFAS.

## Prerequisites

- Standard HTTP JSON client plus `netCDF4` / `numpy` for NOAA NWM `channel_rt` NetCDF decoding.
- Check [hydrology sources](references/hydrology-sources.md) for verified endpoint URLs, field mappings, and unit factors, and [hydrology recipes](references/hydrology-recipes.md) for standalone Python USGS OGC v1, NWM `channel_rt`, ECCC, UK EA, and IMGW parsers.

## Instructions

1. **Resolve gauge, agency, and native reach identifiers.**
   - **United States:** Do not guess an NWS `lid`; query `https://api.water.noaa.gov/nwps/v1/gauges/<USGS_OR_LID>` (`01646500` works directly when `lid` is unknown, whereas unverified aliases such as `WDCV2` return `404`). Record all three join keys from the gauge payload: `lid` (`BRKM2`), `usgsId` (`01646500`), and `reachId` (`4512772`).
   - Check `status.flood.categories`: not every active USGS/NWPS gauge carries official flood stage thresholds (some return `None`).
2. **Fetch gauge observations and reconcile `kcfs`, `ft³/s`, and `m³/s`.**
   - **NOAA NWPS Stage/Flow:** `https://api.water.noaa.gov/nwps/v1/gauges/<ID>/stageflow` returns `observed` and `forecast` series (`primaryUnits` = `ft`, `secondaryUnits` = **`kcfs`**, where `1 kcfs = 1,000 ft³/s`).
   - **USGS OGC Water Data API v1 (Primary) & Legacy NWIS IV:** Query [USGS OGC Water Data API v1](https://api.waterdata.usgs.gov/) as the primary route: `/ogcapi/v1/collections/monitoring-locations/items/USGS-<SITE>?f=json` for metadata and `/ogcapi/v1/collections/continuous/items?monitoring_location_id=USGS-<SITE>&parameter_code=<CODE>&datetime=<START>/<END>&f=json` separately for discharge (`00060` in `ft^3/s`) and gage height (`00065` in `ft`) — note the mandatory `USGS-` ID prefix, UTC `time`, `approval_status` (`Provisional` vs `Approved`), and `qualifier`. For groundwater depth-to-water (`72019`), filter by `monitoring_location_id` or query `/ogcapi/v1/collections/latest-continuous/items?parameter_code=72019&limit=2&f=json`. Legacy `waterservices.usgs.gov/nwis/iv/` (reporting `P`/`A` qualifiers and `noDataValue=-999999.0`) is scheduled for retirement on **February 22, 2027** per the [USGS OGC migration guide](https://api.waterdata.usgs.gov/docs/ogcapi/migration/).
3. **Join to NOAA National Water Model (NWM) `channel_rt` NetCDF.**
   - List [NOAA NWM AWS S3](https://registry.opendata.aws/noaa-nwm-pds/) (`nwm.YYYYMMDD/short_range/nwm.tHHz.short_range.channel_rt.fFFF.conus.nc`), filter `feature_id == int(reachId)`, and inspect `model_initialization_time` vs `model_output_valid_time`.
   - Unpack `streamflow` (`scale_factor ≈ 0.01`, `add_offset = 0.0`, `_FillValue = -999900`) cleanly using `netCDF4`; raw NWM discharge is in **`m3 s-1`** (`× 35.3146667` to compare with `ft3/s`). Remember NWM covers ~2.78 million reaches, including ungauged streams, and represents modeled flow rather than observed rating curves.
4. **Retrieve Canadian, UK, and global river feeds cleanly.**
   - **Canada (ECCC):** Query [ECCC Hydrometric Realtime OGC API](https://api.weather.gc.ca/collections/hydrometric-realtime?f=json). **Always** pass `STATION_NUMBER=` or `datetime=` bounds; an unsorted `limit=2` request can return stale November records instead of current telemetry. Verify `LEVEL` (`m`), `DISCHARGE` (`m³/s`), and quality symbol fields.
   - **United Kingdom (EA):** Query [UK Environment Agency Flood API](https://environment.data.gov.uk/flood-monitoring/doc/reference) (`id/floods`, `id/stations`). Note that local station levels report in **`mASD`** (Meters Above Site Datum) rather than Ordnance Datum (`mAOD`), and transport errors can occur from restricted client environments while Linux/ return `200` cleanly.
   - **Global/Europe:** Route multi-week probabilistic river discharge anomalies to [Copernicus GloFAS](https://global-flood.emergency.copernicus.eu/).

## Example

**Request:** Cross-walk USGS gauge `01646500` (Potomac River at Little Falls near Washington, DC) across NOAA NWPS, USGS NWIS/OGC, and NOAA NWM `12Z` short-range forecast on December 8, 2026.

1. **NWPS Discovery & Stage/Flow:** `https://api.water.noaa.gov/nwps/v1/gauges/01646500` returned `lid='BRKM2'`, `usgsId='01646500'`, **`reachId=4512772`**. `/stageflow` reported observed (`2026-12-08T12:50:00Z`) stage `3.77 ft` and flow **`8.16 kcfs`** (`8,160 ft³/s`), plus a 12-point forecast.
2. **USGS OGC API v1 & Legacy NWIS Check:** On Dec 9, 2026 (`14:13–14:19 UTC`), `api.waterdata.usgs.gov/ogcapi/v1/collections/monitoring-locations/items/USGS-01646500?f=json` returned metadata (`3,516 B`, `NAVD88`, `37.04 ft`), while separate `/ogcapi/v1/collections/continuous/items` queries for `2026-12-08T12:45Z/12:55Z` decoded `00060 = '8160'` `ft^3/s` (`Provisional`, `qualifier=None`) and `00065 = '3.77'` `ft` (`Provisional`, `qualifier=None`) at `2026-12-08T12:50:00+00:00` — matching NWPS `8.16 kcfs` / `3.77 ft` and legacy `waterservices.usgs.gov/nwis/iv`. Historical `2024-01-01T00:00Z/00:30Z` verified `approval_status='Approved'` (`9640 ft^3/s`).
3. **NOAA NWM Reach Join (`feature_id=4512772`):** Downloaded `nwm.20261208/short_range/nwm.t12z.short_range.channel_rt.f001.conus.nc` (`13,870,360 bytes`, valid `2026-12-08_13:00:00`). Index `463,283` (`feature_id=4512772` among `2,776,734` reaches) decoded **`228.800 m³/s` (`8,080.0 ft³/s`)** — within `1%` of the simultaneous USGS gauge reading!

See [hydrology recipes](references/hydrology-recipes.md) for executable Python helpers covering USGS OGC `Provisional`/`Approved` separation, NWPS `kcfs -> ft³/s`, NWM `channel_rt` unpacking, and ECCC/UK EA/IMGW checks.

## Limitations

- Flood-category stage thresholds apply to a fixed gauge rating curve and local zero datum (`mASD`, gage datum); never compare stage values across gauges or across channel shifts without datum alignment.
- USGS legacy WaterServices (`waterservices.usgs.gov/nwis/iv/`) is scheduled for retirement on **February 22, 2027** in favor of `api.waterdata.usgs.gov/ogcapi/v1/`. Always filter `continuous/items` by `monitoring_location_id` (unfiltered `parameter_code=72019` across all U.S. sites timed out at 20 s).
- ECCC OGC default queries without `datetime=` ordering can return non-recent records, and UK EA endpoints failed from our local Windows host (`ERR`) while succeeding (`200`).
