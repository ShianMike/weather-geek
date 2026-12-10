---
name: wrf-mpas-and-wofs-output
description: Decode and verify native convection-scale model output and gridded analyses - WRF ARW wrfout_d0* NetCDF4 (Arakawa-C unstaggering, base-state reconstruction, cumulative precipitation split), MPAS-A Voronoi unstructured meshes (radian coordinates, connectivity arrays, staggered zgrid), NSSL WoFS 3 km 18-member rapidly-updating storm ensembles, and NOAA URMA 2.5 km analyses with 2dvarerr uncertainty fields. Use when decoding raw WRF/MPAS NetCDF, unstructured-mesh fields, WoFS ensemble probabilities, or CONUS surface analyses.
metadata:
  source: self
  source_type: self
  risk: safe
---

# WRF, MPAS, WoFS, and URMA Native Output

Retrieve and decode four native-format families that standard lat-lon GRIB readers do not handle: **WRF ARW** `wrfout_d0*` (staggered curvilinear NetCDF4), **MPAS-A** (unstructured Voronoi mesh NetCDF), **NSSL WoFS** (rapidly-updating 3 km storm ensembles), and **NOAA URMA** (`2.5 km` NDFD-grid GRIB2 analyses). Each family carries perturbation- or staggered-form fields that must be reconstructed before physical use, and each has distinct delivery routes. For standard GRIB2 model cycles use [weather model runs](../weather-model-runs/SKILL.md); for member and probability conventions use [ensemble forecasts and probabilities](../ensemble-forecasts-and-probabilities/SKILL.md).

## When to Use

- Decode **`wrfout_d0*` ARW output**: unstagger `U`/`V`/`W`/`PH` from `*_stag` dimensions, reconstruct `theta = T + 300.0`, `pres = P + PB`, geopotential height `(PH + PHB) / 9.81`, rotate `U10`/`V10` to earth-relative with `SINALPHA`/`COSALPHA`, split cumulative `RAINC + RAINNC + RAINSH` across `XTIME`, or build native coordinates from `MAP_PROJ` (Lambert, Polar Stereographic, Mercator, Lat-Lon).
- Read **MPAS-A** unstructured output: `nCells`/`nVertices`/`nEdges` dimensions, radian `latCell`/`lonCell`, `areaCell` weights, `cellsOnCell`/`cellsOnVertex` connectivity, `pressure_base + pressure_p`, staggered `zgrid` on `nVertLevelsP1`, and spatial extraction via `cKDTree`, Delaunay triangulation, or `UXarray`.
- Retrieve **WoFS** (Warn-on-Forecast System) storm-scale ensembles: `3 km` 18-member baseline plus the `1.5 km` WoF Hybrid deterministic member, 5-minute product cadence, `UP_HELI_MAX` and `REFD_MAX` diagnostics, ensemble probabilities and paintball swaths, and its rapidly-updating latency behavior.
- Retrieve and verify **URMA** (`2.5 km` CONUS, plus AK, HI domains) analyses and the accompanying **`2dvarerr` analysis-uncertainty fields** from `s3://noaa-urma-pds` or NOMADS, and choose between URMA and the `1 h` real-time **RTMA** based on latency and observation content.
- Cross-check analyses against storm-scale context with [convective indices and mesoscale diagnostics](../convective-indices-and-mesoscale-diagnostics/SKILL.md), [NOAA MRMS products](../noaa-mrms-products/SKILL.md) for radar-based QPE, and [severe storm reports](../severe-storm-reports/SKILL.md) for event verification.

## Required Inputs

