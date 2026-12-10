# NWEM, WEA/SAME Crosswalk, Extended Bulletins, and IEM NWS API v1

Reference for Non-Weather Emergency Messages (NWEM), Wireless Emergency Alerts / Specific Area Message Encoding (`WEA`/`SAME`), additional hydrology/fire/climate/public bulletin families, and the complete IEM NWS API v1 + bulk AFOS retrieval suite. For VTEC/UGC/CAP grammar see [VTEC, UGC, CAP, and delivery](vtec-ugc-cap-and-delivery.md); for verified checksums see [verified NWS samples](verified-nws-samples.md).

## 1. Non-Weather Emergency Messages (NWEM) & `AQA`

NOAA NWS relays civil emergency alerts from authorized state/local/federal authorities under dedicated `/products/types` codes (`0` active live at Dec 9 check time unless noted):

| Code | Product Name | Notes & Verification |
| --- | --- | --- |
| `AQA` | Air Quality Alert | **Decoded live** (`AEAK79 PAFG`, `AQAAFG`, `1,125 B`, `526a4cae6e68851e...`, AK DEC relay via Fairbanks). |
| `CAE` | Child Abduction Emergency (AMBER) | Documented in `/products/types`; `0` active live (`HTTP 200` empty `@graph`). |
| `CEM` | Civil Emergency Message | Documented in `/products/types`; `0` active live. |
| `LAE` | Local Area Emergency | Documented in `/products/types`; `0` active live. |
| `EVI` | Evacuation Immediate | Documented in `/products/types`; `0` active live. |
| `CDW` | Civil Danger Warning | Documented in `/products/types`. |
| `FRW` | Fire Warning (civil/structural/wildfire relay) | Documented in `/products/types`; `0` active live (distinct from WFO `RFW` Red Flag Warning). |
| `HMW` | Hazardous Materials Warning | Documented in `/products/types`. |
| `EQW` | Earthquake Warning | Documented in `/products/types`. |
| `VOW` | Volcano Warning | Documented in `/products/types`. |
| `BLU` | Blue Alert | **Absent** from `/products/types` (`None`); `0` active live. |

## 2. WEA, NWR SAME, and CAP Routing Crosswalk

