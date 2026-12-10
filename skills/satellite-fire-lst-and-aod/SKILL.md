---
name: satellite-fire-lst-and-aod
description: Retrieve and decode GOES-19 ABI Level 2 Active Fire Characterization (ABI-L2-FDCC Mask/Power/Temp/Area), Land Surface Temperature (ABI-L2-LSTC), Aerosol Optical Depth (ABI-L2-AODC), and NASA AERONET Version 3 Direct Sun surface sun-photometer validation. Use when separating active fire Mask codes from non-fire flags, enforcing GOES-19 AODC 3-tier DQF filtering against bright-surface bias, or stripping AERONET preamble rows and -999 missing sentinels.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Satellite Fire, Land Surface Temperature, and AOD

Decode GOES-R ABI Level 2 fire detections (`FDCC`), thermal skin temperatures (`LSTC`), and aerosol optical depth (`AODC`), enforce strict `Mask` and `DQF` filtering, and validate columnar AOD against NASA AERONET ground sun photometers.

## Overview

Geostationary ABI Level 2 land and aerosol products measure thermal fire radiative power (**`ABI-L2-FDCC`**), clear-sky skin temperature (**`ABI-L2-LSTC`**, **`K`** — distinct from `2 m` shelter air temperature), and `550 nm` aerosol optical depth (**`ABI-L2-AODC`**). All three live publicly on AWS Open Data (`s3://noaa-goes19`) in fixed-grid NetCDF4, while **`NASA AERONET v3`** supplies cloud-screened ground-truth columnar AOD and Ångström exponent (`440–870 nm`) for aerosol size validation. Pair fire hotspots with plume polygons and surface `PM2.5` in [wildfire smoke and air quality](../wildfire-smoke-and-air-quality/SKILL.md), and native ABI grid geometry with [GOES ABI imagery](../goes-abi-imagery/SKILL.md) and [satellite RGB and derived imagery](../satellite-rgb-and-derived-imagery/SKILL.md).

## When to Use

