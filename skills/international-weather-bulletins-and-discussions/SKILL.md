---
name: international-weather-bulletins-and-discussions
description: Retrieve and decode official non-U.S. national meteorological text bulletins, synoptic forecast discussions, weather tips, and warning feeds across Canada (ECCC citypageweather OGC API & MSC Datamart FXCN/FPCN/WWCN), Japan (JMA overview_forecast & warning JSON), Germany (DWD text_forecasts cp1252 bulletins), Hong Kong (HKO warnsum/warningInfo/swt/flw/fnd), New Zealand (MetService CAP RSS/XML), UK Met Office (WarningsRSS), and Philippines (PAGASA HTML forecast/advisories). Use when looking up international synoptic narratives, bilingual city forecasts, regional warning text, or character-encoding rules outside NOAA NWS.
metadata:
  source: self
  source_type: self
  risk: safe
---

# International Weather Bulletins and Synoptic Discussions

Retrieve and decode official national meteorological service (NMS) forecast narratives, technical synoptic discussions, weather advisories, and warning feeds across Canada, Japan, Germany, Hong Kong, New Zealand, the United Kingdom, and the Philippines.

## Overview

Outside the United States, national meteorological services distribute text forecasts, synoptic discussions, and warning summaries across heterogeneous formats and encodings rather than a single AFOS/VTEC convention: OGC API Features GeoJSON (`ECCC`), plain WMO alphanumeric streams (`dd.weather.gc.ca`), UTF-8 prefecture JSON (`JMA`), **`cp1252`** Windows-Latin-1 WMO text bulletins (`DWD`), multilingual JSON API endpoints (`HKO`), CAP 1.2 RSS/XML (`MetService`), Atom/RSS (`UK Met Office`), and public HTML pages (`PAGASA`). Always verify HTTP status, `Content-Type`, character encoding, and empty-warning responses (`{}`, `[]`, or 0-item RSS channels) before parsing.

## When to Use

- Fetch Canadian bilingual forecasts or raw WMO text bulletins (`FXCN*` upper-wind/forecast tables, `FPCN*` public/marine forecasts, `WWCN*` color-coded warnings) from **ECCC**.
- Retrieve **Japan JMA** Japanese UTF-8 synoptic forecast discussions (`overview_forecast/<AREA>.json`) and municipal warning/advisory JSONs (`warning/<AREA>.json`).
- Parse **Germany DWD** synoptic short-range discussions (`SXDL31_DWAV_LATEST`) and thematic weather reports (`FPDL13_*`) with proper `cp1252` decoding.
- Query **Hong Kong Observatory (HKO)** multilingual local forecasts (`flw`), 9-day outlooks (`fnd`), special weather tips (`swt`), and active warning summaries (`warnsum`/`warningInfo`).
- Pull **New Zealand MetService** CAP 1.2 RSS/XML alerts, **UK Met Office** RSS warning channels, or **Philippines PAGASA** synopsis/advisory HTML pages.

For NOAA NWS warnings, watches, and AFD/PMD/SWOMCD/FFGMPD bulletins, see [NWS text products and discussions](../nws-text-products-and-discussions/SKILL.md); for international CAP 1.2 alert aggregation (`MeteoAlarm`, `DWD CAP`, `ECCC CAP-CP`, `WMO SWIC`), see [weather alerts and warnings](../weather-alerts-and-warnings/SKILL.md); and for European ESTOFEX convective outlooks, see [weather outlooks](../weather-outlooks/SKILL.md).

## Prerequisites

- HTTP client (`requests`) plus `json`, `xml.etree.ElementTree`, and explicit character decoding (`utf-8` vs `cp1252`).
- Target country area/office/region identifier (e.g., `130000` Tokyo on JMA, `CWAO`/`CWHF`/`CWNT` on ECCC, `lang=en`/`tc`/`sc` on HKO).
- Review provider endpoints, encoding rules, and retired/404 paths in [global bulletin routes](references/global-bulletin-routes.md), and standalone Python parsers/encoding guards in [international bulletin Python recipes](references/international-bulletin-recipes.md).

## Instructions

