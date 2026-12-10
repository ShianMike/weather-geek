---
name: era5-reanalysis-data
description: Discover, fetch, decode, verify, and visualize ECMWF ERA5 and ERA5-Land reanalysis data from Copernicus CDS API v2, keyless Google Research ARCO-ERA5 Zarr, and keyless NSF NCAR AWS NetCDF4 archives, including geopotential height conversion, ERA5 vs ERA5-Land accumulation resets, cos(lat) area weighting, and cross-mirror verification.
metadata:
  category: reanalysis-and-nwp
  primary-sources: |-
    https://cds.climate.copernicus.eu/api/catalogue/v1/collections/reanalysis-era5-single-levels
    gs://gcp-public-data-arco-era5/ar/full_37-1h-0p25deg-chunk-1.zarr-v3
    s3://nsf-ncar-era5
---

# ERA5 and ERA5-Land Reanalysis Data

Retrieve, decode, cross-verify, and plot ECMWF **ERA5** (`0.25°`, `1940–present`, `37` pressure levels + single levels) and **ERA5-Land** (`0.1°`, `1950–present`) across keyless cloud mirrors and the official Copernicus Climate Data Store (CDS) API v2.

## When to Use

- You need global or regional hourly atmospheric reanalysis on pressure levels or single levels (`1940–present`) without API keys via **Google Research ARCO-ERA5** (`gs://gcp-public-data-arco-era5`, Zarr v3/v2) or **NSF NCAR ERA5** (`s3://nsf-ncar-era5`, NetCDF4 `ds633.0`).
- You need native **ERA5-Land (`0.1°`, `1950–present`)**, monthly means, model levels, or custom CDS spatial/variable subsetting via **Copernicus CDS API v2** (`cdsapi >= 0.7`, PAT authentication, `CC-BY-4.0`).
- You need to convert ECMWF **geopotential (`m² s⁻²`)** to height (`m`/`dam`), separate **1-hour step accumulations (`ERA5`)** from **`00 UTC` cumulative resets (`ERA5-Land`)**, apply **downward-positive** flux signs, handle **`valid_time`/`expver`** overlaps (`ERA5` vs `ERA5T`), or compute **`cos(lat)`** spherical area averages.
- Use [reanalysis and gridded climate datasets](../reanalysis-and-gridded-climate-datasets/SKILL.md) for daily gauge/satellite precipitation products (`CHIRPS`, `CPC`, `PRISM`, `nClimGrid`), [weather model runs](../weather-model-runs/SKILL.md) for `BARRA-R2`/`JRA-3Q`/`CERRA`/operational NWP, and [STRATA and SCREAM data](../strata-scream-data/SKILL.md) for `ne1024pg2` climate downscaling comparisons.

## Required Inputs

1. **Product scope**: ERA5 single levels, ERA5 pressure levels (`1..1000 hPa`, 37 levels), ERA5 vertically integrated diagnostics, ERA5 invariant fields (`LSM`, surface `Z`), or ERA5-Land (`0.1°` land surface).
2. **Spatial & temporal domain**: Point (`lat`, `lon`) or bounding box (`lat_min..lat_max`, `lon_min..lon_max`) plus UTC timestamp(s) or interval (`1940-01-01` onward). Keep local time zones only for user display.
3. **Quantity & processing intent**: Instantaneous analysis variables (`VAR_2T`, `MSL`, `Z`, `U/V`), short-forecast hourly accumulations (`tp = cp + lsp`, `ssrd`, `sshf`), spherical area statistics, cross-mirror validation, or synoptic plotting.
4. **Access constraints**: Keyless anonymous cloud access (`ARCO-ERA5` / `NSF NCAR`) vs. authenticated CDS Personal Access Token (`~/.cdsapirc`).

## Procedure

1. **Select the delivery route before fetching.**
   - Use **Google Research `ARCO-ERA5` (`gs://gcp-public-data-arco-era5/ar/full_37-1h-0p25deg-chunk-1.zarr-v3`)** first for keyless multi-variable slicing, point time series, or synoptic plots across `273` variables from `1940-01-01` to the `~5–6 day` lagged `ERA5T` edge (requiring `zarr >= 3`).
   - Use **AWS `s3://nsf-ncar-era5` (`ds633.0`)** via anonymous HTTP Range NetCDF4 reads (`s3fs` + `h5netcdf`) for individual variable archives (`194001–present`), vertically integrated fields (`e5.oper.an.vinteg`), static terrain/land-sea mask (`e5.oper.invariant/197901/`), or exact `CP`/`LSP` decomposition. Do not use retired `s3://era5-pds` (now returns `Access Denied`).
   - Use **Copernicus CDS API v2** when you need `ERA5-Land` (`0.1°`), `ERA5` monthly means (`reanalysis-era5-*-monthly-means`), model levels, or official netCDF/GRIB packaging under `CC-BY-4.0`. Inspect catalog metadata keyless first via `/api/catalogue/v1/collections/<slug>`. Details live in [ERA5 sources and collections](references/era5-sources-and-collections.md).

