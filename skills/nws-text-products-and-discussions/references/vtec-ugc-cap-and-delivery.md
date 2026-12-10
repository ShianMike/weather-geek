# VTEC, UGC, CAP 1.2, Hazard Simplification, Formats, and Delivery Routes

Technical parsing and delivery specification for NOAA National Weather Service (NWS) warnings, watches, discussions, tabular/coded forecasts, and operational messages. See [NWS product catalog](nws-product-catalog.md) for the full code taxonomy, [NWS text & IEM parsing recipes](nws-text-recipes.md) for standalone Python VTEC/UGC/IEM parsers, and [verified NWS samples](verified-nws-samples.md) for checksums and replay commands.

## 1. P-VTEC and H-VTEC Grammar & Sentinels

### P-VTEC (`/k.aaa.cccc.pp.s.####.begin-end/`)
Match with:
```regex
/([OPEXT])\.([A-Z]{3})\.([A-Z0-9]{4})\.([A-Z]{2})\.([A-Z])\.(\d{4})\.(\d{6}T\d{4}Z)-(\d{6}T\d{4}Z)/
```

- **`k` (Class):** `O` operational, `T` test, `E` experimental, `X` experimental in operational feed.
- **`aaa` (Action):** `NEW` (new event), `CON` (continued), `EXT` (extended in time), `EXA` (expanded in area), `EXB` (expanded in area and time), `UPG` (upgraded), `CAN` (cancelled), `EXP` (expired), `COR` (corrected), `ROU` (routine).
- **`cccc` (Office):** 4-character ICAO issuing office (`KTSA`, `KHGX`, `KWNS`, `KMLB`, `PAAQ`).
- **`pp.s` (Phenomena + Significance):** `W` Warning, `A` Watch, `Y` Advisory, `S` Statement, `F` Forecast, `O` Outlook, `N` Synopsis. Common pairs: `TO.W` Tornado Warning, `SV.W` Severe Thunderstorm Warning, `FF.W` Flash Flood Warning, `FL.W` Flood Warning, `FA.W` Areal Flood Warning, `EW.W` Extreme Wind Warning, `SQ.W` Snow Squall Warning, `DS.W` / `DS.Y` Dust Storm Warning / Dust Advisory, `MA.W` Special Marine Warning, `TS.W` Tsunami Warning, `TO.A` / `SV.A` Tornado / Severe Thunderstorm Watch, `WS.W` / `WW.Y` Winter Storm Warning / Winter Weather Advisory, `FW.W` Red Flag Warning, `ZF.Y` Freezing Fog Advisory.
- **`####` (ETN):** 4-digit Event Tracking Number, reset annually per `(office, phenomena, significance)` at `0000 UTC` on January 1.
- **`begin-end` (`YYMMDDTHHMMZ`):**
  - **`000000T0000Z` in `begin`**: event already in progress on `CON`/`EXT`/`CAN`/`EXP` bulletins (carry true onset time forward from the initial `NEW` message or query `https://mesonet.agron.iastate.edu/json/vtec_event.py?wfo=TSA&phenomena=TO&significance=W&etn=47&year=2024`).
  - **`000000T0000Z` in `end`**: duration unknown / "until further notice" (common on long-duration river `FL.W` and tsunami `TS.W` bulletins).

### H-VTEC (`/nwsli.s.ic.begin.crest.end.fr/`)
Match with:
```regex
/([A-Z0-9]{5})\.([0-3NU])\.([A-Z]{2})\.(\d{6}T\d{4}Z)\.(\d{6}T\d{4}Z)\.(\d{6}T\d{4}Z)\.([A-Z]{2})/
```

- **`nwsli`**: 5-character NWS Location Identifier for a river forecast gauge (`COCF1` on `KMLB FLS`) or **`00000`** sentinel for areal/flash-flood polygons (`FA.W`/`FF.W`).
- **`s` (Flood severity):** `0` N/A, `1` Minor, `2` Moderate, `3` Major, `N` None, `U` Unknown.
- **`ic` (Immediate cause):** `ER` excessive rainfall, `SM` snowmelt, `IJ` ice jam, `DM` dam/levee failure, `UU` unknown.
- **`begin.crest.end`**: Three UTC timestamps (`000000T0000Z` when past/unknown/UFN).
- **`fr` (Flood record status):** `OO` N/A, `NO` near record, `NR` new record, `UU` unknown.

