---
name: agrometeorology-gdd-and-crop-drought
description: Compute modified crop Growing Degree Days (86/50 corn cap vs unmodified GDD), FAO-56 Penman-Monteith vs Hargreaves-Samani reference evapotranspiration (ET0) from NASA POWER (AG community WS2M at 2 m height), frost/hard-freeze days (<=0°C vs <=-2.22°C), and decode NOAA PSL EDDI flash-drought Esri ASCII grids and USDM cumulative D0-D4 drought statistics CSVs. Use when avoiding 2 m vs 10 m wind errors in FAO-56 ET0, unmodified heat-cap GDD bias, or treating USDM cumulative percentages as disjoint areas.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Agrometeorology, GDD, and Crop Drought

Calculate crop heat units (`GDD` with upper thermal cutoffs), surface reference evapotranspiration (`ET₀`), freeze-risk day counts, flash-drought evaporative demand (`EDDI`), and USDM drought-area shares without wind-sensor height mismatches or cumulative-category double counting.

## Overview

Agricultural weather workflows translate meteorological drivers (`T2M_MAX`, `T2M_MIN`, `ALLSKY_SFC_SW_DWN`, `WS2M`, `RH2M`) into phenology (**Modified 86/50 Growing Degree Days**), crop water demand (**FAO-56 Penman-Monteith `ET₀`**), and rapid-onset flash drought (**NOAA PSL `EDDI`** and **NDMC USDM area statistics**). **NASA POWER (`community=AG`)** exposes daily `2 m`-adjusted wind (`WS2M`), radiation (`MJ m⁻² d⁻¹` in `AG` mode), and humidity cleanly in JSON, **NOAA PSL** distributes `0.125°` CONUS `EDDI` Esri ASCII grids, and **`usdmdataservices.unl.edu`** serves tabular weekly drought percentages. Pair solar irradiance checks with [solar radiation and evapotranspiration](../solar-radiation-and-evapotranspiration/SKILL.md) and long-term baseline normals with [climate normals and drought indices](../climate-normals-and-drought-indices/SKILL.md).

## When to Use

- Compute **Modified 86/50 °F (`30/10 °C`) Corn GDD** vs. unmodified daily mean GDD across summer heat waves (`T_max > 30 °C` / `86 °F`) and spring/autumn frost/hard-freeze counts (`<= 0 °C` and `<= -2.22 °C` / `28 °F`).
- Compute daily **FAO-56 Penman-Monteith `ET₀` (`mm day⁻¹`)** vs. temperature-only **Hargreaves-Samani `ET₀`** from NASA POWER `community=AG` APIs (`WS2M`, `ALLSKY_SFC_SW_DWN`).
- Decode `NOAA PSL` **`EDDI` (`0.125°` CONUS `.asc`)** flash-drought evaporative demand grids (`2 wk` to `12 wk` timescales).
- Query `USDM` weekly statistics (`GetDroughtSeverityStatisticsByAreaPercent`) and convert **cumulative** `D0–D4` shares into **disjoint** drought tiers.

## Prerequisites

