---
name: flash-flood-and-qpf-qpe-analysis
description: Retrieve and decode NOAA MRMS FLASH hydrologic flash-flood products (CREST Max Unit Streamflow, CREST Soil Saturation, QPE ARI, QPE-to-FFG ratio), compare paired MRMS MultiSensor Pass 2 vs RadarOnly hourly QPE, and cross-check WPC QPF MapServer/5 km GRIB1 forecasts and NCEP Stage IV 4 km QPE analyses. Use when distinguishing MRMS -999.0 vs -3.0 no-coverage sentinels, WPC 5km_qpf -0.01 bit-packing jitter, or WPC MapServer group layers.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Flash Flood and QPF/QPE Analysis

Integrate real-time flash-flood hydrologic guidance (`MRMS FLASH`), radar-vs.-multisensor hourly rainfall (`QPE`), Stage IV national precipitation mosaics, and WPC quantitative precipitation forecasts (`QPF`) while enforcing product-specific no-coverage sentinels and unit conventions.

## Overview

Flash-flood situational awareness pairs **observed antecedent soil saturation and routed runoff (`FLASH`)** with **quantitative precipitation estimates (`QPE`)** and **forecasts (`QPF`)**. **NOAA MRMS `1 km` (`s3://noaa-mrms-pds`)** distributes real-time hydrologic CREST unit streamflow (`m³ s⁻¹ km⁻²`), soil saturation (`%`), Average Recurrence Interval (`ARI`), and Flash Flood Guidance ratio (`FFG`), alongside `MultiSensor_QPE_01H_Pass2` and `RadarOnly_QPE_01H`. **NOAA WPC** distributes `5 km` gridded `QPF` and vector polygons (`Inches`), and **NCEP NOMADS (`pcpanl`)** publishes `4 km` polar-stereographic **Stage IV** QPE (`kg m⁻²`). Pair watershed gauges and streamflow routing with [river gauges and flood forecasts](../river-gauges-and-flood-forecasts/SKILL.md), MRMS radar conventions with [NOAA MRMS products](../noaa-mrms-products/SKILL.md), and excessive-rainfall risk tiers with [weather outlooks](../weather-outlooks/SKILL.md).

## When to Use

