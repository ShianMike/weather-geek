---
name: convective-indices-and-mesoscale-diagnostics
description: Retrieve and compute severe convective thermodynamic and kinematic diagnostics including SBCAPE, MLCAPE, MUCAPE, CIN, 0-6 km and 0-1 km bulk shear (BWD), 0-3 km and 0-1 km storm-relative helicity (SRH), Updraft Helicity (MXUPHL 5000-2000 m), Lifted Index (LFTX/4LFTX), EHI, and fixed-layer STP/SCP across NOAA HRRR 3 km, NOAA GFS 0.25°, and SPC Mesoanalysis. Use when diagnosing elevated vs surface-based instability, HRRR f001+ helicity availability, or GRIB2 unit quirks in bulk shear and lifted index.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Convective Indices and Mesoscale Diagnostics

Discover, decode, and combine severe-convection thermodynamic instability and vertical wind shear fields without misinterpreting elevated `MUCAPE`, GRIB2 shear metadata units, or `f000` updraft-helicity initialization placeholders.

## Overview

Severe storm forecasting balances instability (**CAPE** / **CIN** / **LFTX**), deep-layer vertical wind shear (**0–6 km BWD** for supercell organization), low-level streamwise vorticity ingestion (**0–1 km / 0–3 km SRH** and **0–1 km BWD** for tornadogenesis), and storm-scale updraft rotation (**Updraft Helicity `MXUPHL`**). **NOAA HRRR `3 km`** exposes surface, mixed-layer (`90–0 mb`), and most-unstable (`255–0 mb`) parcels alongside vector shear components (`VUCSH`/`VVCSH`) and `5000–2000 m` `MXUPHL` on forecast hours (`f001+`), while **NOAA GFS `0.25°`** covers global parcels (`180–0 mb` and `255–0 mb`), `HLCY`, and best 4-layer lifted index (`4LFTX`). Pair sounding parcel traces with [upper-air sounding analysis](../upper-air-sounding-analysis/SKILL.md), hazard areas with [weather outlooks](../weather-outlooks/SKILL.md), and event reports with [severe storm reports](../severe-storm-reports/SKILL.md).

## When to Use