- Extract active fire detections (`Power` in `MW`, fire temperature `Temp` in `K`, instantaneous sub-pixel `Area` in `m²`) from `ABI-L2-FDCC` while screening out cloud/water/suspect mask categories.
- Retrieve clear-sky `2 km` Land Surface Temperature (`LST` in `K`/`°C`, `DQF == 0`) from `ABI-L2-LSTC`.
- Quantify smoke/haze loading using `ABI-L2-AODC` (`DQF == 0` High vs. `DQF == 1` Medium vs. `DQF == 2` Low quality) and validate column optical depth against [NASA AERONET v3](https://aeronet.gsfc.nasa.gov/).

## Prerequisites

- Python packages: `requests`, `netCDF4`, `numpy`.
- Review [fire, LST, and AOD sources](references/fire-lst-aod-sources.md), [fire, LST, and AOD Python recipes](references/fire-lst-aod-recipes.md), [NOAA GOES AWS archive](https://registry.opendata.aws/noaa-goes/), and [NASA FIRMS](https://firms.modaps.eosdis.nasa.gov/).

## Instructions

1. **Locate the latest valid ABI L2 CONUS granule (`YYYY/JJJ/HH/`).**
   - List `https://noaa-goes19.s3.amazonaws.com/?list-type=2&prefix=<PROD>/<YYYY>/<JJJ>/<HH>/&max-keys=10` for completed UTC hours (`ABI-L2-FDCC`, `ABI-L2-LSTC`, `ABI-L2-AODC`), and cast unsigned `DQF`/`Mask` MaskedArrays via `.astype(int)` before `np.ma.filled(..., 255)` to avoid `uint8` `OverflowError`.
2. **Filter `ABI-L2-FDCC` strictly by `Mask` active-fire category codes.**
   - **`Mask` is NOT a continuous fire intensity:** it holds categorical status integers including off-Earth (`40`), clouds (`50`), water (`100`), clear land (`150`–`153`), and saturated/unusable classes (`200+`). Processed active fire pixels carry **`10–15`** (instantaneous processed/saturated/high/med/low confidence) and **`30–35`** (temporally filtered active fire classes).
   - Never rely solely on unmasked `Area`/`Power` count mismatches (`Area` may be populated on `30` non-masked pixels while only `13` carry `Mask` fire codes and `6–9` carry finite `Temp`/`Power`); mask strictly to `np.isin(mask, [10, 11, 12, 13, 14, 15, 30, 31, 32, 33, 34, 35])`.
3. **Separate `ABI-L2-AODC` quality tiers (`DQF 0/1/2/3`) and `ABI-L2-LSTC` skin temperatures.**
   - **`AODC` has three retrieval tiers (`0` High, `1` Medium, `2` Low, `3` No retrieval):** **`DQF == 2`** pixels frequently exhibit extreme positive bias over bright deserts, snow edges, sunglint, and thin cloud fringes (`AOD` up to **`4.999`**, `p95 = 1.251`), inflating regional means nearly `10×` compared to **`DQF == 0`** (`p95 = 0.163`, `max = 1.065`)! Note valid low-aerosol retrieval noise extends down to **`-0.05`**.
   - Filter **`ABI-L2-LSTC`** to `DQF == 0` (`LST` units **`K`**), keeping thermal skin temperature physically distinct from `2 m` air temperature.
4. **Validate AOD with `NASA AERONET Version 3` Direct Sun CSV downloads.**
   - Request `https://aeronet.gsfc.nasa.gov/cgi-bin/print_web_data_v3?...&AOD15=1&AVG=10&if_no_html=1`. Locate the CSV header dynamically (`AERONET_Site,` or `Date(dd:mm:yyyy)` after `5` preamble info lines), parse `AOD_500nm`, `AOD_440nm`, and `440-870_Angstrom_Exponent` (high `AE > 1.2` indicates fine smoke/urban particles; low `AE < 0.8` indicates coarse dust), and mask `-999.` missing values.

## Example

**Request:** Decode daytime GOES-19 `ABI-L2-FDCC`, `ABI-L2-LSTC`, and `ABI-L2-AODC` (`2026/341/18Z`) and pull coincident AERONET v3 Direct Sun measurements at `GSFC` (`Dec 1–7, 2026`).

1. **GOES-19 `ABI-L2-FDCC` (`490,866 B`, SHA-256 `44632797634d54fa`):**
   - `13` processed fire pixels (`Mask`: `{15: 1, 30: 6, 33: 2, 34: 1, 35: 3}` vs. `1,996,637` clear `150`, `1,050,303` water `100`, `21,215` cloud `50`). Even though `Area` was non-masked on `30` cells, filtering to fire classes yielded `9` finite `Power` (`29.72–105.37 MW`, median `40.90 MW`), `6` `Temp` (`400.77–809.88 K`), and `6` `Area` (`4,000–126,997 m²`).
2. **GOES-19 `ABI-L2-LSTC` (`2,890,281 B`, `(1500, 2500)`, SHA-256 `53ca80dc5559ace5`):**
   - `DQF == 0`: **`626,975`** clear land pixels spanning **`259.27–319.42 K` (`-13.88` to `+46.27 °C`, median `+21.51 °C`)** (`DQF 1`: `275,432`; `2`: `203,557`; `3`: `2,596,874`; `255`: `47,162`).
3. **GOES-19 `ABI-L2-AODC` (`8,188,389 B`, `(1500, 2500)`, SHA-256 `73954f7201ab498d`):**
   - **`DQF == 0` (`874,897` px):** `min = -0.05`, `p50 = 0.0456`, `p95 = 0.1633`, `max = 1.0654`.
   - **`DQF <= 1` (`1,433,057` px):** `p50 = 0.0578`, `p95 = 0.2193`, `max = 2.3445`.
   - **`DQF == 2` Low (`489,772` px):** `p50 = 0.1849`, **`p95 = 1.2510`**, **`max = 4.9994`** (bright-surface/sunglint artifact spike).
4. **NASA AERONET `GSFC` v3 (`189,618 B`, SHA-256 `66be9bb27325`):**
   - Skipped `5` preamble lines; parsed **`173`** valid rows through `07:12:2026` (`AOD_500nm = 0.0108–0.1005`, `AOD_440nm = 0.0107–0.1170`, `440-870_Angstrom_Exponent = 0.0409–1.7406`).

## Limitations

- Geostationary `2 km` ABI fire detection (`FDCC`) misses small/low-intensity under-canopy burns or cloud-obscured fires; pair with `375 m` polar VIIRS I4/I5 detections (NASA FIRMS) and surface smoke networks when investigating sub-grid ignitions.
- `ABI-L2-LSTC` (`2 km` clear-sky radiative skin temperature) diverges sharply (`+5` to `+20 °C` in midday sun) from sheltered `2 m` air temperature and is unavailable beneath overcast clouds.
- AERONET Direct Sun measurements require cloud-free solar line-of-sight (no nocturnal AOD except lunar photometry sites) and return sparse point validation rather than continuous regional maps.
