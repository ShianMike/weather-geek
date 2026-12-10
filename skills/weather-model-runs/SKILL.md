---
name: weather-model-runs
description: Find and verify forecast or reanalysis data by cycle, lead, valid time, variable, level, member and grid. Use for GRIB selection or accumulation windows.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Weather model runs

## When to Use

Use this skill to resolve a complete forecast run or retrieve a model or reanalysis field for a precise time and level.

## Resolve the requested data

1. Determine the intended model or collection, geographic window, variable, vertical level, and validity interval. For forecasts, identify the initialization, forecast lead, and any ensemble member or statistic. For reanalysis, identify the collection version and release status.
2. Check the producer's inventory for its file layout, current availability, and archive policy. Resolve a latest run only when the files or messages needed by the request are available. Record the requested run and the run chosen.
3. Inspect the file or index for exact message metadata before fetching a subset. Match parameter, level type and level, time range, step type, grid, and ensemble identity. Preserve the precise object path and message selection. For byte-range fetches, verify that the index and response belong to the same source object.
4. For the post-SCN 25-89 AI streams (`AIGFS`, `AIGEFS`, `HGEFS`), follow the documented NOMADS and NOAA EAGLE routes, `.idx` byte-range selection, and `cfgrib`/`eccodes` ensemble-statistic keys in [AIGFS/AIGEFS/HGEFS access](references/ai-model-access.md). Keep AI guidance labeled separately from physics-based `GFS`/`GEFS`, and state the member pool for hybrid-ensemble statistics. For AI model family context see [AI weather prediction models](../ai-weather-prediction-models/SKILL.md); for limited-area model output see [WRF/MPAS/WoFS output](../wrf-mpas-and-wofs-output/SKILL.md).

## Verify time and values

- Preserve the initialization, lead and valid time, including the start and end of accumulation or averaging. For an hourly total, use a matching interval or difference compatible cumulative fields with the same run, member, parameter, accumulation start, and grid. Check for resets. Use the native definition of the quantity before converting units.
- Verify one field against the producer's inventory or an independent reader. Check the decoded parameter and level, grid and coordinate orientation, time-range metadata, and units. Record any selected slice or interpolation.
- Report the reproducible source, chosen cycle or collection, valid interval, variable, level, member where relevant, and incomplete or unavailable data.

## Example

Find a complete model run for an hourly precipitation total. Verify the field's message metadata and accumulation bounds before deriving or reporting the depth. [Model access and verification](references/model-sources.md) · [Regional NWP and radar decoders](references/regional-nwp-and-radar-decoders.md)

## Limitations

A published cycle can lack the fields or leads needed by the request. Changes in accumulation reset or grid must be resolved before differencing fields.
