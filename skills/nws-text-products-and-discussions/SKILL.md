---
name: nws-text-products-and-discussions
description: Retrieve, parse, and trace NOAA National Weather Service (NWS) text bulletins across warnings, watches, forecast and mesoscale discussions, tabular/SHEF forecasts, hydrology, climate reports, NWEMs, and operational messages via api.weather.gov (JSON-LD/CAP 1.2 XML/Atom), NOAA TGFTP/NWWS-OI/EMWIN, SWPC, and Iowa Environmental Mesonet (IEM) AFOS/VTEC/API v1/GIS archives. Use when looking up WFO AFD/HWO/WSW/NPW/RFW/CFW/MWW/SQW/DSW/EWW/SMW/MWS/ZFP/PFM/AFM/SFT/FWF/FWS/RFD/CWF/CLI/CLM/CF6/RER/RWR/SPS/PNS/FTM/ADA/ADM, NWEMs (AQA/CAE/CEM/LAE/EVI/CDW/FRW/HMW/EQW/VOW), SPC SWODY/SWOMCD/SAW/SEL/WWP/WOU/WCN/FWDDY, WPC PMD/FFGMPD, NHC TCP/TCM/TCD/TCU/TWD/TWO/HLS, RFC RVF/FFG/RR1-3 SHEF, aviation CWA/MIS/SIGC, tsunami TSU/TIB, WEA/SAME routing, or P-VTEC/H-VTEC Hazard Simplification lifecycles.
metadata:
  source: self
  source_type: self
  risk: safe
---

# NWS Text Products, Discussions, Watches, Warnings, and Messages

Retrieve and decode official NOAA National Weather Service (NWS) text bulletins across local Weather Forecast Offices (WFOs), River Forecast Centers (RFCs), Center Weather Service Units (CWSUs), Tsunami Warning Centers (NTWC/PTWC), SWPC, and national centers (SPC, WPC, NHC, CPC), parse structured VTEC/UGC/CAP/SHEF/polygon blocks, and bridge short-retention live feeds to historical archives.

## Overview

NOAA NWS distributes operational warnings, watches, advisories, forecast/mesoscale discussions, tropical advisories, river/climate/public tables, and status messages using **WMO headers** (`TTAAii CCCC YYGGgg`) paired with **AWIPS / AFOS PILs** (`NNNXXX`, e.g., `AFDOUN`, `TORTSA`, `SWOMCD`, `FFGMPD`, `SEL9`, `TSUWCA`). Live feeds expose REST JSON-LD, GeoJSON, Atom, and **CAP 1.2 XML** via `https://api.weather.gov` (`338` documented product codes across `1,605` locations), raw WMO streams via **NOAA TGFTP** (`217` `TT` prefixes under `/data/raw/`), and push feeds via **NWWS-OI (XMPP)** and **EMWIN**. Multi-year historical lookup of raw bulletins, Storm-Based Warning (SBW) polygons, VTEC lifecycles, and watch/discussion geometries uses the **Iowa Environmental Mesonet (IEM)** AFOS, VTEC, OpenAPI v1 GeoJSON, and CGI Shapefile archives.

## When to Use

- **Warnings & Advisories:** Fetch or trace convective/short-fuse SBWs (`TOR`, `SVR`, `FFW`, `EWW`, `SQW`, `DSW`, `SMW`), flood (`FLW`, `FLS`), winter/non-precip/fire/coastal/marine (`WSW`, `NPW`, `RFW`, `CFW`, `MWW`, `MWS`), IBW tags, CAP 1.2 XML `<parameter>` blocks, and **2024–2025 Hazard Simplification** VTEC transitions (`WC.W`/`WC.Y` -> `EC.W`/`CW.Y`, `EH.W` -> `XH.W`).
- **Watches & Outlooks:** Trace the full SPC watch chain (`SAW0`–`9`, `SEL0`–`9`, `WWP0`–`9`, `WOU0`–`9`, `WCN`) and `FFA`, plus narrative outlooks (`SWODY1`–`3`, `FWDDY1`–`8`).
- **Forecast & Mesoscale Discussions:** Retrieve WFO `AFD`/`HWO`, WPC/CPC `PMD` sub-products (`PMDSPD`, `PMDEPD`, `PMDEP3`–`7`, `PMDSA`, `PMDCA`, `PMDTHR`, `PMD90D`), WPC Mesoscale Precipitation Discussions (**`FFGMPD`**), SPC Mesoscale Discussions (**`SWOMCD`**), and NHC tropical suite (`TCP`, `TCM`, `TCD`, `TCU`, `TWD`, `TWO`, `HLS`).
- **Tabular, Hydrology, Climate, Aviation, NWEM & Operational Messages:** Parse WFO `FWF`/`FWS`/`RFD`, `CWF`/`OFF`, `ZFP`/`PFM`/`AFM`/`SFT`/`SCS`/`RWR`/`NOW`, RFC **SHEF** `.ER`/`.B`/`.AR` timeseries (`RVF`, `RVA`, `RVS`, `FFG`, `RR1`–`RR3`, `RRM`, `ESF`), `CLI`/`CLM`/`CF6`/`RER`, aviation `CWA`/`MIS`/`SIGC`, NWEM/air-quality relays (`AQA`, `CAE`, `CEM`, `LAE`, `EVI`, `CDW`, `FRW`, `HMW`, `EQW`, `VOW`), WEA/SAME crosswalks, polygon `SPS`, `PNS` storm surveys, `FTM`, `LSR`, `ADA`/`ADM`, tsunami `TSU`/`TIB`, and SWPC space-weather discussions/alerts.

