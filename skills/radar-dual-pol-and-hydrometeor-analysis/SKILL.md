---
name: radar-dual-pol-and-hydrometeor-analysis
description: Retrieve and decode NOAA MRMS hail/rotation/dual-pol grids (MESH, MESH Max, MergedAzShear 0-2 and 3-6 km at 0.005°, MergedRhoHV, MergedZdr, EchoTop_18, VIL_Density, PrecipFlag) and single-site Czechia CHMI CZRAD ODIM HDF5 ZDR/RHOHV polar volumes. Use when separating MRMS dual missing codes (-999.0 and -99.0 vs -3.0), preserving valid negative ZDR values, handling AzShear 10^-3 s^-1 units, or decoding uint8 ODIM dual-pol moments.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Radar Dual-Pol and Hydrometeor Analysis

Decode multi-radar severe-convection and dual-polarization mosaics (`MRMS`) alongside native single-site polar `ZDR` and correlation coefficient (`RHOHV`) ODIM HDF5 volumes without confusing negative differential reflectivity, no-coverage codes, or `0.005°` azimuthal-shear grids.

## Overview

Dual-polarization radar discriminates hydrometeor shape, phase, and biological/ground clutter using **Differential Reflectivity (`ZDR` `dB`)** and **Cross-Correlation Coefficient (`RhoHV` / `CC`)**, while derived hail and rotation mosaics quantify convective severity (**`MESH`** hail size `mm`, **`VIL Density`** `g m⁻³`, **`EchoTop_18`** `km`, **`MergedAzShear`** rotation, and **`PrecipFlag`** hydrometeor/precipitation classes). **NOAA MRMS (`s3://noaa-mrms-pds`)** serves all CONUS grids in gzipped GRIB2, and **Czechia CHMI CZRAD** serves open single-site **`vol_zdr`** and **`vol_rhohv`** ODIM HDF5 sweeps for Brdy-Praha (`brd`) and Skalky (`ska`). Pair single-site reflectivity and velocity geometry with [ODIM radar volumes](../odim-radar-volumes/SKILL.md), MRMS QPE with [NOAA MRMS products](../noaa-mrms-products/SKILL.md), and hydrologic impacts with [flash flood and QPF/QPE analysis](../flash-flood-and-qpf-qpe-analysis/SKILL.md).

## When to Use

- Diagnose hail and storm intensity from `MRMS` `MESH_00.50`, `MESH_Max_60min`, `VIL_Density_00.50`, and `EchoTop_18_00.50`.
- Screen rotation cores using `0.005°` (`7000 × 14000`) `MergedAzShear_0-2kmAGL` and `MergedAzShear_3-6kmAGL`.
- Filter biological clutter/chaff (`RhoHV < 0.80`) from uniform rain/snow (`RhoHV >= 0.95`) and detect oblate raindrop updraft columns (`ZDR > +1.5 dB` vs. valid negative/tumbled ice `ZDR < 0 dB`) in both **MRMS** mosaics and **CHMI CZRAD ODIM HDF5** polar volumes.
- Decode categorical surface **`PrecipFlag_00.00`** precipitation regimes without interpolating integers.

## Prerequisites

