---
name: tornado-tracks-and-surveys
description: Discover, retrieve, and compare tornado track geometries, damage survey points/polygons, and intensity ratings across NWS DAT FeatureServer, SPC WCM/SVRGIS, NCEI Storm Events, Canada NTP, ESSL ESWD/IF-scale, and JMA Tornado DB/JEF-scale. Use when aligning surveyed centerlines with straight-line tracks and separating F, EF, IF, and JEF rating eras.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Tornado tracks and surveys

## Overview

Tornado records come in two fundamentally different geometric and review forms: **operational damage-survey GIS tracks** (multi-vertex centerlines, damage polygons, and geocoded Damage Indicators issued by forecast offices or survey teams) and **climatological summary tracks** (typically simplified start-to-end segments or point records standardized in national historical archives). Intensity scales also differ across periods and agencies (Fujita F-scale, Enhanced Fujita EF-scale, International Fujita IF-scale, and Japanese Enhanced Fujita JEF-scale). [NWS DAT Viewer](https://apps.dat.noaa.gov/StormDamage/DamageViewer/) · [SPC SVRGIS](https://www.spc.noaa.gov/gis/svrgis/)

## When to Use

Use this skill to retrieve tornado centerlines, damage footprints, peak wind estimates, path lengths/widths, or multi-decade tornado records for an event, region, or time range. For rapid preliminary storm reports before damage surveys finish, start with [severe storm reports](../severe-storm-reports/SKILL.md).

## Prerequisites

Resolve the country/region, UTC date or year span, target storm or EF/F/IF threshold, and whether the task needs **high-detail surveyed geometry** (to overlay on radar or imagery) or **standardized multi-decade counts**. Preserve the issuing agency, scale system, quality-control (`qc`) status, and start/end coordinates.

## Instructions

1. **Select the authoritative track and survey source by country and era:**
   - **United States — Detailed WFO Surveys:** Query [NWS Damage Assessment Toolkit (DAT) Viewer](https://apps.dat.noaa.gov/StormDamage/DamageViewer/) and its keyless ArcGIS [DamageViewer FeatureServer](https://services.dat.noaa.gov/arcgis/rest/services/nws_damageassessmenttoolkit/DamageViewer/FeatureServer?f=json) (`0: Damage Points SDE`, `1: Damage Lines SDE`, `2: Damage Polygons SDE`). Key attributes include `wfo`, `event_id`, `efscale`, `efnum`, `stormdate`/`starttime`/`endtime` (epoch ms UTC; check for `null` on legacy rows), `length` (miles), `width` (yards), `maxwind` (mph), and `qc` (`Y`/`N`).
   - **United States — Historical 1950–Present Climatology:** Use [SPC WCM tornado tables](https://www.spc.noaa.gov/wcm/) (`1950-2025_actual_tornadoes.csv`), [SPC SVRGIS shapefiles](https://www.spc.noaa.gov/gis/svrgis/) (`1950-2025-torn-aspath.zip`), and [NOAA NCEI Storm Events Database](https://www.ncei.noaa.gov/stormevents/). Note that `1950–January 2007` uses the **F-scale**, whereas **February 1, 2007 onward** uses the **EF-scale**, and `mag = -9` indicates an unknown rating (do not treat `-9` as `F0`/`EF0` or null-free).
   - **Canada:** Use Western University's [Northern Tornadoes Project (NTP)](https://www.uwo.ca/ntp/) and [NTP Open Data Hub](https://ntpopendata-westernu.opendata.arcgis.com/) (Canadian EF-scale, enhanced radar/satellite/ground survey coverage especially since 2017).
   - **Europe:** Use [ESSL ESWD](https://www.eswd.eu/) and the [International Fujita (IF) Scale](https://www.essl.org/cms/international-fujita-scale/) for cross-border European tornado tracks and QC tiers.
   - **Japan:** Use [JMA Tornado Database](https://www.data.jma.go.jp/stats/data/bosai/tornado/) (`ichiran.csv`, encoded in **`cp932` / Shift_JIS**, using `-9999` and `-8888` sentinel codes for missing/not-applicable fields) alongside JMA's [Japanese Enhanced Fujita (JEF) Scale](https://www.jma.go.jp/jma/kishou/books/jef/index.html) documentation (adopted April 2016).
2. **Respect geometry and coordinate differences:**
   - **DAT `Damage Lines SDE`** returns multi-vertex `LineString`/`MultiLineString` tracks tracing actual curved damage centerlines, whereas **SPC CSV/SVRGIS `aspath`** connects `(slat, slon)` to `(elat, elon)` as a straight segment (and `Locations` in Storm Events can record multi-county segment splits—check `ns`, `sn`, `sg` segment flags in SPC CSVs so split county segments are not double-counted).
   - Always check `qc` status in NWS DAT: preliminary un-QC'd surveys may omit segments, revise peak `efscale`, or adjust coordinates before matching NCEI Storm Events.
3. **Separate damage-derived wind speeds from radar/anemometer winds:**
   - EF/IF/JEF ratings and `maxwind` values are **damage-based estimates** derived from surveyed Damage Indicators and Degrees of Damage, not direct 10-m anemometer or mobile Doppler radar winds.
4. **Report provenance cleanly:** State the agency, layer or file version, scale system (`F`, `EF`, `IF`, or `JEF`), geometry representation (surveyed centerline vs straight-line segment vs polygon), QC flag, and unknown-rating sentinel handling (`-9`, `-9999`, `UNK`).

## Example

Query EF3+ tornado tracks from NWS DAT FeatureServer Layer 1, verify the 1950–2025 SPC CSV (`73,458` rows, F-to-EF transition boundary, `1,546` unknown `-9` records), and decode JMA's `cp932`-encoded `ichiran.csv`. See [tornado track sources and verified samples](references/tornado-sources.md) for exact fields, byte sizes, SHA-256 digests, and decoded examples, and [tornado survey recipes](references/tornado-survey-recipes.md) for standalone Python DAT, SPC, and `cp932` JMA parsers.

## Limitations

Weak tornadoes in open fields, nocturnal events, and sparse-population regions remain under-surveyed across historical archives, creating artificial trends across eras (such as post-1990s WSR-88D adoption or post-2017 Canadian NTP surveys). NWS DAT `stormdate` can be `null` on older 2011–2012 records (requiring fallback to `starttime`), and JMA `ichiran.csv` requires `cp932` decoding rather than UTF-8.
