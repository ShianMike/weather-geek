# Urban heat island, degree days, and energy weather sources

Verified NOAA CPC, NCEI, RTMA, IEM, and European health-weather routes checked on December 8, 2026.

## Verified sources

| Source | Access & format | Verified parameters / notes | Link |
| --- | --- | --- | --- |
| NOAA CPC Weighted Degree Days | Keyless HTTPS pipe-delimited ASCII (`2026/`, U.S. public domain) | `Population`, `UtilityGas`, `Electricity`, `StatesCONUS` Heating/Cooling (`base 65 °F`, `341` cols) | [CPC Degree Days Overview](https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/cdus/degree_days/) · [CPC 2026 Weighted Data](https://ftp.cpc.ncep.noaa.gov/htdocs/degree_days/weighted/daily_data/2026/) |
| NOAA NCEI 1991–2020 Daily Normals | Keyless HTTPS station CSV (`366` rows) | `DLY-HTDD`/`CLDD` across bases `40–72 °F`, direct decimal `°F-d`, `'X'` zero flag | [NCEI Daily Normals Directory](https://www.ncei.noaa.gov/data/normals-daily/1991-2020/access/) |
| NOAA NCEP RTMA `2.5 km` | Keyless NOMADS GRIB2 + `.idx` (`*.grb2_wexp`) + AWS `noaa-rtma-pds` | `(1597, 2345)` CONUS `2dvaranl_ndfd` (`t2m`, `u10/v10`) & `2dvarerr_ndfd` (`±K` error) | [NOMADS RTMA directory](https://nomads.ncep.noaa.gov/pub/data/nccf/com/rtma/prod/) · [RTMA AWS Bucket](https://noaa-rtma-pds.s3.amazonaws.com/?list-type=2&delimiter=/&max-keys=10) |
| IEM ASOS/AWOS Archive | Keyless CSV request API | `tmpf` with `'M'`/`'T'` strings and configurable local time zone (`tz`) | [IEM ASOS Request](https://mesonet.agron.iastate.edu/request/download.phtml) |
| DWD Open Data Pollen Index | Keyless JSON (`s31fg.json`, DWD Open Data) | `27` German regions, `8` pollen types (`0`–`3` & `-1` categories) | [DWD Pollen `s31fg.json`](https://opendata.dwd.de/climate_environment/health/alerts/s31fg.json) |

## Decoded checks & format traps (December 8, 2026)

- **CPC vs. fuel weights (`2026-12-06`):** `UtilityGas.Heating.txt` (`11,336 B`, `c0d8244bc3c6`, `CONUS=16`), `Population.Heating.txt` (`11,293 B`, `8ac844078bf2`, `CONUS=14`), and `Electricity.Heating.txt` (`11,217 B`, `9f097ba51ce1`, `CONUS=9`) quantify regional heating-fuel differences; `Population.Cooling.txt` (`10,649 B`, `7048256e8c70`) gave `1`.
- **RTMA file naming & splitting:** `2dvaranl_ndfd.grb2_wexp` (`17,789,150 B` Range, `8e5f94c46c5f`) + `2dvarerr_ndfd.grb2_wexp` (`4,213,274 B`, `806518d332cd`) span `(1597, 2345)`. `cfgrib` separates `2 m` `t2m` from `10 m` `u10/v10` into distinct datasets.
- **IEM ASOS UHI & DWD Pollen (Dec 8, 2026 CPU):** `NYC` vs `MGJ` July 2026 (`429,911 B`, SHA-256 `dadfc8e4833a...`) showed `+4.24 °C` nocturnal UHI vs `+0.13 °C` daytime and `+51%` higher `CDD65`. `DWD s31fg.json` (`15,986 B`, SHA-256 `5150c1445fed...`) decoded `27` regions cleanly.

For standalone Python CPC fuel-weighted HDD/CDD parsing, NCEI `USW00094728.csv` multi-base normals decoding, RTMA `cfgrib` level-split & `anl`/`err` significance testing, and paired ASOS `ΔT_min` helpers, see [UHI and energy recipes](uhi-energy-recipes.md).
