# Reanalysis and Gridded Climate Dataset Sources

Verified CONUS and global daily climate grids, CHIRPS v3.0 GeoTIFFs, NOAA PSL CPC Unified Precipitation, PRISM, and reanalysis routes.

## Provider Catalog

| Producer & Product | Coverage & Variables | Access, Archive & Reuse Terms | Verification (Dec 8, 2026) | Key Pitfalls |
| --- | --- | --- | --- | --- |
| **NOAA NCEI nClimGrid-Daily** ([Product Page](https://www.ncei.noaa.gov/products/land-based-station/nclimgrid-daily) · [2026 Grids](https://www.ncei.noaa.gov/data/nclimgrid-daily/access/grids/2026/) · [AWS Listing](https://noaa-nclimgrid-daily-pds.s3.amazonaws.com/?list-type=2&prefix=v1-0-0/grids/2026/&max-keys=5)) | CONUS ~5 km (`596×1385`) daily `tmin`, `tmax`, `tavg` (`°C`), `prcp` (`mm`) from 1951–present | Anonymous HTTPS & AWS S3 (`noaa-nclimgrid-daily-pds`); monthly NetCDF4; U.S. Public Domain | **Decoded** (`202611-scaled` & `202612-prelim`) | Current-month `-prelim.nc` allocates all days of the month with trailing future days fully masked (`idx -1` empty!) |
| **UCSB CHIRPS v3.0** ([CHIRPS v3 Portal](https://www.chc.ucsb.edu/data/chirps3) · [2025 Daily `rnl` GeoTIFFs](https://data.chc.ucsb.edu/products/CHIRPS/v3.0/daily/final/rnl/2025/)) | `60°S–60°N` `0.05°` (`2400×7200`) daily rainfall (`mm/day`) blending IR + gauge stations | Anonymous HTTPS GeoTIFFs; 1981–present; Open public data (attribute CHC/UCSB) | **Decoded** (`2025.01.22.tif`) | **`src.nodata = None`** in GeoTIFF tag while ocean/masked cells hold **`-9999.0`**; older `CHIRPS-2.0/global_daily/netcdf/p05/` path returned `404` |
| **NOAA PSL CPC Global Unified Precip** ([CPC Global Dir](https://downloads.psl.noaa.gov/Datasets/cpc_global_precip/)) | Global land `0.5°` gauge-interpolated daily precipitation (`precip.YYYY.nc`) | Anonymous HTTPS NetCDF (`~58 MB/yr`, 1979–present); U.S. Public Domain | **Endpoint & HEAD checked** | Land-only analysis; gauge density drops sharply in sparse regions |
| **OSU PRISM Climate Group** ([PRISM Portal](https://prism.oregonstate.edu/)) | CONUS 800 m / 4 km daily & monthly `ppt`, `tmin`, `tmax`, `tmean`, `tdmean`, `vpd` | Anonymous HTTPS web services & bulk downloads; Oregon State PRISM attribution/terms | **Documented / HTTP 200** | Topographic regression weights differ from simple IDW grids; review redistribution terms for commercial pipelines |
| **Global/Regional Reanalyses (`ERA5`, `CERRA`, `BARRA2`, `JRA-3Q`, `MERRA-2`)** ([ERA5 data](../../era5-reanalysis-data/SKILL.md) · [Weather model runs](../../weather-model-runs/SKILL.md)) | 3D/surface hourly to monthly reanalyses | Keyless `ARCO-ERA5` GCS & `NSF NCAR` S3 + CDS (`ERA5`/`ERA5-Land`/`CERRA`, CC BY 4.0), NCI THREDDS (`BARRA-R2`, CC BY 4.0), DIAS/NCAR (`JRA-3Q`, CC BY-NC-SA 4.0), GES DISC (`MERRA-2`) | **Decoded** (`ERA5` ARCO & NCAR verified Dec 9; `BARRA-R2` Dec 8) | Track `ERA5T` (`expver=0005`) vs final `0001`, 1-h vs `00Z` cumulative resets, and non-commercial flags (`JRA-3Q`) |

## Verified Samples (December 8, 2026)

| Product | Exact Checked URL / File | Size & SHA-256 | Decoded Grid & Checks |
| --- | --- | --- | --- |
| NOAA nClimGrid `scaled` | `https://www.ncei.noaa.gov/data/nclimgrid-daily/access/grids/2026/ncdd-202611-grd-scaled.nc` | `58,809,195 bytes` · `3c54fd3240dfda654d92821fab8a2f4ccf85a5131fdb4d97b9263e5121f93b52` | `(30, 596, 1385)`, `30/30` populated; day `30` `tavg=[-13.02, 24.90] °C`, `prcp=[0.00, 62.86] mm` |
| NOAA nClimGrid `prelim` | `https://www.ncei.noaa.gov/data/nclimgrid-daily/access/grids/2026/ncdd-202612-grd-prelim.nc` | `12,305,271 bytes` · `1da574bc57267667375d915663dc681ebfcde3737ce3f6dad2bdf1be040edf2a` | `(31, 596, 1385)`, `4/31` populated (`idx=3` max populated; days `5–31` masked); `tavg=[-8.95, 27.52] °C`, `prcp=[0.00, 79.81] mm` |
| UCSB CHIRPS v3.0 TIF | `https://data.chc.ucsb.edu/products/CHIRPS/v3.0/daily/final/rnl/2025/chirps-v3.0.rnl.2025.01.22.tif` | `13,161,856 bytes` · `1e6feeefd5e89a5b2502b05fa6e862871209cfd0f9e005ff786b653dc21dd866` | `EPSG:4326`, `(2400, 7200)` `0.05°`, `src.nodata=None`, valid ocean sentinel `-9999.0`, `2,280,474` positive cells up to `170.94 mm/day` |
| NOAA PSL `precip.2026.nc` | `https://downloads.psl.noaa.gov/Datasets/cpc_global_precip/` | `Content-Length: 58,412,544` (`HEAD` + dir `200`) | Active `precip.2025.nc` & `precip.2026.nc` verified |

## Hosted replay

- Replay after `python -m pip install -q netCDF4 rasterio numpy`. Mask `-9999.0` explicitly on CHIRPS GeoTIFFs and check populated timestep masks before indexing `-prelim.nc` NetCDFs. For standalone Python helpers covering `nClimGrid` `-prelim` scans, `CHIRPS v3.0` masking, `BARRA-R2` THREDDS paths, and `cos(lat)` spatial means, see [reanalysis and gridded recipes](reanalysis-recipes.md).
- **Verified Dec 9, 2026 CPC Unified & OSU PRISM 4 km replays (`netCDF4 1.7.5.1.post1`, `rasterio 1.5.2`):**
  - **CPC US Unified (`precip.V1.0.2026.nc`, `8,453,330 B`, SHA-256 `40e8467e93ea1c40...`):** Shape `(342, 120, 300)`, `342/342` populated days; index `341` has **`13,626` valid land cells** peaking at **`54.43 mm`** (`±0.01 mm` tolerance; ocean masked cleanly).
  - **CPC Global Unified (`precip.2026.nc`, `58,588,860 B`, SHA-256 `f2c7b4bf86107613...`):** Shape `(341, 360, 720)`, latest populated global day peaks at **`518.94 mm`** (keep land mask distinct from `0.0 mm`).
  - **OSU PRISM 4 km Daily (`prism_ppt_us_25m_20261208.zip` -> `.tif`, `1,006,786 B`, SHA-256 `c75bd4ca65b9f387...`):** `EPSG:4269`, `(621, 1405)`, explicit `nodata = -9999.0`, **`481,631` valid CONUS cells** peaking at **`93.438 mm`**.
- For CMIP6 future projections (`s3://nex-gddp-cmip6` `_v2.0.nc`, `360_day` vs `proleptic_gregorian` calendars, and `s3://cmip6-pds`) and NOAA Atlas 14 PDS/AMS extreme rainfall IDF tables (`fe_text.csv` vs `fe_text_mean.csv`), see [climate projections and CMIP6](../../climate-projections-and-cmip6/SKILL.md).
