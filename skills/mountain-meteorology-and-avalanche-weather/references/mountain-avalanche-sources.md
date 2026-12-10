# Mountain meteorology and avalanche weather sources

| Producer & product | Variables, resolution & units | Verified format, smoothing & network quirks | Access & reuse terms |
| --- | --- | --- | --- |
| **U.S. National Avalanche Center (`NAC`)** | Regional GeoJSON zones (`danger_level` `-1, 1..5`, `off_season`, `travel_advice`) | Distinguish `danger_level = -1` and `off_season` from active winter ratings (`1–5`). | Keyless HTTPS GeoJSON; U.S. open public data. [NAC Avalanche Map API](https://api.avalanche.org/v2/public/products/map-layer) |
| **Avalanche Canada (`AvCan`), EAWS & SLF** | Regional forecasts across `alp`/`tln`/`btl` bands (`AvCan`) & European portals | Extract per-elevation ratings (`Alpine`, `Treeline`, `Below Treeline`) rather than collapsing into one tier. | Keyless HTTPS JSON/web; open public safety portals. [Avalanche Canada API](https://api.avalanche.ca/forecasts/en/products) · [EAWS](https://www.avalanches.org/) · [SLF Bulletin](https://www.slf.ch/en/avalanche-bulletin-and-snow-situation.html) |
| **NOAA HRRR `3 km` (`GCP HRRR`)** | `HGT:surface` (`m`), `HGT:0C isotherm` (`gpm`), `PRES:0C` (`Pa`), `TMP`/`U`/`V` `700 mb` | `HGT:0C` writes `0.0 gpm` (`-3,545 m` below Rockies peaks, `0` `NaN`s); `3 km` peak terrain smoothed at `3,995 m`. | Keyless GCS & NOMADS; U.S. public domain. [GCP HRRR](https://storage.googleapis.com/high-resolution-rapid-refresh/) |
| **USDA NRCS SNOTEL AWDB REST API** | Mountain station `WTEQ` (`in`), `SNWD` (`in`), `TOBS` (`°F`), `elevation` (`ft`) | Timed out locally on Windows while succeeding `HTTP 200`. | Keyless HTTPS REST JSON; USDA public domain. [SNOTEL AWDB Swagger](https://wcc.sc.egov.usda.gov/awdbRestApi/swagger-ui/index.html) |

## Verified decodes (December 8, 2026)

| Source / file | Size & SHA-256 prefix | Decoded counts, elevations & traps |
| --- | --- | --- |
| **U.S. NAC Map Layer & Avalanche Canada** | `NAC` `318,763 B` (`2be50934149d`) · `AvCan` `182,343 B` (`643ee8e17a77`) | `NAC`: `91` zones (`-1`: `40`, `1`: `8`, `2`: `32`, `3`: `7`, `4`: `4`, `off_season`: `1`); `AvCan`: `24` regions with `alp`/`tln`/`btl` objects. |
| **HRRR `20261208/12Z f000` (`(1059, 1799)` CONUS)** | `HGT_sfc` `2,153,695 B` (`922acb13b637`) · `HGT_0C` `2,228,512 B` (`6002188b273c`) | `HGT_sfc = -81.14..3,995.08 m`; `HGT_0C = 0.0..5,215.36 gpm` (`791,804` cells `AGL <= 1 m`, min `AGL = -3,545.49 m`); `W_700` `p50=13.17, max=37.62 m/s` (`704,615` `>= 15 m/s`); `T_700 = -20.11..+10.83 °C`. |
| **Colorado SNOTEL (`2026-12-07`)** | `1344:CO:SNTL` & `682:CO:SNTL` | `Alta Lakes` (`11,290 ft`): `SNWD=31 in`, `WTEQ=7.3 in`, `TOBS=6.3 °F`; `Park Reservoir` (`9,990 ft`): `SNWD=24 in`, `WTEQ=5.7 in`, `TOBS=0.7 °F`. |

### Hosted replay

Fetch `NAC` and `AvCan` JSON. Use HTTP `Range` for the HRRR `HGT:surface`, `0C isotherm`, and `700 mb` slices and check for `0.0 gpm` clamping below the terrain. Run the SNOTEL AWDB requests. See [mountain and avalanche recipes](mountain-avalanche-recipes.md) for standalone Python advisory parsers, HRRR `0.0 gpm` guards, and SNOTEL inversion checks.