2. **Verify actual populated timestamps and release status (`ERA5` vs `ERA5T`).**
   - Never trust `ds.time[-1]` alone in `ARCO-ERA5`: the Zarr time axis is pre-allocated from `1900-01-01T00:00Z` to `2050-12-31T23:00Z` (`1,323,648` steps), while populated data start at `1940-01-01T00:00Z` and end ~5–6 days before UTC today (`2026-12-03T00:00Z` as checked `2026-12-09`; `1900-01-01` and `2026-12-04+` return `NaN`).
   - In CDS downloads spanning the recent ~2–3 month boundary, inspect `expver` (`0001` final ERA5 vs `0005` preliminary ERA5T) and `valid_time` (renamed from `time` in CDS v2 NetCDF), coalescing overlapping `expver` coordinates before analysis.

3. **Apply ERA5 grid, coordinate, and sign rules strictly.**
   - **Descending latitude (`90.0°` to `-90.0°`, `-0.25°`)**: Subset with `latitude=slice(lat_north, lat_south)` (never `slice(south, north)` or xarray returns zero rows).
   - **`0..359.75°` longitude**: Convert western-hemisphere longitudes using `lon_e % 360.0` (e.g., Norman, OK `-97.44°E` -> `262.56°E`, nearest `0.25°` node `262.50°E`). Wrap across `0°` when spanning the prime meridian.
   - **Geopotential to height**: Both `geopotential` (`z` in pressure levels and `Z` in `e5.oper.invariant`) are in **`m² s⁻²`**, not meters. Divide by standard gravity **`9.80665 m s⁻²`** for geopotential meters (and by `10.0` for `dam` contours).
   - **Downward-positive energy fluxes**: In ECMWF convention, fluxes are positive downwards toward Earth's surface (`surface_solar_radiation_downwards >= 0`; downward sensible heat is `+`, upward surface heating is `-`).

4. **Preserve accumulation intervals and reset semantics.**
   - In hourly **ERA5** (`CDS`, `ARCO-ERA5`, `NSF NCAR e5.oper.fc.sfc.accumu`), forecast parameters come from `06:00` and `18:00 UTC` runs (`forecast_hour = 1..12`) and are stored as **non-cumulative 1-hour step accumulations** (`tp` in `m`, `ssrd`/`sshf` in `J m⁻²`). Convert to hourly average flux via `J m⁻² / 3600 = W m⁻²` and `tp * 1000 = mm h⁻¹`. Never difference adjacent hourly ERA5 steps.
   - On `NSF NCAR` (`e5.oper.fc.sfc.accumu`), add convective + large-scale precipitation (`128_143_cp + 128_142_lsp`) because `228_tp` is not published as a pre-summed NetCDF variable.
   - By contrast, **hourly ERA5-Land** accumulates monotonically from `00 UTC` (`step 01..24`) and resets at `00 UTC`, requiring step differencing (`tp[H] - tp[H-1]` for `H = 02..24 UTC`). See [decoding, physics, and display](references/era5-decoding-physics-and-display.md).

5. **Use `cos(lat)` weighting for regional/global statistics and cross-verify mirrors.**
   - Always weight scalar regional/global means by `cos(np.deg2rad(latitude))`; unweighted global averaging at `0.25°` heavily over-weights polar rows (`-8.90 K` cold bias observed on global `2m_temperature` at `2024-05-07T00:00Z`).
   - Account for **`QuantizeBitGroomNumberOfSignificantDigits = 7`** when cross-checking `ARCO-ERA5` against `NSF NCAR` NetCDF4 (`~5.2e-4 K` RMSE on `2m_temperature`, `~5.6e-2 m² s⁻²` RMSE on `500 hPa Z`, `~3.1e-7 m` RMSE on `tp`).

