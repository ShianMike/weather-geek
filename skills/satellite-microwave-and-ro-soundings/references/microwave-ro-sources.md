# Satellite microwave, GNSS-RO, and ocean wind sources

Active endpoints, file layouts, and retired-path checks refreshed on December 8, 2026.

## Active data routes

| Dataset | Access route & format | Key parameters / flags | Link |
| --- | --- | --- | --- |
| NOAA-21 `ATMS-SDR` & `GEO` | Keyless AWS S3 HDF5 (`s3://noaa-nesdis-n21-pds`, U.S. public domain) | `(scans, 96, 22)` `uint16` `BrightnessTemperature` (`>=65528` fill) + `BrightnessTemperatureFactors` | [NOAA JPSS AWS](https://registry.opendata.aws/noaa-jpss/) |
| NOAA-21 `NUCAPS-EDR` | Keyless AWS S3 NetCDF4 (`NUCAPS-EDR/YYYY/MM/DD/`) | `2D` `(120, 100)` `Pressure` (`-9999.0` below surface), `Temperature`, `H2O_MR`, `Quality_Flag` (`0` = pass) | [NOAA JPSS AWS](https://registry.opendata.aws/noaa-jpss/) |
| UCAR CDAAC `COSMIC-2` `wetPf2` | Keyless HTTPS `.tar.gz` (`level2/YYYY/DOY/`, ~1-day NRT lag) | NetCDF3/4 profiles (`MSL_alt`, `Temp`, `temp_dry`, `Pres`, `pres_dry`, `Vp`, `sph`, `rh`); split string attrs on `","` | [UCAR COSMIC-2 NRT](https://data.cosmic.ucar.edu/gnss-ro/cosmic2/nrt/) · [COSMIC-2 2026 Archive](https://data.cosmic.ucar.edu/gnss-ro/cosmic2/nrt/level2/2026/) |
| NOAA NCEI Blended Seawinds v2.0 | Keyless HTTPS NetCDF4 (`access/nrt/wind/2024/`) | `u_wind`, `v_wind` (`-9999.0`), `mask` (`{0,1,2,6}`), `(4, 1, 719, 1440)` | [Blended Sea Winds Product](https://www.ncei.noaa.gov/products/blended-sea-winds) · [NRT Winds Dir](https://www.ncei.noaa.gov/data/blended-global-sea-surface-wind-products/access/nrt/wind/) |
| NOAA CoastWatch ERDDAP Winds | Keyless ERDDAP `griddap` NetCDF/JSON (`noaacwBlendedWinds6hr`) | Subsets `u_wind`, `v_wind`, `mask` (`2026-10-29T18:00Z` checked) | [CoastWatch `noaacwBlendedWinds6hr`](https://coastwatch.noaa.gov/erddap/info/noaacwBlendedWinds6hr/index.json) · [NOAA ASCAT](https://manati.star.nesdis.noaa.gov/datasets/ASCATData.php) |

## Decoded verification notes & retired mirrors (December 8, 2026)

- **ATMS & NUCAPS:** `SATMS_j02` (`145,061 B`, `0997ca5860ba`) + `GATMO_j02` (`115,551 B`, `0f2eb90d960b`) calibrated cleanly (`Ch 1 = 157.32 K` median; `Ch 18 = 261.33 K`); `NUCAPS-EDR_v3r2` (`3,725,556 B`, `8034a0f7799f`) gave `107` `QF=0` vs `13` `QF=1` retrievals.
- **COSMIC-2:** `2026/342/` returned `HTTP 404` while `2026/341/wetPf2_nrt_2026_341.tar.gz` (`156,722,673 B`, `4b174f81f230`, `4,671` profiles) decoded cleanly once temporary NetCDF files (`tempfile`) and comma-split string attributes were used. Also `s3://noaa-nesdis-cosmic2-pds` returned `HTTP 404`.
- **Blended Winds retired slugs:** `https://www.ncei.noaa.gov/data/blended-global-sea-surface-wind-products/access/winds/6-hourly/`, `s3://noaa-ncei-nbs-pds`, and `coastwatch.pfeg.noaa.gov/erddap/info/ncdcOw6hr/index.json` all returned `HTTP 404` on December 8, 2026 (verification: `NBS v2.0` `17,484,191 B`, SHA-256 `34676f808a59...`; ERDDAP `789,012 B`, SHA-256 `9ee0c25bfbde...`).

See also: [microwave, RO, and ocean wind Python recipes](microwave-ro-recipes.md).
