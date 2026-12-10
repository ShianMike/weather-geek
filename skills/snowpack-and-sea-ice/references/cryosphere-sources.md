# Cryosphere, Snowpack, and Sea-Ice Sources

Verified NSIDC Sea Ice Index, NOAA NOHRSC SNODAS, USDA SNOTEL AWDB, USNIC IMS, and EUMETSAT OSI SAF routes.

## Provider Catalog

| Producer & Product | Coverage & Variables | Access, Archive & Reuse Terms | Verification (Dec 8, 2026) | Key Pitfalls |
| --- | --- | --- | --- | --- |
| **NSIDC NOAA Sea Ice Index v4.0 (`G02135`)** ([Product Page](https://nsidc.org/data/g02135) · [North Daily Dir](https://noaadata.apps.nsidc.org/NOAA/G02135/north/daily/data/)) | Arctic & Antarctic daily/monthly sea-ice extent & area (`10^6 km²`, 1978–present) | Anonymous HTTPS CSV & PNGs; U.S. Public Domain | **Decoded** (`N_` & `S_` CSVs) | First **2 lines** are headers; read whitespace-padded CSV columns carefully and monitor `Missing` & `Source Data` (AMSR2 vs SSMIS) |
| **NOAA NOHRSC SNODAS (`G02158`)** ([Product Page](https://nsidc.org/data/g02158) · [Dec 2026 Masked Dir](https://noaadata.apps.nsidc.org/NOAA/G02158/masked/2026/12_Dec/)) | CONUS 1 km daily modeled `SWE` (`1034`), Snow Depth (`1036`), snowmelt, precip (`2003–present`) | Anonymous HTTPS `.tar` archives; U.S. Public Domain | **Decoded** (`SNODAS_20261208.tar`) | Both `.txt.gz` and `.dat.gz` inside `.tar` are gzipped; unpack binary as big-endian `>i2` (`mm` = `Meters / 1000`), mask `-9999`, check `32767` cap |
| **USDA NRCS SNOTEL AWDB REST API** ([Swagger Docs](https://wcc.sc.egov.usda.gov/awdbRestApi/swagger-ui/index.html)) | Western U.S. & Alaska mountain stations (`*:ST:SNTL`); daily/hourly `WTEQ`, `SNWD`, `PREC`, `TAVG` | Anonymous HTTPS REST JSON; USDA Public Domain | **Decoded on the tested Linux host** (`*:CO:SNTL`, `1344:CO:SNTL`) | Timed out locally on Windows while succeeding `HTTP 200`; units are **inches (`in`)** for `SNWD`/`WTEQ` |
| **USNIC IMS Daily Northern Hemisphere Snow/Ice (`G02156`)** ([USNIC IMS](https://usicecenter.gov/Products/ImsHome) · [NSIDC `G02156`](https://noaadata.apps.nsidc.org/NOAA/G02156/)) | Northern Hemisphere `1 km`, `4 km`, `24 km` categorical surface cover (sea, land, sea ice, snow) | Anonymous HTTPS ASCII/GeoTIFF/NetCDF; U.S. Public Domain | **Documented / Dir HTTP 200** | Categorical mask codes (open water / snow-free land / sea ice / snow cover), not physical snow depth |
| **EUMETSAT OSI SAF** ([OSI SAF Portal](https://osi-saf.eumetsat.int/)) | Global & polar sea-ice concentration, edge, type, drift & SST (NetCDF/EUMDAC) | Open EUMETSAT/OSI SAF FTP/THREDDS & Data Store; EUMETSAT Open Policy | **Documented / HTTP 200** | Check sensor algorithm & land-spillover coastal masks across hemisphere products |

## Verified Samples (December 8, 2026)

| Product | Exact Checked URL / Member | Size & SHA-256 | Decoded Checks & Units |
| --- | --- | --- | --- |
| NSIDC Sea Ice `North` v4.0 | `https://noaadata.apps.nsidc.org/NOAA/G02135/north/daily/data/N_seaice_extent_daily_v4.0.csv` | `1,920,595 bytes` · `d7d1f24e7dbcc98a590b5ecb71f94b72cc33fcee31dc523c0b471ef70550ef9a` | `15,926` lines; latest `2026-12-07`: `Extent = 10.283 × 10^6 km²`, `Missing = 0.000`, `AMSR2 v2.0` |
| NSIDC Sea Ice `South` v4.0 | `https://noaadata.apps.nsidc.org/NOAA/G02135/south/daily/data/S_seaice_extent_daily_v4.0.csv` | `1,842,399 bytes` · `0adb68cba7c4cc4533ae95e8d55022caa5b5cc6d5898b3845134dfc6eb17f120` | `15,926` lines; latest `2026-12-07`: `Extent = 10.874 × 10^6 km²`, `Missing = 0.000`, `AMSR2 v2.0` |
| NOHRSC SNODAS Daily Tar | `https://noaadata.apps.nsidc.org/NOAA/G02158/masked/2026/12_Dec/SNODAS_20261208.tar` | `14,878,720 bytes` · `4ad408dc0b55a9d3fb37a667ec8bf950aeb0759734570de5d7bf687a79925c6a` | `16` members; SWE (`1034`, `2,052,128 B` gz): `(3351, 6935) >i2`, `nodata=-9999`, `p99.9=233.0 mm` (`15` cells at `32767`); Snow Depth (`1036`, `3,255,391 B` gz): `p99.9=853.0 mm` (`31` cells at `32767`) |
| USDA SNOTEL AWDB (Linux) | `https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1/data?stationTriplets=1344:CO:SNTL&elements=WTEQ,SNWD&duration=DAILY&beginDate=2026-12-01&endDate=2026-12-08` | `977 bytes` (`stations` CO = `50,878 bytes`, `200`) | `118` active `*:CO:SNTL` stations; `Alta Lakes` (`11,290 ft`) on `2026-12-07`: `SNWD=31 in`, `WTEQ=7.3 in` |

## Hosted replay

- Replay using standard `tarfile`, `gzip`, `numpy` (`>i2`), and `json` plus `rasterio`/`netCDF4` for USNIC IMS and OSI SAF. Run `wcc.sc.egov.usda.gov` queries on the tested Linux host if your local firewall drops long-polling NRCS API handshakes.
- **Verified Dec 9, 2026 USNIC IMS 4 km & EUMETSAT OSI SAF replays (`rasterio 1.5.2`, `netCDF4 1.7.5.1.post1`):**
  - **USNIC IMS `G02156` 4 km (`ims2026342_4km_GIS_v1.3.tif.gz`, `446,254 B`, SHA-256 `5843351c7b250e8f...`):** Categorical `(6144, 6144)` NH polar stereographic mask decoding exact pixel counts: `{0 (outside): 10,122,123, 1 (open water): 17,575,478, 2 (snow-free land): 6,743,593, 3 (sea ice): 627,441, 4 (snow cover): 2,680,101}`.
  - **OSI SAF NH Sea-Ice Concentration (`ice_conc_nh_polstere-100_multi_202612081200.nc`, `9,408,574 B`, SHA-256 `258a6b134bece747...`):** `(1120, 760)` 10 km polar stereographic grid; **`423,730` valid pixels** (`99,493 >= 15%` ice concentration) paired with categorical `status_flag` values `[0, 2, 4, 6, 14, 18, 20, 22]` (land/coast spillover/open-water masking).
- For operational winter storm impacts (`outlooks/wpc_wssi/MapServer`), NOHRSC `sfav2` `4 km` snowfall analyses (`m`), NBM probabilistic snow/ice (`ASNOW`/`FICEAC`/`SNOWLVL`), and GFS `CSNOW`/`CFRZR`/`CICEP` masks alongside bulk `SNOD`/`WEASD` (`9.56` median pack SLR), see [winter weather and icing](../../winter-weather-and-icing/SKILL.md). For U.S./Canadian alpine avalanche advisories (`NAC` `91` zones & `AvCan` `alp`/`tln`/`btl`), `HRRR` `HGT:0C` sub-terrain `0.0 gpm` traps, `700 hPa` ridge winds, and elevation-pair SNOTEL inversions, see [mountain meteorology and avalanche weather](../../mountain-meteorology-and-avalanche-weather/SKILL.md). For standalone Python NSIDC CSV, SNODAS `>i2`, and SNOTEL parsing helpers, see [cryosphere recipes](cryosphere-recipes.md).
