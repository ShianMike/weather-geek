---
name: atmospheric-transport-and-trace-gas-satellites
description: Attribute smoke, dust, ozone, and pollution plumes by running NOAA ARL HYSPLIT backward/forward trajectories and 27-member meteorological ensembles against GDAS/GFS/NAM/HRRR archives, parsing tdump ASCII endpoint files, then cross-checking transport with NASA/SAO TEMPO hourly daytime NO2/HCHO/O3 columns over North America, ESA Sentinel-5P TROPOMI daily global NO2/CH4/CO/SO2/HCHO/O3 columns, hyperspectral IR sounders (IASI, CrIS, AIRS), and active cloud/aerosol profilers (CloudSat, CALIPSO, EarthCARE). Use when applying TEMPO main_data_quality_flag or TROPOMI qa_value filters, separating tropospheric from stratospheric columns, or pairing trajectories with column and profile observations.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Atmospheric transport and trace-gas satellites

Pair Lagrangian transport modeling (`HYSPLIT`) with satellite trace-gas columns (`TEMPO`, `TROPOMI`), hyperspectral IR sounder profiles (`IASI`, `CrIS`, `AIRS`), and active cloud/aerosol curtains (`CloudSat`, `CALIPSO`, `EarthCARE`) to attribute plumes and composition anomalies.

## Overview

Plume attribution needs two independent legs: a transport leg that says where the air came from, and an observation leg that confirms the quantity arrived. `HYSPLIT` provides the transport leg from NOAA ARL's HYSPLIT-ready meteorological archives (`GDAS`, `GFS`, `NAM`, `HRRR`) as backward or forward trajectories in `tdump` ASCII files, with a 27-member meteorological-grid-offset ensemble to expose transport uncertainty. The observation leg spans three satellite tiers: hourly daytime geostationary columns over North America (NASA/SAO `TEMPO` for `NO2`, `HCHO`, `O3`), once-daily global columns from a sun-synchronous orbit (ESA `TROPOMI` on Sentinel-5P for `NO2`, `CH4`, `CO`, `SO2`, `HCHO`, `O3`), and vertical structure from hyperspectral IR sounders (`IASI`, `CrIS`, `AIRS`) plus active profiling (CloudSat `94 GHz` CPR, CALIPSO `CALIOP` `532/1064 nm`, ESA/JAXA `EarthCARE` with CPR Doppler + `ATLID` `355 nm` + `MSI` + `BBR`). This skill routes each tier and enforces each product's quality-filter contract (`main_data_quality_flag`, `qa_value`, cloud fraction, AMF assumptions) before comparing them.

## When to Use

- Attribute a plume, aerosol layer, or trace-gas enhancement at a receptor to a source region with backward trajectories (or forward trajectories from a candidate source), including 27-member ensemble spread.
- Retrieve ARL meteorological archive files (`GDAS`, `GFS`, `NAM`, `HRRR`) and decode `tdump` trajectory files, including diagnostic fields such as `PRESSURE`, `THETA`, `MIXDEPTH`, `RAINFALL`, and `SUN_FLUX`.
- Get hourly daytime `NO2`, `HCHO`, or `O3` columns over North America from `TEMPO` (`L2` swath or `L3` `0.02°` gridded).
- Get once-daily global `NO2`, `CH4`, `CO`, `SO2`, `HCHO`, or `O3` columns from `TROPOMI` with strict `qa_value` filtering and averaging-kernel comparisons.
- Add vertical structure with hyperspectral IR sounders or active cloud/aerosol profilers for the same event.

## Prerequisites

