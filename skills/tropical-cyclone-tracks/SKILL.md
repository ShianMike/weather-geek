---
name: tropical-cyclone-tracks
description: Find and compare tropical cyclone advisories, forecast tracks, and best tracks by storm, agency and time. Use for aliases, IBTrACS, landfall and wind conventions.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Tropical cyclone tracks

## When to Use

Use this skill for the observed, forecast, or post-season track of a named or numbered cyclone.

## Prerequisites

- Standard Python (`csv`, `datetime`, `math`) and target basin/agency identifiers, storm season, and UTC fix window.
- Review [agency archives and checks](references/track-sources.md), [tropical cyclone track recipes](references/tc-track-recipes.md), and [HAFS-A/B storm grids](references/hafs-grids.md).

## Instructions


1. Resolve the cyclone by basin, season, agency ID, names or aliases, and date range. Preserve the original agency identifiers. Confirm any crosswalk with dates and positions, especially where local and international names differ or the same name was reused.
2. Choose the record type that answers the question. Use an issued advisory or forecast for what was known or predicted at the time. Use a final agency best track for a retrospective history. If collecting multiple agencies through IBTrACS, retain the selected agency's fields and the archive version.
3. Preserve issue time, forecast lead and valid time, or best-track fix time as applicable. Track revisions and missing fields. Express center position, pressure, sustained wind, and wind radii with their units. Record the agency's sustained-wind averaging period before comparing intensities.
4. For track overlays, handle longitude wrap at the antimeridian and show the actual fix times. If a landfall or crossing time is needed, prefer a documented agency event. Label an interpolated crossing and report the method and uncertainty.
5. For model-generated guidance, keep the model, cycle, and forecast lead explicit and distinct from official forecasts and best tracks. NOAA `HAFS-A`/`HAFS-B` publish storm-following parent and storm-nest GRIB2 grids, `.idx` byte-range selection, and per-lead tracker output for matching storm ID, cycle, lead, and best-track alignment. [HAFS-A/B storm grids](references/hafs-grids.md) · The dropsonde and HDOB observations that feed these forecasts are covered by [tropical cyclone aircraft recon](../tropical-cyclone-aircraft-recon/SKILL.md).

Verify one timestamp and position against the agency record. For a forecast comparison, match the same storm and valid times and preserve the forecast issue time. Report the source, record type, version or advisory, storm identity, and what differences in method or coverage mean for the comparison.

## Example

Match a PAGASA storm name to a JMA storm ID using its basin and dates, then compare one shared fix time. Or align a `HAFS-A` nest grid and tracker lead against the NHC best track at one valid time. [Agency archives and checks](references/track-sources.md) · [HAFS-A/B storm grids](references/hafs-grids.md) · [Tropical cyclone track recipes](references/tc-track-recipes.md)

## Limitations

Agencies can revise tracks or report different wind averaging periods, landfall times, and center fixes. Retain each record's version and conventions.
