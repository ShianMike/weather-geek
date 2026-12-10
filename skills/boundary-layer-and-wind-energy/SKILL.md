---
name: boundary-layer-and-wind-energy
description: Retrieve and compute planetary boundary-layer depth (HPBL), hub-height winds (80 m / 100 m vs 10 m), power-law vertical wind shear alpha, air-density-corrected Wind Power Density (WPD), friction velocity (FRICV), roughness length (SFCR), and ventilation index across NOAA GFS, NOAA HRRR, ECMWF IFS Open Data, Global Wind Atlas, NREL WIND Toolkit, NOAA PSL wind profilers, and ARL HYSPLIT. Use when extrapolating surface winds to turbine hub height or quantifying boundary-layer pollutant mixing.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Boundary Layer and Wind Energy

Retrieve hub-height winds and planetary boundary-layer diagnostics, compute physically consistent air-density wind power density and shear exponents, and avoid standard sea-level density or logarithmic-layer errors above the surface layer.

## Overview

Wind-resource assessment and air-quality dispersion depend on heights above standard `10 m` surface anemometers (`80–100 m` turbine hub heights) and mixing depth (`HPBL`). **NOAA GFS `0.25°`** publishes global `HPBL`, `100 m`/`80 m`/`10 m` `UGRD`/`VGRD`, friction velocity `FRICV` (`u*`), and aerodynamic roughness `SFCR` (`z₀`); **NOAA HRRR `3 km`** publishes CONUS `80 m` winds and `HPBL`; and **ECMWF IFS `0.25°`** publishes `100u`/`100v` and `10u`/`10v` via JSON-lines `.index` byte ranges. Pair synoptic/upper-level flow with [upper-air charts and jet streams](../upper-air-charts-and-jet-streams/SKILL.md) and surface smoke/PM concentration with [wildfire smoke and air quality](../wildfire-smoke-and-air-quality/SKILL.md).

## When to Use