1. **Model family and file object**: raw `wrfout_d0<domain>_<YYYY-MM-DD_HH:MM:SS>` (plus `wrfinput`/`wrfbdy`/`geo_em` companions), MPAS-A `x*.static.nc` mesh plus `history.*.nc`/`diag.*.nc` streams, a WoFS cycle and member or product type, or a URMA domain and valid hour.
2. **Spatial and temporal domain**: point, box, or full grid; initialization or valid UTC time; for forecasts, lead or accumulation window (WoFS minutes `00..90`/`180`, URMA hourly analyses, WRF/MPAS output intervals).
3. **Quantity and form**: instantaneous versus cumulative (precipitation totals, `UP_HELI_MAX` window maxima), staggered versus cell-centered, grid-relative versus earth-relative winds, analysis versus uncertainty field.
4. **Route constraints**: keyless HTTP (AWS S3, NOMADS, NSSL viewers) versus hosted-file access; retention windows (NOMADS URMA rolls ~14 days; WoFS is real-time only).

## Procedure

1. **Identify the family and exact file object.** Confirm the producer, domain (WRF `d01..`, MPAS mesh `x1.<cells>.static.nc`, WoFS CONUS subset, URMA `urma2p5`/`akurma`/`hiurma`), and the file naming before fetching. WRF `wrfout` files carry a `Times` character stamp and `XTIME` (minutes since start); URMA objects follow `urma2p5.t<HH>z.2dvaranl_ndfd.grb2_wexp` plus `.idx`. [WoFS and URMA routes and evidence](references/wofs-and-urma-routes.md)

2. **Decode WRF staggered grids and reconstruct base states.** Average Arakawa-C staggered arrays (`0.5 * (A[..., :-1] + A[..., 1:])` on the matching axis), then rebuild full fields (`theta`, pressure, height, temperature) before any physical diagnostic. Never contour raw `T`, `P`, or `PH`. [WRF and MPAS grids and decoding](references/wrf-mpas-grids-and-decoding.md)

3. **Handle MPAS unstructured geometry explicitly.** Convert radian coordinates, select cells by nearest-neighbor or polygon membership, area-weight every regional statistic with `areaCell`, and rebuild triangular connectivity from `cellsOnVertex` for display. Never treat MPAS cells as a lat-lon grid.

4. **Resolve the WoFS route before promising a decode.** The NSSL realtime viewers (`wof.nssl.noaa.gov`, `cbwofs.nssl.noaa.gov`) and product documentation are verified; the documented AWS bucket (`s3://noaa-wofs-pds`) returned `NoSuchBucket` and THREDDS catalog paths returned `404` on `2026-12-10`. Record the exact check when using documented `wofs_ALL_*` / `wofs_ENS_*` / `wofs_SWT_*` streams, and treat file-level access as pending until a cycle resolves. [WoFS routes and evidence](references/wofs-and-urma-routes.md)

5. **Fetch URMA fields with byte-range subsetting and keep the uncertainty fields.** Read the wgrib2-style `.idx`, compute message byte spans, and issue HTTP `Range` requests for only the fields needed (`t2m`, `d2m`, `u10`, `v10`); pair each analysis with its matching `2dvarerr` message before quoting values as "observations". Use RTMA (`com/rtma/prod/`) when the request needs ~`1 h` latency instead of URMA's delayed, observation-rich analysis.

6. **Verify one reconstructed value before reporting.** Check coordinate plausibility (terrain height at a known point, pressure decreasing with model level, cumulative precipitation non-decreasing across `XTIME`), cross-check against the provider's own viewer or an independent reader (wrf-python, xwrf, UXarray, cfgrib), and label every claim with its evidence level (`Documented`, `Endpoint checked`, `Sample checked`, `Decoded`). replay the fixed-input decodes and live fetches in the linked recipes.

## Output and Verification

Report:

- The exact object identity (file path or S3 key, cycle, domain, member), the retrieval time, and the evidence level reached for each claim.
- Reconstructed units after decoding (`K`, `Pa` -> `hPa`, `m² s⁻²` -> `m`, radians -> degrees, grid-relative -> earth-relative) and the staggered-to-mass interpolation applied.
- For accumulations: the differencing rule (same run, member, variable, and accumulation start; no cross-run differences; WRF resets at simulation start, URMA `pcp_01h`/`pcp_06h` are interval analyses).
- For WoFS: whether values are member fields, ensemble means, percentiles, or member-fraction probabilities, and the 5-minute versus 15-minute stream used.
- For URMA: the analysis-uncertainty (`2dvarerr`) value or ratio wherever a point value is quoted.
- Remaining access or coverage gaps (WoFS bulk access unresolved from this network, PR URMA domain unresolved in the bucket, retention windows).

