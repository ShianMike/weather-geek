---
name: mountain-meteorology-and-avalanche-weather
description: Retrieve and interpret avalanche bulletins across US National Avalanche Center (NAC GeoJSON), Avalanche Canada, EAWS, and SLF alongside HRRR 3 km terrain smoothing, 0°C freezing-level isotherm traps below mountain terrain, 700 hPa ridge-top wind-slab loading (>=15 m/s), and multi-elevation USDA SNOTEL SWE/snow-depth/temperature inversions. Use when checking alpine danger ratings (Alpine/Treeline/Below Treeline), detecting sub-terrain HRRR 0°C heights, or querying SNOTEL from Linux hosts.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Mountain Meteorology and Avalanche Weather

Combine operational regional avalanche advisories, high-resolution NWP freezing-level and ridge-top wind analyses, and multi-elevation snowpack telemetry while accounting for sub-grid mountain peak smoothing and clamped `0 °C` isotherm altitudes.

## Overview

Complex-terrain precipitation phase, rain-on-snow melt, and wind-slab avalanche formation depend on **freezing level height relative to terrain**, **ridge-top wind loading (`700 hPa`)**, and **elevation-band snowpack (`SWE`, depth, inversion temperatures)**. Operational warnings live in standardized public JSON from the [U.S. National Avalanche Center](https://api.avalanche.org/v2/public/products/map-layer), [Avalanche Canada](https://api.avalanche.ca/forecasts/en/products), [EAWS](https://www.avalanches.org/), and [WSL SLF](https://www.slf.ch/en/avalanche-bulletin-and-snow-situation.html), while **NOAA HRRR `3 km`** (`GCP HRRR`) supplies surface elevation, `0 °C` isotherm altitude/pressure, and `700 hPa` winds/temperature, and **USDA SNOTEL AWDB** resolves alpine point snowpack (`WTEQ`, `SNWD`, `TOBS`). Pair cryosphere gridded snowpacks with [snowpack and sea ice](../snowpack-and-sea-ice/SKILL.md), precipitation phase with [winter weather and icing](../winter-weather-and-icing/SKILL.md), and hydrologic melt runoff with [river gauges and flood forecasts](../river-gauges-and-flood-forecasts/SKILL.md).

## When to Use

- Query active North American avalanche danger levels (`-1` no-rating, `1` Low .. `5` Extreme) and elevation bands (`Alpine`, `Treeline`, `Below Treeline`).
- Determine whether precipitation falls as rain or snow in mountain catchments by comparing `HGT:0C isotherm` (`gpm`) against model terrain `HGT:surface` (`m`) and actual valley/summit elevations.
- Screen `700 hPa` (`~3,000 m MSL`) wind speeds (`>= 15 m s⁻¹` wind-slab snow transport threshold) and temperatures across alpine ranges in `HRRR 3 km`.
- Pull multi-elevation Colorado/Western U.S. SNOTEL telemetry (`WTEQ`, `SNWD`, `TOBS`) on Linux/ to spot sub-alpine valley cold-pool temperature inversions.

## Prerequisites

- Python packages: `requests`, `eccodes`, `numpy`.
- Review [mountain and avalanche sources](references/mountain-avalanche-sources.md), standalone Python helpers in [mountain and avalanche recipes](references/mountain-avalanche-recipes.md), and [GCP HRRR](https://storage.googleapis.com/high-resolution-rapid-refresh/).

## Instructions

1. **Parse official avalanche advisories first (`avalanche.org` & `avalanche.ca`).**
   - From [NAC Map Layer GeoJSON](https://api.avalanche.org/v2/public/products/map-layer), separate `off_season == True` and `danger_level == -1` (unrated/early-season zones) from active tiered advisories (`1–5`, plus `travel_advice`).
   - From [Avalanche Canada Products](https://api.avalanche.ca/forecasts/en/products), extract `report.dangerRatings[0].ratings` separately across **`alp`** (`Alpine`), **`tln`** (`Treeline`), and **`btl`** (`Below Treeline`) because wet-snow or wind-slab problems frequently decouple across elevation bands.
2. **Decode HRRR `HGT:0C isotherm` vs. `HGT:surface` without falling for clamped sea-level heights.**
   - **`0 °C` isotherm trap:** HRRR `HGT:0C isotherm` contains **`0` `NaN` values** over winter CONUS terrain, instead writing **`0.0 gpm`** wherever air temperature at the surface (or entire atmospheric column) is already `<= 0 °C`! Over high plateaus and mountains (`2,500–3,995 m` in `3 km` model terrain), `HGT_0C - HGT_sfc` drops as low as **`-3,545.49 m`** (`791,804` cells `<= 1 m AGL`)! Never report `0.0 gpm` above `3,500 m` peaks as an elevated freezing level — compute `agl_0c = np.maximum(0.0, hgt_0c - hgt_sfc)` and check `T_2m` when `agl_0c == 0`.
   - **Terrain smoothing:** HRRR `3 km` terrain peaks at **`3,995.08 m`** across CONUS (nearly `400 m` lower than real Colorado `14,000 ft` / `4,400 m` summits!). Adjust NWP `0 °C` MSL heights against actual station/point elevation rather than unadjusted grid terrain.
3. **Query `700 hPa` ridge winds and Linux-only USDA SNOTEL elevation pairs.**
   - Pull `HRRR :TMP:700 mb:`, `:UGRD:700 mb:`, `:VGRD:700 mb:` via `.idx` byte ranges; flag regions where `hypot(u700, v700) >= 15 m/s` (`~29 kt`) for leeward cornice and wind-slab loading.
   - Run `wcc.sc.egov.usda.gov` SNOTEL REST queries on the tested Linux host (Windows hosts often time out on AWDB REST handshakes) across paired high/mid stations (`*:ST:SNTL`) and verify elevation (`elevation` in `ft`), `SNWD`/`WTEQ` (`in`), and cold-air drainage inversions (`TOBS` in `°F`).
4. **Report full mountain provenance:** Cite exact advisory issuer and valid date, elevation band (`alp`/`tln`/`btl`), NWP horizontal grid resolution (`3 km` terrain ceiling), `HGT:0C` MSL vs. true point AGL clearance, and SNOTEL units (`in`, `°F`, `ft`).

## Example

**Request:** Audit U.S. & Canadian avalanche zones, decode HRRR `12Z f000` CONUS freezing levels and `700 hPa` winds, and compare two Colorado SNOTEL sites on December 8, 2026.

1. **U.S. NAC (`318,763 B`, `2be50934149d`) & Avalanche Canada (`182,343 B`, `643ee8e17a77`):**
   - **NAC:** `91` forecast zones (`1` off-season, `40` at `-1` no rating, `8` Low `1`, **`32` Moderate `2`**, `7` Considerable `3`, `4` High `4`); active sample **`Togwotee Pass, WY`** (`Bridger-Teton Avalanche Center`, Level `2` Moderate).
   - **Avalanche Canada:** `24` forecast regions with distinct `alp`, `tln`, and `btl` danger tiers (including early-season labels in coastal Newfoundland).
2. **NOAA HRRR `3 km` (`20261208/12Z f000`, `(1059, 1799)` CONUS):**
   - `HGT:surface` (`2,153,695 B`, `922acb13b637`): **`-81.14` to `3,995.08 m`**.
   - `HGT:0C isotherm` (`2,228,512 B`, `6002188b273c`): **`0.0` to `5,215.36 gpm`** (`0` `NaN`s), where **`791,804`** sub-freezing CONUS cells had `HGT_0C - HGT_sfc <= 1.0 m` (dipping down to **`-3,545.49 m`** below high terrain when clamped to `0 gpm`); `PRES:0C` spanned `546–1,026 hPa`.
   - `700 hPa` ridge winds: `p50 = 13.17`, `p95 = 25.77`, **`max = 37.62 m/s`** (`704,615` CONUS cells **`>= 15 m/s`**); `700 hPa` `TMP = -20.11` to `+10.83 °C` (`p50 = -2.55 °C`).
3. **Colorado SNOTEL Elevation Pair (`2026-12-07`):**
   - `1344:CO:SNTL` (**`Alta Lakes`**, `11,290 ft`): `SNWD = 31 in`, `WTEQ = 7.3 in`, `TOBS = +6.3 °F`.
   - `682:CO:SNTL` (**`Park Reservoir`**, `9,990 ft`, `1,300 ft` lower): `SNWD = 24 in`, `WTEQ = 5.7 in`, **`TOBS = +0.7 °F`** (cold-pool inversion `5.6 °F` colder at lower site).

See [mountain and avalanche recipes](references/mountain-avalanche-recipes.md) for executable Python NAC/Avalanche Canada parsers, HRRR `HGT:0C` `0.0 gpm` underground clamping guards, `700 hPa` wind-slab screening, and SNOTEL inversion checks.

## Limitations

- Smoothed `3 km` HRRR terrain misses narrow sub-3 km couloirs, ridgeline acceleration, and deep canyon inversions; high-alpine Rockies summits sit `~300–450 m` higher than HRRR `HGT:surface` (`3,995 m` cap).
- An isothermal freezing level (`HGT:0C`) diagnosis does not account for wet-bulb evaporative cooling (`Tw <= 0 °C` permits snow `300–600 m` below the dry-bulb `0 °C` isotherm in dry air) or sub-freezing cold pools trapped beneath elevated warm noses (Check `HRRR CSNOW`/`CFRZR` masks).
- Avalanche danger scales (`1–5`) summarize regional spatial probability, instability sensitivity, and destructive size rather than slope-scale stability tests on individual aspects.
