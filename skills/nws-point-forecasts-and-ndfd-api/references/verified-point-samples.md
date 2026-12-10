# Verified Point, NDFD, Zone, MOS, and BUFKIT Samples

The samples were checked on December 9, 2026, from 15:49 to 15:51 UTC.

## 1. NWS Point, NDFD Gridpoint, Zones, Observations, Offices & Glossary (`api.weather.gov`)

| Endpoint Checked | HTTP / Size / SHA-256 | Decoded Output & Caveats |
| --- | --- | --- |
| `/points/35.2226,-97.4395` | `HTTP 200` · `3,918 B` · `5a08a158a1dd342d...` | `cwa='OUN'`, `gridId='OUN'`, `gridX=100`, `gridY=83`, `radarStation='KTLX'`, `forecastZone=.../zones/forecast/OKZ029`, `county=.../zones/county/OKC027`, `fireWeatherZone=.../zones/fire/OKZ029`. |
| `/gridpoints/OUN/100,83/forecast` & `/forecast/hourly` | `12,911 B` (`bdac030d47b467f8...`) & `162,006 B` (`36139f28fd70dcb5...`) | `14` 12-h periods (`Today`, `56 °F`, `Sunny`) & `156` hourly periods (`39 °F`, `Sunny`). |
| `/gridpoints/OUN/100,83` (`forecastGridData`) | `HTTP 200` · `276,598 B` · `4fe69897844cdee5...` | `temperature`: `wmoUnit:degC`, `158` values (`2026-12-09T00:00:00+00:00/PT1H`: `8.333333...`), `0` nulls; `probabilityOfPrecipitation`: `wmoUnit:percent`, `12` values (`.../P4D`: `0`); `quantitativePrecipitation`: `wmoUnit:mm`, `34` values (`.../PT6H`: `0`); `windGust`: `wmoUnit:km_h-1`, `118` values (`7.408`); `hazards`: `0` active entries (`uom=None`). |
| `/gridpoints/OUN/100,83/stations` & `/stations/KOUN/observations/latest` | `79,223 B` (`41d6ed59d4615b8a...`) & `4,632 B` (`7ddd021cc31a750b...`) | `56` stations (`KOUN`, `KTIK`, `KOKC`, `KPWA`, `KSNL`). `KOUN` `2026-12-09T13:45:00+00:00`: `temperature=2` (`wmoUnit:degC`, `qualityControl='V'`), while `barometricPressure=None` (`qualityControl='Z'`), `dewpoint=None`, `windGust=None`, `seaLevelPressure=None`, `precipitationLastHour=None`. |
| `/zones/{type}/{id}` (`OKZ029`, `OKC027`, `GMZ755`, `GMZ040`, `PZZ251`, `GMZ700`) | `HTTP 200` (`16,687–254,992 B`); `GMZ700` **`HTTP 404`** | `OKZ029` (`public` `20,864 B` & `fire` `20,854 B`), `OKC027` (`county` `20,109 B`), `GMZ755` (`/zones/coastal/`, `coastal` `209,942 B`, `fc171b0f3ef50f3d...`), `GMZ040` (`/zones/offshore/`, `offshore` `16,687 B`, `e32372fb85fff40a...`), `PZZ251` (`/zones/forecast/` & `/zones/marine/`, `coastal` `254,992 B`, `75b78b3b71d755e0...`). `/zones/{marine,forecast}/GMZ700` returned `HTTP 404`. |
| `/offices/OUN`, `/offices/{OUN,SEW,TSA}/headlines`, `/glossary` | `HTTP 200` (`71–903,891 B`) | `OUN` (`12,849 B`, `sr`); `OUN` & `SEW` headlines `0` (`71 B`); `TSA` headlines `1` (`850 B`, `120764a3ac5a85cd...`, `2026-12-07T16:30:00+00:00` tornado summary); `/glossary` (`903,891 B`, `a96acb3dbca51b4e...`, **`3,183` terms**). |

## 2. NBM, GFS MOS, Retired NAM MOS, & IEM BUFKIT

