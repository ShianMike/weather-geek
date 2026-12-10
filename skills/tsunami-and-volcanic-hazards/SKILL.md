---
name: tsunami-and-volcanic-hazards
description: Retrieve and verify tsunami bulletins and CAP alerts (NOAA NTWC/PTWC, JMA Bosai), deep-ocean DART bottom-pressure tsunameters (NOAA NDBC), USGS Volcano Hazards HANS alerts (aviation color code vs ground alert level), USGS earthquake tsunami flags, NCEI Hazel historical tsunami records, NZ GeoNet VAL, and BMKG TEWS. Use when distinguishing deep-ocean water column height from detided tsunami amplitude or separating aviation volcanic color codes from ground volcano alert levels.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Tsunami and Volcanic Hazards

Retrieve operational tsunami bulletins, deep-ocean DART tsunameter series, volcano alert notices, seismic trigger metadata, and historical tsunami records while separating coastal alert tiers from raw pressure-derived ocean depths and aviation ash color codes from ground alert levels.

## Overview

Tsunami and volcano feeds span distinct physical measurements and alerting frameworks: **NOAA NTWC/PTWC** Atom and CAP 1.2 feeds issue basin-specific coastal threat tiers (`Warning`, `Advisory`, `Watch`, `Information Statement`), **NOAA NDBC DART** buoys log bottom-pressure-derived ocean water-column depth in meters (`~4,195 m`) where tides (`~3–4 m`) dominate raw cm-scale tsunami signals until detided, **USGS HANS** distinguishes pilot-facing Aviation Color Codes (`GREEN`/`YELLOW`/`ORANGE`/`RED`) from ground-facing Volcano Alert Levels (`NORMAL`/`ADVISORY`/`WATCH`/`WARNING`), and **USGS FDSN** earthquake feeds expose a binary `tsunami` trigger indicator separately from magnitude/depth. Cross-check [aviation weather hazards](../aviation-weather-hazards/SKILL.md) for active VAAC ash advisories and `VA` International SIGMETs, and [marine buoy and tide observations](../marine-buoy-and-tide-observations/SKILL.md) for coastal CO-OPS tide gauges.

## When to Use

- Poll NOAA **NTWC** (`PAAQAtom.xml`) and **PTWC** (`PHEBAtom.xml`) Atom feeds and decode linked **CAP 1.2** tsunami XML messages (`WEAK53`, `WEGM42`) or inspect Japan **JMA Bosai** (`tsunami/data/list.json`) and Indonesia **BMKG TEWS** (`autogempa.json`) feeds.
- Download and parse **NOAA NDBC DART** `.dart` tsunameter files (`realtime2/<ID>.dart`), separating `T=1` (15-min normal), `T=2` (1-min), and `T=3` (15-sec triggered event mode) sampling and `9999.000` missing sentinels.
- Query **USGS Volcano Hazards HANS** (`getElevatedVolcanoes`, `getMonitoredVolcanoes`) or **New Zealand GeoNet VAL** (`volcano/val`) to track elevated volcanoes and aviation vs. ground alert tiers.
- Query **USGS Earthquake FDSN** GeoJSON (`tsunami` flag, depth km, UTC origin time) or **NOAA NCEI Hazel** historical tsunami REST archives.

## Prerequisites

