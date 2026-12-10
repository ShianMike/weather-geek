---
name: weather-outlooks
description: Retrieve and interpret official severe convective, excessive rainfall, and fire weather outlooks (NOAA SPC Day 1-8, Mesoscale Discussions, WPC ERO Day 1-5, IEM outlook archives, and ESTOFEX). Use when checking issue vs valid/expire times, risk categories, probabilities, and overlapping vs non-overlapping outlook polygons.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Weather outlooks

## Overview

Convective, excessive rainfall, and fire weather outlooks communicate synoptic-to-mesoscale hazard probabilities and categorical risk tiers across multi-hour or multi-day validity windows. Official GIS feeds expose both **layered** (`lyr`, overlapping polygons where higher-tier areas sit inside lower-tier footprints) and **non-layered** (`nolyr`, mutually exclusive ring-cut polygons) representations, along with separate conditional intensity or hatched significant-hazard overlays. [SPC Convective Outlooks](https://www.spc.noaa.gov/products/outlook/) · [WPC Excessive Rainfall Outlook](https://www.wpc.ncep.noaa.gov/qpf/excessive_rainfall_outlook_ero.php)

## When to Use

Use this skill to retrieve current or archived convective outlooks, probabilistic tornado/hail/wind grids, SPC Mesoscale Discussions or Watches, WPC Excessive Rainfall Outlooks (ERO), or SPC Fire Weather Outlooks, and to evaluate whether a target point or interval falls inside a forecast risk polygon. For raw NWS bulletin parsing across `AFD`, `SWOMCD`, `MPD`, `SEL0`–`SEL9`/`WWP0`–`WWP9`, `WCN`, and `TCD`/`TWD`, see [NWS text products and discussions](../nws-text-products-and-discussions/SKILL.md); for post-event observed storm reports, use [severe storm reports](../severe-storm-reports/SKILL.md); for dedicated multi-week/seasonal CPC tercile GIS outlooks, MJO indices, and CFSv2/SEAS5, use [subseasonal and seasonal outlooks](../subseasonal-and-seasonal-outlooks/SKILL.md); and for fuel moisture indices and wildfire perimeters alongside SPC fire weather polygons, use [fire weather and danger indices](../fire-weather-and-danger-indices/SKILL.md).

## Prerequisites

Resolve the target point or region, hazard type (convective severe, flash-flood rainfall, or fire weather), lead time (Day 1–3, Day 4–8, or mesoscale watch/discussion), and whether you need the **latest** issuance or the outlook **as issued prior to an event**. Verify UTC `ISSUE`, `VALID`, and `EXPIRE` fields on every geometry.

## Instructions

1. **Select the official outlook producer and product:**
   - **NOAA SPC Convective Outlooks (CONUS):** Use [SPC Outlooks](https://www.spc.noaa.gov/products/outlook/) for Day 1–3 GeoJSON/SHP/KML files (`day1otlk_cat.lyr.geojson`, `day1otlk_cat.nolyr.geojson`, `day1otlk_torn.lyr.geojson`, hail, and wind), [SPC MapServer (`SPC_wx_outlks`)](https://mapservices.weather.noaa.gov/vector/rest/services/outlooks/SPC_wx_outlks/MapServer?f=json) (26 vector layers including Conditional Intensity tiers), [SPC Day 4–8](https://www.spc.noaa.gov/products/exper/day4-8/), [SPC Mesoscale Discussions](https://www.spc.noaa.gov/products/md/), [SPC Watches](https://www.spc.noaa.gov/products/watch/), and [SPC Fire Weather Outlooks](https://www.spc.noaa.gov/products/fire_wx/).
   - **NOAA WPC Excessive Rainfall Outlooks (CONUS):** Use [WPC ERO](https://www.wpc.ncep.noaa.gov/qpf/excessive_rainfall_outlook_ero.php), live GeoJSON feeds (`Day1_Latest.geojson` through `Day5_Latest.geojson`), Shapefiles, KMZ, and [WPC Precipitation Hazards MapServer](https://mapservices.weather.noaa.gov/vector/rest/services/hazards/wpc_precip_hazards/MapServer?f=json) (layers `0–4`).
   - **Archived U.S. Outlooks:** Query [SPC Outlook Archive](https://www.spc.noaa.gov/products/outlook/archive/) (yearly directories of timestamped `day1otlk_YYYYMMDD_HHMM-geojson.zip` / `-shp.zip`) or [IEM SPC Outlooks GIS archive](https://mesonet.agron.iastate.edu/request/gis/spc_outlooks.phtml).
   - **Europe:** Check [ESTOFEX](https://www.estofex.org/) and its valid forecast list (`showforecast.cgi?listvalid=yes`). Confirm whether a valid forecast actually exists for the target date, as ESTOFEX operates on a volunteer basis and may have periods without daily issuance.
2. **Handle `lyr` vs `nolyr` geometries and empty/placeholder days:**
   - Use **`nolyr`** when assigning a single highest categorical tier (`LABEL`, `DN`) to a point via point-in-polygon lookup, and **`lyr`** when querying whether a point exceeds any threshold tier without missing nested polygons.
   - Check the GeoJSON geometry type when no risk exists: WPC ERO GeoJSON can return a single placeholder `Point` with `"OUTLOOK": "None Expected"` (`dn=0`) rather than polygons.
3. **Preserve `ISSUE`, `VALID`, and `EXPIRE` timestamps:**
   - Day 1 outlooks are updated multiple times per convective day (e.g., `0600Z`, `1300Z`, `1630Z`, `2000Z`, `0100Z`). When evaluating forecast skill or pre-event awareness, retrieve the issuance stamped *before* the event rather than overwriting with the `2000Z` update.
4. **Report complete forecast context:** Include producer, product and cycle (`ISSUE`), `VALID`–`EXPIRE` UTC bounds, risk tier (`LABEL`/`LABEL2`) and numerical probability (`DN`) if probabilistic, and geometry mode (`lyr` vs `nolyr`).

## Example

Fetch live SPC Day 1 `day1otlk_cat.lyr.geojson` vs `day1otlk_cat.nolyr.geojson`, WPC ERO `Day1_Latest.geojson`, and inspect `SPC_wx_outlks` and `wpc_precip_hazards` MapServer layers. See [outlook sources and verified checks](references/outlook-sources.md) for verified schemas, layer lists, and December 8, 2026 sample outputs, and [outlook polygon recipes](references/outlook-polygon-recipes.md) for standalone Python `lyr`/`nolyr` point-in-polygon lookup and WPC placeholder guards.

## Limitations

Categorical outlook labels summarize probabilistic severe or flash-flood coverage within 25 miles (40 km) of a point and do not map 1:1 across agencies (SPC, WPC, and ESTOFEX define separate thresholds and periods). ESTOFEX is volunteer-run and intermittently offline or without active forecasts.