### 2024–2025 NWS Hazard Simplification VTEC Transitions
Historical and cross-year VTEC queries must handle NOAA's **Hazard Simplification** consolidations verified via IEM `vtec_events.py`:
- **Cold Weather (Fall 2024 transition):** Legacy Wind Chill Warning (`WC.W`) and Wind Chill Advisory (`WC.Y`) consolidated into **Extreme Cold Warning (`EC.W`)** and **Cold Weather Advisory (`CW.Y`)**. Verified at `FGF`: `2024` recorded `{'WC.W': 1, 'WC.Y': 8, 'EC.W': 0, 'CW.Y': 2}`, whereas `2025` recorded `{'WC.W': 0, 'WC.Y': 0, 'EC.W': 7, 'CW.Y': 24}`.
- **Extreme Heat (Spring 2025 transition):** Legacy Excessive Heat Warning (`EH.W`) transitioned to **Extreme Heat Warning (`XH.W`)**. Verified at `PSR`: `2024` recorded `{'EH.W': 10, 'XH.W': 0}`, whereas `2025` recorded `{'EH.W': 0, 'XH.W': 7}`.

## 2. Universal Geographic Codes (UGC) & Purge Times

- **Format:** `SS[CZ]###-###-DDHHMM-` (e.g., `KSC007-015-017-...-070400-`, `LHZ345-LMZ323-341-342-344>346-092200-`, `PZZ251-252-081615-`).
  - `C`: FIPS county/parish/independent-city code (`SSC###`, e.g., `OKC113`, `TXC197`).
  - `Z`: Public forecast zone, fire zone, or marine zone (`SSZ###`, e.g., `AKZ318`, `CAZ088`, `PZZ530`, `GMZ700`).
  - **`>` range operator:** Expands numerically within the same state/type prefix (e.g., `LMZ344>346` -> `LMZ344`, `LMZ345`, `LMZ346`; `ASZ001>004` -> `ASZ001..004`).
  - **Trailing `DDHHMM-`:** Purge/expiration day-of-month and UTC time (`092200-`). Note that **WPC `FFGMPD`** uses placeholder `000` state zone tokens (`VAZ000-NCZ000-SCZ000-GAZ000-TNZ000-270830-`) because its footprint is defined by `LAT...LON`.
