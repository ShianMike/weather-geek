---
name: satellite-rgb-and-derived-imagery
description: Construct quantitative geostationary RGB composites (Air Mass, Day Cloud Phase Distinction, Nighttime Microphysics, synthetic-green True Color) from GOES-19 ABI-L2-MCMIPC 16-band NetCDF4 granules and decode ABI-L2-TPWC total precipitable water and ABI-L2-DMWC derived motion winds. Use when handling ABI missing solar green channel 0.51 um, 3.9 um Band 7 daytime solar contamination, uint8 DQF_C* fill traps, or TPWC multi-DQF arrays.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Satellite RGB and Derived Imagery

Build quantitative meteorological RGB composites from multi-band geostationary ABI Cloud and Moisture Imagery (`CMIP`) and decode Level 2 precipitable water and cloud-drift wind products without channel-range, solar-angle, or `DQF` dtype pitfalls.

## Overview

Multi-spectral RGB composites compress three physical band differences or reflectances into color channels for diagnosing dry stratospheric intrusions (**Air Mass**), low stratus/fog vs. high ice clouds (**Nighttime Microphysics**, **Day Cloud Phase Distinction**), and natural surface/smoke scenes (**True Color**). **NOAA GOES-19 `ABI-L2-MCMIPC`** bundles all `16` resampled `2 km` CONUS bands (`CMI_C01`–`CMI_C16`) in one NetCDF4 file, while **`ABI-L2-TPWC`** and **`ABI-L2-DMWC`** deliver column moisture and cloud-track winds. Pair native GOES-R ABI scanning geometry with [GOES ABI imagery](../goes-abi-imagery/SKILL.md) and Himawari RGB bands with [Himawari AHI](../himawari-ahi/SKILL.md).

## When to Use

- Compute normalized `[0, 1]` channels and gamma stretches for Air Mass, Nighttime Microphysics, Day Cloud Phase Distinction, or True Color RGBs from GOES-19 `ABI-L2-MCMIPC` NetCDF4 files.
- Verify daytime `3.9 µm` Band `C07` solar contamination vs. valid nighttime stratus contrast (`C13 - C07`).
- Decode GOES-19 L2 Total Precipitable Water (`ABI-L2-TPWC`) and Derived Motion Winds (`ABI-L2-DMWC`) with proper `DQF` quality filtering.

## Prerequisites

