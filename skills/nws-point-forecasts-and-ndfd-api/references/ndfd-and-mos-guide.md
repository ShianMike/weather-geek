# NDFD Gridpoints, Zone Polygons, Observations, MOS Guidance, and BUFKIT Guide

Reference rules for `api.weather.gov` grid/point/zone/station endpoints, NBM/MOS station guidance, and IEM BUFKIT profiles. See [verified point samples](verified-point-samples.md) for checksums and replay steps, and [NDFD, ACIS, and MOS Python recipes](ndfd-point-recipes.md) for executable ISO-8601 duration, ACIS trace, and MOS `-88` decoders.

## 1. `/points` -> `/gridpoints` Schema & ISO-8601 Duration Expansion

1. **Precision rule:** Round coordinates to 4 decimal places (`https://api.weather.gov/points/35.2226,-97.4395`). Excess decimal digits trigger an HTTP redirect before returning the metadata feature.
2. **Grid mapping:** `properties` provides `cwa`, `gridId`, `gridX`, `gridY`, `radarStation`, `forecastZone`, `county`, `fireWeatherZone`, `forecast`, `forecastHourly`, `forecastGridData`, and `observationStations`. Also pair with `https://mesonet.agron.iastate.edu/api/1/nws/centers_for_point.json?lon={lon}&lat={lat}` to resolve `wfo`, `rfc`, and `cwsu`.
3. **Decoding `forecastGridData` (`properties.<field>`):**
   - Each parameter contains `uom` (`wmoUnit:degC`, `wmoUnit:percent`, `wmoUnit:mm`, `wmoUnit:km_h-1`, `wmoUnit:m`, `wmoUnit:degree_(angle)`) and a `values` list of `{"validTime": "<start>/<duration>", "value": <number|null>}`.
   - **ISO-8601 durations:** A single entry can represent `PT1H` (1 hour), `PT6H` (6 hours, common in `quantitativePrecipitation`), `PT12H`, or even multi-day `P4D` (observed in `probabilityOfPrecipitation`: `2026-12-09T00:00:00+00:00/P4D`). Parse both `P<n>D` and `PT<n>H` segments (e.g., via regex `^P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?)?$`) rather than assuming hourly rows!
   - **Accumulations & nulls:** Divide `quantitativePrecipitation` (`mm`) over its own `PTnH` interval (do not sum adjacent entries blindly without aligning durations), and check `value is not None` before numeric aggregation.
   - **`hazards` field:** Carries active grid-level hazard objects (`phenomena`, `significance`, `event_number`) when warnings/advisories cover the cell, or `values: []` when clear (`uom=None`).

## 2. Zone GeoJSON Endpoints (`/zones/{type}/{ugc}`)

When `/alerts/active` omits inline polygons (`geometry: null` on zone/county/marine alerts), fetch the authoritative GeoJSON geometry from `api.weather.gov`:

| Zone Category | Example UGC | Verified Endpoint Path(s) | GeoJSON `properties.type` & Notes |
| --- | --- | --- | --- |
| **Public Forecast Zone** | `OKZ029` | `/zones/forecast/OKZ029` | `type='public'`, `Polygon`/`MultiPolygon`. Matches `forecastZone` from `/points`. |
| **County / Parish** | `OKC027` | `/zones/county/OKC027` | `type='county'`. Matches `county` from `/points` and FIPS `SAME` codes (`040027`). |
| **Fire Weather Zone** | `OKZ029` | `/zones/fire/OKZ029` | `type='fire'`. Matches `fireWeatherZone` from `/points` (`FWF`/`RFW`). |
| **Coastal Marine Zone** | `GMZ755`, `PZZ251` | `/zones/coastal/{ugc}` (also `/zones/forecast/{ugc}` & `/zones/marine/{ugc}` for `PZZ251`) | `type='coastal'`. Verified on `GMZ755` (`209,942 B`) and `PZZ251` (`254,992 B`). |
| **Offshore Marine Zone** | `GMZ040` | `/zones/offshore/GMZ040` | `type='offshore'`. Verified `Polygon` (`16,687 B`). |
| **Marine Synopsis / Non-polygon** | `GMZ700` | Returns **`HTTP 404`** on `/zones/marine/` and `/zones/forecast/` | Synopsis zones (e.g., `GMZ700` referenced in `CWF`) lack polygon geometry endpoints; handle `404` gracefully. |

