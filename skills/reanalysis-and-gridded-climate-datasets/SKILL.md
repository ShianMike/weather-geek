---
name: reanalysis-and-gridded-climate-datasets
description: Discover, retrieve, and decode daily and historical gridded climate datasets and reanalyses across NOAA NCEI nClimGrid-Daily NetCDF, UCSB CHIRPS v3.0 GeoTIFF, NOAA PSL CPC Global Unified Precipitation, PRISM, and ERA5/BARRA2/JRA-3Q/MERRA-2. Use when separating preliminary vs scaled climate grids, masking undocumented -9999 GeoTIFF fill values, or matching spatial grids and licensing.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Reanalysis and Gridded Climate Datasets

Retrieve and validate gridded historical precipitation and temperature datasets (`nClimGrid-Daily`, `CHIRPS v3.0`, `CPC Global`, `PRISM`) and atmospheric reanalyses (`ERA5`, `CERRA`, `BARRA2`, `JRA-3Q`, `MERRA-2`) while enforcing release status (`prelim` vs `scaled`/`final`), undocumented nodata masks, and licensing terms.

## Overview

Gridded climate records differ sharply from operational NWP forecasts and vary in processing completeness and grid encoding: `nClimGrid-Daily` pre-allocates full monthly arrays where trailing days are masked and labels releases `-prelim` vs `-scaled`, `CHIRPS v3.0` GeoTIFFs store `-9999.0` over oceans even when `nodata` metadata reads `None`, and atmospheric reanalyses split by domain and commercial terms (`ERA5`/`BARRA2` CC BY 4.0 vs `JRA-3Q` CC BY-NC-SA 4.0). Checking populated time slices, missing markers, and commercial vs. non-commercial licences prevents invalid climate anomalies.

## When to Use

- Download and decode CONUS ~5 km daily temperature and precipitation grids from **NOAA NCEI nClimGrid-Daily** (`-scaled` vs `-prelim`).
- Retrieve quasi-global (`60°S–60°N`) `0.05°` daily **CHIRPS v3.0** precipitation GeoTIFFs or **NOAA PSL CPC Global Unified Daily Precipitation** NetCDFs.
- Route **ERA5** and **ERA5-Land** workflows directly to [ERA5 and ERA5-Land reanalysis data](../era5-reanalysis-data/SKILL.md), and select between **PRISM**, **CERRA**, **BARRA-R2**, **JRA-3Q**, and **MERRA-2** (paired with [weather model runs](../weather-model-runs/SKILL.md)).

## Prerequisites

- `netCDF4`, `rasterio`, and `numpy` for reading multi-day CONUS NetCDF4 and global `0.05°` GeoTIFF files.
- See [reanalysis and gridded climate sources](references/reanalysis-sources.md), standalone Python helpers in [reanalysis and gridded recipes](references/reanalysis-recipes.md), and [weather model runs](../weather-model-runs/SKILL.md).

## Instructions

1. **Confirm temporal vintage, processing tier, and license.**
   - Separate **preliminary** operational monthly aggregates (`ncdd-YYYYMM-grd-prelim.nc`, `ERA5T`) from finalized / bias-adjusted releases (`-scaled.nc`, `CHIRPS final`, `ERA5`).
   - Verify license terms before commercial/public redistribution: **NOAA nClimGrid**, **PSL**, and **CHIRPS** are open/public, **ERA5** and **BARRA2 (`ob53`)** carry **CC BY 4.0**, **JMA JRA-3Q** is **CC BY-NC-SA 4.0**, and **PRISM** carries specific OSU attribution/redistribution policies.
2. **Decode NOAA NCEI nClimGrid-Daily (`ncdd-YYYYMM-grd-*.nc`).**
   - List ``https://www.ncei.noaa.gov/data/nclimgrid-daily/access/grids/<YYYY>/`` (for example [2026 nClimGrid-Daily directory](https://www.ncei.noaa.gov/data/nclimgrid-daily/access/grids/2026/), or `noaa-nclimgrid-daily-pds` AWS S3 `v1-0-0/grids/<YYYY>/`).
   - When reading an active `-prelim.nc` file mid-month, **never index `var[-1]` blindly**: monthly NetCDFs allocate the full calendar month (`time=31` in December) with trailing unpopulated days completely masked! Scan populated timesteps (`np.sum(~np.ma.getmaskarray(arr[t])) > 0`) first.
