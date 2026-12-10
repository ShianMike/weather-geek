# Tsunami and Volcanic Hazard Sources

Verified operational bulletins, deep-ocean DART tsunameters, volcano alert APIs, seismic triggers, and historical tsunami catalogs.

## Provider Catalog

| Producer & Product | Coverage & Observable | Access, Archive & Reuse Terms | Verification (Dec 8, 2026) | Key Pitfalls |
| --- | --- | --- | --- | --- |
| **NOAA NTWC & PTWC** ([Tsunami.gov](https://www.tsunami.gov/) · [NTWC Atom](https://www.tsunami.gov/events/xml/PAAQAtom.xml) · [PTWC Atom](https://www.tsunami.gov/events/xml/PHEBAtom.xml)) | Pacific, U.S./Canada Arctic/Atlantic/Gulf/Caribbean coastal tsunami advisories & CAP 1.2 XML | Keyless HTTPS Atom + CAP XML; U.S. public domain | **Decoded** (`PAAQAtom`, `PHEBAtom`, `PAAQCAP.xml`) | Information Statements use `severity='Minor'`; check `cap:parameter` blocks rather than just feed titles |
| **NOAA NDBC DART** ([DART Stations](https://www.ndbc.noaa.gov/dart_stations.php) · [46409.dart](https://www.ndbc.noaa.gov/data/realtime2/46409.dart)) | Deep-ocean bottom-pressure water column `HEIGHT` (`m`), sampling modes `T=1/2/3` (~45-day rolling + archive) | Keyless HTTPS ASCII (`realtime2/`); U.S. public domain | **Decoded** (`46409.dart`: `3,651` rows) | Decommissioned buoys (`21413.dart`) and legacy `dart.shtml` return `404`; detide `~4,195 m` signal before measuring wave amplitude; missing = `9999.000` |
| **USGS Volcano Hazards (HANS)** ([Monitored JSON](https://volcanoes.usgs.gov/hans-public/api/volcano/getMonitoredVolcanoes) · [Elevated JSON](https://volcanoes.usgs.gov/hans-public/api/volcano/getElevatedVolcanoes)) | U.S. & Northern Mariana volcanoes (`vnum`, `alert_level`, `color_code`, notice links) | Keyless HTTPS JSON API; U.S. public domain | **Decoded** (`69` monitored, `3` elevated) | Keep Aviation Color Code (`GREEN..RED`) distinct from Ground Alert Level (`NORMAL..WARNING`) |
| **USGS Earthquake FDSN** ([M5.5+ GeoJSON query](https://earthquake.usgs.gov/fdsnws/event/1/query?format=geojson&minmagnitude=5.5&limit=5)) | Global earthquakes (`mag`, `depth_km`, `tsunami` flag, epoch-ms origin UTC) | Keyless HTTPS GeoJSON FDSN web service; U.S. public domain | **Decoded** (`5` events) | `tsunami=1` reflects tsunami potential screening/advisory issuance, not confirmed inundation |
| **NOAA NCEI Hazel** ([Tsunami API Docs](https://www.ngdc.noaa.gov/hazel/hazard-service/docs/api.json) · [2024+ Events JSON](https://www.ngdc.noaa.gov/hazel/hazard-service/api/v1/tsunamis/events?minYear=2024) · [Search Portal](https://www.ngdc.noaa.gov/hazel/view/hazards/tsunami/event-search)) | Global historical tsunami source & runup database | Keyless HTTPS REST JSON; U.S. public domain | **Decoded** (`55` events `>= 2024`) | Always filter/inspect `eventValidity` (`-1` erroneous to `4` definite tsunami) before statistics |
| **NZ GeoNet VAL, BMKG TEWS & JMA Tsunami** ([GeoNet VAL](https://api.geonet.org.nz/volcano/val) · [BMKG TEWS](https://data.bmkg.go.id/DataMKG/TEWS/autogempa.json) · [JMA Tsunami JSON](https://www.jma.go.jp/bosai/tsunami/data/list.json)) | New Zealand Volcanic Alert Levels (`0–5`), Indonesia rapid quake/tsunami status, Japan Bosai bulletins | Keyless HTTPS JSON; official agency open feeds (attribute provider) | **Decoded** (all 3 endpoints) | GeoNet VAL scales `0–5` differ from USGS text/color conventions |

## Verified Samples (December 8, 2026)

| Source / Endpoint | Size & SHA-256 | Decoded Checks & Metadata |
| --- | --- | --- |
| **`PAAQAtom.xml` & `PAAQCAP.xml`** | `1,976 B` (`c33d5f96...`) & `4,317 B` (`18d2f494...`) | `PAAQ-1-tpjows`: `Tsunami Information`, `Minor`, `4.0 Mwp`, `33 km`, `59.100, -136.100`, sent `2026-12-04T23:55:43Z` |
| **NDBC `46409.dart`** | `113,243 B` · `71e42ef032958225695887dfa107648377de3ca20d7c4581ed4c4369d87913c7` | `3,651` rows (`T=1: 3,373`, `T=2: 274`, `T=3: 4`), `0` `9999.000` missing, `HEIGHT = 4193.527–4197.466 m` |
| **USGS HANS (`getElevatedVolcanoes` & `getMonitoredVolcanoes`)** | `1,963 B` (`7e0ac52e...`) & `45,386 B` (`4a47e063...`) | `69` monitored; `3` elevated: `Great Sitkin` (`WATCH`/`ORANGE`), `Kilauea` (`ADVISORY`/`YELLOW`), `Ahyi Seamount` (`ADVISORY`/`YELLOW`) |
| **USGS FDSN `minmagnitude=5.5&limit=5`** | `4,124 B` · `cf445ff055378c2f42ba3fd08c05a00aac114089c3cf94a7c7d560c59d7f7f15` | `5` events: `us6000ufaf` (`M5.7` Adak AK, `tsunami=1`), `us6000ufsm` (`M6.4` Fiji `571 km`, `tsunami=0`) |
| **NCEI Hazel `minYear=2024`** | `24,064 B` · `825d37838a41abc62686b4891923617872d11d2994c010bb48ff28b574c26062` | `55` events; `id=5907` (`2024-01-01 JAPAN`, `M7.5`, `maxWaterHeight=11.34 m`, `eventValidity=4`) |
| **GeoNet VAL, BMKG TEWS & JMA Tsunami** | `3,074 B` / `348 B` / `3,749 B` (`b2628635...`) | NZ: `White Island` L2, `Ruapehu` L1 (`12` total); BMKG: `M5.4` `Tidak berpotensi tsunami`; JMA: `1` bulletin (`2026-11-30`) |

## Hosted replay

- Replay using Python standard library `json`, `urllib.request`, and `xml.etree.ElementTree`.
- Note unresolved access gap: Smithsonian Global Volcanism Program (`volcano.si.edu`) returned `HTTP 403` to automated GET requests.
- For standalone Python `PAAQCAP.xml`, NDBC `.dart` `T=1/2/3` harmonic detiding, and USGS HANS/FDSN parsing recipes, see [tsunami and volcano recipes](tsunami-volcano-recipes.md).