- Python packages: `requests`, `numpy`.
- Review [agrometeorology and crop drought sources](references/agro-drought-sources.md), standalone Python helpers in [agro and crop drought recipes](references/agro-drought-recipes.md), and the [NASA POWER API docs](https://power.larc.nasa.gov/docs/services/api/).

## Instructions

1. **Fetch NASA POWER with `community=AG` and check `-999.0` & wind height (`WS2M`).**
   - Query `https://power.larc.nasa.gov/api/temporal/daily/point?parameters=T2M_MAX,T2M_MIN,ALLSKY_SFC_SW_DWN,WS2M,RH2M&community=AG&...&format=JSON`. Notice `community=AG` directly returns `ALLSKY_SFC_SW_DWN` in **`MJ m⁻² day⁻¹`** (unlike `RE` which defaults to `kWh m⁻² day⁻¹`!) and **`WS2M` at `2 m`**, the exact height required by **FAO-56 Penman-Monteith**. Never plug standard **`10 m` surface wind (`WS10M`)** into FAO-56 without `u2 = u10 * 0.748` height scaling (`u10` inflates `ET₀`).
2. **Apply 86/50 thermal cutoffs for crop GDD and compare FAO-56 vs. Hargreaves `ET₀`.**
   - For **Modified 86/50 Corn GDD**: clamp daily `T_max = min(max(T_max, 10.0), 30.0)` and `T_min = min(max(T_min, 10.0), 30.0)` before averaging `GDD_C = max(0, 0.5 * (T_max + T_min) - 10.0)` (`GDD_F = GDD_C * 1.8`). Omitting the `30 °C` upper cutoff overstates summer crop progress during hot days (`> 30 °C`).
   - Run full **FAO-56 `ET₀`** (accounting for `ALLSKY` solar net radiation, humidity vapor-pressure deficit, `WS2M`, and site elevation from GeoJSON `geometry.coordinates[2]`) and compare against **Hargreaves-Samani** when wind or humidity are suspect.
3. **Decode `PSL EDDI` Esri ASCII grids and disentangle `USDM` cumulative statistics.**
   - **`PSL EDDI` (`0.125°` CONUS `.asc`):** Parse the 6-line Esri ASCII header (`ncols=464, nrows=224, xllcorner=-125.0, yllcorner=25.0, cellsize=0.125, nodata_value=-9999`), mask `-9999`, and recognize that **`EDDI` values are inverse-normal mapped z-scores (`~ -2.1` to `+2.1`)**, where **positive `EDDI` (`>= +0.8` ED0, `>= +1.3` ED1, `>= +2.0` ED3)** represents anomalously HIGH evaporative demand (dry/flash-drought stress).
   - **USDM cumulative trap (`usdmdataservices.unl.edu`):** In `StatisticsFormatID=1` CSV outputs, **`None + D0 == 100.00%`** because **`D0` through `D4` are nested cumulative percentages** (`D0` includes `D1–D4`, `D1` includes `D2–D4`, etc.)! Always compute **`disjoint_D0_only = D0 - D1`**, `D1_only = D1 - D2`, ..., `D4_only = D4` before plotting pie charts or adding categories.
4. **Report full agrometeorological provenance:** Specify GDD base/cap (`10/30 °C` `86/50 °F`), `ET₀` equation and wind measurement height (`2 m` `WS2M`), NASA POWER `community` (`AG`), EDDI timescale (`12wk` vs `02wk`), and USDM `cumulative` vs. `disjoint` tier definitions.

## Example

**Request:** Compute July 2026 GDD & `ET₀` plus November 2026 freeze counts for Ames, Iowa (`42.03°N, -93.62°E`), and decode latest CONUS `EDDI` (`12wk`) and USDM drought statistics on December 8, 2026.

1. **NASA POWER `AG` — Ames, IA (`42.03°N, -93.62°E`, `elev = 310.22 m`):**
   - **July 2026 (`3,426 B`, SHA-256 `174c0b8710e6`):** **`18`** days reached `T_max > 30.0 °C` (`86 °F`).
     - **Modified 86/50 GDD:** **`452.82 °C-day` (`815.08 °F-day`)** vs. **Unmodified simple GDD:** **`478.85 °C-day` (`861.93 °F-day`)** (`+46.85 °F-day` / `+5.75%` heat-stress overestimation without cap).
     - **`ET₀` comparisons:** **FAO-56 (`WS2M`) = `153.34 mm`** vs. erroneous `10 m`-unscaled wind test **`158.60 mm`** (`+3.4%` error) and temperature-based **Hargreaves-Samani = `164.86 mm`** (`+7.5%` bias).
   - **November 2026:** **`13`** frost/freeze days (`T_min <= 0.0 °C`) and **`9`** killing hard-freeze days (`T_min <= -2.22 °C` / `28 °F`).
2. **NOAA PSL `EDDI_ETrs_12wk_20261203.asc` (`1,767,229 B`, SHA-256 `8a53967eb11a`, `224 × 464` `0.125°`):**
   - `79,831` valid CONUS cells (`-2.0985` to `+2.1047`, `p50 = +0.135`): **`24.43%`** at `ED0 >= 0.8`, **`7.83%`** at `ED1 >= 1.3`, and **`1.85%`** at `ED3 >= 2.0`.
3. **USDM Statistics API (`2026-12-01`, `970 B`, `0d7754321b77`, `12` weeks):**
   - Latest CONUS row (`StatisticFormatID=1`): `None = 41.85%`, **`D0 = 58.15%`** (`41.85 + 58.15 = 100.00%` cumulative check), `D1 = 37.83%`, `D2 = 17.76%`, `D3 = 8.16%`, `D4 = 2.88%` -> disjoint **`D0`-only = `20.32%`**.

See [agro and crop drought recipes](references/agro-drought-recipes.md) for standalone Python Modified 86/50 GDD, chill-hour/Utah Chill Unit calculators, `(224, 464)` PSL `EDDI` Esri ASCII decoding, and `shapely` USDM crop-overlap analysis.

## Limitations

- Gridded NASA POWER `0.5° × 0.625°` MERRA-2 temperatures smooth localized frost pockets in low-lying river bottoms; cross-check field freeze dates against county ASOS or mesonet minimum temperatures.
- Modified 86/50 GDD simplifies nonlinear leaf-temperature responses during extreme heat/VPD stress (`> 35 °C`) or drought-induced stomatal closure.
- `EDDI` isolates atmospheric evaporative demand (`ETrs` anomalies) without accounting for deep root-zone soil moisture storage or irrigation deliveries; combine with `NDVI`/soil probes and USDM assessments.
