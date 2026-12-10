---
name: satellite-microwave-and-ro-soundings
description: Decode NOAA-21 ATMS microwave brightness temperatures (SDR + GEO scale factors and uint16 fill masks), NUCAPS-EDR 100-level retrievals (2D Pressure and Quality_Flag gating), COSMIC-2 wetPf2 GNSS radio occultation tarballs, and NOAA NCEI / CoastWatch Blended Seawinds v2.0 ocean vector winds. Use when analyzing all-weather thermal/moisture structure or open-ocean surface winds beyond cloud-contaminated IR imagery.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Satellite Microwave and Radio Occultation Soundings

Retrieve cloud-penetrating passive microwave radiance/soundings (`ATMS`, `NUCAPS`), high-vertical-resolution GNSS radio occultation profiles (`COSMIC-2`), and global blended ocean surface winds (`NBS v2.0`).

## Overview

Infrared sounders stop at dense cloud tops, making **passive microwave sounders** (`ATMS` 22 channels `23.8–183.3 GHz` and combined CrIS+ATMS **`NUCAPS-EDR`** 100-level profiles), **GNSS Radio Occultation** (**`COSMIC-2`** `100 m` vertical profiles across `40°S–40°N`), and **scatterometer/radiometer Blended Seawinds v2.0** essential for tropical cyclogenesis, atmospheric rivers, and oceanic storm cores. Pair optical/IR imagery swaths with [polar-orbiting satellite swaths](../polar-orbiting-satellite-swaths/SKILL.md), mission selection with [satellite product discovery](../satellite-product-discovery/SKILL.md), balloon soundings with [upper-air sounding analysis](../upper-air-sounding-analysis/SKILL.md), and marine wave heights with [ocean waves and storm surge](../ocean-waves-and-storm-surge/SKILL.md).

## When to Use

- Calibrate packed `uint16` **`ATMS-SDR`** granules (`SATMS_j02_*`) and geolocate them using paired **`ATMS-SDR-GEO`** (`GATMO_j02_*`) on `s3://noaa-nesdis-n21-pds` / `noaa-nesdis-n20-pds`.
- Screen **`NUCAPS-EDR`** `100`-level temperature and `H2O_MR` retrievals using per-FOV `Quality_Flag` and `2D` `(FOR, Level)` `Pressure`.
- Parse UCAR CDAAC **`COSMIC-2` `wetPf2_nrt_*.tar.gz`** daily tarballs with unit-suffixed string global attributes (`bad`, `lat`, `lon`).
- Decode `u_wind`, `v_wind`, and `mask` from **NCEI Blended Seawinds v2.0** (`access/nrt/wind/`) and live **NOAA CoastWatch ERDDAP** (`noaacwBlendedWinds6hr`).

## Prerequisites

- Python packages: `requests`, `h5py`, `netCDF4`, `numpy`.
- Review [microwave, GNSS-RO, and wind sources](references/microwave-ro-sources.md) and [microwave, RO, and ocean wind Python recipes](references/microwave-ro-recipes.md) for active URLs, decode traps, and retired mirror notes.

## Instructions

