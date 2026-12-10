---
name: surface-analysis-and-isobars
description: Retrieve official synoptic surface pressure and frontal analyses (WPC CODSUS, surface charts, OPC, DWD, UK Met Office, JMA, BoM) and derive or verify gridded mean sea-level pressure (MSLP) isobars from NWP/reanalysis (GFS PRMSL, ECMWF msl, ERA5, DWD ICON, BoM BARRA2). Use when checking units, contour intervals, terrain reduction, and frontal coordinates.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Surface analysis and isobars

## Overview

Synoptic surface charts combine human-analyzed fronts, troughs, pressure centers, and **mean sea-level pressure (MSLP)** isobars with background numerical pressure fields. Coded textual bulletins (such as WPC `CODSUS` and `coded_srp.txt`) distribute explicit pressure-center coordinates and frontal polylines in compact ASCII alongside rendered national weather maps. Gridded NWP and reanalysis datasets provide quantitative MSLP (`Pa` or `hPa`) suitable for drawing isobars—provided `PRMSL`/`msl` is strictly separated from surface station pressure (`PRES`/`sp`) and aviation altimeter setting (`QNH`). [WPC Surface Analysis](https://www.wpc.ncep.noaa.gov/html/sfc2.shtml) · [DWD Surface Analysis Charts](https://opendata.dwd.de/weather/charts/analysis/)

## When to Use

Use this skill to locate an official surface weather map or coded frontal analysis for a synoptic time (`00Z`, `06Z`, `12Z`, `18Z`, or 3-hourly `03Z`/`09Z`/`15Z`/`21Z`), decode WPC `CODSUS` or `coded_srp.txt` frontal coordinates, or retrieve numerical MSLP grids to compute or verify 4 hPa (or 2 hPa) isobar contours. For broader model cycle discovery, pair with [weather model runs](../weather-model-runs/SKILL.md).

## Prerequisites

Resolve the region or ocean basin, valid UTC synoptic time, and whether you need **human-analyzed fronts and centers** (official chart or coded text) or **quantitative MSLP values** (gridded GRIB2/NetCDF4). Confirm input pressure units (`Pa` vs `hPa`) and grid longitude convention (`0–360°` vs `-180°` to `180°`).

## Instructions

1. **Choose the official synoptic surface chart or coded bulletin:**
   - **North America & Oceans (NOAA WPC & OPC):** Use [WPC Surface Analysis](https://www.wpc.ncep.noaa.gov/html/sfc2.shtml) and [WPC Surface Archive](https://www.wpc.ncep.noaa.gov/archives/web_pages/sfc/sfc_archive.php) for analyzed charts, [WPC CODSUS (`discussions/codsus`)](https://www.wpc.ncep.noaa.gov/discussions/codsus) for current analyzed `HIGHS`/`LOWS` and frontal polylines (`COLD`, `WARM`, `STNRY`, `OCFNT`, `TROF`), [WPC Coded Surface Frontal Prog (`coded_srp.txt`)](https://www.wpc.ncep.noaa.gov/basicwx/coded_srp.txt) for forecast positions, [WPC National Forecast Chart MapServer](https://mapservices.weather.noaa.gov/vector/rest/services/outlooks/natl_fcst_wx_chart/MapServer?f=json), and [NOAA OPC](https://ocean.weather.gov/) for Atlantic/Pacific marine surface analyses.
   - **Europe & Global Basins (DWD & UK Met Office):** Retrieve DWD Open Data surface charts from [DWD analysis charts directory](https://opendata.dwd.de/weather/charts/analysis/) (dated PNGs at 6-hourly synoptic times) and [UK Met Office surface pressure charts](https://weather.metoffice.gov.uk/maps-and-charts/surface-pressure).
   - **East Asia & Australia:** Check [JMA Weather Maps](https://www.jma.go.jp/bosai/weather_map/) for western North Pacific surface charts and [BoM Synoptic Charts](https://www.bom.gov.au/australia/charts/) / [Archive](https://www.bom.gov.au/australia/charts/archive/) (noting automated HTTP clients encounter HTTP 403 WAF blocks on `bom.gov.au`).
2. **Decode WPC coded frontal bulletins accurately:**
   - Check the `VALID` line (`MMDDHHZ` in `codsus` or `YYYYMMDDHHMMZ` in `coded_srp.txt`).
   - Note coordinate precision differences: `codsus` uses compact `LATLON` pairs (`3983` = `39°N, 83°W`, or 5-digit `40116` = `40°N, 116°W` west of `100°W`), whereas `coded_srp.txt` uses tenths of a degree (`4921241` = `49.2°N, 124.1°W`, `HIGHS`/`LOWS` with `370780` or `4001130`). See the [WPC frontal code guide](https://www.wpc.ncep.noaa.gov/html/fntcodes2.shtml).
3. **Retrieve numerical MSLP for isobar generation:**
   - **NOAA GFS `0.25°` (`PRMSL`):** Read the `.idx` file on AWS (`s3://noaa-gfs-bdp-pds`), select `:PRMSL:mean sea level:` (not `:PRES:surface:`), and download only that message via HTTP `Range` request.
   - **Other numerical sources:** Select `msl` in [ECMWF Open Data](https://www.ecmwf.int/en/forecasts/datasets/open-data), `mean_sea_level_pressure` in [ERA5 single levels](https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels), `PMSL` in [DWD ICON](https://opendata.dwd.de/weather/nwp/v1/m/), or `psl` in [BoM BARRA2 (`ob53`)](https://opus.nci.org.au/spaces/NDP/pages/264241166/BOM+BARRA2+ob53).
   - Convert **`Pa` to `hPa` (`val / 100.0`)** and contour standard synoptic isobars at **4 hPa intervals centered on `1000 hPa`** (e.g., `992, 996, 1000, 1004, ...`, or `2 hPa` for detailed mesoscale analysis).
4. **Report provenance and physical caveats:** State the issuing agency, valid UTC synoptic time, pressure variable (`PRMSL`/`msl`/`psl` vs `PRES`), contour interval, and note any high-terrain reduction artifacts (e.g., over the Rockies, Andes, or Tibetan Plateau where surface elevation exceeds ~1,500 m).

## Example

Decode WPC `codsus` and `coded_srp.txt`, list DWD synoptic PNG charts, and subset the single `:PRMSL:mean sea level:` GRIB2 message via HTTP `Range` from GFS `0.25°` (`gfs.20261208/00/atmos/gfs.t00z.pgrb2.0p25.f000`) to generate 4 hPa isobars. See [surface chart sources and decoded samples](references/surface-charts.md) for exact byte ranges, SHA-256 digests, and verified MSLP readings, and [surface analysis and CODSUS Python recipes](references/surface-analysis-recipes.md) for bulletin parsers and contour checks.

## Limitations

Reduced MSLP over high mountains relies on model- or station-dependent lapse-rate assumptions and does not represent true local surface pressure. Rendered PNG/GIF weather charts cannot be re-contoured or queried quantitatively, and `bom.gov.au` chart pages returned HTTP 403 to scripted GET requests on December 8, 2026.
