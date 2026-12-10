---
name: extratropical-cyclones-and-frontogenesis
description: Track extratropical cyclone deepening rates (Sanders-Gyakum Bergeron scaling), compute spherical-coordinate 850 hPa thermal advection and 2D Petterssen kinematic frontogenesis, and align NOAA GFS, ECMWF IFS, and NOAA OPC High Seas text bulletins. Use when diagnosing explosive cyclogenesis, frontal rainbands, or checking NWP SLP minima against marine warnings.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Extratropical Cyclones and Frontogenesis

Track baroclinic low-pressure centers and frontal forcing across global NWP (`GFS`, `ECMWF IFS`) and official marine bulletins (`NOAA OPC`) using latitude-scaled deepening rates and true spherical finite differences.

## Overview

Explosive extratropical cyclogenesis and narrow frontal precipitation bands depend on **central-pressure tendency**, **baroclinic thermal advection**, **horizontal frontogenesis**, and **mid-tropospheric vertical motion** (`700 hPa` `ω`). Global GRIB2 suites ([NOAA GFS `0.25°`](https://registry.opendata.aws/noaa-gfs-bdp-pds/) via `.idx` byte ranges and [ECMWF IFS `0.25°`](https://data.ecmwf.int/forecasts/) via `.index` byte offsets) give full kinematics alongside [NOAA Ocean Prediction Center (OPC)](https://www.weather.gov/opc/) High Seas text warnings ([Met Office UK Storm Centre](https://www.metoffice.gov.uk/weather/warnings-and-advice/uk-storm-centre/index) covers named UK/European windstorms). Pair sea-level pressure contour rules with [surface analysis and isobars](../surface-analysis-and-isobars/SKILL.md), jet-streak coupling with [upper-air charts and jet streams](../upper-air-charts-and-jet-streams/SKILL.md), and run/offset mechanics with [weather model runs](../weather-model-runs/SKILL.md).

## When to Use

- Measure whether an extratropical low meets the **Bergeron** explosive-deepening threshold (`B >= 1.0`, normalized to `60°` latitude over `24 h`).
- Compute `850 hPa` potential temperature `θ`, spherical thermal advection (`-V · ∇T`), and **2D kinematic Petterssen frontogenesis `F_2D`** (`K (100 km)⁻¹ (3 h)⁻¹`) paired with `700 hPa` omega (`VVEL`).
- Cross-check GFS `PRMSL` and ECMWF `msl` storm positions (`0–360°` vs `-180–180°` longitudes) against [NOAA OPC High Seas bulletins](https://tgftp.nws.noaa.gov/data/forecasts/marine/high_seas/) (`HSFAT1`, `HSFEP1`, `HSFNP`).

## Prerequisites

- Python packages: `requests`, `numpy`, `cfgrib`, `eccodes`.
- Review [cyclone and frontogenesis sources](references/cyclone-frontogenesis-sources.md) for `.idx`/`.index` byte-range selection and OPC text bulletin behavior.

## Instructions

1. **Fetch matched `f000` and `f024` MSLP and `850`/`700`/`500 hPa` fields via byte range.**
   - From `https://noaa-gfs-bdp-pds.s3.amazonaws.com/gfs.YYYYMMDD/HH/atmos/`, pull `:PRMSL:mean sea level:`, `:HGT:500 mb:`, `:TMP:850 mb:`, `:UGRD:850 mb:`, `:VGRD:850 mb:`, and `:VVEL:700 mb:`. Convert `PRMSL` and ECMWF `msl` from **`Pa` to `hPa`** (`/ 100.0`).
   - Materialize lazy `cfgrib.open_datasets()` objects (`.load()`) before deleting any temporary GRIB2 file, and reconcile `0..360°` (GFS) vs `-180..179.75°` (ECMWF `msl`) before comparing coordinates.
2. **Compute the Sanders–Gyakum Bergeron deepening rate `B`.**
   - Match the same moving cyclone core across `t0` and `t0 + 24 h` (`Δp_24h = p_24 - p_0` in `hPa`, negative for deepening) rather than subtracting unrelated basin minima.
   - Normalize to `60°` latitude: **`B = (-Δp_24h / 24.0) * (sin(60°) / sin(|φ_mid|))`** (`φ_mid = 0.5 * (φ_0 + φ_24)`). Without latitude scaling, a `37°→41°N` Kuroshio cyclone deepening `-12.74 hPa` appears as `0.53` unscaled vs **`+0.729 Bergeron`** scaled.
3. **Compute spherical `cos(φ)` frontogenesis `F_2D` and thermal advection.**
   - Set `dx = a cos(φ) Δλ` and `dy = a Δφ` (`a = 6,371,000 m`), respecting descending N→S latitude array order (`Δφ < 0`). Convert `θ = T_850 * (1000 / 850)^0.286`.
   - Compute 2D kinematic frontogenesis `F_2D = (1 / |∇θ|) * [ -θ_x (u_x θ_x + v_x θ_y) - θ_y (u_y θ_x + v_y θ_y) ] * 10⁵ * 10800` in **`K (100 km)⁻¹ (3 h)⁻¹`**. **Critical trap:** omitting `cos(φ)` in `dx` underestimates mid/high-latitude `F_2D` by `> 5×` (`23.83` naive vs **`123.11 K (100 km)⁻¹ (3 h)⁻¹`** true at `63.75°N`!). Verify positive `F_2D` aligns with negative `700 hPa` `VVEL` (ascent, `Pa s⁻¹`).
4. **Verify OPC High Seas text bulletins without relying on stub files.**
   - Check [`north_atlantic.txt`](https://tgftp.nws.noaa.gov/data/forecasts/marine/high_seas/north_atlantic.txt) (`HSFAT1`), [`east_pacific_1.txt`](https://tgftp.nws.noaa.gov/data/forecasts/marine/high_seas/east_pacific_1.txt) (`HSFEP1`), and [`north_hawaii.txt`](https://tgftp.nws.noaa.gov/data/forecasts/marine/high_seas/north_hawaii.txt) (`HSFNP`); avoid [`north_pacific.txt`](https://tgftp.nws.noaa.gov/data/forecasts/marine/high_seas/north_pacific.txt) (`HSFEPI`) when it carries only a `48 B` header stub.

## Example

**Request:** Track December 8, 2026 `00Z`–`24Z` Northern Hemisphere extratropical lows in GFS and ECMWF IFS `0.25°`, compute `850 hPa` spherical frontogenesis, and inspect active OPC warnings.

- **GFS vs. ECMWF `f000` (`4,821,028 B` GFS, `518,400 B` ECMWF `msl`):** Deepest `f000` centers matched closely — North Atlantic **`978.55 hPa`** (`46.00°N, 317.25°E` GFS) vs **`978.79 hPa`** (`46.25°N, -42.75°E` ECMWF), and North Pacific **`973.84 hPa`** (`59.00°N, 208.25°E` GFS) vs **`972.15 hPa`** (`59.25°N, -152.00°E` ECMWF). Both occluded systems filled over `24 h` (`+14.81` and `+15.29 hPa`).
- **Deepening wave (`Labrador` & `Kuroshio`):** A baroclinic wave off Japan deepened from `994.83 hPa` (`37.25°N, 143.50°E`) to `982.08 hPa` (`41.00°N, 160.50°E`, `dp24 = -12.74 hPa`, **`+0.729 Bergeron`**), while a Labrador low deepened `-6.44 hPa` (`+0.303 Bergeron`).
- **Kinematics & OPC:** Peak `30°–65°N` `850 hPa` `F_2D` reached **`123.11 K (100 km)⁻¹ (3 h)⁻¹`** (`|∇θ| = 23.15 K/100 km` at `63.75°N, 340.50°E`; naive Cartesian gave `23.83`); N Atlantic `±5°` `700 hPa` `VVEL` spanned `-2.174..+1.077 Pa s⁻¹` with `+87.06` / `-80.25 K day⁻¹` thermal advection. OPC `HSFAT1` (`6,216 B`) carried `1 STORM` + `3 GALE` warnings (`979–999 MB`), and `HSFEP1` (`6,615 B`) carried `1 STORM` + `3 GALE` (`967–1002 MB`), while `north_pacific.txt` returned a `48 B` stub. See [cyclone and frontogenesis sources](references/cyclone-frontogenesis-sources.md) for byte sizes and SHA-256 digests, and [cyclone and frontogenesis Python recipes](references/cyclone-frontogenesis-recipes.md) for Bergeron and spherical `cos(φ)` frontogenesis implementations.

## Limitations

- Single-level `2D` Petterssen frontogenesis omits tilting/diabatic latent heating terms, which frequently dominate occluded maritime cores and warm-seclusion bent-back fronts.
- Unsmoothed central finite differences on `0.25°` NWP grids amplify steep terrain or coastal baroclinic zones; apply a light spatial filter or focus on synoptic `100 km` frontal bands before automated feature tracking.
- Always track individual storm centers rather than basin-wide `min(PRMSL)` when two cyclones exchange dominance inside a basin box.
