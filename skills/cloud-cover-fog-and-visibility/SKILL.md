---
name: cloud-cover-fog-and-visibility
description: Retrieve and interpret surface visibility, cloud ceiling vs cloud base height, layered cloud fractions (LCDC/MCDC/HCDC vs TCDC), NBM probabilistic FAA ceiling thresholds (<500/<1000/<3000 ft), HRRR FAA flight categories (LIFR/IFR/MVFR/VFR), and GOES-19 L2 cloud height, phase, and clear-sky mask NetCDF4 products (ACHAC/ACTPC/ACMC). Use when computing FAA flight categories, distinguishing clear-sky ceiling sentinels, or separating cloud overlap from linear summation.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Cloud Cover, Fog, and Visibility

Discover, decode, and cross-check visibility, ceiling height, cloud-layer fraction, FAA flight categories, and GOES-R L2 cloud top/phase retrievals without mixing cloud base with ceiling, naively summing cloud layers, or mistaking clear-sky fill values for high clouds.

## Overview

Cloud and aviation ceiling diagnostics combine model boundary-layer fields with geostationary L2 satellite retrievals. **NOAA HRRR `3 km`** reports surface visibility (`m`), cloud ceiling (`HGT:cloud ceiling` `gpm`), cloud base, and low/mid/high/total cloud cover; **NOAA NBM `2.5 km`** adds probabilistic ceiling exceedance (`prob <152.4 m` `500 ft`, `<304.8 m` `1000 ft`, `<914.5 m` `3000 ft`); and **GOES-19 L2 CONUS** distributes Cloud Top Height (`ABI-L2-ACHAC`), Cloud Top Phase (`ABI-L2-ACTPC`), and Binary Clear Sky Mask (`ABI-L2-ACMC`). Cross-check station `METAR` ceilings and low-visibility warnings via [aviation weather hazards](../aviation-weather-hazards/SKILL.md) and [airport METAR observations](../airport-metar-observations/SKILL.md).

## When to Use

- Classify CONUS grid points or terminal forecasts into FAA **LIFR**, **IFR**, **MVFR**, and **VFR** categories using both ceiling (`BKN`/`OVC` <= `5/8` sky) and horizontal visibility (`SM` / `m`).
- Retrieve NBM probabilistic ceiling risk for fog and low-stratus aviation planning.
- Compare NWP layered clouds (`LCDC`/`MCDC`/`HCDC`) against total column cloud cover (`TCDC`) without double-counting overlapping decks.
- Decode GOES-19 L2 Cloud Top Height (`HT`), Cloud Top Phase (`Phase` categorical codes `0..5`), and Clear Sky Mask (`BCM`) NetCDF4 granules alongside `DQF` quality arrays.

## Prerequisites

