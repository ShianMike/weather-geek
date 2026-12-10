---
name: winter-weather-and-icing
description: Retrieve and verify winter precipitation types, snow accumulation percentiles, freezing-rain ice accretion, and severity impacts across NOAA WPC WSSI, NOAA NOHRSC National Snowfall Analysis (sfav2), NOAA NBM probabilistic ASNOW/FICEAC/SNOWLVL, NOAA GFS CSNOW/CFRZR/CICEP/SNOD/WEASD, ECCC HRDPS, and airport METAR present weather. Use when distinguishing snow depth vs SWE, binary precipitation-type masks vs hourly rates, or flat-surface vs radial ice loads.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Winter Weather and Icing

Discover, decode, and cross-check winter storm severity outlooks, snowfall analyses, probabilistic snow/ice percentiles, categorical precipitation-type masks, and snowpack depth vs. water equivalent without mixing incompatible units, accumulation intervals, or surface geometries.

## Overview

Winter weather requests span several distinct quantities: **WPC Winter Storm Severity Index (WSSI)** translates meteorological hazards into societal impact tiers (`Winter Weather Area` through `Extreme`), **NOHRSC `sfav2`** delivers `4 km` CONUS snowfall analyses in meters (`m`), **NOAA NBM** publishes probabilistic `ASNOW`, `SNOWLVL`, and `FICEAC` percentiles on a `2.5 km` CONUS grid (`cfgrib` labels all three `unknown`), and **NOAA GFS** provides instantaneous categorical precipitation-type masks (`CSNOW`, `CFRZR`, `CICEP`, `CRAIN`) alongside snow depth (`SNOD`) and snow water equivalent (`WEASD`). Pair surface checks with [airport METAR observations](../airport-metar-observations/SKILL.md) (`FZRA`, `PL`, `SN`) and deeper snowpack hydrology with [snowpack and sea ice](../snowpack-and-sea-ice/SKILL.md).

## When to Use

- Query live WPC WSSI polygons and impact tiers or locate Day 1–3 Probabilistic Winter Precipitation Forecasts (PWPF).
- Download and decode NOHRSC National Snowfall Analysis v2 (`sfav2` NetCDF/GeoTIFF/GRIB2) over arbitrary multi-hour windows (`6h`, `24h`, `48h`, `72h`, season-to-date).
- Fetch NBM probabilistic snow accumulation (`ASNOW` `10%`/`50%`/`90%`), freezing-rain accumulation (`FICEAC`), or snow level (`SNOWLVL`) via `.idx` HTTP `Range` (`206`) requests.
- Separate GFS freezing rain (`CFRZR`), ice pellets (`CICEP`), snow (`CSNOW`), and rain (`CRAIN`) masks or compare `SNOD`/`WEASD` bulk snow density against fresh snowfall ratios.

## Prerequisites