1. **Pair and calibrate `ATMS-SDR` + `ATMS-SDR-GEO` HDF5 swaths.**
   - Download matching timestamps from `ATMS-SDR/YYYY/MM/DD/` and `ATMS-SDR-GEO/YYYY/MM/DD/` on [`noaa-nesdis-n21-pds`](https://registry.opendata.aws/noaa-jpss/).
   - Mask `uint16` fill codes **`>= 65528`** BEFORE multiplying `BrightnessTemperature` `(scans, 96, 22)` by `BrightnessTemperatureFactors` `[scale, offset]` (`0.00503609`, `0.0`). Pair channels by physics: `Ch 1 (23.8 GHz)` ocean water vapor, `Ch 6 (53.6 GHz)` mid-tropospheric temperature, `Ch 16 (88.2 GHz)` ice-scattering convective cores, `Ch 18 (183.3±7 GHz)` mid/upper moisture. Account for limb cooling away from nadir (`SatelliteZenithAngle` up to `64.2°`).
2. **Respect `NUCAPS-EDR` `2D` `Pressure` arrays and `Quality_Flag`.**
   - `Pressure` is **`(Number_of_CrIS_FORs, 100)`** (`(120, 100)`), NOT a fixed `1D` vector, and levels below surface topography store **`-9999.000 mb`** (`H2O_MR` `NaN`). Filter profiles to **`Quality_Flag == 0`** (`107 / 120` accepted in NOAA-21 test granule) and always drop negative pressure levels before Skew-T interpolation.
3. **Decode `COSMIC-2 wetPf2` string attributes and lowercase dry variables cleanly.**
   - CDAAC NRT tarballs at `https://data.cosmic.ucar.edu/gnss-ro/cosmic2/nrt/level2/YYYY/DOY/` lag real time by ~1 day (`2026/342/` returned `404` while `2026/341/` served `4,671` `_nc` profiles; `s3://noaa-nesdis-cosmic2-pds` returned `404`).
   - **Critical traps:** Global attributes include unit strings (`lat = '24.314, Nominal latitude (degrees North)'`), so parse `float(str(nc.lat).split(",")[0])` and gate on `str(nc.bad).split(",")[0].strip() == "0"`. Temperature/pressure variables are `Temp`, `Pres`, **`temp_dry`**, **`pres_dry`**, `Vp`, `sph`, `rh` (`temp_dry`/`pres_dry` can be `NaN` in the lowest moist `~0.5 km` while wet `Temp`/`Vp` remain valid).
4. **Compute Blended Seawinds speed from components (`u_wind`, `v_wind`).**
   - NCEI HTTP `nrt/wind/` stops at `2024/6-hourly/` (`d20240910`), storing `u_wind`, `v_wind` (`-9999.0`), and `mask` (`{0, 1, 2, 6}`) with NO `windspeed` variable — compute `np.hypot(u_wind, v_wind)`. For 2026 ERDDAP subsets, query [`noaacwBlendedWinds6hr`](https://coastwatch.noaa.gov/erddap/info/noaacwBlendedWinds6hr/index.json) on `coastwatch.noaa.gov` (legacy `pfeg` `ncdcOw6hr`/`s3://noaa-ncei-nbs-pds` returned `404`).

## Example

**Request:** Decode NOAA-21 ATMS/NUCAPS granules for December 8, 2026 `00:00Z`, inspect COSMIC-2 `wetPf2` `2026/341`, and verify NCEI/CoastWatch Blended Seawinds v2.0.

- **NOAA-21 `ATMS-SDR` + `GEO` (`145,061 B` / `115,551 B`):** `(12, 96, 22)` swath across `46.59°–53.98°N`, `zenith 0.56°–64.22°`, `0` fills: `Ch 1 = 145.56–172.65 K` (`p50=157.32 K`), `Ch 6 = 230.46–242.66 K`, `Ch 16 = 201.59–231.14 K`, `Ch 18 = 235.03–264.94 K`.
- **NOAA-21 `NUCAPS-EDR` (`3,725,556 B`):** `120` FORs (`107` `QF=0`, `13` `QF=1`); FOR `0` (`47.64°N, 176.98°E`): `T(496.6 hPa) = 237.76 K`, `T(201.0 hPa) = 222.86 K`, surface fill levels at `-9999.0 mb`.
- **COSMIC-2 (`wetPf2_nrt_2026_341.tar.gz`, `156.7 MB`, `4,671` profiles):** First `60` gave `49` `bad=='0'` and `11` `bad=='1'`; tropical profile `wetPf2_C2E1.2026.341.00.00.R14_0001.0001_nc` (`24.31°N, 0.57°E`, `0.100 km` grid) measured `20.04 °C`, `Vp=6.04 hPa` at `0.45 km` (`temp_dry=NaN`), and `-8.62 °C` vs `temp_dry=-13.15 °C` (`+4.53 °C` wet–dry difference) at `5.00 km`.
- **Blended Winds:** NCEI `d20240910` (`17.48 MB`, `NBS_v02_wind_6hourly_d20240910.nc`) yielded `0.00–29.73 m s⁻¹` (`p50=7.04`); CoastWatch `noaacwBlendedWinds6hr` served through `2026-10-29T18:00Z` (`789,012 B`, `0.00–26.72 m s⁻¹`). See [microwave and GNSS-RO sources](references/microwave-ro-sources.md) for byte sizes and SHA-256 checksums.

## Limitations

- Blended Seawinds v2.0 NRT HTTP directories stopped at September 10, 2024 (`coastwatch.noaa.gov` reached `2026-10-29T18Z` on December 8, 2026); fall back to ASCAT swaths ([Manati](https://manati.star.nesdis.noaa.gov/datasets/ASCATData.php)) or NWP `10 m` winds for real-time gaps.
- `ATMS` coarse `~16–75 km` footprints blur small convective cores relative to `375 m` VIIRS IR, and `COSMIC-2` coverage drops off poleward of `~40°` latitude.
