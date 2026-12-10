# Subseasonal and Seasonal Outlook Sources

Verified NOAA CPC GIS outlooks, MJO index archives, NOAA CFSv2 GRIB2 cloud subsets, and ECMWF/Copernicus seasonal routes.

## Provider Catalog

| Producer & Product | Coverage & Observable | Access, Archive & Reuse Terms | Verification (Dec 8, 2026) | Key Pitfalls |
| --- | --- | --- | --- | --- |
| **NOAA CPC 6–10 Day, 8–14 Day, Week 3–4 & Seasonal Outlooks** ([6–10 Day](https://www.cpc.ncep.noaa.gov/products/predictions/610day/) · [8–14 Day](https://www.cpc.ncep.noaa.gov/products/predictions/814day/) · [Week 3–4](https://www.cpc.ncep.noaa.gov/products/predictions/WK34/) · [Long-Range](https://www.cpc.ncep.noaa.gov/products/predictions/long_range/) · [GIS Archive](https://ftp.cpc.ncep.noaa.gov/GIS/us_tempprcpfcst/)) | U.S. (CONUS + AK) tercile probability shifts (`Above`/`Below`/`Normal`/`EC`) in Shapefile `.zip` (`NAD83`) & KML | Keyless HTTPS FTP-directory downloads; U.S. public domain | **Decoded** (`610temp_latest.zip`, `814temp_latest.zip`, `seasprcp_latest.zip` Leads 1 & 10) | `EC` (`33%` Equal Chances) is no-tilt climatology, NOT `Normal`; `seasprcp_latest.zip` bundles `14` leads so don't open first alphabetical `.shp` (`lead10`) blindly |
| **MJO Phase & Amplitude Indices (`PSL OMI`, `CPC MJO`, `BoM RMM`)** ([NOAA PSL OMI](https://psl.noaa.gov/mjo/mjoindex/omi.1x.txt) · [CPC MJO Portal](https://www.cpc.ncep.noaa.gov/products/precip/CWlink/MJO/mjo.shtml) · [CPC Daily MJO ASCII](https://www.cpc.ncep.noaa.gov/products/precip/CWlink/daily_mjo_index/proj_norm_order.ascii) · [BoM RMM](https://www.bom.gov.au/climate/mjo/graphics/rmm.74toRealtime.txt)) | Global daily MJO indices (`OMI`/`ROMI`/`RMM1`/`RMM2`, phase `1–8`, amplitude `>= 1.0` active) | Keyless HTTPS ASCII text; U.S. public domain / BoM attribution | **Decoded** (tail-date audit completed Dec 8, 2026) | BoM `rmm.74toRealtime.txt` stopped on **`2024-02-24`**, `romi.1x.txt` stopped on **`2023-08-23`**, and legacy CPC `CLIVAR`/`obs_data` RMM links returned `404`; `omi.1x.txt` reached `2026-06-24` |
| **NOAA CFSv2 GRIB2 (`AWS` & `NOMADS`)** ([CFSv2 AWS Bucket](https://noaa-cfs-pds.s3.amazonaws.com/?list-type=2&max-keys=5) · [NOMADS CFS](https://nomads.ncep.noaa.gov/pub/data/nccf/com/cfs/prod/)) | Global coupled seasonal forecasts (`6hrly_grib_01`, `monthly_grib_01`), `0.9375°` Gaussian (`384×190`) | Keyless AWS S3 (`noaa-cfs-pds`) & NOMADS `.grb2.idx` HTTP `Range`; U.S. public domain | **Decoded** (`flxf2026120800.01...grb2` `TMP 2m`) | Operational cycles span 4 runs/day out to 9 months; match exact `flxf`/`pgbf` file & `.idx` byte range |
| **ECMWF SEAS5 & Copernicus CDS** ([ECMWF SEAS5 2 m Chart](https://charts.ecmwf.int/products/seasonal_system5_standard_2mtm) · [CDS Seasonal Monthly](https://cds.climate.copernicus.eu/datasets/seasonal-monthly-single-levels)) | Global `1°` ensemble seasonal anomalies (`51` real-time members, 7 months ahead) | Charts public; CDS API GRIB/NetCDF requires free CDS credentials (**CC BY 4.0**) | **Documented / HTTP 200** | Programmatic multi-member GRIB/NetCDF downloads require CDS API setup |

## Verified Samples (December 8, 2026)

| Sample | Exact Size & SHA-256 | Decoded Checks & Metadata |
| --- | --- | --- |
| **CPC `610temp_latest.zip`** | `3,358,288 B` · `ce516e886cb8c79283564470e782e26bd2b98b28decb08e8bdf9e92f45f11e30` | `25` polygons (`2026-12-13` to `2026-12-17`): `Above: 14`, `Below: 8`, `Normal: 3` (`Prob=36%`) |
| **CPC `seasprcp_latest.zip` (`lead1_DJF_prcp.shp`)** | `50,717,058 B` · `c8ce00672227270275ffae22904b782a5ad5fd0803e66557ee076a0c396f5687` | `14` leads bundled; `lead1_DJF_prcp` (`DJF 2026-2027`): `21` shapes (`Above: 8`, `Below: 9`, **`EC: 4` @ `33%`**) |
| **BoM `rmm.74toRealtime.txt`** | `2,597,997 B` · `4e5757c7104ca3063a051bb6fa8f7ffd56e81a01bcc3b67c0fe4bf720761af11` | `18,166` rows (`290` `999` missing), latest date **`2024-02-24`** (`RMM1=-0.00315`, `RMM2=0.12846`, `phase=7`, `amp=0.12850`) |
| **NOAA PSL `omi.1x.txt` & CPC `proj_norm_order.ascii`** | `452,893 B` (`52b5d504...`) & `354,323 B` (`751530fa...`) | `omi.1x.txt`: `12,959` rows through **`2026-06-24`** (`amp=0.40105`); CPC ASCII: `3,579` lines to `2026` (`*****` blanks) |
| **CFSv2 `flxf2026120800.01.2026120800.grb2` (`Range 2027315-2109607`)** | `82,293 B` (`206`) · `31a5adc14962315f515255dfb181c3f9b628d52b38cbc6eaf9cc37996260a128` | `.idx` line `37` `:TMP:2 m above ground:anl:`, `(384 × 190)` Gaussian, `2t = 233.811–313.957 K` |

## Hosted replay

- Replay after `python -m pip install -q pyshp cfgrib eccodes numpy`.
- Always specify exact `lead<N>_<SEAS>_*.shp` inside CPC seasonal `.zip` files and inspect tail dates on MJO ASCII feeds before assuming real-time updates. For standalone Python CPC `EC`/`Normal` decoders, PSL OMI `(PC2, -PC1)` phase rotation, frozen BoM RMM guards, and CFSv2 `.idx` byte-range helpers, see [S2S outlook recipes](s2s-outlook-recipes.md).