- Python standard library (`urllib.request`, `json`, `xml.etree.ElementTree`, `datetime`).
- Review [tsunami and volcanic hazard sources](references/tsunami-volcano-sources.md), standalone Python helpers in [tsunami and volcano recipes](references/tsunami-volcano-recipes.md), and the [NDBC DART station list](https://www.ndbc.noaa.gov/dart_stations.php).

## Instructions

1. **Resolve hazard domain, basin/observatory authority, and alert vs. physical measurement.**
   - **Coastal tsunami threat vs. open-ocean wave:** Use NTWC/PTWC CAP feeds for public threat categories; inspect DART bottom-pressure records (`HEIGHT` in meters) to check raw deep-ocean sampling (`T=1/2/3`) and coastal CO-OPS water levels (`q=p`/`v`) for shoreline observations. Never equate `4,196 m` water-column `HEIGHT` with tsunami amplitude without subtracting tide and mean sea-floor depth.
   - **Volcanic unrest vs. airborne ash:** Use USGS HANS / GeoNet VAL for edifice unrest, Aviation Color Code, and Ground Alert Level; route active ash plumes in flight corridors to [aviation weather hazards](../aviation-weather-hazards/SKILL.md) (`VAAC` and `isigmet` `hazard='VA'`).
2. **Fetch and parse operational tsunami feeds and DART buoys cleanly.**
   - Check [NTWC Atom](https://www.tsunami.gov/events/xml/PAAQAtom.xml) and [PTWC Atom](https://www.tsunami.gov/events/xml/PHEBAtom.xml), following `<link href="...CAP.xml">` entries for structured CAP 1.2 parameters (`EventLocationName`, `EventPreliminaryMagnitude`, `EventDepth`, `EventLatLon`).
   - Discover active DART IDs via [NDBC DART stations](https://www.ndbc.noaa.gov/dart_stations.php) and fetch `https://www.ndbc.noaa.gov/data/realtime2/<STATION>.dart` (note deprecated/inactive buoys such as `21413.dart` and legacy `dart.shtml` return `HTTP 404`). Parse `#YY MM DD hh mm ss T HEIGHT`, convert `'9999.000'` to `NaN`, and inspect `T=2`/`3` intervals for triggered detections.
3. **Query USGS HANS Volcanoes, USGS Earthquakes, NCEI Hazel, and Pacific feeds.**
   - Query `https://volcanoes.usgs.gov/hans-public/api/volcano/getElevatedVolcanoes` and `/getMonitoredVolcanoes` (keep `alert_level` and `color_code` in separate fields; inspect `notice_url` for HVO/AVO/NMI/CVO/YVO text).
   - Query [USGS Earthquake FDSN](https://earthquake.usgs.gov/fdsnws/event/1/query?format=geojson&minmagnitude=5.5&limit=5), [NCEI Hazel Tsunamis API](https://www.ngdc.noaa.gov/hazel/hazard-service/api/v1/tsunamis/events?minYear=2024) (note `eventValidity` `-1..4` and `maxWaterHeight` in `m`), [GeoNet VAL](https://api.geonet.org.nz/volcano/val), [BMKG TEWS](https://data.bmkg.go.id/DataMKG/TEWS/autogempa.json), and [JMA Bosai Tsunami JSON](https://www.jma.go.jp/bosai/tsunami/data/list.json).
4. **Report complete hazard provenance:** Record agency/observatory, bulletin/event ID, UTC origin and update timestamps, alert tier vs. raw measurement units, DART sampling code (`T`), and historical validity/quality scores.

## Example

**Request:** Inspect active Pacific tsunami bulletins, NDBC DART `46409`, elevated USGS/NZ volcanoes, recent `M5.5+` seismic tsunami triggers, and 2024+ historical tsunamis on December 8, 2026.

1. **NTWC & PTWC Atom / CAP:**
   - `PAAQAtom.xml` (`1,976 B`, `SHA-256 c33d5f96...`) linked `PAAQCAP.xml` (`4,317 B`, `identifier="PAAQ-1-tpjows"`, `event="Tsunami Information"`, `severity="Minor"`, `4.0 Mwp`, `33 km`, `25 miles SW of Haines, Alaska`, `2026-12-04T23:55:43Z`); `PHEBAtom.xml` (`1,953 B`) listed `CHIAPAS  MEXICO` (`2026-11-30T13:45:59Z`).
2. **NDBC DART `46409` (`46409.dart`, `113,243 B`, `SHA-256 71e42ef0...`):**
   - Decoded **`3,651`** rows (`T=1`: `3,373`, `T=2`: `274`, `T=3`: `4`; `0` `9999.000` missing rows), bottom-pressure-derived water-column `HEIGHT = 4193.527–4197.466 m`.
3. **USGS HANS (`69` monitored, `3` elevated) & NZ GeoNet (`12` monitored):**
   - USGS elevated: **`Great Sitkin`** (`WATCH` / `ORANGE`, `vnum=311120`, `avo`), **`Kilauea`** (`ADVISORY` / `YELLOW`, `hvo`), and **`Ahyi Seamount`** (`ADVISORY` / `YELLOW`, `nmi`).
   - GeoNet VAL elevated: **`White Island`** (Level `2`) and **`Ruapehu`** (Level `1`).
4. **USGS FDSN & NCEI Hazel:**
   - USGS FDSN (`5` events): `us6000ufaf` (`M5.7`, `262 km WSW of Adak, Alaska`, depth `17.966 km`, **`tsunami=1`**, `2026-12-03T10:59:48.966Z`) vs deep Fiji `us6000ufsm` (`M6.4`, `571 km`, `tsunami=0`).
   - NCEI Hazel (`minYear=2024`, `55` events): led by `id=5907` (`2024-01-01 JAPAN HONSHU: W COAST`, `M7.5`, `maxWaterHeight=11.34 m`, `eventValidity=4`).

See [tsunami and volcano recipes](references/tsunami-volcano-recipes.md) for standalone Python NTWC/PTWC `PAAQCAP.xml`, NDBC `.dart` `T=1/2/3` harmonic detiding, and USGS HANS/FDSN parsing implementations.

## Limitations

- NDBC DART `HEIGHT` (`~4,195 m`) embeds mean ocean depth plus ~`3–4 m` astronomical tide; tidal harmonic prediction or high-pass filtering is required before extracting millimeter-to-centimeter tsunami waves.
- Smithsonian Global Volcanism Program (`volcano.si.edu`) returned `HTTP 403` to automated scripted GET requests on December 8, 2026, and legacy `21413.dart` / `ndbc.noaa.gov/dart.shtml` returned `HTTP 404`.
- Tsunami Information Statements (`severity="Minor"`) and USGS `tsunami=1` flags reflect rapid initial threat screening rather than confirmed shoreline inundation.