1. **Select the producer route and handle empty active-warning containers cleanly.**
   - **Canada (ECCC):** Use `https://api.weather.gc.ca/collections/citypageweather-realtime/items?limit=...&f=json` for bilingual (`en`/`fr`) forecasts + embedded `warnings`, or traverse `https://dd.weather.gc.ca/today/bulletins/alphanumeric/<YYYYMMDD>/<TT>/<CCCC>/<HH>/` dynamically (`FX/`, `FP/`, `WW/`) for raw WMO bulletins (`FXCN06`, `FPCN10`, `WWCN11`).
   - **Japan (JMA):** Query `https://www.jma.go.jp/bosai/forecast/data/overview_forecast/<AREA>.json` (`130000` Tokyo) and `/bosai/warning/data/warning/<AREA>.json`. Note `/bosai/information/data/list.json` and `/bosai/forecast/data/overview_week/130000.json` returned `HTTP 404` on Dec 9, 2026.
   - **Germany (DWD):** List `https://opendata.dwd.de/weather/text_forecasts/txt/` (note parent `text_forecasts/` also hosts `html/`, `json/`, `tables/`) and fetch `SXDL31_DWAV_LATEST` (*Synoptische Übersicht Kurzfrist*) or `FPDL13_*` (*Wetter aktuell*).
   - **Hong Kong (HKO):** Query `https://data.weather.gov.hk/weatherAPI/opendata/weather.php?dataType={warnsum,warningInfo,swt,flw,fnd}&lang=en`. When no warnings/tips are active, `warnsum` and `warningInfo` return `{}` (`2 B`) and `swt` returns `{"swt": []}` (`10 B`).
   - **New Zealand, UK & Philippines:** Parse RSS `<item><link>` CAP XML URLs from `https://alerts.metservice.com/cap/rss`, check `https://www.metoffice.gov.uk/public/data/PWSCache/WarningsRSS/Region/UK` (`0` `<item>` entries when quiet), and fetch `https://www.pagasa.dost.gov.ph/weather` / `/weather/weather-advisory`.
2. **Enforce exact encoding and timezone preservation.**
   - Decode DWD `text_forecasts/txt/` bytes as **`cp1252`** (strict `utf-8` raises `UnicodeDecodeError` on German umlauts like `Übersicht` and `Niederschlägen`), JMA JSON as `utf-8` (retaining `+09:00` JST timestamps), and HKO JSON (`updateTime` with `+08:00` HKT).
3. **Preserve original language labels and warning severity tiers.**
   - Retain native terminology alongside English translations when present (`YELLOW WARNING - SNOWFALL` on ECCC `WWCN11`; Japanese warning codes inside JMA `areaTypes`; `severity='Minor'` CAP fields on MetService).

## Example

Verified (December 9, 2026; exact sizes, SHA-256 checksums, and replay in [verified international samples](references/verified-international-samples.md), and Python parsers in [international bulletin Python recipes](references/international-bulletin-recipes.md)):

1. **Canada ECCC:** `citypageweather-realtime` (`101,702 B`, `bc-27` Vernon, `13` forecast periods), `FXCN06_CWAO_091520___40908` (`1,007 B`, winds/temps aloft), `FPCN10_CWHF_090930___27638` (`1,931 B`, Halifax Harbour marine), and `WWCN11_CWNT_091040___00984` (`1,022 B`, `YELLOW WARNING - SNOWFALL`).
2. **Japan JMA & Germany DWD:** JMA Tokyo `overview_forecast/130000.json` (`715 B`, `気象庁`, `2026-12-09T16:39:00+09:00`) & `warning/130000.json` (`14,069 B`); DWD `SXDL31_DWAV_LATEST` (`15,594 B`, `cp1252`, *SYNOPTISCHE ÜBERSICHT KURZFRIST*) & `FPDL13_DWMZ_070600` (`7,317 B`, `cp1252`).
3. **HKO, MetService, UKMO & PAGASA:** HKO `flw` (`1,585 B`) & `fnd` (`4,863 B`, 9-day + sea/soil temp), quiet `warnsum`/`warningInfo`/`swt`; MetService RSS (`14` items) -> CAP XML (`5,538 B`, `event='wind'`, `Christchurch and Banks Peninsula`); UKMO RSS (`582 B`, `0` items); PAGASA `/weather` (`147,312 B`, `Synopsis Easterlies affecting the country.`).

## Limitations

- Most national feeds provide short rolling live windows (no built-in multi-year archive comparable to IEM AFOS); ECCC `dd.weather.gc.ca/today/` retained rolling multi-month folders (`20260520/`–`20261209/`) during check, while JMA/HKO/MetService/UKMO serve current state only.
- DWD `text_forecasts/txt/` files omit BOM and require `cp1252` fallback; JMA `/bosai/information/data/list.json` and `/bosai/forecast/data/overview_week/130000.json` returned `HTTP 404` on December 9, 2026.
- PAGASA pages return full HTML (`131–147 KB`) rather than a structured text-bulletin JSON feed, and regional/WAF availability varies by host IP.