- **Documentation routes checked (`HTTP 200`):** [NWS Wireless Emergency Alerts (WEA)](https://www.weather.gov/wrn/wea) (`39,682 B`), [NWS VTEC Overview](https://www.weather.gov/vtec/) (`26,218 B`), and [NOAA Weather Radio (NWR)](https://www.weather.gov/nwr/) (`41,073 B`, linking to `/nwr/nwrsame` and `/nwr/sameenz`; note `/nwr/same` returns `HTTP 404`).
- **CAP 1.2 `<parameter>` & `<geocode>` routing:**
  - `BLOCKCHANNEL` values (`EAS`, `NWEM`, `CMAS`) indicate which dissemination channels carry or suppress the alert (`CMAS` = Wireless Emergency Alerts / WEA).
  - `EAS-ORG` carries the Emergency Alert System originator code (`WXR` for NWS, `CIV` for civil authorities).
  - `<geocode>` pairs NWS `UGC` (`FLC009`) with 6-digit NWR **SAME** FIPS codes (`012009` = `PSSCCC`).
  - WEA/CMAS dissemination depends on hazard significance and CAP/IBW damage threat parameters (`TOR`, `SVR` with `SEVERE THUNDERSTORM DAMAGE THREAT...DESTRUCTIVE`, `FFW` with `CONSIDERABLE` or `CATASTROPHIC`, `SQW`, `DSW`, `EWW`, `TSW`, and NWEMs like `CAE`/`EVI`/`LAE`).

## 3. Additional NWS Bulletin Families (`RVA`, `RVS`, `FFG`, `RR*`, `FWS`, `RFD`, `RWR`, `CLM`, `AFM`, `SFT`, `SCS`)

- **Hydrology & SHEF observations (`RVA`, `RVS`, `FFG`, `RR1`–`RR3`, `RRM`):**
  - `RVA` (River Summary) & `RVS` (River Statement): multi-county river/gauge narrative summaries (`RVATSA` `8,551 B`, `RVSWFO` `2,720 B`).
  - `FFG` (Flash Flood Guidance): RFC gridded/county **SHEF `.B`** table (`FFGSJU`, `2,253 B`, `.B ALR 20261209 Z DH12/DC202612091231 /DUE/PPHCF/PPTCF/PPQCF` giving 1-, 3-, and 6-h runoff thresholds).
  - `RR1` / `RR2` / `RR3` / `RRM`: automated **SHEF `.AR`** hydrologic/NOS gauge observation reports (`RR1GJT`, `RR3ACR` `721,389 B`, `RRMJAX` 6-min NAVD88 water levels).
- **Fire, Roundup, Monthly Climate, Tabular Forecasts & CPC:**
  - `FWS` (Spot Forecast for wildfire/hazmat incidents, `FWSOKX` `3,975 B`), `RFD` (Rangeland/Grassland Fire Danger, `RFDICT` `21,560 B`), `RWR` (Regional Weather Roundup hourly station table, `RWREKA` `2,942 B`), `CLM` (Monthly Climate Report, `CLMTUS` `4,534 B`), `AFM` (Area Forecast Matrices, `AFMDMX` `117,291 B`), `SFT` (Tabular State Forecast, `SFTLZK` `7,248 B`), `SCS` (Selected Cities Summary, `SCS04` `3,399 B`).
  - **CPC 6–10d / 30d discussions:** `PMD30D` verified in IEM AFOS (`202611302000-KWBC-FXUS07-PMD30D`), and CPC 6–10 day prognostic narrative verified at `https://www.cpc.ncep.noaa.gov/products/predictions/610day/fxus06.html` (`HTTP 200`, `27,105 B`). `/products/types` also indexes `HMD`, `QPF`, `QPS`, and `TCE`.

## 4. Verified IEM NWS API v1 & Bulk AFOS Endpoints

| Endpoint & Required Params | Verified Response & Schema Highlights |
| --- | --- |
| `/api/1/nws/centers_for_point.json?lon=-97.4395&lat=35.2226` | `HTTP 200` (`308 B`, `ce520ec4bd4c8d10...`) -> returns `wfo`, `rfc`, and `cwsu` for any U.S. coordinate. |
| `/api/1/nws/lsrs_by_point.json?lon=...&lat=...&begints=...&endts=...` | `HTTP 200` (`22,679 B`, `33e883884c49ea7f...`, `55` LSRs near Norman OK on May 6–7, 2024). Optional `radius_degrees`/`radius_miles`. |
| `/api/1/nws/outlook_by_point.json?lon=-96.178&lat=36.557&valid=2024-05-07T02:00Z` | `HTTP 200` (`2,283 B`, `97fc8cead8bda62a...`, `10` outlook rows across Day 1–3 convective/fire tiers). |
| `/api/1/nws/sbw_by_line.json?start_lat=...&start_lon=...&end_lat=...&end_lon=...&begints=...&endts=...` | `HTTP 200` (`4,462 B`, `0b5678cde46cea82...`, `6` intersecting SBWs incl. `tornadotag='RADAR INDICATED'`). Must use snake_case `start_lat`/`start_lon` (`422` otherwise). |
| `/api/1/nws/spc_outlook.geojson?day=1&valid=2024-05-07T00:00Z&cycle=20` | `HTTP 200` (`16,124 B`, `9862ac0daae9901c...`, `13` polygons). **`cycle` is required** (`422` if omitted). |
| `/api/1/nws/ugcs.geojson?state=OK&just_active=true` | `HTTP 200` (`262,856 B`, `3c6f53810020f207...`, `159` active OK county/zone geometries). |
| `/api/1/nws/wpc_national_hilo.json?sdate=2026-12-08&edate=2026-12-08` | `HTTP 200` (`4,081,015 B`, `7bd16675026a6bc1...`, `17,516` national max/min temp rows). |
| `/api/1/vtec/county_zone.json?wfo=TSA&year=2024` | `HTTP 200` (`153,100 B`, `0de49f7a25aa8b2e...`, `552` county/zone VTEC event records). |
| `/api/1/vtec/events_status.json?valid=2024-05-07T02:39Z&wfo=TSA` | `HTTP 200` (`6,933 B`, `e03ee55422b76797...`, `10` snapshot rows). Filters by `valid` timestamp (not `year`). |
| `/cgi-bin/afos/retrieve.py?pil=AFDOUN&sdate=2024-05-06T00:00Z&edate=2024-05-07T12:00Z&fmt=text` | `HTTP 200` (`text/plain`, `4,170 B`, `019b0f3293b1ed46...`) — single-request multi-bulletin text dump across date windows. |

## 5. NOAA Event-Driven `WWA` MapServer, GHWO, & Marine/Fire Additions

- **NWS Event-Driven ArcGIS `WWA/watch_warn_adv/MapServer`:** Metadata (`4,782 B`, `a063da7f29372c5f...`) defines Layer `0` (`CurrentWarnings`) and Layer `1` (`WatchesWarnings`). Querying Layer `1` returned active polygons (`3,165 B`, `5e486edb44159adf...`, attributes `prod_type`, `msg_type`, `phenom`, `sig`, `wfo`, `cap_id`, `url`) while Layer `0` returned `0` features. `vector/rest/services/?f=json` exposes folders `['aviation', 'fire_weather', 'hazards', 'obs', 'outlooks', 'precip', 'Utilities']`.
- **GHWO/eHWO & Marine/Fire (`GLF`, `NSH`, `MIM`, `FWM`):** `weather.gov/erh/ghwo` (`HTTP 200`, `41,398 B`) serves Experimental Graphical Hazardous Weather Outlook while `weather.gov/oun/ghwo` returned `HTTP 404`. Live `/products/types` decoded `GLF` (`FZUS61 KBUF GLFSL`, `1,451 B`, `555c51c622a74ab9...`) and `NSH` (`FZUS53 KAPX NSHAPX`, `8,081 B`, `b57e79470d6a3209...`), while `MIM` & `FWM` had `0` active live (`206` IEM `FWM` rows on `2024-05-06`), and `tgftp.nws.noaa.gov/data/forecasts/marine/` returned `7` directories (`coastal/`, `great_lakes/`, `high_seas/`, `near_shore/`, `offshore/`, `surf_zone/`, `weather_stmt/`).
