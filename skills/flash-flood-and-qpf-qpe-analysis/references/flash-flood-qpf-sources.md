# Flash flood, QPE, and QPF sources

| Producer & product | Grid, units & cadence | Verified sentinels & pitfalls | Access & reuse terms |
| --- | --- | --- | --- |
| **NOAA MRMS `FLASH` (`s3://noaa-mrms-pds`)** | CONUS `1 km` (`3500×7000`): CREST streamflow (`m³/s/km²`), soil sat (`%`), ARI, FFG ratio | `ecCodes` reports `unknown`/`unknown` with `bitmapPresent=0`; **no-coverage encodes as `-999.0`** (`vs. -3.0` on QPE!). | Keyless AWS S3 (.grib2.gz); U.S. public domain. [NOAA MRMS AWS](https://registry.opendata.aws/noaa-mrms-pds/) · [MRMS GRIB2 Tables](https://www.nssl.noaa.gov/projects/mrms/operational/tables.php) |
| **NOAA MRMS `MultiSensor_QPE_Pass2` vs. `RadarOnly_QPE`** | CONUS `1 km` hourly QPE (`mm`) | Pair on identical `YYYYMMDD-HHMMSS`; mask `-3.0` separately (`RadarOnly` excludes `8.36M` vs. `1.51M` cells). | Keyless AWS S3; U.S. public domain. [NOAA MRMS AWS](https://registry.opendata.aws/noaa-mrms-pds/) |
| **NCEP Stage IV `4 km` (`pcpanl/prod/`)** | CONUS `4 km` (`881×1121` `polar_stereographic`), `tp` (`kg m⁻²` = `mm`), `0-1h` | Uses GRIB2 `bitmapPresent=1` (`474,490` of `987,601` cells unmasked); check regional RFC latency. | Keyless NOMADS; U.S. public domain. [NCEP Stage IV NOMADS](https://nomads.ncep.noaa.gov/pub/data/nccf/com/pcpanl/prod/) |
| **NOAA WPC `5km_qpf` & `wpc_qpf/MapServer`** | CONUS `5 km` (`689×1073` `lambert`, `mm`) & vector polygons (`Inches`) | `5km_qpf` GRIB1 encodes dry zeros as **`-0.01 mm`** (`clamp >= 0`); MapServer `Layer 0` returns `0` features (use `Layer 1+`). | Keyless HTTPS & ArcGIS REST; U.S. public domain. [WPC 5km QPF](https://ftp.wpc.ncep.noaa.gov/5km_qpf/) · [WPC QPF MapServer](https://mapservices.weather.noaa.gov/vector/rest/services/precip/wpc_qpf/MapServer?f=json) |

## Verified decodes (December 8, 2026)

| Source & file | Size & SHA-256 prefix | Decoded stats & sentinels |
| --- | --- | --- |
| **MRMS `FLASH_CREST_MAXUNITSTREAMFLOW` (`15:30Z`)** | `2,446,630 B` (`.gz`) · `8e2989ef438b` | `(3500, 7000)`: `15,684,594` `-999.0` cells; `8,815,406` valid (`2,394,292 > 0`), `p95=0.3`, `max=24.3 m³/s/km²`. |
| **MRMS `FLASH_CREST_MAXSOILSAT` (`15:30Z`)** | `6,961,225 B` (`.gz`) · `695c81b6b0b6` | `8,815,406` valid (`8,461,632 > 0`): `p50=49.0%`, `p95=87.0%`, `max=100.0%`. |
| **MRMS `FLASH_QPE_ARI01H` & `FFG01H` (`06:38Z`)** | `50,846 B` (`909c16b620b2`) & `62,722 B` (`01d3158ab603`) | `ARI01H`: `8,381,525` valid (`0 > 0`); `FFG01H`: `8,761,212` valid (`31,612 > 0`, `max=30.0`). |
| **Paired MRMS `MultiSensor_Pass2` vs. `RadarOnly` (`03:00Z`)** | Matched `20261208-030000` | `Pass2 max = 43.6 mm` vs. `RadarOnly max = 38.6 mm`; across `952,778` wet cells (`> 0.1 mm`), `Pass2 - RadarOnly mean = +0.909 mm` (`[-12.1, +31.2 mm]`). |
| **WPC `p24m_2026120812f168.grb` & MapServer `Layer 1`** | `252,199 B` (`4c12d02ffb42`) | `(689, 1073)` `144–168h`: `min=-0.01, p50=-0.01, p95=31.74, max=59.865 mm`; MapServer `Layer 1`: `11` polygons (`Inches`). |
| **NCEP Stage IV `st4_conus.2026120814.01h.grb2`** | `126,643 B` (`d7dd883f81ba`) | `(881, 1121)` `polar_stereographic`: `474,490` unmasked valid cells, `0.0–7.375 mm`. |

### Hosted replay

Download and `gunzip` `FLASH` CREST/ARI/FFG and matched `03:00Z` `MultiSensor` vs. `RadarOnly` QPE grids, verify `-999.0` vs. `-3.0` sentinel separation, and decode Stage IV + WPC `5km_qpf` (`-0.01` zero-floor check). See [flash-flood and QPF/QPE recipes](flash-flood-qpf-recipes.md) for standalone Python sentinel, bitmap, and `-0.01 mm` zero-jitter recipes.