- Python packages: `requests`, `netCDF4`, `cfgrib`, `eccodes`, `numpy`.
- Review [winter weather and icing sources](references/winter-icing-sources.md), standalone Python helpers in [winter and icing recipes](references/winter-icing-recipes.md), and the [NOAA GFS AWS archive](https://registry.opendata.aws/noaa-gfs-bdp-pds/).

## Instructions

1. **Resolve the winter quantity, vertical/surface frame, and accumulation interval.**
   - Distinguish **new snowfall accumulation** (depth over a specified `6h`/`24h`/`72h` window), **total snowpack depth** (`SNOD` in `m`), **snow water equivalent** (`WEASD` in `kg m⁻²` = `mm`), **freezing-rain ice accretion** (flat-pan liquid-equivalent vs. radial cable accretion such as FRAM), **snow level** (`SNOWLVL` altitude), and **impact severity** (`WSSI`).
2. **Fetch WPC WSSI outlooks from the active REST folder.**
   - Query `https://mapservices.weather.noaa.gov/vector/rest/services/outlooks/wpc_wssi/MapServer?f=json` (`25` layers across `Overall Impact`, `Snow Amount`, `Snow Load`, `Ice Accumulation`, `Blowing Snow`, and `Flash Freeze`). Do **not** query `hazards/wpc_wssi/MapServer`, which returns `error.code = 404`.
   - Consult [WPC WSSI](https://www.wpc.ncep.noaa.gov/wwd/wssi/wssi.php) and [WPC PWPF](https://www.wpc.ncep.noaa.gov/pwpf/wwd_accum_probs.php) for product definitions; verify legacy `ftp.wpc.ncep.noaa.gov/GIS/` directories before hardcoding shapefile ZIP paths (checked links returned `404` on December 8, 2026).
3. **Decode NOHRSC `sfav2` and NBM winter `.idx` slices explicitly.**
   - List monthly `sfav2` NetCDF/GeoTIFF/GRIB2 files under `https://www.nohrsc.noaa.gov/snowfall_v2/data/<YYYYMM>/`, mask `_FillValue` (`-99999.0`), convert `m` to inches (`× 39.3701`) for U.S. comparisons, and record the exact analysis window (for example `24h` ending `12Z`).
   - On `noaa-nbm-grib2-pds`, parse the `.idx` text before decoding: `cfgrib` surfaces `ASNOW`, `SNOWLVL`, and `FICEAC` under variable name `unknown` (`units='unknown'`). Compare median (`50% level`) vs. reasonable-worst-case (`90% level`) percentiles and preserve the exact `dt=1 hour` or `dt=6 hour` interval.
4. **Separate GFS precipitation-type masks and snow-to-liquid ratios cleanly.**
   - Keep GFS `CSNOW`, `CFRZR`, `CICEP`, and `CRAIN` (`Code table 4.222`, `0`/`1`) distinct; check whether overlapping flags or transition zones occur on a `0.25°` grid, and verify high-resolution transitions with ECCC [HRDPS 2.5 km](https://eccc-msc.github.io/open-data/msc-data/nwp_hrdps/readme_hrdps_en/) (`BLSN`, `CONDAFZPCPN`) and surface METAR present-weather codes.
   - Compute bulk snowpack SLR (`(SNOD * 1000) / WEASD`) only where `WEASD >= 5 kg m⁻²`, and never present aged snowpack bulk ratio (`~9.6:1`) as a fresh-snowfall forecast ratio.

## Example

**Request:** Verify live WPC WSSI layers, CONUS 24h NOHRSC snowfall, NBM `50%`/`90%` snow and freezing rain, and GFS precipitation types for December 8, 2026.

1. **WPC WSSI:** `outlooks/wpc_wssi/MapServer` returned `25` layers (`Overall_Impact_Day_1` returned `2,000` features, `issue_time="12Z 2026/12/08"`, `impact="WINTER WEATHER AREA"`), while `hazards/wpc_wssi/MapServer` returned `error.code = 404`.
2. **NOHRSC `sfav2_CONUS_24h_2026120812.nc`** (`325,842 B`, SHA-256 `6535b988...`): `(850, 1500)` grid (`_FillValue=-99999.0`, `511,046` valid cells), peaking at **`0.31997 m` (`12.60 in`)** at `(48.54°N, -121.1°E)` in the Washington Cascades.
3. **NOAA NBM (`blend.20261208/12Z` `f024` CONUS `1597×2345`):** `ASNOW` `23–24h` `50%` peaked at `0.049` (`23,339` nonzero) vs. `90%` at `0.079` (`156,712` nonzero); `SNOWLVL` `50%` spanned `0.0–4288.0`; deterministic `FICEAC` `18–24h` (`525,145 B`, `43,725` nonzero) peaked at `1.024` vs. `50%` `FICEAC` at `1.006` (`175` nonzero).
4. **NOAA GFS (`gfs.20261208/00Z` `f024`):** Binary `(Code table 4.222)` masks identified `109,286` `CSNOW`, `103` `CFRZR`, `114` `CICEP`, and `122,802` `CRAIN` points; bulk `(SNOD*1000)/WEASD` across `314,017` cells (`WEASD >= 5 kg m⁻²`) showed median **`9.56`** (`p10=3.03`, `p90=9.98`).

See [winter and icing recipes](references/winter-icing-recipes.md) for standalone Python WSSI guards, NOHRSC `sfav2` masking, NBM `.idx` `unknown` relabeling, and GFS p-type/SLR calculations.

## Limitations

- NBM GRIB2 messages for `ASNOW`, `SNOWLVL`, and `FICEAC` decode as `unknown` in `cfgrib` (`units='unknown'`); inspect the accompanying `.idx` file and NBM documentation to verify units (`m`, `mm`, or `ft`).
- GFS `0.25°` categorical masks are grid-scale point indicators and checked `18–24 hour ave` `CSNOW` also stored binary `[0.0, 1.0]` in the verified `f024` file (`bitsPerValue=3`); use NBM or HRDPS for sub-25 km precipitation-type gradients.
- Legacy WPC GIS paths (`ftp.wpc.ncep.noaa.gov/GIS/`, `day1_pwpf_gt_4.shp.zip`) and `hazards/wpc_wssi/MapServer` returned `404` on December 8, 2026; resolve active feature services dynamically via `outlooks/wpc_wssi/MapServer`.