Related workflows: [NWS point forecasts and NDFD API](../nws-point-forecasts-and-ndfd-api/SKILL.md) (`/points`, `forecastGridData`, `/zones` GeoJSON polygons, `NBH`/`NBS`/`NBE`/`MAV`/`MEX`, and `bufkit`), [international weather bulletins and discussions](../international-weather-bulletins-and-discussions/SKILL.md) (`ECCC`/`JMA`/`DWD`/`HKO`/`MetService`/`UKMO`/`PAGASA`), [climate normals and drought indices](../climate-normals-and-drought-indices/SKILL.md) (`ACIS` / `NOWData` / `ThreadEx`), [weather alerts and warnings](../weather-alerts-and-warnings/SKILL.md) (international CAP 1.2), [weather outlooks](../weather-outlooks/SKILL.md) (graphical SPC/WPC GIS polygons), [severe storm reports](../severe-storm-reports/SKILL.md) (LSR/SPC CSV/Storm Events), [tropical cyclone tracks](../tropical-cyclone-tracks/SKILL.md), [river gauges and flood forecasts](../river-gauges-and-flood-forecasts/SKILL.md), [aviation weather hazards](../aviation-weather-hazards/SKILL.md), [tsunami and volcanic hazards](../tsunami-and-volcanic-hazards/SKILL.md), and [space weather and aurora](../space-weather-and-aurora/SKILL.md).

## Prerequisites

- HTTP client (`requests`) sending a descriptive **`User-Agent`** header (required by `api.weather.gov`).
- Issuing office 4-letter ICAO (`KOUN`, `KTSA`, `KWNS`, `KWNH`, `KWBC`, `KNHC`, `PAAQ`) and/or 3-letter AFOS/WFO ID (`OUN`, `TSA`, `FGF`, `PSR` — note IEM `json/vtec_event.py` requires 3-letter `TSA`).
- Consult the full taxonomy in [NWS product catalog](references/nws-product-catalog.md), exact parser/API rules in [VTEC, UGC, CAP, and delivery](references/vtec-ugc-cap-and-delivery.md), NWEM/WEA/IEM API v1 details in [NWEM, WEA, and IEM API](references/nwem-wea-and-iem-api.md), and standalone Python parsers/validators in [NWS text & IEM parsing recipes](references/nws-text-recipes.md).

## Instructions

