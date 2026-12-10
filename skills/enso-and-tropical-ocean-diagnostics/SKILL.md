---
name: enso-and-tropical-ocean-diagnostics
description: Retrieve and interpret coupled ENSO, SOI, MEIv2, Indian Ocean Dipole (DMI), PDO, and AMO teleconnection indices alongside NOAA RTOFS mixed-layer depth and SSH (3298x4500 tripolar) and Argo GDAC tropical Pacific 20°C isotherm depth (D20), isothermal layer depth (ILD), and barrier layer thickness. Includes standalone stdlib parsers for the CPC soi/ersst5 fixed-width -999.9 merge traps and PSL MEIv2/DMI/PDO/AMO series, plus a NumPy D20/ILD/MLD/BLT calculation. Use when handling CPC SOI two-block fixed-width -999.9 merges, SOI vs Nino3.4 sign inversion, or EOS-80 tropical thermocline calculations.
metadata:
  source: self
  source_type: self
  risk: safe
---

# ENSO and Tropical Ocean Diagnostics

Combine atmospheric pressure oscillations (`SOI`, `MEIv2`), coupled tropical sea-surface anomaly regions (`Niño 1+2`/`3`/`3.4`/`4`, Indian Ocean Dipole `DMI`), decadal basin modes (`PDO`, `AMO`), and subsurface tropical thermocline/barrier-layer structure (`RTOFS`, `Argo`) without sign confusion or fixed-width parser breaks.

## Overview

Tropical coupled air–sea variability is anchored in both **surface indices** (eastern-vs.-central Pacific SST gradient across Niño `1+2`/`3`/`3.4`/`4`, equatorial Walker circulation via Tahiti–Darwin `SOI`, multivariate `MEIv2`, Indian Ocean `DMI`) and **subsurface ocean heat storage** (`20 °C` isotherm depth `D20`, dynamic mixed-layer depth `MLD`, and salinity-stratified barrier layers `ILD - MLD`). **NOAA CPC & PSL** serve open plain-text ENSO/IOD/PDO/AMO series, **NOMADS RTOFS Global `1/12°`** distributes `3298 × 4500` diagnostic `mixed_layer_thickness` and `ssh` grids, and **Argo GDAC** distributes open NetCDF temperature/salinity profiles (`TEMP`, `PSAL`). Pair ocean currents and coral bleaching heat stress with [ocean currents and marine heatwaves](../ocean-currents-and-marine-heatwaves/SKILL.md) and seasonal tercile outlooks with [subseasonal and seasonal outlooks](../subseasonal-and-seasonal-outlooks/SKILL.md).

## When to Use

