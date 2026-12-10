---
name: weather-alerts-and-warnings
description: Retrieve, decode, and reconcile official Common Alerting Protocol (CAP 1.2) and VTEC weather warnings from NOAA NWS, EUMETNET MeteoAlarm, DWD OpenData, ECCC MSC Datamart, and WMO SWIC. Use when resolving active warnings, parsing warning zones, handling updates/cancellations, or checking historical VTEC records.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Weather Alerts and Warnings

Retrieve official meteorological warnings, parse CAP 1.2 and VTEC identifiers, and separate active alert feeds from historical warning archives.

## Overview

National meteorological services issue structured warnings using Common Alerting Protocol (CAP 1.2) XML feeds and, in the United States, Valid Time Event Code (VTEC) strings embedded inside NOAA NWS GeoJSON properties. This skill helps resolve active warnings for a point or zone, decode bilingual or localized `<info>` blocks, track superseding revisions and cancellation semantics, and route historical U.S. queries to archives.

## When to Use

- Look up active official weather alerts for a U.S. state, forecast zone, marine zone, or lat/lon point.
- Fetch and decode European warnings from EUMETNET MeteoAlarm Atom/CAP feeds or Germany's DWD OpenData CAP ZIP bundles.
- Retrieve bilingual Canadian CAP-CP XML alerts from ECCC MSC Datamart.
- Reconcile warning updates, expirations, or cancellations across `msgType`, VTEC action codes, and feed removal semantics.
- Route historical U.S. warning queries beyond the ~7-day live NWS API window to VTEC archives.

## Prerequisites