- Decode MRMS `FLASH_CREST_MAXUNITSTREAMFLOW`, `FLASH_CREST_MAXSOILSAT`, `FLASH_QPE_ARI01H`, and `FLASH_QPE_FFG01H` (`.grib2.gz` on `(3500, 7000)` `regular_ll`).
- Quantify gauge-adjustment impact by comparing timestamp-matched **MRMS `MultiSensor_QPE_01H_Pass2`** against **`RadarOnly_QPE_01H`**.
- Fetch [NCEP Stage IV `4 km` (`pcpanl`)](https://nomads.ncep.noaa.gov/pub/data/nccf/com/pcpanl/prod/) hourly `st4_conus` mosaics (`(881, 1121)`) or [WPC `5 km` QPF](https://ftp.wpc.ncep.noaa.gov/5km_qpf/) (`lambert` `(689, 1073)`) and [WPC QPF MapServer](https://mapservices.weather.noaa.gov/vector/rest/services/precip/wpc_qpf/MapServer?f=json) polygons.

## Prerequisites

- Python packages: `requests`, `eccodes`, `numpy`.
- Review [flash-flood and QPF/QPE sources](references/flash-flood-qpf-sources.md), standalone Python helpers in [flash-flood and QPF/QPE recipes](references/flash-flood-qpf-recipes.md), [NOAA MRMS AWS](https://registry.opendata.aws/noaa-mrms-pds/), and [MRMS operational GRIB2 tables](https://www.nssl.noaa.gov/projects/mrms/operational/tables.php).

## Instructions

1. **Decode `MRMS FLASH` GRIB2 files with explicit `-999.0` masking and `unknown` triplet awareness.**
   - Unlike `MultiSensor_QPE_01H_Pass2` and `RadarOnly_QPE_01H` (which write **`-3.0`** for no-coverage cells), **`MRMS FLASH` CREST/ARI/FFG grids set `bitmapPresent=0` and write `-999.0`** across ~`15.68–16.12 million` ocean/outside-domain cells (`0` `-3.0` cells)! Wait for `gzip.decompress` -> `eccodes`, mask `arr < 0`, and consult NSSL MRMS GRIB2 tables when `shortName="unknown"` and `units="unknown"`.
2. **Match exact UTC timestamps (`YYYYMMDD-HHMMSS`) when pairing `MultiSensor` vs. `RadarOnly` QPE.**
   - **`RadarOnly_QPE_01H`** has a substantially smaller valid coverage mask than gauge-blended **`MultiSensor_QPE_01H_Pass2`** (`8,356,861` vs. `1,512,918` `-3.0` cells on CONUS)! Intersect `(ms >= 0) & (ro >= 0)` before differencing wet precipitation cells so missing-radar regions do not enter bias means.
3. **Handle WPC `5km_qpf` GRIB1 `-0.01 mm` zero jitter, MapServer Layers, and Stage IV bitmaps.**
   - **WPC `5km_qpf` (`ftp.wpc.ncep.noaa.gov/5km_qpf/`):** Decodes on `(689, 1073)` Lambert Conformal in `kg m⁻²` (`mm`), with GRIB1 decimal packing shifting zero-rain cells to **`-0.01 mm`** (`min = -0.01, p50 = -0.01`). Clamp `np.maximum(qpf, 0.0)` while preserving `bitmapPresent=1` (`7,417` masked cells outside domain).
   - **WPC QPF MapServer:** `Layer 0` (`QPF_24_48 hours`) is a group layer that returns **`0` features** — query **`Layer 1` (`QPF 24 Hour Day 1`)** through `Layer 5` (`units='Inches'`, distinct from `mm` in `5km_qpf/` and Stage IV!).
   - **NCEP Stage IV (`pcpanl`):** Decodes `(881, 1121)` `polar_stereographic` (`4 km`) with `bitmapPresent=1` masking `~513,111` outside-CONUS/ocean pixels cleanly to `NaN` (`474,490` valid cells).
4. **Report full hydrologic provenance:** Cite exact MRMS product/pass (`Pass2` vs. `RadarOnly`), interval end UTC (`stepRange` in `5km_qpf` vs. `0-1` in Stage IV), spatial resolution (`1 km`, `4 km`, `5 km`), unit system (`mm`, `inches`, `m³ s⁻¹ km⁻²`, `%`), and masked vs. unmasked cell counts.

## Example

**Request:** Compare MRMS `FLASH` CREST/ARI/FFG, paired `MultiSensor` vs. `RadarOnly` QPE (`03:00Z`), WPC `5km_qpf` + MapServer `Layer 1`, and NCEP Stage IV `4 km` QPE (`14:00Z`) on December 8, 2026 (+ local MapServer query).

1. **MRMS `FLASH` (`s3://noaa-mrms-pds`, `(3500, 7000)` `regular_ll`, `2026-12-08`):**
   - `FLASH_CREST_MAXUNITSTREAMFLOW_00.00` (`15:30Z`, `2,446,630 B`, `8e2989ef438b`): `15,684,594` `-999.0` cells, `8,815,406` valid (`2,394,292 > 0`), `p95 = 0.3`, `p99 = 0.5`, **`max = 24.3 m³ s⁻¹ km⁻²`**.
   - `FLASH_CREST_MAXSOILSAT_00.00` (`15:30Z`, `6,961,225 B`, `695c81b6b0b6`): `8,815,406` valid (`p50 = 49.0%`, `p95 = 87.0%`, `max = 100.0%`).
   - `FLASH_QPE_ARI01H` (`06:38Z`, `50,846 B`, `909c16b620b2`): `16,118,475` `-999.0`, `8,381,525` valid (`0` cells `> 0 yr`).
   - `FLASH_QPE_FFG01H` (`06:38Z`, `62,722 B`, `01d3158ab603`): `15,738,788` `-999.0`, `8,761,212` valid (`31,612 > 0`, `max = 30.0`).
2. **Paired `MRMS 01H QPE` (`20261208-030000`):**
   - `MultiSensor_QPE_01H_Pass2` (`max = 43.6 mm`, `1,512,918` `-3.0`) vs. `RadarOnly_QPE_01H` (`max = 38.6 mm`, `8,356,861` `-3.0`). Across `952,778` wet cells (`> 0.1 mm`), **`MultiSensor - RadarOnly` mean = `+0.909 mm`** (`-12.1` to `+31.2 mm`).
3. **WPC QPF & NCEP Stage IV:**
   - `WPC 5km_qpf` (`p24m_2026120812f168.grb`, `252,199 B`, `4c12d02ffb42`, `(689, 1073)`): `731,880` finite cells spanning **`-0.01` to `59.865 mm`** (`p50 = -0.01` dry jitter).
   - `WPC QPF MapServer`: `Layer 0` returned `0` features; **`Layer 1` (`QPF 24 Hour Day 1`)** returned `11` polygons with `units="Inches"`.
   - `NCEP Stage IV` (`st4_conus.2026120814.01h.grb2`, `126,643 B`, `d7dd883f81ba`, `(881, 1121)`): `474,490` unmasked CONUS cells spanning `0.0–7.375 mm`.

See [flash-flood and QPF/QPE recipes](references/flash-flood-qpf-recipes.md) for standalone Python MRMS `-999.0`/`-3.0` masking, Stage IV `(881, 1121)` bitmap guards, and WPC `5km_qpf` `-0.01 mm` clamping helpers.

## Limitations

- MRMS `FLASH_CREST` models unmanaged overland/channel runoff assuming natural soil storage; urban storm sewers, snowmelt-on-frozen-ground, and dam releases require local gauge cross-checks.
- `Stage IV` `pcpanl` mosaics assemble regional RFC radar+gauge grids with uneven latency across RFC boundaries; missing RFC tiles leave holes masked by the GRIB2 bitmap for the initial hour.
- `WPC QPF MapServer` displays smoothed synoptic areal isohyets (`Inches`) suitable for broad impact graphics, whereas deterministic hydrologic modeling requires gridded `5km_qpf` (`mm`) or NBM/GEFS ensembles.
