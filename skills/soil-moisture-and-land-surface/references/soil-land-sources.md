# Soil moisture and land-surface sources

| Producer & dataset | Coverage & vertical layer | Format, units, & sentinels | Access & terms |
| --- | --- | --- | --- |
| **NOAA USCRN (`hourly02` / `daily01`)** | ~159 U.S. climate reference sites; `5/10/20/50/100 cm` probes | Whitespace ASCII `.txt` (`HEADERS.txt`); `SOIL_MOISTURE_*` (`m³/m³`), `SOIL_TEMP_*` (`°C`); `-99.000` / `-9999.0` sentinels. | Keyless HTTPS; U.S. public domain. [USCRN Portal](https://www.ncei.noaa.gov/access/crn/) · [USCRN Headers](https://www.ncei.noaa.gov/pub/data/uscrn/products/hourly02/HEADERS.txt) · [USCRN 2026 Hourly](https://www.ncei.noaa.gov/pub/data/uscrn/products/hourly02/2026/) · [USCRN 2026 Daily](https://www.ncei.noaa.gov/pub/data/uscrn/products/daily01/2026/) |
| **USDA NRCS SCAN (AWDB REST API)** | U.S. agricultural basins; `-2`, `-4`, `-8`, `-20`, `-40 in` depths | JSON REST (`/stations`, `/data`); `SMS` (`%` volumetric), `STO` (`°F`). | Keyless HTTPS (timed out locally on Windows; `HTTP 200` on the tested Linux host); U.S. public domain. [AWDB REST Swagger](https://wcc.sc.egov.usda.gov/awdbRestApi/swagger-ui/index.html) |
| **NOAA GFS `0.25°` Land-Surface (`SOILW`/`TSOIL`)** | Global `0.25°`; `0–0.1 m` (plus deeper model layers) | GRIB2 + `.idx` byte-range; `soilw` (`Proportion`), `st` (`K`); oceans masked `NaN`. | Keyless AWS S3; U.S. public domain. [NOAA GFS AWS](https://registry.opendata.aws/noaa-gfs-bdp-pds/) |
| **NASA SMAP (`SPL3SMP_E`, `SPL4SMGP`) & NLDAS-2** | Global `9 km` (`0–5 cm` L3 / root-zone L4) & CONUS `0.125°` | HDF5 / NetCDF4 with freeze/thaw, snow, and urban retrieval flags. | Free NASA Earthdata Login required; NASA open policy. [SMAP L3](https://nsidc.org/data/spl3smp_e) · [SMAP L4](https://nsidc.org/data/spl4smgp) · [NASA NLDAS](https://ldas.gsfc.nasa.gov/nldas) |
| **ISMN (International Soil Moisture Network)** | Global harmonized in-situ validation networks | Standardized CSV/CEOP exports with harmonized QC flags (`G`, `D`, `M`). | Free ISMN registration; network attribution per dataset. [ISMN Portal](https://ismn.earth/en/) |

## Verified checks (December 8, 2026)

| Source & sample | Size & SHA-256 | Decoded soil & frozen checks |
| --- | --- | --- |
| **NOAA USCRN `CRNH0203-2026-CO_Boulder_14_W.txt`** | `2,000,068 B` · `a704f4fb96a950f51c986d4115edbfd15a10bbe0c9ddc88078b4e50a533b8b01` | `159` station files in `2026/`; `8,197` hourly rows, `10` soil columns (`5` moisture + `5` temp), `2,331` `-99.000` missing `SM5` rows, `5,866` valid rows (`3` frozen `ST5 <= 0 °C`). Sample `2026-11-27 23:00Z` thawed `SM5=0.098 m³/m³, ST5=0.1 °C`; `2026-11-28 00:00Z` `SM5=0.097 m³/m³, ST5=0.0 °C`. |
| **USDA NRCS SCAN (`*:NE:SCAN`, `2111:NE:SCAN`)** | `HTTP 200` on the tested Linux host (`Johnson Farm`) | Returned `2` Nebraska SCAN stations; `2026-12-07` daily values: `SMS:-2 = 23.8 %`, `SMS:-8 = 25.6 %`, `STO:-2 = 32 °F` (at freezing boundary). |
| **NOAA GFS `20261208/00Z` `f000` `SOILW` & `TSOIL` (`0–0.1 m`)** | `SOILW` `364,286 B` (`a4a08d9d...`) · `TSOIL` `622,520 B` (`3e31a762...`) | `(721, 1440)`: `SOILW` `350,995` valid land cells (`0.02–1.0 Proportion`, `687,245` ocean `NaN`); `TSOIL` `483,731` valid cells (`221.97–313.83 K`). **`221,704` (`63.16%`)** of valid `SOILW` land cells had `TSOIL <= 273.15 K`. |

### Hosted replay

Read `HEADERS.txt` dynamically to index USCRN soil columns rather than hardcoding column offsets, filter `-99.0` sentinels, and mask GFS `SOILW` where `TSOIL <= 273.15 K`. See [soil and land-surface recipes](soil-land-recipes.md) for standalone Python USCRN/SCAN QC, GFS frozen-soil masking, and SMAP/NLDAS-2 helpers.
