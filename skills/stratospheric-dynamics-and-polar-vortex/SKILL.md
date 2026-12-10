---
name: stratospheric-dynamics-and-polar-vortex
description: Analyze stratospheric polar vortex winds and Sudden Stratospheric Warming (SSW) metrics at 10-100 hPa, compute cos(lat)-weighted polar cap temperatures and zonal Fourier Wave-1/Wave-2 amplitudes from GFS 0.25° GRIB2 byte ranges, inspect tropical-polar tropopause contrast (WMO thermal and PV=2e-06 dynamic tropopause), and parse NOAA CPC/PSL AO, AAO, PNA, and fixed-width QBO indices. Use when evaluating 10 hPa 60°N zonal flow reversals, split vs displacement vortex waves, or fixed-width QBO text traps.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Stratospheric Dynamics and Polar Vortex

Quantify stratospheric polar-vortex strength, wave-number displacement vs. split geometry, QBO wind shear, tropopause structure, and teleconnection indices without polar area-weighting errors or fixed-width ASCII parsing bugs.

## Overview

Subseasonal extratropical predictability relies heavily on stratosphere–troposphere coupling: weak or reversed `10 hPa` `60°N` zonal winds (**Sudden Stratospheric Warmings, SSW**), wave-1 displacement vs. wave-2 split planetary waves, equatorial **Quasi-Biennial Oscillation (QBO)** winds at `30` and `50 hPa`, and tropopause folding (`±2 PVU`). **NOAA GFS `0.25°`** publishes global `10`, `30`, `50`, and `100 hPa` heights, winds, temperatures, `WMO` thermal tropopause (`PRES`/`TMP`), and `PV=±2e-06` dynamic tropopause fields via `.idx` byte ranges, while **NOAA CPC & PSL** maintain daily `AO`/`AAO`/`PNA` and monthly `QBO` indices. Pair synoptic tropospheric waves with [upper-air charts and jet streams](../upper-air-charts-and-jet-streams/SKILL.md) and long-range outlooks with [subseasonal and seasonal outlooks](../subseasonal-and-seasonal-outlooks/SKILL.md).

## When to Use

- Compute `10`, `30`, `50`, and `100 hPa` zonal-mean wind `[u](60°N)` to evaluate WMO major SSW criteria (`[u](60°N, 10 hPa) < 0 m s⁻¹` and `T(90°N) - T(60°N) > 0 K`).
- Decompose `60°N` `10 hPa` geopotential height into **zonal Fourier Wave-1 vs. Wave-2 amplitudes** (`m`) to distinguish vortex displacement (`Wave 1`) from vortex split (`Wave 2`).
- Compute **area-weighted (`cos(lat)`)** polar-cap (`60°–90°N`) temperature and height averages alongside equatorial `30`/`50 hPa` QBO shear and `PV=2e-06` tropopause height.
- Fetch and parse daily `CPC AO`/`AAO`/`PNA` ASCII series and monthly `PSL`/`CPC QBO` tables.

## Prerequisites

