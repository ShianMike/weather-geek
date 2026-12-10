---
name: severe-storm-reports
description: Retrieve and verify severe weather storm reports across SPC daily CSVs, NWS Local Storm Reports (LSR), IEM GeoJSON feeds, NOAA NCEI Storm Events Database archives, and international equivalents (ESWD, NTP, BoM). Use when separating preliminary spotter reports, filtered duplicates, and finalized climatological event records.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Severe storm reports

## Overview

Severe storm report products exist at three distinct verification stages: rapid preliminary Local Storm Reports (LSRs) issued by forecast offices, filtered daily storm report summaries that remove obvious duplicates within a convective day, and quality-controlled national storm event databases published weeks or months later. Mixing preliminary operational logs with finalized climatologies produces duplicate counts, unverified magnitudes, and shifted day boundaries. [SPC Storm Reports](https://www.spc.noaa.gov/climo/reports/) · [NCEI Storm Events Database](https://www.ncei.noaa.gov/stormevents/)

## When to Use

Use this skill to locate, retrieve, and compare observed tornado, hail, damaging wind, heavy rain, or severe convective event reports for a place and date. For detailed damage paths and EF/IF/JEF survey ratings, pair with [tornado tracks and surveys](../tornado-tracks-and-surveys/SKILL.md). For trained spotter, crowdsourced mPING, or research field intercepts, see [storm spotter and field observations](../storm-spotter-and-field-observations/SKILL.md).

## Prerequisites

Resolve the target region, UTC date or convective day window, hazard category (tornado, hail, wind, or all severe events), and whether the question requires real-time situational awareness or a finalized climatological count. Keep each report's source agency, report status (`preliminary`, `filtered`, or `finalized`), time zone convention, and magnitude units distinct.

## Instructions

1. **Select the verification tier that matches the request:**
   - **Real-time / operational U.S. reports:** Use [NWS API LSR text bulletins](https://api.weather.gov/products/types/LSR), [SPC daily storm reports](https://www.spc.noaa.gov/climo/reports/) (`today_*.csv`, `yesterday_*.csv`, or dated `YYMMDD_rpts_filtered.csv`), or [IEM LSR GeoJSON](https://mesonet.agron.iastate.edu/geojson/lsr.php?hours=24) for point geometries and `SOURCE` attribution.
   - **Finalized U.S. severe weather archives:** Use [NOAA NCEI Storm Events bulk CSV archives](https://www.ncei.noaa.gov/pub/data/swdi/stormevents/csvfiles/) (`StormEvents_details-ftp_v1.0_dYYYY_*.csv.gz`, plus `fatalities` and `locations`) or [NCEI SWDI](https://www.ncei.noaa.gov/products/severe-weather-data-inventory). Note that Storm Events publication lags real time by roughly 2–4 months while WFOs review and finalize entries.
   - **International severe storm databases:** Check [ESSL European Severe Weather Database (ESWD)](https://www.eswd.eu/) across Europe (note QC levels `QC0` through `QC2`), [Western University Northern Tornadoes Project](https://www.uwo.ca/ntp/) in Canada, and [Bureau of Meteorology Severe Storms Archive](https://www.bom.gov.au/australia/stormarchive/) in Australia (subject to automated WAF HTTP 403 restrictions).
2. **Apply the source's exact day and time-zone rules:**
   - **SPC daily CSVs** span the **1200 UTC to 1200 UTC convective day** (`Time` is `HHMM` UTC; reports from `0000`–`1159` belong to the next calendar UTC day).
   - **NWS LSRs and IEM GeoJSON** preserve UTC `issuanceTime` or `valid` timestamps (`ISO 8601`).
   - **NCEI Storm Events CSVs** store `BEGIN_DATE_TIME` and `END_DATE_TIME` in the local time zone declared in `CZ_TIMEZONE` (such as `CST-6` or `PST-8`) rather than UTC; convert explicitly using `CZ_TIMEZONE` before aligning with radar or satellite times.
3. **Parse multi-section CSVs and preserve magnitude qualifiers:**
   - Combined SPC report CSVs (`YYMMDD_rpts_filtered.csv`) concatenate three distinct CSV tables inside one file with repeating header lines: `Time,F_Scale,...` (tornadoes), `Time,Speed,...` (wind in knots/MPH or `UNK`), and `Time,Size,...` (hail in hundredths of an inch, e.g., `175` = `1.75 in`). Split on header lines rather than assuming a single schema.
   - Distinguish measured (`M`) vs estimated (`E`) wind speeds in NWS LSRs and retain `UNK` / empty magnitude fields instead of coercing them to zero.
4. **Report provenance and gaps:** State the exact producer, product or URL, verification status (`preliminary`, `filtered`, or `finalized`), UTC conversion rule, record counts, and whether zero reports reflect calm weather or lack of spotters/reporting coverage.

## Example

Retrieve and compare filtered SPC storm reports for the May 21, 2024 outbreak (`240521_rpts_filtered.csv`), recent 24-hour IEM LSR GeoJSON reports, and finalized 2024 records in `StormEvents_details-ftp_v1.0_d2024_c20261119.csv.gz`. See [report sources and verified samples](references/report-sources.md) for exact section schemas, byte sizes, SHA-256 digests, and decoded records, and [storm report recipes](references/storm-report-recipes.md) for standalone Python SPC CSV splitting, `CZ_TIMEZONE` conversion, and cross-tier deduplication helpers.

## Limitations

Preliminary LSRs and SPC daily reports suffer from population-density bias, daytime/nighttime reporting gaps, duplicate entries from adjacent spotters, and uncalibrated wind or hail estimates; absence of a report never proves absence of severe weather. NCEI Storm Events CSVs lag operational events by months and encode local `CZ_TIMEZONE` timestamps rather than UTC. Automated clients may encounter HTTP 403 WAF blocks on BoM's Severe Storms Archive.