| Endpoint / Query | HTTP / Size / SHA-256 | Decoded Values, Sentinels & Retirement Evidence |
| --- | --- | --- |
| NOMADS `blend/prod/` & `blend.20261209/06/text/blend_nbhtx.t06z` | `HTTP 200` (`2,240 B`, `2,615 B`) · Range `HTTP 206` (`2,048 B`, `5997a083f5d6e8f5...`) | Live NBM `blend_{nbe,nbh,nbs,nbx}tx.t06z` files confirmed; parsed `NBH GUIDANCE 12/09/2026 0600 UTC`. |
| NOMADS `gfs_mos/prod/` vs `nam_mos/prod/` & TGFTP `DC.mos/` | `gfs_mos` `HTTP 200` (`3,227 B`) · `nam_mos` **`HTTP 404`** (`584 B`) · TGFTP `HTTP 403` (`199 B`) | Verified live `mdl_gfsmav.t00z`/`t06z`, `mdl_gfsmex.t00z`, `mdl_gfsmcg`, `mdl_gfsmcx`, `mdl_mavbufr.xtrn.t00z`, and **`nam_mos/prod/` `HTTP 404`** post-Nov-3-2026 retirement (`SCN26-47`). |
| IEM AFOS (`MAVOKC`, `MEXOKC`, `NBHOKC`, `NBSOKC`, `NBEOKC`, `METOKC`) | `HTTP 200` on `2026-12-08` (`1,230–3,115 B`); `METOKC` = `0` on both dates | `2026-12-08`: `MAVOKC` (`4`), `MEXOKC` (`2`), `NBHOKC` (`24`), `NBSOKC` (`4`, `FOUS16`), `NBEOKC` (`2`), `METOKC` (`0`). (`2024-05-06` per-station PILs returned `0`; use `mos.json` for 2024.) |
| IEM `/api/1/mos.json` (`KOKC` `GFS`, `NBS`, `NAM` 2024 vs 2026) | `GFS`: `22,816 B` (`be2cfad4a094489f...`), `NBS`: `23,586 B` (`c2dcdd00d648744e...`), `NAM 2024`: `22,826 B` (`0bef2075ccf53f7a...`), `NAM 2026`: **`HTTP 404`** (`178 B`) | `GFS` (`21` rows, `tmp=34, dpt=30, cig=8, vis=7`), `NBS` (`23` rows, `tmp=51, dpt=31, sky=1, gst=11, cig=-88, lcb=-88` sentinel!), `NAM 2024-05-06T12Z` (`21` rows, `tmp=78, dpt=69, wsp=19`) vs `NAM 2026-12-08T12Z` **`HTTP 404`**. |
| IEM `/api/1/nws/bufkit.json` (`KDSM GFS` & `KOKC HRRR`) | `13,452 B` (`fe887f1db76e4d03...`) & `12,557 B` (`5ddc9ed75b7767f8...`) | Both return `58` variables + `profiles`: `KDSM GFS 06Z` (`62` levels, `PRES=981.4 hPa, TMPC=2.24, HGHT=294.0 m`, MTArchive `gfs3_kdsm.buf`); `KOKC HRRR 13Z` (`50` levels, `PRES=973.4 hPa, TMPC=3.04, CFRL=0.0, HGHT=402.98 m`, MTArchive `hrrr_kokc.buf`). |

## Hosted replay

Replay with Python `requests` (`User-Agent` set):

1. `GET https://api.weather.gov/points/35.2226,-97.4395` -> follow `forecastGridData` (`temperature`, `probabilityOfPrecipitation` `P4D`, `quantitativePrecipitation` `PT6H`), `/zones/forecast/OKZ029`, `/zones/coastal/GMZ755`, `/stations/KOUN/observations/latest` (`qualityControl='V'` vs `'Z'`), `/offices/TSA/headlines`, and `/glossary` (`3,183`).
2. Probe `https://nomads.ncep.noaa.gov/pub/data/nccf/com/nam_mos/prod/` (`HTTP 404`) vs `blend/prod/` & `gfs_mos/prod/` (`HTTP 200`), then verify IEM `/api/1/mos.json?station=KOKC&model=NAM&runtime=2024-05-06T12:00Z` (`HTTP 200`) vs `2026-12-08T12:00Z` (`HTTP 404`) and `model=NBS` (`cig=-88`).
3. Fetch `https://mesonet.agron.iastate.edu/api/1/nws/bufkit.json?station=KOKC&model=HRRR` and verify `profiles[0]['levels']` (`50` levels, `973.4 hPa`).
