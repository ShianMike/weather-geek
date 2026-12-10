# Wildfire Smoke and Air-Quality Sources

Smoke plume polygons, HRRR-Smoke GRIB2 fields, active thermal fire detections, and surface/atmospheric composition routes.

## Provider Catalog

| Producer & Product | Coverage & Observable | Access, Archive & Reuse Terms | Verification (Dec 8, 2026) | Key Pitfalls |
| --- | --- | --- | --- | --- |
| **NOAA OSPO HMS Smoke Polygons** ([HMS Product Page](https://www.ospo.noaa.gov/products/land/hms.html) · [Dec 2026 Shapefiles](https://satepsanone.nesdis.noaa.gov/pub/FIRE/web/HMS/Smoke_Polygons/Shapefile/2026/12/)) | North America (CONUS/adjacent); visual geostationary smoke polygons (`Light`, `Medium`, `Heavy`) | Anonymous HTTPS `.zip` shapefiles (multi-year archive); U.S. Public Domain | **Decoded** (`20261207` populated & `20261208` early 0-feature) | Daylight visible imagery only; categorical tiers are column-integrated approximations (`~5/16/27 µg/m³` heuristic), not surface `PM2.5`; overlapping polygons occur |
| **NOAA HRRR-Smoke (`MASSDEN` & `COLMD`)** ([GCP Bucket](https://storage.googleapis.com/high-resolution-rapid-refresh/) · [NOAA NOMADS HRRR](https://nomads.ncep.noaa.gov/pub/data/nccf/com/hrrr/prod/)) | 3 km CONUS / Alaska; `MASSDEN` (`8 m above ground`, `kg/m³`), `COLMD` (`kg/m²`), `AOTK` | Anonymous HTTPS HTTP `Range` via `.grib2.idx` (GCP multi-year archive; NOMADS rolling 2-day); U.S. Public Domain | **Decoded** (`hrrr.20261208/conus/hrrr.t13z.wrfsfcf01.grib2` via GCP & NOMADS) | `noaa-hrrr-pds.s3.amazonaws.com` returned empty (`0` keys) on Dec 8, 2026; ecCodes reports `shortName='unknown'` for `discipline=0, category=20, number=0`; `× 1e9` converts `kg/m³` -> `µg/m³` |
| **NASA FIRMS** ([Portal](https://firms.modaps.eosdis.nasa.gov/) · [API Docs](https://firms.modaps.eosdis.nasa.gov/api/)) | Global MODIS / VIIRS active thermal fire hotspots & FRP (`MW`), NRT & archive | Free `MAP_KEY` registration for API CSV/JSON; NRT map downloads; NASA Open Data | **Documented / HTTP 200** | Detects thermal surface heat anomalies (`FRP`), NOT smoke plumes or PM2.5; cloud/canopy masks hide low-intensity fires |
| **EPA AirNow** ([Portal](https://www.airnow.gov/) · [API Docs](https://docs.airnowapi.org/)) | U.S. / Canada / Mexico partner regulatory & temporary monitors; hourly `PM2.5`, `PM10`, `O3`, AQI | Free API key required for REST JSON/CSV; U.S. Government public data | **Documented / HTTP 200** | Keep concentration (`µg/m³`), NowCast weighted averages, and categorical AQI distinct |
| **Copernicus CAMS (ADS)** ([CAMS Portal](https://atmosphere.copernicus.eu/) · [Atmosphere Data Store](https://ads.atmosphere.copernicus.eu/)) | Global & European atmospheric composition, `PM2.5`, AOD, wildfire biomass-burning fluxes (`GFAS`) | Free ADS account & personal access token; EU Copernicus Open License | **Documented / HTTP 200** | Requires ADS API key and queuing via `cdsapi`-compatible client for gridded GRIB/NetCDF |

## Verified Samples (December 8, 2026)

| Source | Exact Checked Request / Byte Range | Size & SHA-256 | Decoded Checks & Metadata |
| --- | --- | --- | --- |
| NOAA HMS Smoke (Dec 8 early UTC) | `https://satepsanone.nesdis.noaa.gov/pub/FIRE/web/HMS/Smoke_Polygons/Shapefile/2026/12/hms_smoke20261208.zip` | `927 bytes` · `2b041495aad3d373d39a8e325b454cf1cbec3cac2f09b571fc34535b2627dc7a` | `features=0` at `13:53Z`; DBF fields `['Satellite', 'Start', 'End', 'Density']`; `.prj` `GCS_WGS_1984` |
| NOAA HMS Smoke (Dec 7 populated) | `https://satepsanone.nesdis.noaa.gov/pub/FIRE/web/HMS/Smoke_Polygons/Shapefile/2026/12/hms_smoke20261207.zip` | `50,153 bytes` · `9748ba0d306889f5dc7fe573fb71a82531ef827bda6ec1707079e9a79d041306` | `105` features (`Light: 64`, `Medium: 37`, `Heavy: 4`); `bbox=(-126.52412, 9.34794, -78.07599, 46.90157)`; `sample[0]` `GOES-WEST`, `2026341 1300`–`1600`, `Light` |
| NOAA HRRR-Smoke `MASSDEN` (`NOMADS` & `GCP`) | `.../hrrr.20261208/conus/hrrr.t13z.wrfsfcf01.grib2` (`Range: bytes=50295071-51273397`, `.idx` line `76`) | `978,327 bytes` (`206`) · `f4f1f471adfd6a2220b0f858658c8f500797abca42cc8b2736b44bb0d7391d77` | `lambert` `(1059, 1799)` (`1,905,141` pts); `discipline=0, parameterCategory=20, parameterNumber=0, scaledValue=8`; `valid_time=2026-12-08T14:00:00Z`; `min=1.039e-25`, `max=2.098e-07 kg/m³` (**`209.812 µg/m³`**); `.idx` lines `108` (`AOTK`) & `109` (`COLMD` on `entire atmosphere (considered as a single layer)`) also verified |

## Hosted replay

- Replay after `python -m pip install -q pyshp cfgrib eccodes`. Use `eccodes` Section 4 triplet matching (`discipline=0, parameterCategory=20, parameterNumber=0`) alongside `.idx` strings when ecCodes reports `shortName='unknown'`.
- For keyless geostationary `2 km` **GOES-19 `ABI-L2-FDCC`** active fire `Mask`/`Power`/`Temp`, **`ABI-L2-LSTC`** skin temperature, **`ABI-L2-AODC`** (`550 nm` `DQF 0/1/2` filtering), and **`NASA AERONET v3`** ground sun-photometer validation, pair with [satellite fire, LST, and AOD](../../satellite-fire-lst-and-aod/SKILL.md).
- For **NOAA NCEP UFS-AQM (`Grid 227` raw vs. `_bc`, `ecCodes`)**, **2024 Revised EPA `PM₂.₅` AQI (`<= 9.0` Good)**, **NOAA `GEFS-Aerosols` `AOD`/dust**, **Canada `ECCC AQHI`**, and **Finland `FMI AQ WFS`**, pair with [air quality forecasts and dust](../../air-quality-forecasts-and-dust/SKILL.md).
- Pending authenticated API checks: NASA FIRMS (`MAP_KEY`), EPA AirNow (`API_KEY`), and Copernicus ADS (`ads.atmosphere.copernicus.eu`).
- For runnable HMS GeoJSON intersection, HRRR-Smoke `.idx` / `MASSDEN` (`* 1e9`) decoders, and AirNow auth guards, see [smoke and air-quality Python recipes](smoke-aq-recipes.md).
