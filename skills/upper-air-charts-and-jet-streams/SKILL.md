---
name: upper-air-charts-and-jet-streams
description: Retrieve and verify synoptic upper-air constant-pressure fields (500 hPa geopotential height and vorticity, 1000-500 hPa thickness, 250/300 hPa jet stream winds, 850 hPa temperature/moisture) across NOAA GFS, ECMWF IFS, SPC upper-air/mesoanalysis, and WPC medium-range charts. Use when checking gpm vs geopotential m2/s2 units, wind speed conversions, and constant-pressure diagnostics.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Upper-air charts and jet streams

## Overview

Upper-air charts map synoptic troughs, ridges, baroclinic zones, and jet streaks on constant-pressure surfaces (`1000`, `850`, `700`, `500`, `300`, `250`, and `200 hPa`). Numerical GRIB2 forecast and analysis grids provide exact **geopotential height (`HGT` / `gh` in `gpm`)**, **absolute vorticity (`ABSV` in `s⁻¹`)**, **`u`/`v` wind components (`m s⁻¹`)**, and **temperature (`TMP`/`t` in `K`)**, while official centers publish rendered synoptic analyses and mesoanalysis graphics. Confusing geopotential height (`gpm`/`dam`) with raw geopotential (`m² s⁻²` in ERA5) causes ~9.8× scaling errors. [NOAA GFS AWS archive](https://registry.opendata.aws/noaa-gfs-bdp-pds/) · [SPC Upper-Air Maps](https://www.spc.noaa.gov/obswx/maps/)

## When to Use

Use this skill to plot or check constant-pressure levels (`500 hPa` heights/vorticity, `1000–500 hPa` thickness, `250/300 hPa` jet cores, `850 hPa` thermal advection/frost lines, or `700 hPa` vertical motion), or to compare upper-air analyses across models and soundings. For vertical station profiles and Skew-T/hodograph diagnostics at one launch site, use [upper-air sounding analysis](../upper-air-sounding-analysis/SKILL.md).

## Prerequisites

Resolve the target UTC analysis or forecast cycle, valid time, constant-pressure level(s) (`mb` in GFS `.idx`, `levelist` in ECMWF `.index`), physical quantity, and geographic region. Confirm unit conversions (`gpm -> dam` via `/ 10`, `m² s⁻² -> gpm` via `/ 9.80665`, `m s⁻¹ -> kt` via `× 1.94384`).

## Instructions

1. **Select the numerical model or official chart product:**
   - **NOAA GFS `0.25°` (Global, U.S. public domain):** Parse `gfs.t<HH>z.pgrb2.0p25.f<FFF>.idx` on AWS `s3://noaa-gfs-bdp-pds` or NOMADS and HTTP `Range`-fetch exact pressure-level lines such as `:HGT:500 mb:`, `:HGT:1000 mb:`, `:ABSV:500 mb:`, `:UGRD:250 mb:`, `:VGRD:250 mb:`, and `:TMP:850 mb:`. [NOAA GFS AWS archive](https://registry.opendata.aws/noaa-gfs-bdp-pds/) · [NOAA NOMADS](https://nomads.ncep.noaa.gov/)
   - **ECMWF IFS `0.25°` Open Data (Global, CC BY 4.0):** Parse `*-<step>h-oper-fc.index` at `https://data.ecmwf.int/forecasts/<YYYYMMDD>/<HH>z/ifs/0p25/oper/` for `levtype == "pl"`, `param in {"gh", "t", "u", "v", "vo", "r"}`, and `levelist` (e.g., `"500"`, `"250"`). Note that ECMWF Open Data distributes `gh` directly in `gpm`, whereas Copernicus ERA5 pressure levels distribute geopotential `z` in `m² s⁻²`. [ECMWF Forecasts](https://data.ecmwf.int/forecasts/) · [ECMWF Open Data](https://www.ecmwf.int/en/forecasts/datasets/open-data)
   - **Official Rendered Charts & Mesoanalysis:** Use [SPC Observed Upper-Air Maps](https://www.spc.noaa.gov/obswx/maps/) (`925/850/700/500/300/250 mb` radiosonde analyses), [SPC Mesoanalysis](https://www.spc.noaa.gov/exper/mesoanalysis/) (hourly CONUS derived fields), and [WPC Medium-Range 500 hPa Charts](https://www.wpc.ncep.noaa.gov/medr/medr.shtml). Cross-check observed radiosondes with [NOAA IGRA](https://www.ncei.noaa.gov/products/weather-balloon/integrated-global-radiosonde-archive).
2. **Compute derived synoptic diagnostics with verified units:**
   - **`500 hPa` height in decameters (`dam`):** `HGT_500_gpm / 10.0` (standard `6 dam` contours centered near `540`/`564 dam`).
   - **`1000–500 hPa` thickness (`dam`):** `(HGT_500_gpm - HGT_1000_gpm) / 10.0` (`540 dam` rain/snow reference line). Verify that `1000 hPa` height can be negative in deep cyclones or model-extrapolated beneath high terrain (where `1000 hPa` lies underground).
   - **Jet stream speed (`kt`):** `hypot(u, v) * 1.94384` (Earth-relative `UGRD`/`VGRD`; retain units `m s⁻¹` vs `kt`).
   - **Absolute vorticity (`10⁻⁵ s⁻¹`):** Multiply `ABSV` (`s⁻¹`) by `1e5`. Notice ECMWF Open Data provides relative vorticity `vo` (`s⁻¹`) rather than absolute vorticity—add planetary Coriolis `2 * Omega * sin(lat)` before comparing `vo` to GFS `ABSV`.
3. **Report complete upper-air provenance:** Cite model, cycle, pressure level, exact GRIB2 byte range and SHA-256, coordinate convention (`0–360°` vs `-180°..180°`), unit conversions, and any underground pressure-level extrapolation over high terrain.

## Example

Subset `500/1000 hPa` `HGT`, `500 hPa` `ABSV`, `250 hPa` `UGRD`/`VGRD`, and `850 hPa` `TMP` from GFS `0.25°` (`2026-12-08 00Z`), and compare GFS vs. ECMWF IFS `500 hPa` `gh` at `(40.0°N, 100.0°W)`. See [upper-air sources and decoded checks](references/upper-air-sources.md) for byte ranges, SHA-256 digests, and numeric results, and [upper-air Python diagnostic recipes](references/upper-air-recipes.md) for unit guards, isotachs, and vorticity conversions.

## Limitations

Isentropic/pressure levels (`1000 hPa` and `850 hPa`) intersect high plateaus and mountain ranges (Rockies, Andes, Tibetan Plateau), making underground `1000–500 hPa` thickness and `850 hPa` temperatures model-extrapolated artifacts rather than physical air values. Relative (`vo`) and absolute (`ABSV`) vorticity cannot be compared directly without adding planetary vorticity.