- Compare surface-based (`SBCAPE`), mixed-layer (`MLCAPE`), and most-unstable (`MUCAPE`) parcels across a baroclinic boundary to detect elevated instability (`MUCAPE >> 0` where `SBCAPE == 0`).
- Pull `0–6 km` and `0–1 km` bulk wind difference (`VUCSH`/`VVCSH`), `0–3 km`/`0–1 km` `HLCY` (`SRH`), and `MXUPHL` (`5000–2000 m` max hourly updraft helicity) from [GCP HRRR](https://storage.googleapis.com/high-resolution-rapid-refresh/) via `.idx` byte ranges.
- Compute composite indices such as Energy-Helicity Index (`EHI = CAPE * SRH / 160,000`), Supercell Composite (`SCP`), and fixed-layer Significant Tornado Parameter (`STP`) with shear clamping (`BWD6`).
- Cross-check operational convective analysis contours using [SPC Mesoanalysis](https://www.spc.noaa.gov/exper/mesoanalysis/) and climatological percentile context using [SPC Sounding Climatology](https://www.spc.noaa.gov/exper/soundingclimo/).

## Prerequisites

- Python packages: `requests`, `eccodes`, `cfgrib`, `numpy`.
- Review [convective and mesoscale sources](references/convective-mesoscale-sources.md), standalone Python helpers in [convective diagnostics recipes](references/convective-diagnostics-recipes.md), and the [NOAA GFS AWS archive](https://registry.opendata.aws/noaa-gfs-bdp-pds/).

## Instructions

1. **Resolve exact parcel layer and forecast hour (`f000` vs. `f001+`) before fetching.**
   - Always check `.idx` level strings carefully: **HRRR** mixed-layer is **`90-0 mb above ground`**, whereas **GFS** publishes **`180-0 mb above ground`**, and both use **`255-0 mb above ground`** for most-unstable (`MUCAPE`/`MUCIN`). Fetch `sb`, `ml`, and `mu` separately by `.idx` byte offset (`HTTP 206`) because all share `shortName="cape"`.
   - **Never pull `MXUPHL` from analysis `f000`:** `hrrr.wrfsfcf00.grib2.idx` lists placeholder `:MXUPHL:...:0-0 day max fcst:` lines (`424 B` empty initialization arrays). Switch to **`f001+`** (`0-1 hour max fcst:`) for nonzero storm-rotation diagnostics.
2. **Decode HRRR `VUCSH`/`VVCSH`, `MXUPHL`, `CIN`, and `LFTX`/`4LFTX` with verified unit rules.**
   - **Bulk shear metadata trap:** ecCodes reports **`units="s**-1"`** on HRRR `:VUCSH:` and `:VVCSH:` (`0-6000 m` and `0-1000 m`), even though numeric magnitudes are vector wind differences in **`m s⁻¹`** (`hypot(VUCSH, VVCSH)` reaches `59.65 m/s = 115.95 kt`). Convert to knots via `× 1.943844`.
   - **`MXUPHL` metadata:** ecCodes reports `shortName="unknown"`, `units="unknown"` (`m² s⁻²`).
   - **Lifted Index (`LFTX` / `4LFTX`) units:** Reported in **`K` (temperature difference `ΔK == Δ°C`)**, not absolute Kelvin; negative values (`-6.5` HRRR, `-8.74` GFS) denote unstable buoyancy — never subtract `273.15`.
   - **`CIN` sign & GRIB2 packing jitter:** Convective inhibition is negative (`<= 0 J kg⁻¹`, down to `-1618.96` in GFS), though GFS GRIB2 decimal packing can leave tiny positive `+0.03967 J kg⁻¹` noise on zero cells (`np.minimum(cin, 0.0)` before using in STP denominators).
3. **Compute vector bulk shear and clamped composite indices.**
   - Vector magnitude: `bwd6 = np.hypot(u_shr6, v_shr6)` (`m/s`), `bwd1 = np.hypot(u_shr1, v_shr1)`.
   - Energy-Helicity Index: `ehi = (cape * srh) / 160000.0` (keep `SBCAPE`-based and `MLCAPE`-based EHI clearly labeled).
   - Supercell Composite (non-buoyancy-normalized core term): clamp effective deep-shear factor `bwd6_eff = 0` for `< 10 m/s`, linearly scaled `bwd6 / 20` on `[10, 30]`, capped at `1.5` above `30 m/s` before multiplying `(mu_cape / 1000.0) * (np.maximum(srh3, 0.0) / 50.0) * bwd6_eff`.
4. **Report full convective provenance:** State model (`HRRR 3 km` vs. `GFS 0.25°`), init UTC and forecast hour (`f000` vs. `f001`), exact parcel definitions (`surface`, `90-0 mb`, `180-0 mb`, `255-0 mb`), shear layers (`0-6 km` vs. `0-1 km`), and any unit/metadata overrides applied.

## Example

**Request:** Compare surface vs. elevated instability, vector bulk shear, `EHI`, `SCP`, and `MXUPHL` across CONUS in HRRR `f001` vs. global GFS `f000` on December 8, 2026.

1. **NOAA HRRR `3 km` (`20261208/12Z f001`, `(1059, 1799)` CONUS, `14` `HTTP 206` slices):**
   - `f00` vs. `f01`: verified `f00` `.idx` held `0-0 day max fcst:` placeholders (`~424 B`), while `f01` `MXUPHL 5000-2000 m` (`62,486 B`, `566d19cfc869`) decoded `0.0–16.9 m² s⁻²` (`0` cells `>= 25`).
   - Parcels: `SBCAPE` max `2060.0 J/kg` (`480,619 > 0` cells), `MLCAPE 90-0 mb` max `1570.0 J/kg` (`336,913 > 0`), `MUCAPE 255-0 mb` max `2060.0 J/kg` (`423,270 > 0`), isolating **`4,403` elevated-instability CONUS cells** (`MUCAPE >= 100` where `SBCAPE == 0`).
   - Kinematics & composites: `BWD6` median `21.85 m/s`, max **`59.65 m/s` (`115.95 kt`)**; `SRH 0-3 km` `-318.0` to `859.0 m² s⁻²`; `SRH 0-1 km` `-285.8` to `684.8 m² s⁻²`; `LFTX` `-6.5` to `34.1 ΔK`; peak `EHI_SB = 2.4975`, `EHI_ML = 1.89`, `SCP_nolcl = 8.4005`.
2. **NOAA GFS `0.25°` (`20261208/00Z f000`, `(721, 1440)` global, `6` `HTTP 206` slices):**
   - `SBCAPE` max **`3511.0 J/kg`**, `MLCAPE (180-0 mb)` max **`2797.0 J/kg`**, `MUCAPE (255-0 mb)` max `3511.0 J/kg`, `SB CIN` `-1618.96` to `+0.03967 J/kg` (packing residual on zeros), `SRH 0-3 km` `-699.82` to `1858.18 m² s⁻²`, and `4LFTX` `-8.74` to `+46.86 ΔK`.

See [convective diagnostics recipes](references/convective-diagnostics-recipes.md) for standalone `.idx` parsing, `f000` `MXUPHL` placeholder rejection, `VUCSH`/`VVCSH` unit override, and `EHI`/`SCP`/`STP` functions.

## Limitations

- Single-column thermodynamic indices (`CAPE`/`CIN`/`EHI`) ignore convective initiation triggers, cap erosion rate, and storm mode (linear vs. discrete) that require reflectivity/updraft-helicity inspection or soundings.
- HRRR fixed-layer shear (`0–6 km` / `0–1 km`) uses `surface`–`6 km` rather than effective inflow layer shear (`EBWD`); deep warm-sector vs. cool-sector frontal boundaries can inflate fixed-layer shear.
- GRIB2 readers (`cfgrib`/`eccodes`) report incorrect units (`s**-1` on `VUCSH`/`VVCSH` and `K` on `LFTX`/`4LFTX`) and `unknown` on `MXUPHL`, so downstream workflows must enforce physical units explicitly.
