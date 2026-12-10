# Climate projections and extreme rainfall IDF sources

| Producer & archive | Coverage & variables | Format, calendar, & endpoint quirks | Access & reuse terms |
| --- | --- | --- | --- |
| **NASA NEX-GDDP-CMIP6 (`s3://nex-gddp-cmip6`)** | Global `0.25°` daily (`1950–2100`, `historical` & `SSP1-2.6/2-4.5/3-7.0/5-8.5`) | NetCDF4 (`tasmax` `K`, `pr` `kg m⁻² s⁻¹`). Prefer **`_v2.0.nc`** over unversioned files in the same key prefix; inspect `time.calendar` (`proleptic_gregorian`, `noleap`, `360_day`). | Keyless AWS S3 (`us-west-2`); NASA / CC BY-SA 4.0 GCM terms. [NEX-GDDP-CMIP6 AWS](https://registry.opendata.aws/nex-gddp-cmip6/) · [WorldClim CMIP6](https://www.worldclim.org/data/cmip6/cmip6climate.html) |
| **AWS / Pangeo CMIP6 (`s3://cmip6-pds`)** | Global native CMIP6 multi-model Zarr stores (`ScenarioMIP`, `HighResMIP`, etc.) | Zarr stores indexed by `83.97 MB` `pangeo-cmip6.csv` (`HTTP 206` capable). | Keyless AWS S3; WCRP CMIP6 terms (CC BY 4.0 for most models). [CMIP6 AWS Registry](https://registry.opendata.aws/cmip6/) · [Pangeo CMIP6 CSV Range](https://cmip6-pds.s3.amazonaws.com/pangeo-cmip6.csv) |
| **NOAA Atlas 14 PFDS CSV API** | U.S. Volumes 1–11 point IDF depths (`in`/`mm`) & intensities (`in/hr`), `5-min`–`60-day` | `fe_text.csv?...&series=pds` returns `Content-Type: text/html` CSV. For AMS (`AEP`), use **`fe_text_mean.csv?...&series=ams`** (`fe_text.csv?...&series=ams` returns `<b>ERROR input type</b>`). Excludes WA/OR/ID/MT/WY (`Error 3.0`). | Keyless HTTPS; U.S. public domain. [NOAA Atlas 14 PFDS](https://hdsc.nws.noaa.gov/pfds/) · [Boulder PDS CSV Sample](https://hdsc.nws.noaa.gov/cgi-bin/hdsc/new/fe_text.csv?lat=40.015&lon=-105.2705&data=depth&units=english&series=pds) · [Boulder AMS CSV Sample](https://hdsc.nws.noaa.gov/cgi-bin/hdsc/new/fe_text_mean.csv?lat=40.015&lon=-105.2705&data=depth&units=english&series=ams) |

## Verified local checks (December 8, 2026)

| Source & sample | Size & SHA-256 | Decoded checks & format traps |
| --- | --- | --- |
| **`ACCESS-CM2` `ssp245` `r1i1p1f1` `tasmax` `2015_v2.0.nc`** | `247,692,873 B` · `8ea2dd26f5c1469fcb30d88be1b2afd1259e78b7f0ca6297d937fed13d4b0a81` | Coexists with unversioned `2015.nc` (`244,371,963 B`). Shape `(365, 600, 1440)`, `lat [-59.875..89.875]`, `lon [0.125..359.875]`, `calendar="proleptic_gregorian"`, `units="K"`; `(39.875°N, 254.875°E)` mean `291.33 K` (`18.18 °C`), max `35.14 °C`. |
| **`UKESM1-0-LL` `ssp245` `r1i1p1f2` `tasmax` `2015_v2.0.nc`** | `244,307,225 B` · `6ff817ba4051e272dcf8689a47f08e1ece6968a252ed536b2717cb1a360df8e1` | **`calendar="360_day"` (`360` time steps)** — calendar checks are mandatory before cross-model averaging. |
| **AWS `s3://cmip6-pds/pangeo-cmip6.csv`** | `83,974,211 B` (`HTTP 206` `bytes=0-16383`) | Verified master CSV header and `CMIP6/ScenarioMIP/` S3 hierarchy. |
| **NOAA Atlas 14 Boulder (`40.015, -105.2705`, Vol 8 v2)** | PDS `4,169 B` (`5b0fc251...`) · Intensity `4,497 B` (`cf2c1a2d...`) · AMS `1,536 B` (`79e44909...`) | `24-hr` PDS `2-yr/10-yr/100-yr/1000-yr`: **`2.06 / 3.25 / 5.49 / 8.21 in`** vs AMS (`fe_text_mean.csv`) **`1.87 / 3.21 / 5.49 / 8.21 in`**. Verified Seattle `(47.6062, -122.3321)` returns `Error 3.0: Selected location is not within a project area` and `fe_text.csv?...&series=ams` returns `25 B` `ERROR input type`. |

### Hosted replay

Check `ds.variables["time"].calendar` across NEX-GDDP-CMIP6 GCMs, filter `_v2.0.nc`, and route Atlas 14 `series=ams` queries to `fe_text_mean.csv`. For standalone Python `_v2.0.nc`, `cftime` `360_day`, Pangeo CSV, and Atlas 14 PDS/AMS recipes, see [CMIP6 and IDF recipes](cmip6-idf-recipes.md).
