# Space Weather and Aurora Sources

Verified geomagnetic, solar-wind, X-ray, and aurora forecast feeds and payload contracts.

## Provider Catalog

| Producer & Product | Coverage & Variables | Access, Archive & Reuse Terms | Verification (Dec 8, 2026) | Key Pitfalls |
| --- | --- | --- | --- | --- |
| **NOAA SWPC JSON Feeds** ([SWPC](https://www.swpc.noaa.gov/) · [Kp](https://services.swpc.noaa.gov/products/noaa-planetary-k-index.json) · [Scales](https://services.swpc.noaa.gov/products/noaa-scales.json) · [RTSW Mag](https://services.swpc.noaa.gov/json/rtsw/rtsw_mag_1m.json) · [RTSW Wind](https://services.swpc.noaa.gov/json/rtsw/rtsw_wind_1m.json) · [GOES X-rays](https://services.swpc.noaa.gov/json/goes/primary/xrays-1-day.json) · [OVATION](https://services.swpc.noaa.gov/json/ovation_aurora_latest.json)) | Global planetary `Kp`, `R/S/G` scales, L1 `Bt`/`Bz_gsm`/wind, GOES `0.1-0.8nm` flux, `360×181` aurora probability | Anonymous HTTPS JSON; rolling real-time + short recent windows (historical in NCEI); U.S. Public Domain | **Decoded** (all 6 JSON feeds) | Legacy `products/solar-wind/mag-1-day.json` & `plasma-1-day.json` returned `404` — use `/json/rtsw/`; filter RTSW by `active: true`; OVATION tuples are `[lon, lat, prob]` |
| **GFZ Potsdam Geomagnetic Web Service** ([GFZ Kp](https://kp.gfz-potsdam.de/en/) · [Sample JSON API](https://kp.gfz-potsdam.de/app/json/?start=2026-12-07T00:00:00Z&end=2026-12-08T00:00:00Z&index=Kp&status=nowcast)) | Definitive `Kp`, `ap`, `Ap`, `Cp`, `C9`, `Hp30`, `Hp60` (`1932–present`) | Anonymous HTTPS JSON; historical archive + nowcast; CC BY 4.0 (attribute GFZ) | **Decoded** (`nowcast` JSON) | Separate provisional `status=pre`/`nowcast` from monthly finalized `status=def` |
| **Kyoto WDC for Geomagnetism (`Dst`)** ([Dst Service](https://wdc.kugi.kyoto-u.ac.jp/dstdir/)) | Equatorial ring-current `Dst` index (`nT`, hourly) | Anonymous web/IAGA-2002 text; 1957–present; open academic attribution | **Documented / HTTP 200** | Keep real-time quicklook, provisional, and final calibrated `Dst` distinct |
| **ESA Space Weather Network (SWE)** ([ESA SWE Portal](https://swe.ssa.esa.int/)) | European/global heliospheric, ionospheric, radiation & geomagnetic services | Web portal & APIs (free ESA SWE registration for full data products) | **Documented / HTTP 200** | Service-specific access policies across federated European Expert Service Centres |

## Verified Samples (December 8, 2026)

| Feed | Exact Endpoint | Size & SHA-256 | Decoded Checks & Fields |
| --- | --- | --- | --- |
| SWPC Planetary `Kp` | `https://services.swpc.noaa.gov/products/noaa-planetary-k-index.json` | `4,631 bytes` · `4eeed02cfcee4ae552a72fcb2ce0db7904cc1a9fa48de73710dee7863d2ebd6c` | `60` 3-hr rows (`Dec 1–8`); latest `2026-12-08T09:00:00`: `Kp=1.67`, `a_running=6`, `station_count=8` |
| SWPC `R/S/G` Scales | `https://services.swpc.noaa.gov/products/noaa-scales.json` | `1,099 bytes` · `cc2bf4f02764c7d0314148fc3b2aa9956971fd89c5515af737b522588e943019` | `DateStamp='2026-12-08'`, `TimeStamp='14:09:00'`, `R=0, S=0, G=0` (`none`) |
| SWPC RTSW Mag & Wind | `.../json/rtsw/rtsw_mag_1m.json` & `rtsw_wind_1m.json` | `1,596,428` (`a3689bfb...`) & `2,781,682 bytes` (`20042f55...`) | `active=True` (`1,412`/`1,410` pts, `SOLAR1`): `bt=3.9 nT`, `bz_gsm=0.79 nT`, `proton_speed=489.3 km/s`, `proton_density=1.59 p/cm³`, `overall_quality=0` |
| GOES Primary X-rays | `https://services.swpc.noaa.gov/json/goes/primary/xrays-1-day.json` | `653,288 bytes` · `a7bb1c78e5a1802c482bc9813a5c0ad8d1479eda04015758ad5d2e3bff35a27e` | `1,437` `0.1-0.8nm` points (`GOES-18`): `14:08Z` `flux=5.315e-07 W/m²` (**`B5.3`**), `electron_contaminaton=False` |
| OVATION Aurora | `https://services.swpc.noaa.gov/json/ovation_aurora_latest.json` | `919,419 bytes` · `d9ef437eba9cfba37a831e1f4cf98721ae064349938853e099adf7a666cddc49` | `obs=2026-12-08T14:03:00Z`, `fcst=2026-12-08T14:56:00Z`, `65,160` pts, max `[117, 72, 20]` |
| GFZ Potsdam `Kp` | `https://kp.gfz-potsdam.de/app/json/?start=2026-12-07T00:00:00Z&end=2026-12-08T00:00:00Z&index=Kp&status=nowcast` | `400 bytes` · `073cc7929cc2c49fae11e5f3217fc97a5c8c6e71c92f0cd5e014b9bbfd15095b` | `9` entries ending `2026-12-08T00:00:00Z` `Kp=1.0`, `status='pre'` |

## Hosted replay

- Replay using Python standard library `json` and `urllib.request` only.
- Pending extensions: programmatic parsing of WDC Kyoto `Dst` fixed-width IAGA-2002 text tables and authenticated ESA SWE service queries.
- For runnable SWPC `Kp` / `RTSW` / `OVATION` (`65,160`-pt) JSON parsers, Kyoto `Dst` fixed-width decoding, and `R/S/G` scale classifiers, see [space weather and aurora Python recipes](space-weather-recipes.md).