## 3. Station Observations, Office Headlines & Glossary

- **`/stations/{id}/observations/latest`:** Returns GeoJSON with nested `{"unitCode": "wmoUnit:*", "value": <num|null>, "qualityControl": "<flag>"}` objects. Verified on `KOUN`: `temperature` reported `2` (`wmoUnit:degC`, `qualityControl='V'`) while `barometricPressure`, `dewpoint`, `windGust`, `seaLevelPressure`, and `precipitationLastHour` were `None` (`qualityControl='Z'`).
- **`/offices/{cwa}` & `/offices/{cwa}/headlines`:** Returns office metadata (`name`, `nwsRegion`, `telephone`, `parentOrganization`) and active local website news headlines (`OUN` and `SEW` had `0` items while `TSA` had `1` headline summarizing the Dec 5–6 tornado).
- **`/glossary`:** JSON-LD dictionary containing `3,183` official NWS definitions (verified `HTTP 200`, `903,891 B`).

## 4. NBM, GFS MOS, Retired NAM MOS & BUFKIT Guidance

| Product / Route | Model & Cadence | Live / Archive Delivery | Format, Sentinels & Retirement Caveats |
| --- | --- | --- | --- |
| **NBM Text Guidance** (`NBH`, `NBS`, `NBE`, `NBX`) | National Blend of Models (hourly `NBH` 1–25 h, short-range `NBS` 6–66 h, extended `NBE`, long `NBX`) | **NOMADS:** `nomads.ncep.noaa.gov/pub/data/nccf/com/blend/prod/blend.YYYYMMDD/HH/text/blend_nb{h,s,e,x}tx.tHHz`<br>**IEM AFOS:** `pil={NBH,NBS,NBE}<STN>` (`FOUS15`/`16`, `FEUS16`)<br>**IEM JSON:** `/api/1/mos.json?station=KOKC&model=NBS` | Plain-text fixed tables or IEM schema JSON. **`-88` sentinel** observed in `NBS` JSON `cig=-88`, `lcb=-88` (unlimited/no ceiling or lowest cloud base). Absent from `api.weather.gov/products/types`. |
| **GFS MOS** (`MAV`, `MEX`) | GFS Model Output Statistics (short `MAV` `FOUS24`, extended `MEX` `FEUS24`) | **NOMADS:** `nomads.ncep.noaa.gov/pub/data/nccf/com/gfs_mos/prod/gfs_mos.YYYYMMDD/mdl_gfsmav.tHHz`, `mdl_gfsmex.tHHz`<br>**IEM AFOS:** `pil={MAV,MEX}<STN>`<br>**IEM JSON:** `/api/1/mos.json?station=KOKC&model=GFS` | Categorical codes (`CL`, `N `, `R `, `cig` `1–8`, `vis` `1–7`). Note `tgftp.../DF.an/DC.mos/` returned `HTTP 403`. |
| **NAM MOS** (`MET`) — **RETIRED** | Retired **November 3, 2026** (`SCN26-47`) | **Live NOMADS (`nam_mos/prod/`) & Dec 2026 IEM `mos.json?model=NAM`:** **`HTTP 404`**<br>**Archive:** `/api/1/mos.json?station=KOKC&model=NAM&runtime=2024-05-06T12:00Z` (`HTTP 200`) | Preserve historical queries before `2026-11-03` via IEM `/api/1/mos.json?model=NAM&runtime=...`; do not route live queries to `MET`. |
| **IEM BUFKIT API & MTArchive/PSU** | Hourly/run forecast vertical profiles (`GFS`, `HRRR`, `RAP`, `RRFS`, archived `NAM`) | `/api/1/nws/bufkit.json?station={ICAO}&model={MODEL}` (or `lon=&lat=`) & raw MTArchive `.buf` / PSU FTP `.buf`+`.cobb`; for raw wrapped `.buf` parsing and winter/severe diagnostics/plotting, see [BUFKIT forecast soundings](../../bufkit-forecast-soundings/SKILL.md). | JSON keys: `server_time`, `variables` (`58` fields), **`profiles`** (forecast hours holding `levels` with `PRES`, `TMPC`, `TMWC`, `DWPC`, `THTE`, `DRCT`, `SKNT`, `OMEG`, `HGHT`, plus `CFRL` on mesoscale runs). Returns `HTTP 422` for retired `NAM` and historical runs. |
