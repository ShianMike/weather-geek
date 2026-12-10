# Air quality forecasts and dust sources

Operational chemical NWP feeds, OGC/WFS air-quality endpoints, and format caveats verified on December 8, 2026.

## Verified endpoints

| Source | Access & format | Verified schema / traps | Link |
| --- | --- | --- | --- |
| NOAA NCEP UFS-AQM (`Grid 227`) | Keyless NOMADS GRIB2 (`ave_24hr_pm25`, `ave_8hr_o3`, raw + `_bc`) | `(1025, 1473)`, `missingValue=9999.0`, `pmtf` `(10**-6 g) m**-3`, `ozcon` `ppb`; decode via `eccodes` | [NOMADS AQM directory](https://nomads.ncep.noaa.gov/pub/data/nccf/com/aqm/prod/) |
| NOAA GEFS-Aerosols (`0.25°`) | Keyless AWS S3 GRIB2 + `.idx` (`s3://noaa-gefs-pds`) | `chem/pgrb2ap25/` (`32` records on `(721, 1440)`); `AOTK` has `shortName='unknown'` in `eccodes` | [NOAA GEFS AWS archive](https://registry.opendata.aws/noaa-gefs/) |
| Canada ECCC AQHI OGC API | Keyless GeoMet GeoJSON (`1–10+` Health Index) | `aqhi-observations-realtime` & `aqhi-forecasts-realtime` | [ECCC AQHI Observations](https://api.weather.gc.ca/collections/aqhi-observations-realtime/items?limit=100&f=json) · [ECCC AQHI Forecasts](https://api.weather.gc.ca/collections/aqhi-forecasts-realtime/items?limit=50&f=json) |
| Finland FMI AQ WFS | Keyless XML (`BsWfsElement`, CC BY 4.0) | `PM25_PT1H_avg`, `PM10`, `O3`, `NO2`, `AQINDEX_PT1H_avg` (`'NaN'` string when offline) | [FMI AQ Helsinki WFS](https://opendata.fmi.fi/wfs?service=WFS&version=2.0.0&request=getFeature&storedquery_id=fmi::observations::airquality::hourly::simple&place=Helsinki) |
| U.S. EPA AirNow & AQI Scale | Revised May 2024 breakpoints; API requires key | `0.0–9.0` Good, `9.1–35.4` Moderate `PM₂.₅`; `0–54` Good `O₃` `ppb` | [EPA AQI Basics](https://www.airnow.gov/aqi/aqi-basics/) · [AirNow API](https://airnowapi.org/) |

## Decoded checks & format notes (December 8, 2026)

- **UFS-AQM `cfgrib` trap:** Calling `cfgrib.open_datasets()` directly on `aqm.t06z.ave_24hr_pm25.227.grib2` raised `OutOfBoundsTimedelta: Cannot convert -7730941046400 seconds to timedelta64[ns] without overflow`. Reading directly with `eccodes` succeeded cleanly across `ave_24hr_pm25` (`3,242,371 B`, `ebeeff2aa9f6`), `_bc` (`3,505,605 B`, `d1cca6bcb1cb`), `ave_8hr_o3` (`69,436,572 B`, `ad248cfc6ebe`), and `_bc` (`75,675,707 B`, `b9f1b6be1528`), showing `10,944` CONUS cells reclassified from `<=12.0` to `Moderate` (`9.1–12.0 µg m⁻³`) under the 2024 EPA rule.
- **GEFS-Aerosols `.idx` & dust maxima:** On `f000` (`13,706,659 B` `Range`, SHA-256 `56dc08afb41b...`), `AOTK` (`550 nm` Total `max=1.944`, `Dust dry` `max=1.175`) and `PMTF`/`PMTC` (`Dust max = 390.6` / `1,829 µg m⁻³`) were separated directly via `.idx` metadata (verified Dec 8, 2026; replay with `requests`, `eccodes`, `numpy`).
- **Python recipes:** See [air quality and dust Python recipes](aq-dust-recipes.md) for 2024 EPA AQI breakpoint classifiers, `UFS-AQM` `eccodes` / `9999.0` masking, `GEFS-Aerosols` `.idx` byte selectors, and `ECCC`/`FMI` parsers.
