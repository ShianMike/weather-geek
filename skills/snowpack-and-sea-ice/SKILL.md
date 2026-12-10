---
name: snowpack-and-sea-ice
description: Retrieve and decode ground snowpack telemetry (USDA NRCS SNOTEL AWDB API), gridded CONUS snow depth and snow water equivalent (NOAA NOHRSC SNODAS binary .tar archives), USNIC IMS snow/ice cover, and NSIDC Sea Ice Index daily/monthly CSVs and EUMETSAT OSI SAF products. Use when checking SWE vs snow depth, decoding big-endian int16 SNODAS grids, or separating sea-ice extent from concentration.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Snowpack and Sea Ice

Retrieve ground SNOTEL observations, gridded NOHRSC SNODAS SWE and snow depth fields, hemispheric NSIDC Sea Ice Index time series, and multi-sensor snow/ice cover products while maintaining endianness, scale factors, and metric vs. customary units.

## Overview

Cryosphere workflows frequently confuse point snow-pillow telemetry (`SNOTEL` Snow Water Equivalent `WTEQ` and snow depth `SNWD` in **inches**), gridded 1 km land-surface snow assimilation (`SNODAS` masked CONUS big-endian `int16` binary grids in **meters / 1000**, i.e., `mm`), and polar satellite sea-ice summaries (**extent** in `10^6 km²` counting cells with `>= 15%` concentration rather than total ice area). Handling compressed `.txt.gz` / `.dat.gz` pairs cleanly inside `SNODAS_*.tar` and verifying client network reachability prevents silent data corruption.

## When to Use

- Download and decode daily NOAA NOHRSC **SNODAS** CONUS 1 km Snow Water Equivalent (`1034`) or Snow Depth (`1036`) grids (`SNODAS_YYYYMMDD.tar`).
- Query western U.S./Alaska **SNOTEL** (`WTEQ`, `SNWD`) station time series via the USDA NRCS AWDB REST API.
- Retrieve Arctic and Antarctic daily/monthly sea-ice extent time series from **NSIDC Sea Ice Index v4.0 (`G02135`)**.
- Locate multisensor daily snow/ice cover (`USNIC IMS`, `G02156`) or European sea-ice/SST datasets (**EUMETSAT OSI SAF**).

## Prerequisites

- Python standard library (`tarfile`, `gzip`, `csv`, `json`) plus `numpy` (`dtype=">i2"` for SNODAS binary unpacking).
- Review [cryosphere sources](references/cryosphere-sources.md), standalone Python helpers in [cryosphere recipes](references/cryosphere-recipes.md), and NSIDC dataset landing pages (`G02135`, `G02158`).

## Instructions

1. **Resolve variable type, spatial support, and units.**
   - Separate **Snow Water Equivalent (SWE / `WTEQ`)** (liquid water mass per unit area) from **Snow Depth (`SNWD`)** (physical snowpack thickness).
   - Separate **Sea-Ice Extent** (cumulative grid-cell area meeting `>= 15%` ice concentration threshold) from net **Sea-Ice Area** or gridded brightness temperature/concentration arrays.
   - Keep point inches (`SNOTEL` `WTEQ`/`SNWD`) distinct from gridded `mm` (`SNODAS`).
2. **Download and decode NOAA NOHRSC SNODAS grids (`G02158`).**
   - Fetch ``https://noaadata.apps.nsidc.org/NOAA/G02158/masked/<YYYY>/<MM_Mon>/SNODAS_<YYYYMMDD>.tar`` (for example, the verified [December 2026 SNODAS directory](https://noaadata.apps.nsidc.org/NOAA/G02158/masked/2026/12_Dec/), or `unmasked/` when non-U.S. coverage outside CONUS mask is needed).
   - List all `.tar` members carefully: both metadata headers (`.txt.gz`) and binary grids (`.dat.gz`) inside modern daily tarballs are gzip-compressed (`16` members = `8` products, including SWE code `1034` and Snow Depth code `1036`).
   - Decompress the matching `.txt.gz` header first and read `Number of columns` (`6935`), `Number of rows` (`3351`), `Data units` (`Meters / 1000.000000` -> `1 raw unit = 1 mm`), `No data value` (`-9999`), and bounding lon/lat (`[-124.733, -66.942]`, `[24.950, 52.875]`).
   - Decompress `.dat.gz` and unpack as big-endian signed 16-bit integer **`numpy.dtype('>i2')`** reshaped `(rows, cols)`. Mask `== -9999` (`nodata`), and check for occasional signed 16-bit upper-cap cells (`32767` in high-elevation pixels) alongside normal extremes.