## Realistic Example

These walkthroughs are documented and await verification with a decoded sample.

- **WRF**: given `wrfout_d01_2026-05-07_00:00:00` from a Lambert CONUS run (`MAP_PROJ = 1`), unstagger `U` (`west_east_stag`), rebuild `pres = P + PB` in `Pa`, height `z = (PH + PHB) / 9.81` on half levels, and quote `T2`-derived `°C` as 2-m potential temperature minus `273.15`. Confirm the rotation sign for `U10`/`V10` -> earth-relative against `wrf-python` `uvmet` on the hosted run before publishing winds. Total precipitation is `RAINC + RAINNC + RAINSH` differenced across `XTIME` within this run only.
- **MPAS-A**: from `x1.40962.static.nc` + one `history` stream, select the cell nearest a target lat-lon with a unit-sphere `cKDTree` (convert `latCell`/`lonCell` radians first), rebuild `pressure = pressure_base + pressure_p`, and compute a regional mean weighted by `areaCell`; interpolate nothing across cell faces without recording the rule.
- **WoFS**: for a severe-weather afternoon, use the NSSL realtime viewer (`wof.nssl.noaa.gov/realtime/`) to identify the cycles and fields (e.g., `UP_HELI_MAX` swaths and 0-1 member-fraction probabilities), then record which documented stream (`wofs_ALL_*`, `wofs_ENS_*`, `wofs_SWT_*`) the request still needs and the exact endpoint checks from [WoFS and URMA routes](references/wofs-and-urma-routes.md) that keep file-level access pending.
- **URMA**: at `2026-12-09 18Z` over CONUS, byte-range fetch `t2m`, `d2m`, `u10`, `v10` from `s3://noaa-urma-pds/urma2p5.20261209/urma2p5.t18z.2dvaranl_ndfd.grb2_wexp` using the published `.idx` offsets (message spans recorded in the reference), and fetch the matching `2dvarerr` messages before quoting the analysis against a station observation. RTMA at the same hour from `com/rtma/prod/rtma2p5.*` is the ~`1 h`-latency companion.

## Material Limitations

- **WRF/MPAS recipes are Documented, not hosted-verified.** The unstaggering, base-state, rotation, and connectivity formulas follow the WRF and MPAS user documentation; no `wrfout`/MPAS sample has been decoded to a checked value in this repo yet (`Replay pending`).
- **WoFS bulk file access is unresolved** (checked `2026-12-10`): `s3://noaa-wofs-pds` and name variants return `NoSuchBucket`, `/thredds/*` paths on both NSSL hosts return `404`, and the AWS Open Data registry entry is absent. Verified surfaces are the NSSL viewers and official documentation; the `wofs_ALL_*`/`wofs_ENS_*`/`wofs_SWT_*` stream details and `UP_HELI_MAX`/`REFD_MAX` field names remain `Documented` only.
- **URMA/RTMA distinctions are Documented**: URMA's ~`6 h` delayed, observation-enriched analysis versus RTMA's ~`1 h` real-time product, the `2.5 km` NDFD polar-stereographic grid, and domain coverage (CONUS/AK/HI documented; a PR analysis route was not found in `noaa-urma-pds` on the check date).
- **Retention**: NOMADS URMA keeps ~`14` days (`urma2p5.20261127..20261210` listed on `2026-12-10`); the S3 archive reaches back to `2014-01-29` (CONUS) but lags the latest hours; WoFS is an experimental real-time system with no committed archive.
- **Post-processed WRF archives rename fields**: public WRF-derived products such as SMN Argentina `WRFDETAR_01H_*.nc` (`s3://smn-ar-wrf`, endpoint checked `2026-12-10`) do not carry raw `wrfout` variable names; confirm each archive's own conventions before applying the raw-WRF recipes.