1. **Resolve live vs. historical route and check `Content-Type` before parsing.**
   - **Live/recent (~days to ~2 weeks):** Check `/products/types/{code}` (or `/locations/{WFO3}`) on `api.weather.gov`, live Event-Driven ArcGIS `https://mapservices.weather.noaa.gov/eventdriven/rest/services/WWA/watch_warn_adv/MapServer/1/query` (`WatchesWarnings` layer; Layer `0` `CurrentWarnings` had `0` rows on check), raw `https://tgftp.nws.noaa.gov/data/raw/{tt}/` & `/data/forecasts/{discussion,marine}/` (`coastal/`, `great_lakes/`, `high_seas/`, `near_shore/`, `offshore/`, `surf_zone/`, `weather_stmt/`), ERH/WFO GHWO (`weather.gov/erh/ghwo` active vs `oun/ghwo` `404`), or `services.swpc.noaa.gov`. Remember **`MCD` and `MPD` are NOT standalone `/products/types` codes** (`SWOMCD` groups under `SWO` live; WPC MPDs live at `metwatch_mpd.php` and under **`FFGMPD`** in IEM AFOS). Sub-products like `PMDSPD`/`PMDEPD`/`PMDEP3`–`7`/`PMDTHR` group under `/products/types/PMD` (distinguish via `wmoCollectiveId`).
   - **Historical raw text (> ~7 days):** Query `https://mesonet.agron.iastate.edu/api/1/nws/afos/list.json?pil={PIL}&date={YYYY-MM-DD}` -> `https://mesonet.agron.iastate.edu/api/1/nwstext/{product_id}`, or use bulk `/cgi-bin/afos/retrieve.py?pil=...&sdate=...&edate=...&fmt=text`. Rotate `0`–`9` (`SAW0`–`9`, `SEL0`–`9`, `WWP0`–`9`, `WOU0`–`9`) modulo watch number.
   - **Historical GIS GeoJSON & Shapefiles:** Use **IEM API v1 GeoJSON/JSON** (`/api/1/nws/spc_mcd.geojson?valid=...`, `/api/1/nws/wpc_mpd.geojson?valid=...`, `/api/1/spc_watch_outline.geojson?valid=...`, `/api/1/nws/spc_outlook.geojson?day=1&valid=...&cycle=...`, `/api/1/vtec/sbw_interval.geojson?begints=...&endts=...&wfo=...`, `/api/1/nws/emergencies.geojson`, `/api/1/nws/{centers_for_point,lsrs_by_point,outlook_by_point,sbw_by_line,wpc_national_hilo}.json`, `/geojson/sbw.geojson?sts=...&ets=...`, `/geojson/sps.geojson`) or **CGI Shapefile ZIPs** (`/cgi-bin/request/gis/{spc_mcd,wpc_mpd,spc_watch,watchwarn,sps,cwas}.py`). Never treat an `HTTP 200` response as valid GIS without inspecting `Content-Type` (`application/vnd.geo+json` / `application/json` vs `text/html`).