6. **Render synoptic diagnostics cleanly and verify the output.**
   - Convert longitudes to `-180..180°` cleanly for CONUS maps (`longitude - 360.0` over `230..295°E`), contour `500 hPa` `Z` every `6 dam` over `250 hPa` jet isotachs (`>= 50 kt`), and pair `2m T` (`°C`) + `4 hPa` MSLP contours + `>= 1 mm h⁻¹` precip overlay. Verify raw PNG magic bytes, pixel dimensions, zero `NaN` counts on analysis slices, and exact metadata provenance.

## Output and Verification

Report:
- Exact route(s) queried (`ARCO-ERA5` Zarr store URL, `NSF NCAR` S3 keys, or `CDS` collection slug), UTC check timestamp, and dependency versions (`xarray`, `zarr`, `h5netcdf`, `gcsfs`/`s3fs`).
- Dataset bounds/release status (`ERA5` vs `ERA5T` / `expver` / `valid_time`), `NaN` count, and units before and after conversion (`m² s⁻² -> m`, `m -> mm h⁻¹`, `J m⁻² -> W m⁻²`).
- Quantitative point/grid values, `cos(lat)`-weighted vs unweighted comparison when summarizing areas, cross-mirror tolerances (where applicable), rendered image verification (dimensions/bytes), and explicit auth or latency gaps.

Checked regression metrics and replay code are documented in [verified ERA5 samples](references/verified-era5-samples.md).

## Realistic Example

On **December 9, 2026 (`16:47–16:53 UTC`)**, querying the central U.S. severe-weather evening of **`2024-05-07T00:00:00Z`** across `ARCO-ERA5` and `NSF NCAR`:
- Nearest `0.25°` node to Norman, OK (`35.25°N, 262.50°E` / `-97.50°E`, invariant surface `Z = 3587.36 m² s⁻² = 365.81 m`, `LSM = 0.9745`): `2m_temperature = 299.868 K (26.718°C)`, `MSL = 999.09 hPa`, `10m wind = 9.639 m/s`, `500 hPa z = 56192.12 m² s⁻² (Z = 5730.00 m)`, `250 hPa jet = 83.60 kt`, `ssrd = 234.58 W m⁻²`, `sshf = +25.21 W m⁻²`.
- Global `2m_temperature` (`721 × 1440`, `0` NaNs): **`288.5082 K`** (`cos(lat)`-weighted) vs **`279.6049 K`** (unweighted, **`-8.9033 K`** polar-overweight bias).
- Wet CONUS cell `(40.50°N, 262.75°E)` confirmed hourly step resets (`2.2081 mm` at `23Z`, peak `10.2294 mm` at `00Z`, `7.5358 mm` at `01Z`, `24-h sum = 21.9012 mm`).
- Full-grid `721 × 1440` cross-mirror comparison (`ARCO` vs `NCAR BitGroom-7`): `VAR_2T max_abs_diff = 9.155e-4 K`, `Z500 = 9.766e-2 m² s⁻²`, and `TP vs (CP+LSP)` = `1.961e-6 m`.
- Rendered 2-panel CONUS chart to `/tmp/era5_synoptic_2panel.png` (`2250 × 930 px`, `763,020 B`, `1.06 s`, valid PNG signature).

## Material Limitations

- **Near-real-time latency**: `CDS` and `ARCO-ERA5` extend to `~5–6 days` behind UTC real time (`2026-12-03T00:00Z` checked `2026-12-09`) as preliminary **`ERA5T`**, while `NSF NCAR` (`ds633.0`) lags `~2–3 months` (`202609` analyses, `202608` forecasts). Neither replaces real-time operational NWP or observations; pair with [weather model runs](../weather-model-runs/SKILL.md) or [surface analysis and isobars](../surface-analysis-and-isobars/SKILL.md).
- **Pre-allocated `NaN` dates in ARCO-ERA5**: Selecting dates in `1900–1939` or after the current `ERA5T` cutoff (`2026-12-04..2050-12-31`) succeeds syntactically without raising `KeyError` and silently returns `NaN`.
- **ERA5-Land absent from keyless mirrors**: Neither `ARCO-ERA5` nor `s3://nsf-ncar-era5` hosts `0.1°` `ERA5-Land` (`reanalysis-era5-land`); retrieve `ERA5-Land` through authenticated `CDS API v2` (`HTTP 401` unauthenticated).
- **Quantization and retired buckets**: `NSF NCAR` applies `BitGroom=7` significant digits (~`5e-4 K` rounding vs unquantized `ARCO-ERA5` `float32`); `s3://era5-pds` now returns `Access Denied`.