- Python packages: `requests`, `cfgrib`, `eccodes`, `netCDF4`, `numpy`.
- Review [cloud cover, fog, and visibility sources](references/cloud-fog-vis-sources.md), [cloud cover, fog, and visibility Python recipes](references/cloud-fog-vis-recipes.md), and [NOAA GOES AWS archive](https://registry.opendata.aws/noaa-goes/).

## Instructions

1. **Enforce ceiling, clear-sky sentinel, and cloud-overlap rules.**
   - Distinguish **cloud base** (lowest scattered cloud layer) from **ceiling** (lowest `BKN`/`OVC` layer `>= 5/8` sky cover or vertical visibility into surface obscuration).
   - Check clear-sky missing conventions explicitly: **HRRR `HGT:cloud ceiling`** writes `NaN` over clear skies (`1,480,439` of `1,905,141` CONUS cells in a verified `12Z` scan), whereas **NBM `CEIL`** encodes **`88,886`** (ceiling) and **`88,888`** (cloud base) for clear/unlimited skies! Mask clear-sky sentinels before taking spatial means.
   - Never add `LCDC + MCDC + HCDC` (`%`): overlapping decks exceed `100%` (`186,312` CONUS cells exceeded `100%` when naively summed, whereas model `TCDC` applies overlap rules and remains strictly `0–100%`).
2. **Compute FAA Flight Categories using the most restrictive criterion.**
   - Apply standard FAA thresholds strictly: **LIFR** if `ceil < 152.4 m (500 ft)` OR `vis < 1609.34 m (1 SM)`; else **IFR** if `ceil < 304.8 m (1000 ft)` OR `vis < 4828.03 m (3 SM)`; else **MVFR** if `ceil < 914.4 m (3000 ft)` OR `vis < 8046.72 m (5 SM)`; else **VFR**.
3. **Decode NBM probabilistic ceiling and GOES-19 L2 cloud NetCDF4 products.**
   - Subset NBM `.idx` lines (`:CEIL:cloud ceiling:6 hour fcst:prob <152.4:` etc.; decode with `cfgrib`). Note NBM also serves `:VIS:surface:` (`m`).
   - Fetch GOES-19 L2 products from `s3://noaa-goes19/<PROD>/<YYYY>/<JJJ>/<HH>/` (checking up to the latest completed UTC hour — future UTC hours for today return empty listings). Keep `Phase` categorical (`0` Clear, `1` Liquid Water, `2` Supercooled Liquid, `3` Mixed, `4` Ice, `5` Unknown) and filter `DQF == 0` when citing valid cloud-top heights (`ACHAC HT` `m`).
4. **Report clear provenance:** State observation/valid UTC time, clear-sky sentinel handling, visibility units (`m` vs. `SM`), ceiling height reference (`AGL` vs. `MSL` in satellite `ACHAC`), and `DQF` valid counts.

## Example

**Request:** Classify CONUS FAA flight categories in HRRR `3 km`, check NBM `6h` ceiling probabilities, and decode daytime GOES-19 `ACHAC`, `ACTPC`, and `ACMC` cloud products (December 8, 2026).

1. **NOAA HRRR `3 km` (`20261208/12Z f000`, `(1059, 1799)` CONUS):**
   - `VIS` spanned `0.0–90,000.0 m`; `HGT:cloud ceiling` (`32.32–11,983.19 gpm`) left `1,480,439` `NaN` clear-sky cells vs. `1,211,554` `NaN` on `cloud base`. Naive `LCDC + MCDC + HCDC` exceeded `100%` in `186,312` cells while `TCDC` stayed `0.0–100.0%`.
   - FAA categories across `1,905,141` cells: **`88,626` LIFR**, **`86,983` IFR**, **`152,643` MVFR**, **`1,576,889` VFR**.
2. **NOAA NBM `2.5 km` (`blend.20261208/12Z f006`, `(1597, 2345)`):**
   - Deterministic `CEIL` ceiling reached clear sentinel **`88,886.0`** (`cloud base` **`88,888.0`**); probabilistic exceedance counts (`> 0%`): `prob <152.4 m` (LIFR) `1,216,742` (`max 90%`), `prob <304.8 m` (IFR) `2,034,968` (`100%`), `prob <914.5 m` (MVFR) `2,758,260` (`100%`).
3. **GOES-19 L2 (`2026/341/18Z`):**
   - `ABI-L2-ACHAC` (`291,521 B`, `(300, 500)`, SHA-256 `50972e16...`): `HT = 0.31–18,852.13 m` (`90,317` `DQF=0`).
   - `ABI-L2-ACTPC` (`635,531 B`, `(1500, 2500)`, SHA-256 `326e75db...`): `Phase` classes `{0: 1,800,113, 1: 678,393, 2: 297,170, 3: 97,570, 4: 808,338, 5: 21,254}`.
   - `ABI-L2-ACMC` (`4,445,743 B`, `(1500, 2500)`, SHA-256 `fddc7fc8...`): `BCM` binary `{0: 1,996,165 Clear, 1: 1,706,672 Cloudy}` (`3,702,837` `DQF=0`).

See [cloud cover, fog, and visibility Python recipes](references/cloud-fog-vis-recipes.md) for runnable FAA flight-category, NBM `88,886`/`88,888` sentinel masking, and max-random cloud overlap recipes.

## Limitations

- Geostationary `ACHAC` reports cloud-top height in meters relative to WGS84 ellipsoid/MSL, which cannot detect fog or stratus hidden beneath opaque higher cirrus decks.
- Model visibility grids (`HRRR VIS`) diagnose boundary-layer RH, hydrometeors, and aerosol/smoke approximations rather than localized shallow radiation fog in river valleys; verify against surface `METAR` / `AWOS`.
- NBM clear-sky `88,886`/`88,888` fill values break unmasked mean ceiling calculations if treated as physical altitudes.