2. **Decode CAP 1.2 XML, UGC ranges, P-VTEC/H-VTEC, and Hazard Simplification.**
   - Request `Accept: application/cap+xml` on `https://api.weather.gov/alerts/{id}` (or poll `/alerts/active.atom`) to capture CAP `<parameter>` metadata (`AWIPSidentifier`, `WMOidentifier`, `VTEC`, `BLOCKCHANNEL`, `EAS-ORG`, `expiredReferences`, IBW/WEA tags) and `<geocode>` (`SAME`/`UGC`). Expand `>` UGC zone ranges (`LMZ344>346`) and resolve `geometry: null` alerts via `https://api.weather.gov/zones/{type}/{ugc}` (see [NWS point forecasts and NDFD API](../nws-point-forecasts-and-ndfd-api/SKILL.md)) or [AWIPS Shapefiles](https://www.weather.gov/gis/AWIPSShapefiles).
   - Parse P-VTEC (`000000T0000Z` start sentinel on `CON`/`EXT` -> fetch initial `NEW` or `json/vtec_event.py?wfo=TSA...`; `000000T0000Z` end -> UFN) and H-VTEC (`COCF1.3.ER` real gauge vs `00000.0.ER` areal placeholder). Normalize **Hazard Simplification** codes across 2024–2025 (`WC.W`/`WC.Y` -> `EC.W`/`CW.Y`; `EH.W` -> `XH.W`).
3. **Parse `LAT...LON` variants, IBW tags, SHEF, and tabular blocks.**
   - Distinguish **space-delimited WFO pairs** (`TOR`/`SVR`/`FFW`/`SQW`/`DSW`/`EWW`/`SMW`/`SPS`, handling 5-digit W longitudes $\ge 100^\circ\text{W}$ like `11336`) from **8/9-digit concatenated tokens** (`SWOMCD`, **`FFGMPD`** where `LAT...LON` may end at EOF without `$$`, and `SAW0`–`9`).
   - Extract IBW lines (`TORNADO...OBSERVED`, `CATASTROPHIC`, `CONSIDERABLE`, `MAX HAIL SIZE`, `MAX WIND GUST`, `WATERSPOUT`), `* WHAT/* WHERE/* WHEN/* IMPACTS`, **SHEF** `.ER`/`.B`/`.AR` hydrologic series (`RVF`, `FFG`, `RR1`–`RR3`, `RRM`), `CLI`/`CLM`/`CF6` `T` trace vs `0.00` vs `MM`, `PFM`/`AFM`/`SFT` tabular columns, `FWF`/`FWS`/`RFD` fire indices, and `TCM` `64/50/34 KT` wind radii.
   - Always check tsunami `TSU`/`TIB` banners for `TEST` strings before treating communications tests as active events.

## Example

Verified (December 9, 2026; full hashes and replay in [verified NWS samples](references/verified-nws-samples.md) and Python helpers in [NWS text & IEM parsing recipes](references/nws-text-recipes.md)):

1. **Live NWS API, CAP XML, SHEF & Tabular/NWEM Bulletins:**
   - `/products/types` (`338`) & `/products/locations` (`1,605`); `KOUN AFD` (`4,325 B`, `7` `.SECTION...` blocks); `KMLB FLS` point-gauge H-VTEC `/COCF1.3.ER.../`; `SQW` (`KMSO`, 5-digit `11336`), `SMW` (`KPQR MA.W.0003`, `40 KTS`), `MWW` (`LMZ344>346`); `PMD` mapping `FXUS01`=`PMDSPD`..`FXUS21`=`PMDTHR`; `RVFMCT` (`264` `.ER`/`.E1`–`.E7` SHEF rows), `RVA`, `RVS`, `FFG` (`.B` SHEF), `RR1`/`RR3`/`RRM` (`.AR` SHEF); `CLI` (`T` trace), `CLM`, `AFM`, `SFT`, `SCS`, `RWR`, `FWS`, `RFD`, `AQA` (`AQAAFG`); `PFMPDT` 3-hourly matrix; `alerts/active` (`483` GeoJSON / `483` Atom entries) + `Accept: application/cap+xml` (`13,764 B`).
2. **Historical IEM Lifecycles (`2024–2025`):**
   - **Barnsdall EF4 (`2024-05-07`):** `TORTSA` -> `SVSTSA` (`CATASTROPHIC`, `OBSERVED`) + `vtec_event.py?wfo=TSA...etn=47` (`svs_count=3`) + `sbw_interval.geojson` (`15` polygons) + `SPSTSA` polygon + Watch #189 quartet (`SAW9` -> `SEL9` -> `WWP9` `90% EF2-EF5` -> `WOU9` -> `WCNTSA`) + `SWODY1` (`HIGH RISK`) + `SIGC` + `CWAZMA`.
   - **Helene (`2024-09-27`), Milton (`2024-10-09/10`), & Cape Mendocino (`2024-12-05`):** `FFWGSP` Flash Flood Emergency + `FFGMPD` (`8-digit` `LAT...LON` to EOF) + `wpc_mpd.geojson?valid=...`; Milton `TCPAT4`/`TCMAT4` (`140 KT` & radii)/`TCUAT4`/`TCDAT4`/`TWOAT`/`HLSTBW`/`EWWTBW`; `TSUWCA` (`/O.NEW.PAAQ.TS.W.0022.../`).
   - **Hazard Simplification (`vtec_events.py`):** `FGF` `2024` (`WC.W`: 1, `WC.Y`: 8, `EC.W`: 0, `CW.Y`: 2) -> `2025` (`EC.W`: 7, `CW.Y`: 24); `PSR` `2024` (`EH.W`: 10) -> `2025` (`XH.W`: 7).

## Limitations

- `api.weather.gov/products` retains only recent operational issuances (~several days to ~2 weeks) and omits standalone `MCD`/`MPD` codes; `RVD` and `RTP` returned `0` active items on check dates.
- Legacy IEM URLs `/geojson/spc_mcd.geojson`, `/geojson/wpc_mpd.geojson`, and `/geojson/spc_watch.geojson` redirect to `/api/` HTML (`45,549 B`) — use `/api/1/nws/{spc_mcd,wpc_mpd}.geojson?valid=...` and `/api/1/spc_watch_outline.geojson?valid=...` instead; CGI `watchwarn.py` rejects `accept=geojson` (`HTTP 422`).
- `www.spc.noaa.gov/products/watch/<YYYY>/` timed out on one `25 s` check before returning `ww0189.html` (`HTTP 200`) in a `15 s` check; prefer IEM AFOS + GIS endpoints for batch retrieval.