- Python packages: `requests`, `netCDF4`, `numpy`.
- Review [satellite RGB and derived imagery sources](references/rgb-derived-sources.md), [standalone RGB recipe math and decode snippets](references/rgb-recipe-math.md), and [CIRA RAMMB VISIT Quick Guides](https://rammb.cira.colostate.edu/training/visit/quick_guides/).

## Instructions

1. **Handle GOES-R ABI `uint8` `DQF` arrays and multi-`DQF` Level 2 schemas safely.**
   - In `ABI-L2-MCMIPC`, `DQF_C01`..`DQF_C16` are `uint8` MaskedArrays (`_FillValue=255`). Calling `np.ma.filled(dqf, -1)` directly raises `OverflowError: Cannot convert fill_value -1 to dtype uint8`; cast `.astype(int)` first or use `fill_value=255` and mask `DQF == 0`.
   - Note **`ABI-L2-TPWC`** exposes **`DQF_Overall`**, **`DQF_Retrieval`**, and **`DQF_SkinTemp`** rather than a single `DQF` variable! Check `list(ds.variables)` dynamically.
2. **Apply documented standard RGB recipes (clip before stretch, mask off-limb).**
   - **True Color (`G_syn` required — ABI lacks a `0.55 µm` green channel):** Compute synthetic green `G_syn = 0.45 * C02 + 0.10 * C03 + 0.45 * C01` on reflectance bands (`C01–C03` `units="1"`), apply solar zenith angle normalization for low sun, and gamma-stretch (`gamma ~ 2.2`).
   - **Day Cloud Phase Distinction:** `R = (280.65 - C13) / (280.65 - 219.65)` (inverted `10.3 µm`), `G = C02 / 0.78`, `B = (C05 - 0.01) / (0.59 - 0.01)` (`1.61 µm` snow/ice absorption). Only valid in daylight (`solar_zenith_angle < 85°`).
   - **Air Mass RGB (day & night):** `R = C08 - C10` (`[-26.2..+0.6 K]` `6.2 - 7.3 µm`), `G = C12 - C13` (`[-43.2..+6.7 K]` `9.6 - 10.3 µm` ozone), `B = (243.9 - C08) / (243.9 - 208.5)` (inverted `6.2 µm`).
   - **Nighttime Microphysics RGB (night ONLY):** `R = C15 - C13` (`[-6.7..+2.6 K]`), `G = C13 - C07` (`[-3.1..+5.2 K]`), `B = C13` (`[243.6..292.6 K]`). Never use Nighttime Microphysics during daytime: solar `3.9 µm` reflection forces `C13 - C07` sharply negative (`-25 K`), destroying low-stratus discrimination.
3. **Cross-check derived `TPWC` and `DMWC` against physical constraints.**
   - Inspect `ABI-L2-TPWC` (`TPW` in `mm`) alongside clear-sky retrieval coverage (`TPWC` retrieves clear-sky pixels only). On `ABI-L2-DMWC`, verify channel (`M6C02` visible low-level vs. `M6C08`/`C14` upper-level), `pressure` (`hPa`), `wind_speed` (`m/s`), and `DQF == 0`.
4. **Report full imagery & derived provenance:** Cite GOES satellite, scan UTC window, product short name, recipe bounds/gamma, solar illumination condition (day vs. night), and `DQF` pass counts.

## Example

**Request:** Verify GOES-19 `ABI-L2-MCMIPC` day (`341/18Z`) vs. night (`342/06Z`) RGB band ranges and decode `ABI-L2-TPWC` and `ABI-L2-DMWC` (+ local NetCDF check, December 8, 2026).

1. **GOES-19 `ABI-L2-MCMIPC` Day (`2026/341/18Z`, `55,128,322 B`, SHA-256 `2bff6c23...`) vs. Night (`2026/342/06Z`, `35,518,423 B`, SHA-256 `d2b50464...`):**
   - `16` `CMI_C*` bands `(1500, 2500)` (`3,702,837` `DQF=0` IR pixels). Daytime True Color `G_syn` `p5–p95` spanned **`[0.0535, 0.3759]`**; Day Cloud Phase RGB channel means `[0.1208, 0.1651, 0.1935]`; Air Mass `C08 - C10` `p5–p95` spanned `[-22.99, -6.76 K]` (day) and `[-23.22, -8.30 K]` (night).
   - Nighttime Microphysics `C13 - C07` `p5–p95` shifted from **`[-24.92, -1.25 K]`** in daytime solar glare to **`[-7.02, +1.62 K]`** at night!
2. **GOES-19 `ABI-L2-TPWC` (`289,996 B`, SHA-256 `b24f6cef...`, `(300, 500)`):**
   - Uses `DQF_Overall` (`91,447` `==0`), `DQF_Retrieval` (`79,903` `==0`), and `DQF_SkinTemp`: `91,574` valid clear-sky pixels spanning **`TPW = 0.77–55.60 mm`**.
3. **GOES-19 `ABI-L2-DMWC` C02 (`618,740 B`, SHA-256 `2576b56d...`):**
   - `21,624` `DQF=0` vectors, `wind_speed = 3.0–32.35 m/s`, `pressure = 700.4–1000.0 hPa`.

## Limitations

- `ABI-L2-MCMIPC` resamples native `0.5 km` (`C02`) and `1 km` (`C01`/`C03`/`C05`) bands onto the `2 km` CONUS fixed grid; fetch `ABI-L1b-RadC` or `ABI-L2-CMIPC` single-band files when native `0.5 km` resolution is required.
- Nighttime Microphysics breaks down across the solar terminator (`solar_zenith_angle < 88°`), and `ABI-L2-TPWC` produces no retrievals inside overcast cloud decks.
- Pre-rendered PNG/WMS RGB tiles cannot be inverted back into calibrated Kelvin brightness temperatures or reflectances; always fetch `CMIPC`/`MCMIPC` NetCDF4 for quantitative thresholds.