- **Zone/County boundary lookup:** Live `/alerts/active` returns `geometry: null` for most zone/marine advisories (`468/483` active alerts on Dec 9, 2026); resolve exact GeoJSON boundaries via NWS `https://api.weather.gov/zones/{type}/{ugc}` (verified for `forecast`, `county`, `fire`, `coastal`, `offshore`; see [NWS point forecasts and NDFD API](../../nws-point-forecasts-and-ndfd-api/SKILL.md)), bulk [AWIPS Shapefiles](https://www.weather.gov/gis/AWIPSShapefiles) / [Zone-County GIS](https://www.weather.gov/gis/ZoneCounty), or IEM `/api/1/nws/ugcs.geojson`.

## 3. IBW Threat Tags, Structured Blocks & `LAT...LON` Polygons

- **Impact-Based Warning (IBW) tags (`TOR`, `SVR`, `FFW`, `SQW`, `DSW`, `SMW`):**
  - Tornado (`TOR`/`SVS`): `TORNADO...RADAR INDICATED` | `OBSERVED`, `TORNADO DAMAGE THREAT...CONSIDERABLE` | `CATASTROPHIC`, headline `...TORNADO EMERGENCY FOR...`.
  - Severe Thunderstorm (`SVR`/`SVS`): `TORNADO...POSSIBLE`, `SEVERE THUNDERSTORM DAMAGE THREAT...CONSIDERABLE` | `DESTRUCTIVE`, `HAIL THREAT...`, `MAX HAIL SIZE...`, `WIND THREAT...`, `MAX WIND GUST...` (`SOURCE...` and `IMPACT...` blocks).
  - Flash Flood (`FFW`/`FFS`): `FLASH FLOOD...RADAR INDICATED` | `OBSERVED`, `FLASH FLOOD DAMAGE THREAT...CONSIDERABLE` | `CATASTROPHIC`, headline `...FLASH FLOOD EMERGENCY FOR...`.
  - Snow Squall / Dust Storm / Special Marine: `SNOW SQUALL...RADAR INDICATED` | `OBSERVED`, `SNOW SQUALL IMPACT...`, `DUST STORM IMPACT...`, `WATERSPOUT...`, `WIND GUST...` (`KTS`).
- **Standardized Hazard/Advisory Sections (`WSW`, `NPW`, `RFW`, `CFW`, `MWW`, `FFA`):** Bullet sections `* WHAT...`, `* WHERE...`, `* WHEN...`, `* IMPACTS...`, `* ADDITIONAL DETAILS...`.
- **`LAT...LON` Coordinate Variants & `TIME...MOT...LOC`:**
  1. **WFO Storm-Based Warnings & Polygon `SPS` (`TOR`, `SVR`, `FFW`, `SVS`, `SQW`, `DSW`, `EWW`, `SMW`, `SPS`):** Space-delimited integer hundredths of a degree (`3676 9581` -> `(+36.76, -95.81)`). West longitudes $\ge 100^\circ\text{W}$ have **5 digits** (`4619 11336` -> `(+46.19, -113.36)`).
  2. **SPC `SWOMCD`, WPC `FFGMPD`, and SPC `SAW0`–`SAW9`:** **Concatenated 8-digit tokens** (`39929534` -> `(+39.92, -95.34)`, `36968025` -> `(+36.96, -80.25)`), expanding to **9 digits** west of `100°W` (`401210145` -> `(+40.12, -101.45)`). Note that `FFGMPD` `LAT...LON` can run directly to EOF without a trailing `$$` or blank line.
  3. **`TIME...MOT...LOC`:** Encodes storm time (`HHMMZ`), motion direction/speed (`215DEG 32KT`), and centroid/line endpoints (`3655 9618`).

## 4. CAP 1.2 XML & Atom Feeds (`api.weather.gov/alerts`)

- Query individual alerts as CAP 1.2 XML with `Accept: application/cap+xml` (`https://api.weather.gov/alerts/{id}`) or poll the active Atom feed at `https://api.weather.gov/alerts/active.atom` (`application/atom+xml`, matching the GeoJSON count).
- Key NWS `<parameter>` `valueName` elements observed inside CAP 1.2 `<info>`: `AWIPSidentifier`, `WMOidentifier`, `NWSheadline`, `VTEC`, `BLOCKCHANNEL` (`EAS`, `NWEM`, `CMAS`), `EAS-ORG` (`WXR`), and `expiredReferences` (plus WEA/IBW parameters such as `WEAHandling`, `CMAMtext`, `eventEndingTime`, `hailThreat`, `windThreat`, `tornadoDetection`, `damageThreat` when present on convective/WEA alerts). `<geocode>` carries `SAME` and `UGC`.

## 5. Coded & Tabular Bulletin Formats (`RVF`, `CLI`/`CF6`, `PFM`, `TCM`)

- **RFC River Forecast `RVF` (SHEF `.E`/`.ER` format):** Encodes basin/gauge time series in Standard Hydrometeorological Exchange Format (`SHEF`), e.g. `.ER DBDC2 1209 Z DH13/DC12091539/HGIFEZZ/DIH+01/` followed by `.E1`, `.E2`, ... slash-delimited stage values (`2.62 / 2.61 / ...`).
- **Daily/Monthly Climate (`CLI`, `CF6`):** Fixed-column ASCII tables with `TEMPERATURE`, `PRECIPITATION`, `SNOWFALL`, `NORMAL`, `DEPARTURE`, `RECORD`, `T` (trace `< 0.01 in` precip or `< 0.1 in` snow — distinct from `0.00`), and `MM`/`M` (missing).
- **Point Forecast Matrices (`PFM`):** Zone/point header with `LAT`/`LON`/`Elev.` followed by aligned 3-hourly local/UTC columns (`Temp`, `Dewpt`, `RH`, `Wind dir`, `Wind spd`, `PoP`, etc.).
- **NHC Forecast/Advisory (`TCMAT*`/`TCMEP*`):** Structured wind-radii quadrants (`64 KT`, `50 KT`, `34 KT` in `NE SE SW NW` nautical miles) and `12`/`24`/`36`/`48`/`60`/`72`/`96`/`120` h forecast positions.

## 6. Real-Time & Historical Delivery Endpoints

| Route | Scope & Latency | Verified Behavior & Caveats |
| --- | --- | --- |
| **NWS API (`api.weather.gov`)** | Live/recent operational (~days to ~2 weeks); `338` types, `1,605` locations | Requires descriptive `User-Agent`. Use `/products/types/{code}` (or `/locations/{LOC}`) and `/alerts/active` (`GeoJSON`/`Atom`/`CAP XML`). **`MCD` and `MPD` are NOT standalone `/products/types` codes.** |
| **NOAA TGFTP (`tgftp.nws.noaa.gov`)** | Open HTTP raw WMO directories (`217` 2-letter `TT` prefixes under `/data/raw/`, plus `/data/forecasts/discussion/`) | No authentication; exposes raw `wf/`, `wu/`, `ww/`, `wg/`, `fx/`, `ac/`, `fl/`, `no/`, `sr/`, `cd/`, `fz/`, `wt/` streams without JSON wrappers. |
| **NWWS-OI & EMWIN** | Sub-second streaming (NWWS-OI XMPP `nwws-oi.weather.gov` room; free NOAA registration) & broadcast/FTP (`GOES-19`/`18` HRIT + TGFTP) | Use for real-time continuous ingestion without polling `api.weather.gov`; documented at [NWWS](https://www.weather.gov/nwws/) and [EMWIN](https://www.weather.gov/emwin/). |
| **IEM AFOS & VTEC JSON** | Multi-decade raw text & VTEC event archive (`mesonet.agron.iastate.edu`) | `/api/1/nws/afos/list.json?pil={PIL}&date={YYYY-MM-DD}` -> `/api/1/nwstext/{product_id}`; bulk `/cgi-bin/afos/retrieve.py?pil=...&sdate=...&edate=...&fmt=text`; `/json/vtec_event.py?wfo=TSA&phenomena=TO&significance=W&etn=47&year=2024` (**3-letter WFO `TSA`**, not `KTSA`!); `/json/vtec_events.py`; `/api/1/vtec/{county_zone,events_status}.json`; plus point/line APIs (`centers_for_point`, `lsrs_by_point`, `outlook_by_point`, `sbw_by_line`, `wpc_national_hilo`). |
| **IEM GIS API v1 & CGI** | Programmatic historical GeoJSON & Shapefile ZIP archives | **Working GeoJSON API v1:** `/api/1/nws/spc_mcd.geojson?valid=...`, `/api/1/nws/wpc_mpd.geojson?valid=...`, `/api/1/spc_watch_outline.geojson?valid=...`, `/api/1/vtec/sbw_interval.geojson?begints=...&endts=...&wfo=...`, `/api/1/nws/emergencies.geojson`, `/api/1/nws/current_flood_warnings.geojson`, `/geojson/sbw.geojson?sts=...&ets=...`, `/geojson/sps.geojson`. **CGI Shapefile/KML/CSV/Excel:** `/cgi-bin/request/gis/{spc_mcd,wpc_mpd,spc_watch,watchwarn,sps,cwas}.py` (`watchwarn.py` accepts `shapefile|excel|csv|kml`, returning `HTTP 422` on `accept=geojson`; `spc_mcd.py` etc. return Shapefile ZIPs by default). **Do NOT use `/geojson/spc_mcd.geojson`, `/geojson/wpc_mpd.geojson`, or `/geojson/spc_watch.geojson`** — they redirect to `/api/` HTML (`45,549 B`)! |