- Python packages: `requests`, `eccodes`, `numpy`.
- Review [stratosphere and polar vortex sources](references/stratosphere-vortex-sources.md), [stratosphere and polar vortex Python recipes](references/stratosphere-vortex-recipes.md), and the [NOAA GFS AWS archive](https://registry.opendata.aws/noaa-gfs-bdp-pds/).

## Instructions

1. **Pull GFS `10–100 hPa` and tropopause messages via `.idx` byte ranges (`HTTP 206`).**
   - Match `:UGRD:(10|30|50|100) mb:anl:`, `:TMP:10 mb:anl:`, `:HGT:10 mb:anl:`, `:PRES:tropopause:anl:`, `:TMP:tropopause:anl:`, and `:PRES:PV=2e-06 (Km^2/kg/s) surface:anl:` (`PV=-2e-06` tracks the Southern Hemisphere dynamic tropopause).
2. **Enforce `cos(deg2rad(lat))` area weighting and FFT wave normalization.**
   - **Never take unweighted grid means poleward of `60°N`:** regular `0.25°` meridians converge sharply toward `90°N`. In `GFS 20261208/00Z`, an unweighted `60°–90°N` mean underestimates `10 hPa` polar-cap temperature by **`-2.92 K`** (`202.440 K` unweighted vs. **`205.361 K`** cosine-weighted)!
   - Compute zonal Fourier amplitudes along the `60°N` latitude circle (`nlon = 1440`) using `fft = np.fft.rfft(z10_60n)` with `amp_k = 2.0 * np.abs(fft[k]) / nlon` (`k=1` displacement, `k=2` split).
   - Check tropical (`5°S–5°N`) cosine-weighted zonal-mean `[u]` at `30 hPa` vs. `50 hPa` for QBO phase, and compare WMO tropical tropopause (`~95–100 hPa`) against polar tropopause (`~280–300 hPa`) and `PV=2e-06` dynamic tropopause folding (`up to ~800 hPa` in deep cutoffs).
3. **Parse CPC daily teleconnections and fixed-width QBO tables safely.**
   - Daily [CPC AO](https://ftp.cpc.ncep.noaa.gov/cwlinks/norm.daily.ao.index.b500101.current.ascii), [AAO](https://ftp.cpc.ncep.noaa.gov/cwlinks/norm.daily.aao.index.b790101.current.ascii), and [PNA](https://ftp.cpc.ncep.noaa.gov/cwlinks/norm.daily.pna.index.b500101.current.ascii) files use `YYYY MM DD value` whitespace columns.
   - **Fixed-width trap in CPC QBO files (`qbo.u30.index` / `qbo.u50.index`):** Both files contain **two stacked blocks** (`ORIGINAL DATA` above `STANDARDIZED DATA`), AND adjacent tokens merge without spaces when missing `-999.90` follows a positive value (e.g., **`"18.43-999.90"`** and **`"12.87-999.90"`** in Nov–Dec 2026)! Never parse `qbo.u30/u50` with `.split()`; slice fixed column widths or extract `re.findall(r"-?\d+\.\d+", line)` after separating `ORIGINAL` vs. `STANDARDIZED`, and mask `-999.90` (`PSL qbo.data` uses `-999.00`).
4. **Report complete stratospheric provenance:** State model cycle, pressure levels, cosine-weighting bounds (`60°–90°N` or `5°S–5°N`), WMO SSW reversal status (`[u](60°N)` vs. `0 m/s`), Wave-1/Wave-2 amplitudes (`m`), and QBO block type (`ORIGINAL m/s` vs. `STANDARDIZED`).

## Example

**Request:** Diagnose the Northern Hemisphere polar vortex, wave-number regime, QBO shear, tropopause contrast, and latest CPC/PSL teleconnection indices on December 8, 2026.

1. **NOAA GFS `20261208/00Z f000` (`(721, 1440)`, `9` `HTTP 206` slices):**
   - `60.0°N` zonal-mean `[u]`: **`+34.419 m/s`** at `10 hPa`, **`+24.032 m/s`** at `30 hPa`, **`+18.175 m/s`** at `50 hPa`, **`+13.177 m/s`** at `100 hPa` — strong westerly vortex (`u10` NH range `-42.851` to `+85.089 m/s`), well away from SSW reversal.
   - Polar cap (`60°–90°N`) `10 hPa`: `cos(lat)`-weighted **`T = 205.361 K` (`-67.79 °C`)** vs. unweighted `202.440 K` (`-2.921 K` polar-convergence bias); weighted height `29,459.73 gpm`; `T(90°N) - T(60°N) = -15.992 K`.
   - `10 hPa` `60°N` height waves: **Wave-1 = `842.53 m`** vs. **Wave-2 = `187.28 m`** (Wave-1 displaced vortex).
   - Equatorial (`5°S–5°N`) QBO winds: `30 hPa = +8.923 m/s`, `50 hPa = +10.082 m/s` (westerly lower/mid stratosphere).
   - Tropopause: WMO thermal tropopause spans **`96.27 hPa` (`191.65 K`)** in the tropics (`|lat|<=15°`) vs. **`282.43 hPa`** over the polar cap (`60°–90°N`); `PV=2e-06` dynamic tropopause `PRES` spans `57.11–808.01 hPa` (global median `99.99 hPa`).
2. **CPC Daily Indices & QBO Tables:**
   - Daily ASCII (`2026-11-30` latest): **`AO = +0.085`** (`505,674 B`, `deaab2f8ad13`), **`AAO = -0.871`** (`315,018 B`, `f2b1315e9fba`), **`PNA = +0.641`** (`505,674 B`, `4dea5ba43605`).
   - `CPC qbo.u30.index` (`14,322 B`, `1bd8b0ee11ce`, `Nov 2026 = +18.43`, merged `"18.43-999.90"`) & `qbo.u50.index` (`14,322 B`, `bd73d256560f`, `Nov 2026 = +12.87`, `"12.87-999.90"`); `PSL qbo.data` (`8,152 B`, `2d06ed3d14b2`, `1948–2026`, latest non-missing `2026-02 = -23.13`).

See [stratosphere and polar vortex Python recipes](references/stratosphere-vortex-recipes.md) for runnable `cos(lat)` polar-cap weighting, WMO SSW detection, `np.fft.rfft` Wave-1/Wave-2 decomposition, and `"18.43-999.90"` QBO parsing helpers.

## Limitations

- Single analysis snapshots (`f000`) establish instantaneous polar-vortex structure; predicting SSW onset requires multi-day ensemble zonal-mean wind trajectories (GEFS / ECMWF).
- GFS standard `pgrb2.0p25` vertical sampling (`10, 30, 50, 100 hPa` plus upper levels) smooths sharp tropical tropopause inversion layers (`TTL`) relative to native hybrid/radiosonde profiles.
- CPC teleconnection ASCII tables and PSL `qbo.data` experience multi-day to multi-month publication lags (`Nov 30` / `Feb 2026` in December 8 checks), requiring GFS/ERA5 zonal means for real-time values.
