# Verified international bulletin samples

The samples were checked on December 9, 2026, from 15:57 to 15:59 UTC using Python 3.13.18.

## Verified Samples

| Provider & Endpoint | HTTP / Size / SHA-256 | Decoded Content & Edge Cases |
| --- | --- | --- |
| **ECCC `citypageweather-realtime`** (`?limit=3&f=json`) | `HTTP 200` · `101,702 B` · `293f8f11afdd4a4c...` | `3` GeoJSON features; `id='bc-27'` (`Vernon`), `warnings=[]`, `forecastGroup.forecasts` = `13` periods. |
| **ECCC Datamart `FX` / `FP` / `WW`** (`20261209`) | `HTTP 200` (`23,318 B` index; `1,007–1,931 B` bulletins) | `FXCN06_CWAO_091520___40908` (`1,007 B`, `6bea9b51cfbb562a...`, 6-digit upper-wind groups `2028 2254+00 ... 7411-15`); `FPCN10_CWHF_090930___27638` (`1,931 B`, `fdee6fd6a4fc6adf...`, Halifax Harbour); `WWCN11_CWNT_091040___00984` (`1,022 B`, `73e862dde6057cf5...`, `YELLOW WARNING - SNOWFALL`). |
| **JMA `overview_forecast/130000.json` & `warning/130000.json`** | `HTTP 200` · `715 B` (`b2ac1207a28f327f...`) & `14,069 B` (`89778235b268626e...`) | UTF-8 JSON (`気象庁`): `overview_forecast` (`2026-12-09T16:39:00+09:00` Tokyo synopsis) & `warning` (`areaTypes` + `headlineText`). (`/bosai/information/data/list.json` & `/overview_week/130000.json` returned `HTTP 404`.) |
| **DWD `text_forecasts/txt/`** (`SXDL31_DWAV_LATEST` & `FPDL13_DWMZ_070600`) | `HTTP 200` · `15,594 B` (`22ecca6db3a2b62f...`) & `7,317 B` (`be7bb06657f135f6...`) | Directory (`41,947 B`, `11` files; parent `text_forecasts/` has `html/`, `json/`, `tables/`, `txt/`). Both files require **`cp1252`** decoding (`SXEU31 DWAV 090810`, *SYNOPTISCHE ÜBERSICHT KURZFRIST*; *Wetter aktuell*). |
| **HKO Open Data (`flw`, `fnd`, `warnsum`, `warningInfo`, `swt`)** | `HTTP 200` · `1,585 B` (`flw`), `4,863 B` (`fnd`), `2–10 B` empty states | `flw` (`d7626655cfc3404b...`, `generalSituation`, `forecastDesc`, `outlook`); `fnd` (`22f80a8bd31a7bcc...`, `weatherForecast`, `seaTemp`, `soilTemp`); quiet `warnsum`/`warningInfo` (`{}`) & `swt` (`{"swt": []}`). |
| **NZ MetService CAP RSS & CAP XML** | `HTTP 200` · `9,858 B` (`3ae2ca531e1712bf...`) & `5,538 B` (`928079103c673e99...`) | `14` RSS items; linked CAP XML `2.49.0.0.554.0.severeweather.nz.20261209075032946.0` parsed `event='wind'`, `severity='Minor'`, `areaDesc='Christchurch and Banks Peninsula'`, polygon (`1,519` chars). |
| **UK Met Office Warnings RSS & PAGASA HTML** | `HTTP 200` · `582 B` (`1bd23cc0757c17d2...`) & `147,312 B` / `131,818 B` | UKMO RSS valid XML (`0` `<item>` tags); PAGASA `/weather` (`be5be896abfe534e...`, `Synopsis Easterlies affecting the country.`) & `/weather/weather-advisory` (`8a596b182f6b2c77...`). |

## Hosted replay

Replay with Python `requests` + `xml.etree.ElementTree`:

1. Fetch ECCC `citypageweather-realtime`, JMA `overview_forecast/130000.json`, HKO `flw`/`fnd`, and MetService `cap/rss` (follow first `<link>` and parse CAP XML).
2. Fetch DWD `SXDL31_DWAV_LATEST` and verify `content.decode('utf-8')` raises `UnicodeDecodeError` while `content.decode('cp1252')` succeeds cleanly.
3. Traverse `https://dd.weather.gc.ca/today/bulletins/alphanumeric/` latest date directory -> `FX/CWAO/` and `WW/` to decode one live bulletin from each.
