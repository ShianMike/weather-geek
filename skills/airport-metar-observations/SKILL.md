---
name: airport-metar-observations
description: Retrieve and verify METAR or SPECI reports by ICAO code and UTC time, and decode their RMK remarks section (automation type, sea-level pressure, exact tenths temperatures, precipitation totals, peak wind, wind shift, RVR, lightning). Use for airport winds, visibility, ceilings, pressure, or decoding the original report.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Airport METAR observations

## When to Use

Use this skill for an airport conditions lookup or to decode a specific METAR or SPECI report. For terminal forecasts (`TAF`), SIGMETs, G-AIRMETs, PIREPs, or volcanic ash advisories, use [aviation weather hazards](../aviation-weather-hazards/SKILL.md).

## Retrieve the report

1. Resolve the airport to its ICAO station identifier. Check the station name and location if the airport is ambiguous or uses a different identifier in a historical archive.
2. Use a documented METAR route. For recent reports, query NOAA Aviation Weather Center with the ICAO ID and bounded lookback. Confirm the service's available history and use a historical archive when the request is older. Keep the raw report and its structured observation time. [Aviation Weather Center Data API](https://aviationweather.gov/data/api/) For older reports, the Iowa Environmental Mesonet ASOS service and NCEI ISD Global Hourly archive return raw reports with the remarks intact; exact checked endpoints are in [METAR RMK decoding](references/metar-rmk-decoding.md).
3. Choose the report by actual observation time. When several reports exist, preserve METAR versus SPECI and any correction markers. Treat an empty successful response as an absence of reports in that query. An HTTP error is a retrieval failure.

## Decode and verify

- Verify a structured value against the raw report when interpreting it. Respect national and provider conventions for wind, visibility, and altimeter. Keep the original wind variation, visibility qualifier, ceiling layers, and pressure setting type when they matter. Distinguish a calm wind from variable direction and missing reports.
- Use the source timestamp to resolve the month and year of the encoded day and UTC time. When interpreting copies with only the raw report, obtain the surrounding date before selecting a solution across a month boundary.
- Report the observation time, station, report type, source, and raw report. Include interpreted fields with their units and any unknown values. If an expected airport has no report, identify the searched window and provider.
- Decode the `RMK` section when the report carries one: automation type (`AO1`/`AO2`), sea-level pressure (`SLPxxx` with the exact `500` -> `950.0` and `499` -> `1049.9` rollover), exact tenths temperature and dewpoint (`T` group), 1-/3-6-/24-hour precipitation (`P`/`6`/`7` groups, where `0000` covers zero and trace and `////` marks missing), peak wind (`PK WND`), wind shift (`WSHFT ... FROPA`), `PRESFR`/`PRESRR`, runway visual range, and lightning, tornado, or funnel cloud remarks. The group reference and a dependency-free parser are in [METAR RMK decoding](references/metar-rmk-decoding.md).

## Example

Find the latest observed ceiling and visibility at Manila airport. Resolve the ICAO ID, fetch a dated report, and verify both elements against the original code groups. [METAR access and checks](references/metar-access.md) To decode the report's `RMK` section (sea-level pressure, precipitation totals, peak wind, lightning), follow [METAR RMK decoding](references/metar-rmk-decoding.md).

## Limitations

Recent API coverage has a limited lookback and historical availability varies by station. A raw report without surrounding date context can leave the month or year ambiguous.