- Python packages: `requests`, `eccodes`, `h5py`, `numpy`.
- Review [dual-pol and severe radar sources](references/dual-pol-sources.md), [dual-pol and hydrometeor Python recipes](references/dual-pol-recipes.md), and [MRMS operational GRIB2 tables](https://www.nssl.noaa.gov/projects/mrms/operational/tables.php).

## Instructions

1. **Expect `unknown` ecCodes triplets and product-specific sentinels on MRMS grids.**
   - All checked MRMS severe/dual-pol products declare `shortName="unknown"`, `units="unknown"`, and `bitmapPresent=0` in ecCodes/cfgrib! Always decode by explicitly matching the AWS prefix key, then inspect sentinels before statistics:
     - **`MESH`, `MESH_Max`, `EchoTop_18`, `VIL_Density` (`(3500, 7000)`, `0.01°`):** **`-3.0`** marks out-of-coverage (`~8.27M` cells) AND **`-1.0`** marks zero/below-threshold inside valid radar coverage (`p50 = -1.0` across quiet radar pixels)! Never pass `-1.0` into physical hail/echo-top averages.
     - **`MergedAzShear_0-2kmAGL` / `3-6kmAGL` (`(7000, 14000)`, `0.005°`!):** Doubles spatial resolution (`98M` cells), uses **`-3.0`** for missing corners (`~2k` cells), and stores shear in **`× 10⁻³ s⁻¹`** (`0.001 s⁻¹`, e.g., `-25.0` to `+57.0`), NOT raw `s⁻¹`!
     - **`MergedRhoHV_00.50` & `MergedZdr_00.50` (`(3500, 7000)`):** Write **BOTH `-999.0` (`~22.70M` clear/out-of-coverage)** AND **`-99.0` (`~1.75M` unfilled radar gaps)** (`MergedZdr` also has minor `-3.0` border cells)! Never mask `val < 0` on **`MergedZdr`**: valid tumbled graupel/hail and vertically oriented ice produce **genuine negative `ZDR` (`-5.5` to `0.0 dB`)**!
     - **`PrecipFlag_00.00`:** Integer categorical codes (`-3` no-coverage, `0` no-precip, `1` warm stratiform, `3` snow, `6` convective, `10` cool stratiform, `91` tropical/hail transition); resample with nearest-neighbor only.
2. **Decode single-site CHMI CZRAD `vol_zdr` / `vol_rhohv` using exact `gain`, `offset`, `nodata`, `undetect`.**
   - In `CHMI` ODIM `uint8` datasets (`(360, 650)`), read `dataset1/data1/what` attributes: `phys = raw.astype(float) * gain + offset`, masking `raw == nodata` (`255`) and `raw == undetect` (`0`). In `vol_zdr`, **`offset = -8.0, gain = 0.0625`** encodes valid negative `ZDR` (`-7.9375` to `0.0 dB`) cleanly when separated from `undetect = 0`!
3. **Cross-check dual-pol clutter screening (`RhoHV < 0.80`) against severe diagnostics.**
   - Reject high-reflectivity/`ZDR` pockets with `RhoHV < 0.80` (chaff, insects, wind turbines, sidelobe clutter) before diagnosing hail or tornado debris (`TDS` combines low `RhoHV < 0.80` co-located with cyclonic `AzShear` and high `Z`).
4. **Report complete radar provenance:** Name operator/product (`MRMS` vs. `CHMI brd`), exact UTC scan, grid geometry (`0.01°`, `0.005°`, or polar `rays × gates`), `gain`/`offset` or MRMS sentinel handling, and valid-gate counts.

## Example

**Request:** Decode live MRMS severe/dual-pol mosaics (`2026-12-08`) alongside matched CHMI Brdy (`brd`) single-site `vol_zdr` and `vol_rhohv` ODIM HDF5 sweeps (`2026-12-08 15:54:11 UTC`).

1. **NOAA MRMS Severe & Dual-Pol (`s3://noaa-mrms-pds`, `CONUS`, Dec 8, 2026):**
   - **`MESH_00.50` / `MESH_Max_60min` (`03:18Z`, `(3500, 7000)`):** `8,274,490` `-3.0` cells; valid interior dominated by `-1.0` null-hail background, peaking at **`4.0 mm`** (`MESH`) and **`18.5 mm`** (`MESH_Max_60min`).
   - **`EchoTop_18` (`434,391 B`) & `VIL_Density` (`131,595 B`):** Same `-3.0` (`8.27M`) + `-1.0` fill convention; peaks **`19.0 km`** (`EchoTop_18`) and **`2.6 g m⁻³`** (`VIL_Density`).
   - **`MergedAzShear_0-2kmAGL` (`264,068 B`, `4f0fff3c90ea`) & `3-6kmAGL` (`169,146 B`, `5ee4ac9f3827`):** `0.005°` **`(7000, 14000)`** grid; `0–2 km` spans **`-25.0` to `+57.0`** (`× 10⁻³ s⁻¹`), `3–6 km` spans `-22.0` to `+21.0`.
   - **`MergedRhoHV_00.50` (`188,406 B`, `07a8789f8d16`, `08:15Z`):** Masked `22,695,001` `-999.0` & `1,754,421` `-99.0` -> `50,578` valid pixels (`0.18–1.05`, median `0.98`, **`974` `< 0.80`** clutter/non-met, `36,959` `>= 0.95`).
   - **`MergedZdr_00.50` (`178,161 B`, `fcfa9f0178c9`, `08:15Z`):** `50,571` valid pixels (`-5.5` to **`+6.1 dB`**, median `+0.1 dB`, including **`17,374` valid `< 0 dB`** pixels).
   - **`PrecipFlag_00.00` (`135,619 B`, `867629542f17`):** `-3`: `8,357,311`, `0`: `15,589,844`, `1` (warm strat): `174,927`, `3` (snow): `227,153`, `6` (convective): `1,323`, `10` (cool strat): `149,441`, `91`: `1`.
2. **Czechia CHMI CZRAD `brd` (`20261208155411`, `(360, 650)`, `uint8`):**
   - `vol_zdr` (`831,889 B`, `4a656b9e1975`): `gain=0.0625, offset=-8.0`, `135,900` `undetect`, **`98,100` valid gates (`-7.9375` to `+7.875 dB`**, median `+0.4375`, **`37,020` `<= 0 dB`**).
   - `vol_rhohv` (`834,194 B`, `6064b6e9ea90`): `133,898` `undetect`, **`100,102` valid gates (`0.0–1.0`**, median `0.82609`, `28,238` `>= 0.95`).

## Limitations

- Mosaic `MergedRhoHV` / `MergedZdr` smooth dual-pol signatures over radar overlaps (`0.01°` CONUS grid) compared to native range-gate sweeps; inspect NEXRAD Level II (`super-res`) or CHMI ODIM polar volumes for Tornadic Debris Signatures or `ZDR` arcs.
- MRMS **`RhoHV > 1.0`** (up to **`1.05`** in Dec 8 data) occurs physically when noisy empirical estimators or calibration offsets slightly exceed theoretical `1.0`.
- MRMS severe products use mixed sentinel conventions (`-999.0` + `-99.0` vs. `-3.0` + `-1.0`); never reuse a single hard-coded mask across different MRMS product families.