- Standard HTTP client capable of sending a descriptive `User-Agent` header (required by NOAA NWS API) and parsing JSON or XML (`xml.etree.ElementTree`, `zipfile`).
- Optional warning-zone boundary files (NWS UGC/county zones, DWD `WARNCELLID` tables, MeteoAlarm `EMMA_ID`, or ECCC `CAP-CP` CLC polygons) when alerts carry geocodes without inline polygons.
- Review [official alert routes](references/alert-sources.md), standalone Python helpers in [alert parsing recipes](references/alert-parsing-recipes.md), and the [OASIS CAP 1.2 standard](https://docs.oasis-open.org/emergency/cap/v1.2/CAP-v1.2-os.html).

## Instructions

1. **Resolve jurisdiction, target area, and time window.**
   - Convert the request to the issuing meteorological agency and UTC interval.
   - Start globally with [WMO Severe Weather Information Centre (SWIC)](https://severeweather.wmo.int/) when the national CAP endpoint is not yet known, then follow the national producer route in [official alert routes](references/alert-sources.md).
2. **Fetch the active feed with required protocol headers.**
   - **United States (NOAA NWS):** Query [NWS Alerts Web Service](https://www.weather.gov/documentation/services-web-alerts) (`https://api.weather.gov/alerts/active` or `/alerts/active?point=LAT,LON` / `?area=STATE`) with `Accept: application/geo+json` and an identifying `User-Agent`. Note that combining certain query filters can fail or return subsets; verify against `/alerts/active` if unexpected errors occur.
   - **Europe (MeteoAlarm):** Use [MeteoAlarm Atom feeds](https://feeds.meteoalarm.org/) (e.g., `meteoalarm-legacy-atom-germany`) or [MeteoAlarm API](https://api.meteoalarm.org/) (**CC BY 4.0**) and follow `<link type="application/cap+xml">` for full CAP 1.2 XML.
   - **Germany (DWD OpenData):** Fetch the latest status ZIP under [DWD CAP alerts](https://opendata.dwd.de/weather/alerts/cap/COMMUNEUNION_CELLS_STAT/) (`Z_CAP_C_EDZW_LATEST_..._MUL.zip`).
   - **Canada (ECCC):** Traverse UTC date (`YYYYMMDD/`), regional office (`CWHX/`, `CWNT/`, `CWUL/`, `CWVR/`, `CWWG/`), and UTC hour subdirectories on [ECCC CAP directory](https://dd.weather.gc.ca/today/alerts/cap/) per [ECCC CAP docs](https://eccc-msc.github.io/open-data/msc-data/alerts/readme_alerts_en/).
3. **Decode CAP 1.2 fields, VTEC strings, and spatial geocodes.**
   - Extract `identifier`, `sender`, `sent` (with numeric UTC offset), `status`, `msgType` (`Alert`, `Update`, `Cancel`), and `<references>` to supersede older versions cleanly.
   - Inside `<info>`, read `<language>`, `<event>`, `<severity>`, `<certainty>`, `<urgency>`, `<effective>`, `<onset>`, and `<expires>`. In real feeds (including DWD and MeteoAlarm CAP), `<effective>` and/or `<expires>` can be omitted while `<onset>` carries start validity; fall back in documented precedence without inventing missing end times.
   - In NWS GeoJSON, check `geometry`: marine and zone warnings commonly return `geometry: null` and rely on `properties.geocode.UGC` / `SAME` codes (`PHZ...`, `MDZ...`) plus `properties.parameters.VTEC` (`/k.aaa.cccc.pp.s.####.begin-end/`).
4. **Handle cancellation semantics and archive boundaries.**
   - **MeteoAlarm cancellation-by-removal:** Canceled or expired alerts drop out of the active Atom/API snapshot rather than remaining indefinitely with `msgType="Cancel"`. Track previously seen `identifier`s when monitoring state changes.
   - **Historical lookback:** NOAA `api.weather.gov` retains only active and recent alerts (~7 days); route historical U.S. VTEC/SBW/text bulletin lookups to the [IEM VTEC Archive](https://mesonet.agron.iastate.edu/vtec/) and [NWS text products and discussions](../nws-text-products-and-discussions/SKILL.md), and verify event narratives in [severe storm reports](../severe-storm-reports/SKILL.md).
5. **Report provenance and unresolved gaps.**
   - Always record the exact feed URL, retrieval UTC timestamp, `identifier`, `msgType`, original event label and language, and whether spatial footprint came from an inline polygon or a geocode table (`UGC`, `WARNCELLID`, `EMMA_ID`, `CLC`).

## Example

**Request:** Check live CAP and VTEC warnings across the U.S., Germany, and Canada on December 8, 2026 (verified at ~13:50Z).

1. **U.S. (NWS API):** `GET https://api.weather.gov/alerts/active` returned `507` active alerts (`updated=2026-12-08T13:43:35+00:00`), including Honolulu (`PHFO`) `Small Craft Advisory` (`severity=Minor`, `sent=2026-12-08T03:42:00-10:00`, `expires=2026-12-08T16:45:00-10:00`, VTEC `/O.CON.PHFO.SC.Y.0047.000000T0000Z-261209T0400Z/`, `geometry=None`, zones `PHZ112`–`PHZ122`).
2. **Germany (MeteoAlarm & DWD):**
   - `meteoalarm-legacy-atom-germany` returned `2,861` Atom entries (`cap:event='black ice'`, `EMMA_ID:DE372`) linking to CAP XML (`67,587 bytes`, `<msgType>Update</msgType>`, `<onset>2026-12-08T08:00:00+01:00</onset>`, empty `<effective>`).
   - DWD `Z_CAP_C_EDZW_LATEST_PVW_STATUS_PREMIUMCELLS_COMMUNEUNION_MUL.zip` (`4,789,377 bytes`) contained `62` CAP XML files (`event='BÖEN'`, `WARNCELLID=501000008`).
3. **Canada (ECCC CAP-CP):** `dd.weather.gc.ca/today/alerts/cap/20261208/CWHX/13/T_WWCN16_C_CWHX_202612081350_2073655550.cap` (`19,934 bytes`) decoded `event='wind'` with `CLC=026200` and `CAP-CP:Location:0.3` geocodes `1005003`, `1009015`.

See [alert parsing recipes](references/alert-parsing-recipes.md) for standalone Python CAP 1.2 XML, P-VTEC/H-VTEC regex, MeteoAlarm Atom removal diff, and DWD ZIP parsing implementations.

## Limitations

- Active APIs do not serve multi-year warning history; historical U.S. polygons/VTEC must come from IEM VTEC or NCEI archives, and long-term European/Canadian CAP histories depend on national archives or user capture.
- Zone-based alerts (`geometry: null`) require an external shapefile/GeoJSON zone lookup (`UGC`, `WARNCELLID`, `EMMA_ID`, or `CLC`) to render maps accurately.
- Local firewalls or aggressive query strings may disrupt requests (`api.weather.gov` requires a descriptive `User-Agent` and `?status=actual&message_type=alert` failed in pre-checks while `/alerts/active` succeeded cleanly).