3. **Retrieve NSIDC Sea Ice Index v4.0 (`G02135`) & USNIC IMS (`G02156`).**
   - Pull hemispheric daily CSVs from `https://noaadata.apps.nsidc.org/NOAA/G02135/north/daily/data/N_seaice_extent_daily_v4.0.csv` and `south/.../S_seaice_extent_daily_v4.0.csv`.
   - Skip the **two** descriptive header lines before reading `Year, Month, Day, Extent, Missing, Source Data`, strip whitespace on fields, and preserve `Missing` (`10^6 sq km` gap column) alongside `Source Data`.
   - For multi-sensor northern-hemisphere binary snow/ice cover masks (`1 km`, `4 km`, `24 km`), consult [USNIC IMS](https://usicecenter.gov/Products/ImsHome) / `G02156`; for global sea-ice climate data records over Europe/Arctic, check [EUMETSAT OSI SAF](https://osi-saf.eumetsat.int/).
4. **Query USDA NRCS SNOTEL AWDB REST API and verify network reachability.**
   - Use `https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1/stations` and `/services/v1/data` with `stationTriplets`, `elements=WTEQ,SNWD`, and `duration=DAILY`.
   - Note client environment behavior: `wcc.sc.egov.usda.gov` timed out from a local Windows host during endpoint probing while returning **HTTP `200`** cleanly; run SNOTEL queries on hosted Linux runtimes or handle connection timeouts with graceful fallback messaging.

## Example

**Request:** Check Arctic/Antarctic sea-ice extent (`Dec 7, 2026`), CONUS SNODAS SWE & Snow Depth (`Dec 8, 2026`), and Colorado SNOTEL `1344:CO:SNTL` (Alta Lakes).

1. **NSIDC Sea Ice Index v4.0:** `N_seaice_extent_daily_v4.0.csv` (`1,920,595 bytes`, `15,926` lines) reported `2026-12-07`: North **`10.283 × 10^6 km²`** (`Missing=0.000`, `NSIDC-0803 AMSR2`); `S_seaice_extent_daily_v4.0.csv` (`1,842,399 bytes`) reported South **`10.874 × 10^6 km²`**.
2. **NOHRSC SNODAS (`SNODAS_20261208.tar`, `14,878,720 bytes`):**
   - Decoded SWE (`us_ssmv11034tS__...dat.gz`, `2,052,128 bytes` gz) & Snow Depth (`1036`, `3,255,391 bytes` gz) with `>i2` shape `(3351, 6935)`, `nodata=-9999`, `Data units='Meters / 1000.000000'`.
   - SWE: `11,989,602` valid land pixels (`2,533,027` > 0), `p99.9 = 233.0 mm` (`max < 32767 = 31,829 mm`, `15` pixels saturated at `32767`). Snow Depth: `2,668,536` positive cells, `p99.9 = 853.0 mm` (`31` pixels at `32767`).
3. **USDA NRCS SNOTEL (`1344:CO:SNTL`, Alta Lakes, `11,290 ft`):** AWDB REST API returned `HTTP 200` (`118` active `*:CO:SNTL` stations); `2026-12-07` reported **`SNWD = 31 in`** and **`WTEQ = 7.3 in`**.

See [cryosphere recipes](references/cryosphere-recipes.md) for executable Python NSIDC v4.0 CSV, SNODAS `.tar` `>i2` `(3351, 6935)` unpacking, and SNOTEL density/unit checks.

## Limitations

- `wcc.sc.egov.usda.gov/awdbRestApi` may time out on restrictive local networks (run SNOTEL calls or record connectivity timeouts cleanly).
- Masked SNODAS archives (`masked/`) clip outputs cleanly to CONUS land borders, while extreme alpine pixels can saturate at the signed 16-bit integer limit (`32767 mm`).
- Daily Sea Ice Index v4.0 preliminary recent rows switch between SSMIS and AMSR2 (`Source Data`) and require tracking the `Missing` column.