- HYSPLIT: ARL READY web trajectory runs need no registration ([Get/Run HYSPLIT](https://www.arl.noaa.gov/hysplit/getrun-hysplit/)); the ARL HYSPLIT-compatible meteorological archive is mirrored on keyless anonymous AWS S3 (`noaa-oar-arl-hysplit-pds`). `tdump` files are plain ASCII, so the bundled parser needs only the Python standard library.
- TEMPO: free NASA Earthdata account (ASDC / `LARC_CLOUD` collections) plus a NetCDF4 reader (`netCDF4`, `h5netcdf`, or `xarray`).
- TROPOMI: free Copernicus Data Space Ecosystem account (`dataspace.copernicus.eu`); documented anonymous AWS mirrors exist for some collections.
- IASI / CloudSat / CALIPSO / EarthCARE routes, auth, and mission status: see [trace-gas, hyperspectral, and active satellites](references/trace-gas-hyperspectral-and-active-satellites.md).
- For surface smoke/dust impacts see [wildfire smoke and air quality](../wildfire-smoke-and-air-quality/SKILL.md) and [air quality forecasts and dust](../air-quality-forecasts-and-dust/SKILL.md); for background greenhouse-gas and ozone baselines see [atmospheric composition and ozone](../atmospheric-composition-and-ozone/SKILL.md); for LEO swath pairing mechanics see [polar-orbiting satellite swaths](../polar-orbiting-satellite-swaths/SKILL.md).

## Instructions

1. **Resolve the transport question before touching data.**
   - Fix the receptor (or candidate source) coordinates, starting height(s), and runtime: backward trajectories run toward the source region (commonly 24–120 h), forward trajectories run from a source to receptors.
   - Choose meteorology by domain and resolution: `gdas1` / `gdas0p5` (global), `gfs0p25` (global, 2019–present), `nam12` (CONUS, 2007–present), `hrrr` (CONUS `3 km`, historical archive no longer updated). See the archive catalog in [HYSPLIT transport and trajectories](references/hysplit-transport-and-trajectories.md).
2. **Run the trajectory and decode the `tdump` endpoint file.**
   - Run single or ensemble trajectories on ARL READY (web, no registration) or a local HYSPLIT install; fetch ARL meteorological files from the keyless S3 mirror for local runs.
   - Decode with the pure-Python parser in [HYSPLIT transport and trajectories](references/hysplit-transport-and-trajectories.md). Rows carry trajectory number, grid number, date/time, forecast hour, age, **latitude then longitude**, height in meters **above ground level**, then the requested diagnostics (`PRESSURE` always first).
   - For uncertainty, run the 27-member ensemble (±1 meteorological grid point in X and Y, ~0.01 sigma units ≈ ~250 m in Z, i.e., all 3×3×3 offsets) and report endpoint spread, not a single deterministic path.
3. **Confirm arrival with TEMPO (hourly daytime North America).**
   - Discover collections on NASA CMR (`cmr.earthdata.nasa.gov`, short names `TEMPO_NO2_L2`, `TEMPO_HCHO_L2`, `TEMPO_O3TOT_L2`; `V04` current, provider `LARC_CLOUD`) and download through Earthdata/ASDC.
   - Read `L2` swath or `L3` `0.02°` gridded NetCDF4; work inside the `product`, `geolocation`, `qa_status`, and `support_data` groups rather than assuming a flat variable list.
   - Filter: keep `main_data_quality_flag == 0`, `eff_cloud_fraction <= 0.2`, and physically sensible solar/viewing zenith-angle limits; never use pixels where the flag is the fill value (retrieval not attempted).
   - Keep tropospheric and stratospheric columns separate (the NO2 product provides both); tropospheric columns depend on the air-mass factor (`AMF`) and its a priori profile assumptions.
4. **Confirm with TROPOMI (once-daily global).**
   - Route through the Copernicus Data Space Ecosystem (registered account) or the documented AWS mirrors; keep `OFFL`/`RPRO` processing streams distinct.
   - Filter strictly: `qa_value > 0.75` for `NO2` and `HCHO`, `qa_value > 0.50` for `CO` and `CH4` (and the relaxed `SO2` threshold); apply averaging kernels when comparing columns with model or profile data.
5. **Add vertical structure when columns alone are ambiguous.**
   - Hyperspectral IR sounders: EUMETSAT Metop `IASI` (`8461` channels, `645–2760 cm-1`), JPSS `CrIS` (`FSR`), Aqua `AIRS` `L2`.
   - Active profilers: CloudSat `94 GHz` CPR (radar operations ceased 2023-12-20; daylight-only after the 2011 battery anomaly), CALIPSO `CALIOP` `532/1064 nm` (science mission ended 2023-08-01), and `EarthCARE` (CPR with Doppler + `ATLID` `355 nm` + `MSI` + `BBR`) for events after 2024.
   - Routes, auth requirements, and `Documented` status are itemized in [trace-gas, hyperspectral, and active satellites](references/trace-gas-hyperspectral-and-active-satellites.md).
6. **Cross-check both legs and report provenance.**
   - Report trajectory endpoints and ensemble spread next to the satellite product, version, and filter thresholds applied, plus remaining cloud/AMF caveats. An attribution supported by only one leg is a hypothesis, not a result.

## Output and Verification

- Record receptor coordinates, starting heights (m AGL and terrain offset `TERR_MSL`), meteorology dataset (`gdas1`/`gfs0p25`/`nam12`), UTC trajectory window, and 27-member ensemble spread alongside satellite collection short name, version (`V04` `TEMPO` / `NRTI`/`OFFL` `TROPOMI`), `qa_value` or `main_data_quality_flag` filter threshold, and retained pixel count.
- Verify one `tdump` endpoint row (confirmed `lat` precedes `lon` and `PRESSURE` appears first) or one ARL meteorological `INDX` header, plus the satellite file's `NaN`/quality-flag mask count before reporting an attribution.

## Example

**Request:** Determine whether an `HCHO` enhancement over the U.S. Southeast on a summer afternoon reflects local photochemistry or transported wildfire smoke, using a 48-hour backward trajectory.

1. Run 48-hour backward trajectories from the receptor at `500 m`, `1000 m`, and `1500 m` AGL on ARL READY with `gfs0p25`/`nam12` meteorology, plus the 27-member ensemble from the `1000 m` start.
2. Decode the `tdump` files with the bundled pure-Python parser; cluster the 27 ensemble endpoints and report the fraction of members crossing the fire region within the plume layer (heights are AGL; convert with the `TERR_MSL` diagnostic if MSL is needed).
3. Pull the `TEMPO_HCHO_L2` granule for the same UTC hour; keep `main_data_quality_flag == 0` and `eff_cloud_fraction <= 0.2`, and inspect the zenith-angle fields in `support_data` before mapping.
4. Pull TROPOMI `HCHO` (`qa_value > 0.75`) for the same day as an independent daily check.
5. Record product versions, filter thresholds, and how many pixels each filter removed.

*Verification level: `Documented`. Each route above is described by its producer; the keyless ARL S3 archive listing was endpoint-checked on December 10, 2026, and the TEMPO CMR collection IDs were endpoint-checked the same day. Hosted runs to record exact `tdump` rows, TEMPO/TROPOMI granule identities, and decoded values are `Replay pending`.*

## Limitations

- Trajectory uncertainty grows with runtime and is largest in weak synoptic flow and near convection; a single deterministic trajectory understates it, so use the 27-member ensemble.
- `tdump` heights are meters AGL (not MSL, not pressure), and row order is latitude then longitude — mixing these up silently corrupts plume-layer comparisons.
- `TEMPO` observes the Greater North America field of regard during daylight only; `TROPOMI` gives one early-afternoon overpass per day. Cloud-contaminated retrievals must be excluded, and tropospheric columns carry AMF profile-assumption error.
- `CH4` requires bias-corrected fields and the inner swath (`VZA < 60°`); `CO` and `CH4` relax to `qa_value > 0.50`, which does not remove every bad pixel.
- Active profilers sample narrow ground-track curtains, not areas; CloudSat and CALIPSO ended in 2023, so 2024-and-later events need `EarthCARE` or passive sounders.
- Every route not marked `Endpoint checked` in the references is `Documented / Replay pending`.