3. **Decode UCSB CHIRPS v3.0 GeoTIFFs & NOAA PSL Global Precip.**
   - Retrieve ``https://data.chc.ucsb.edu/products/CHIRPS/v3.0/daily/final/rnl/<YYYY>/chirps-v3.0.rnl.<YYYY>.<MM>.<DD>.tif`` (for example [2025 CHIRPS v3.0 daily `rnl` GeoTIFFs](https://data.chc.ucsb.edu/products/CHIRPS/v3.0/daily/final/rnl/2025/); note older `CHIRPS-2.0/global_daily/netcdf/p05/` paths returned `404`).
   - **Mask `-9999.0` explicitly:** `rasterio` reports `src.nodata = None` on `chirps-v3.0.rnl.*.tif` even though all non-land/ocean pixels hold `-9999.0`! Always apply `(arr > -9990)` (or `arr >= 0`) rather than trusting `src.nodata`.
   - For `0.5°` global gauge-based land daily rainfall, inspect `https://downloads.psl.noaa.gov/Datasets/cpc_global_precip/` (`precip.YYYY.nc`, `~58 MB/yr`).
4. **Route PRISM and atmospheric reanalyses cleanly.**
   - Consult [PRISM Oregon State](https://prism.oregonstate.edu/) for topographically weighted 800 m/4 km U.S. precipitation/temperature normals & recent series.
   - For **ERA5 / ERA5-Land**, use [ERA5 and ERA5-Land reanalysis data](../era5-reanalysis-data/SKILL.md) (`ARCO-ERA5`, `NSF NCAR`, or CDS API v2); for `CERRA`, `BARRA-R2`, `JRA-3Q`, and `MERRA-2`, follow [weather model runs](../weather-model-runs/SKILL.md) and state dataset version and accumulation conventions explicitly.

## Example

**Request:** Compare NOAA `nClimGrid-Daily` November (`scaled`) vs. December (`prelim`), verify UCSB `CHIRPS v3.0` (`2025-01-22`), and check NOAA PSL `precip.2026.nc`.

1. **NOAA `nClimGrid-Daily` (`(time, 596, 1385)` CONUS `~5 km`):**
   - `ncdd-202611-grd-scaled.nc` (`58,809,195 bytes`): **`30/30` days populated**; day 30 (`idx=29`) `tavg = -13.02` to `+24.90 °C`, `prcp = 0.00` to `62.86 mm`.
   - `ncdd-202612-grd-prelim.nc` (`12,305,271 bytes`): **`4/31` days populated** (`last_day_idx=3`, trailing days masked); day 4 `tavg = -8.95` to `+27.52 °C`, `prcp = 0.00` to `79.81 mm`.
2. **UCSB `CHIRPS v3.0` (`chirps-v3.0.rnl.2025.01.22.tif`, `13,161,856 bytes`):**
   - `EPSG:4326`, `0.05° × 0.05°`, shape `(2400, 7200)` (`60°S–60°N`, `-180°–180°`), **`src.nodata=None`**, with **`-9999.0`** masking oceans and `2,280,474` positive precip cells up to **`170.94 mm/day`**.
3. **NOAA PSL CPC Global Precip:** Confirmed `precip.2026.nc` (`58,412,544 bytes`) & `precip.2025.nc` live (`HTTP 200`).

See [reanalysis and gridded recipes](references/reanalysis-recipes.md) for standalone Python `nClimGrid-Daily` populated-timestep scanning, `CHIRPS v3.0` `-9999.0` masking, `BARRA-R2` THREDDS URLs, and `cos(lat)` weighted averaging.

## Limitations

- Active-month `-prelim.nc` files in `nClimGrid-Daily` pre-allocate future days with masked arrays (`0` valid cells at index `-1`).
- `CHIRPS v3.0` `rnl` GeoTIFFs omit a `NODATA` GeoTIFF tag (`None`), causing naive raster tools to average `-9999.0` fill cells unless manually filtered.
- ERA5/CERRA and MERRA-2 downloads require free CDS or NASA Earthdata registration; PRISM terms restrict unapproved commercial mirroring.