- Compare `Niño 1+2` (coastal EP) vs. `Niño 3.4` (`5°S–5°N, 170°W–120°W`) and `Niño 4` (CP) SST anomalies across [CPC Monthly ERSST.v5 (`1991–2020`)](https://www.cpc.ncep.noaa.gov/data/indices/ersst5.nino.mth.91-20.ascii) and weekly [CPC `wksst9120.for`](https://www.cpc.ncep.noaa.gov/data/indices/wksst9120.for).
- Parse [CPC `soi`](https://www.cpc.ncep.noaa.gov/data/indices/soi), [PSL `MEIv2`](https://psl.noaa.gov/enso/mei/data/meiv2.data), [PSL IOD `DMI`](https://psl.noaa.gov/gcos_wgsp/Timeseries/Data/dmi.had.long.data), [PSL `PDO`](https://psl.noaa.gov/data/correlation/pdo.data), and [PSL `AMO`](https://psl.noaa.gov/data/correlation/amon.us.long.data) while verifying publication lags and missing codes; the [index parsers](references/enso-index-parsers.md) cover the fixed-width and sentinel cases.
- Decode global `rtofs_glo_2ds_n000_diag.nc` (`mixed_layer_thickness`, `ssh`) and compute Argo tropical thermocline `D20`, `ILD` (`ΔT = 0.2 °C`), density `MLD` (`Δσ₀ = 0.03 kg m⁻³`), and barrier layer thickness (`ILD - MLD`).

## Prerequisites

- Python packages: `requests`, `netCDF4`, `numpy`; the index parsers need only the standard library.
- Review [ENSO and tropical ocean sources](references/enso-tropical-sources.md), the [index parsers and barrier-layer recipes](references/enso-index-parsers.md), and [Argo GDAC access](https://argo.ucsd.edu/data/data-from-gdacs/).

## Instructions

1. **Enforce climatology base periods, publication lags, and CPC SOI fixed-width traps.**
   - **Inverted atmospheric sign:** Positive Niño 3.4 / `MEIv2` indicates **El Niño**, whereas **negative `SOI` indicates El Niño** (lower SLP at Tahiti, higher at Darwin). Verify `ersst5.nino.mth.91-20` uses the **`1991–2020`** base period before mixing with older `1981–2010` tables.
   - **`CPC soi` two-block & no-space trap:** `https://www.cpc.ncep.noaa.gov/data/indices/soi` stacks **two blocks** (`ANOMALY` above `STANDARDIZED DATA`), AND `-999.9` missing values merge without spaces (`"-1.1-999.9"`)! Separate blocks first and slice the fixed-width cells (`4`-digit year then `12` fields of width `6`; every data row is `76` characters) instead of `.split()`, which returns `11` tokens for that row. `re.findall(r"-?\d+\.\d+", row)` alone also fails, because it returns the last token as `"-1.1-999.9"`. [CPC parser](references/enso-index-parsers.md#3-parsers)
   - **Check PSL lag dates and sentinels:** On Dec 8, 2026, `meiv2.data` reached month `11` (`ND 2026`, `-999.00` fill), `dmi.had.long.data` stopped at month `5` (`2026`, `-9999.000` fill), `pdo.data` ended at `2025-08` (`-9.99`), and `amon.us.long.data` ended at `2023-01` (`-99.990`). Never plot unmasked sentinel years. Match fills **numerically**: `pdo.data` writes `-9.90` (plus a trailing `-9.90` line), so a string set of `{"-9.99"}` misses it and the series appears to reach `2025-12`. [PSL reader](references/enso-index-parsers.md#3-parsers)
2. **Mask RTOFS `2ds_diag` tripolar fill values cleanly before subsurface summary.**
   - `rtofs_glo_2ds_n000_diag.nc` (`~194.7 MB`) stores `mixed_layer_thickness` (`m`) and `ssh` (`m`) on `(3298, 4500)` curvilinear `(Y, X)` coordinates with `_FillValue = 1.2676506e+30` over land (`8,956,636` ocean points of `14,841,000`). Use `Latitude`/`Longitude` arrays rather than assuming regular lat-lon slices.
3. **Compute Argo tropical Pacific `D20`, `ILD`, and density `MLD` from `QC == '1'` levels.**
   - Filter each tropical profile (`|LATITUDE| <= 10°`) to `TEMP_QC == '1'` and `PSAL_QC == '1'` with `PRES <= 12 dbar` surface coverage down to `>= 250 dbar`.
   - From a `~10 dbar` reference level: linearly interpolate **`D20`** (`T = 20.0 °C`), **`ILD`** (`T <= T_ref - 0.2 °C`), and **`MLD`** (`σ₀(T, S) >= σ₀_ref + 0.03 kg m⁻³` via EOS-80). Positive `ILD - MLD` reveals salinity-controlled **barrier layers** common in warm pool convective regions. The `barrier_layer()` helper returns `D20`, `ILD`, `MLD` and `BLT` together, because `BLT` alone is ambiguous when `MLD` exceeds `ILD`. [Barrier-layer calculation](references/enso-index-parsers.md#5-argo-d20-ild-mld-and-barrier-layer-thickness)
4. **Report full diagnostic provenance:** Record base climatology (`1991–2020`), valid month/season (e.g., `ND 2026` for `MEIv2`), index sign convention, QC flags (`'1'`), and ocean model/profile coordinates.

## Parsers and diagnostics

[ENSO index parsers and Argo barrier-layer diagnostics](references/enso-index-parsers.md) holds the packaged readers.

| Need | Recipe |
| --- | --- |
| Read `CPC soi` without losing a month | `parse_cpc_soi()` splits the two blocks then slices 6-character cells; `"-1.1-999.9"` de-merges as a fallback [here](references/enso-index-parsers.md#3-parsers) |
| Read `CPC ersst5.nino.mth.91-20` | `parse_cpc_ersst()` returns `{(year, month): {'nino12': (sst, anom), ...}}` [here](references/enso-index-parsers.md#3-parsers) |
| Read `PSL MEIv2`/`DMI`/`PDO`/`AMO` | `parse_psl()` returns the coverage line and `{(year, slot): value}`; `meiv2` slots are 2-month seasons [here](references/enso-index-parsers.md#3-parsers) |
| Solve `D20`/`ILD`/`MLD`/`BLT` on a filtered profile | `sigma0()` (EOS-80) plus `barrier_layer()` [here](references/enso-index-parsers.md#5-argo-d20-ild-mld-and-barrier-layer-thickness) |

The parsers were re-run against the live files on `2026-12-10` and reproduce every value recorded below:
`SOI Nov 2026 = -1.1`, `Niño 3.4 2026-06 = 29.17 (+1.44)`, `MEIv2 2026 #11 = 2.63`, `DMI 2026-05 = 0.146`,
`PDO 2025-08 = -2.71`, `AMO 2023-01 = 0.192`.

## Example

**Request:** Compare latest CPC/PSL tropical coupled indices, decode NOAA RTOFS global `MLD`/`SSH`, and diagnose tropical Pacific `D20` & barrier layer thickness from Argo on December 8, 2026.

1. **CPC & PSL Tropical / Basin Indices:**
   - `CPC ersst5.nino.mth.91-20` (`67,087 B`, `bedcd0683c07`, `918` rows, `2026-06`): `Niño 1+2 = 25.94 °C (+2.82)`, `Niño 3 = 28.33 °C (+1.71)`, `Niño 4 = 30.19 °C (+1.22)`, `Niño 3.4 = 29.17 °C (+1.44)`.
   - `CPC wksst9120.for` (`148,983 B`, `068dfa7ba027`, `02DEC2026`): Niño SST/SSTA `28.7 (+6.4)`, `30.0 (+4.9)`, `30.2 (+3.5)`, `29.9 (+1.4)`.
   - `CPC soi` (`12,968 B`, `e0357875a481`): `Nov 2026 Standardized = -1.1` (coupled El Niño atmospheric response; parsed `"-1.1-999.9"` safely); `PSL meiv2` (`5,599 B`) `2026 #11 (ND) = +2.63`; `PSL dmi_iod` `2026-05 = +0.146`; lagging `PSL pdo` ended `2025-08 = -2.71` and `PSL amo` ended `2023-01 = +0.192`.
2. **NOAA RTOFS `rtofs.20261208/rtofs_glo_2ds_n000_diag.nc` (`194,662,710 B`, SHA-256 `d6dbb114061f`):**
   - `(3298, 4500)` tripolar (`8,956,636` ocean cells): `mixed_layer_thickness` **`0.51–721.66 m`** (`median = 37.10 m`, `p95 = 111.45 m`); `ssh` `-1.935` to `+1.642 m` (`median = -0.124 m`).
3. **Argo GDAC Pacific (`20261208_prof.nc`, `8,107,552 B`, `20ebb0c2aa94`, `93` profiles):**
   - Profile `0` at `(-5.828°N, -90.414°E)`: `SST(10 dbar) = 28.203 °C`, `SSS = 34.934 PSU`, thermocline **`D20 = 131.07 dbar`**, `ILD = 35.13 dbar`, `MLD = 28.29 dbar`, yielding a **`6.84 dbar` salinity barrier layer**.

## Limitations

- Single-month ENSO SST/SOI indices establish current conditions rather than NOAA's official 5-consecutive-overlapping-season **ONI (`±0.5 °C`)** El Niño/La Niña episode classification.
- Several PSL teleconnection tables (`AMO` `2023`, `PDO` `2025`, `DMI` `May 2026`) lag real time; use updated NOAA OISST/RTOFS/Argo analyses when multi-month lags matter.
- Computing EOS-80 potential density on `10 dbar`-referenced Argo profiles neglects deep thermobaric compressibility below `~500 dbar`, though it is accurate for tropical upper-ocean `0–200 dbar` mixed-layer depth.
- A negative `ILD - MLD` means no barrier layer, not a negative thickness; report `ILD`, `MLD` and `BLT` together, and never quote `BLT` alone.
- `meiv2.data` rows are two-month seasons (`DJ ... ND`), so slot `11` is `ND`, not November; the file's footer states the ordering and should be read rather than assumed.
- The `CPC soi` and PSL files are plain text with no schema version. Byte sizes and latest valid slots are recorded above with dates because providers revise or extend rows without notice; re-read the coverage line before quoting a "latest" value.