- Extract `80 m` or `100 m` wind speed and direction alongside `10 m` surface winds to compute wind shear exponent `α = ln(V_z2 / V_z1) / ln(z2 / z1)`.
- Compute air-density-adjusted Wind Power Density `WPD = 0.5 * ρ * V³` using local `PRES` (`Pa`) and `TMP` (`K`) (`ρ = P / (R_d * T)`) instead of assuming constant `1.225 kg m⁻³`.
- Assess diurnal boundary-layer collapse and dispersion capacity using `HPBL`, ventilation index (`HPBL × V_hub`), `FRICV`, and `SFCR`, or route plume trajectory runs via NOAA ARL [HYSPLIT](https://www.ready.noaa.gov/HYSPLIT.php).
- Route multi-year turbine micrositing climatologies through the [Global Wind Atlas](https://globalwindatlas.info/en) or [NREL WIND Toolkit](https://registry.opendata.aws/nrel-pds-wtk/).

## Prerequisites

- Python packages: `requests`, `cfgrib`, `eccodes`, `numpy`.
- Review [boundary-layer and wind-energy sources](references/boundary-layer-sources.md), [boundary-layer and wind-energy Python recipes](references/boundary-layer-recipes.md), [upper-air sounding analysis](../upper-air-sounding-analysis/SKILL.md) (vertical profilers, ceilometers & GNSS PWV), and the [NOAA GFS AWS archive](https://registry.opendata.aws/noaa-gfs-bdp-pds/).

## Instructions

1. **Resolve exact wind height (`m AGL`), turbulence metric, and local air density.**
   - Match the target turbine hub height (`80 m` in HRRR vs. `100 m` in GFS and ECMWF Open Data) and avoid substituting `10 m` surface wind or power-law extrapolating `1/7 = 0.143` across stable nocturnal boundary layers (`α` frequently reaches `0.3–0.5` at night).
2. **Pull direct GRIB2 `.idx` / `.index` byte ranges (`HTTP 206`) for vertical shear & density.**
   - From GFS `pgrb2.0p25`: fetch `:HPBL:surface:anl:`, `:UGRD:100 m above ground:anl:`, `:VGRD:100 m above ground:anl:`, `:UGRD:80 m above ground:anl:`, `:VGRD:80 m above ground:anl:`, `:UGRD:10 m above ground:anl:`, `:VGRD:10 m above ground:anl:`, `:FRICV:surface:anl:`, `:SFCR:surface:anl:`, `:PRES:surface:anl:`, and `:TMP:2 m above ground:anl:`.
   - From [GCP HRRR](https://storage.googleapis.com/high-resolution-rapid-refresh/): fetch `:HPBL:surface:anl:`, `80 m` and `10 m` `UGRD`/`VGRD`. From [ECMWF Forecasts](https://data.ecmwf.int/forecasts/) (`ifs/0p25/oper`): fetch `100u`, `100v`, `10u`, `10v` (note ECMWF Open Data omits `blh` boundary-layer height in the standard `0p25/oper` JSON `.index`, so pair with GFS/HRRR or ERA5 for `blh`).
3. **Compute power-law shear, air-density WPD, and ventilation index safely.**
   - Compute `α = ln(V_100 / V_10) / ln(100 / 10)` only where `V_10 >= 3 m s⁻¹` so near-calm ratios do not explode `α`.
   - Compute local air density `ρ = PRES / (287.05 * TMP)` (`kg m⁻³`), `WPD = 0.5 * ρ * V_hub³` (`W m⁻²`), and ventilation index `VI = HPBL * V_hub` (`m² s⁻¹`). Also inspect [NOAA PSL Wind Profilers](https://psl.noaa.gov/data/obs/datadisplay/) when verifying real-time boundary-layer radar wind profiles.
4. **Report complete wind-energy and PBL provenance:** Include valid UTC time (solar local time matters critically for `HPBL`), exact height above ground, local `ρ` vs. sea-level `1.225 kg m⁻³`, shear exponent `α`, and model horizontal resolution.

## Example

**Request:** Compare `100 m`/`80 m`/`10 m` winds, `HPBL`, air density, `WPD`, and ventilation index at `(40.0°N, 100.0°W)` (High Plains wind corridor, nocturnal `00Z` / `18:00 CST`) across GFS `0.25°`, ECMWF IFS `0.25°`, and CONUS HRRR `3 km` on December 8, 2026.

1. **NOAA GFS `20261208/00Z f000` (`(721, 1440)`):**
   - Globally: `HPBL = 8.14–3,400.46 m`, `100 m` peak wind `63.49 m/s`, `p99` `WPD = 5,929.1 W/m²`, global median `α` (`V_10 >= 3 m/s`) `0.0817` (`p10=0.0292`, `p90=0.2199`).
   - At `(40.0°N, 260.0°E)`: nocturnal `HPBL = 65.4 m`, `V_10 = 3.973 m/s`, `V_80 = 6.907 m/s`, `V_100 = 7.159 m/s`, local `ρ = 1.1728 kg/m³` (`~4.3%` below standard sea-level `1.225`), density-adjusted `WPD_100 = 215.2 W/m²`, ventilation index = `468.4 m²/s`, `FRICV = 0.277 m/s`, `SFCR = 0.2054 m`.
2. **ECMWF IFS `20261208/00Z 0h` (`(721, 1440)`):**
   - At `(40.0°N, -100.0°E)`: `V_100 = 7.205 m/s` vs. `V_10 = 2.842 m/s`, yielding a nocturnal decoupled shear exponent **`α = 0.4041`**.
3. **NOAA HRRR `3 km` (`20261208/12Z f000`, `(1059, 1799)` CONUS):**
   - `HPBL` spanned `2.0–2,175.2 m` (`median = 268.4 m`), `80 m` median wind `6.299 m/s` (`max = 32.759 m/s`) vs. `10 m` median `3.668 m/s`.

See [boundary-layer and wind-energy Python recipes](references/boundary-layer-recipes.md) for moist air-density `WPD`, Hellmann `α` shear, Ventilation Index, and ECMWF `.index` omitted-`blh` guard helpers.

## Limitations

- Applying constant `1/7 (0.143)` shear or sea-level air density (`1.225 kg m⁻³`) causes large biases over elevated semi-arid terrain (lower `ρ`) and decoupled nighttime low-level jets (`α = 0.30–0.50`).
- ECMWF Open Data `ifs/0p25/oper` `.index` omits `blh` (`HPBL`), so fetch `HPBL` from GFS, HRRR, or Copernicus ERA5.
- NWP `100 m` and `80 m` grid-cell averages smooth complex ridge-top acceleration and wake effects; consult Global Wind Atlas or NREL WIND Toolkit (`h5pyd`) alongside in-situ lidar/tall-tower observations for bankable siting.
