# ERA5 Sources, Mirrors, and Collection Routes

Checked on **2026-12-09 (`16:47–16:53 UTC`)** (`Python 3.13.18`, `xarray 2025.12.0`, `zarr 3.4.2`, `gcsfs 2026.7.0`, `s3fs 2026.9.0`, `h5netcdf 1.8.3`, `requests 2.34.2`).

## Route Selection Matrix

| Source / Mirror | Auth | Protocol / Format | Spatial Grid | Populated Span (Checked `2026-12-09`) | Latency | Best Use Case & Caveats |
| --- | --- | --- | --- | --- | --- | --- |
| **Google Research ARCO-ERA5 (`ar`)** (`gs://gcp-public-data-arco-era5/ar/full_37-1h-0p25deg-chunk-1.zarr-v3`) | Keyless (`token="anon"`) | GCS Zarr v3 (`zarr >= 3` required) | Global `0.25° × 0.25°` (`721 × 1440`), `37` pressure levels | `1940-01-01T00Z` – `2026-12-03T00Z` *(pre-allocated `1900..2050`)* | `~5–6 days` (`ERA5T`) | Fastest multi-var time series & global/CONUS synoptic slices (`273` vars). Check non-`NaN` bounds! |
| **Google Research ARCO-ERA5 (`co`)** (`gs://gcp-public-data-arco-era5/co/...`) | Keyless (`token="anon"`) | GCS Zarr v1/v2 (native reduced Gaussian N320 `values=542080`) | Native IFS grid / model levels | `single-level-reanalysis.zarr`: `1979..2021-08`; `.zarr-v2`: `1940..latest` *(1900..2050 coords)* | `~5–6 days` (`v2`) | Model levels (`137`), raw `06Z/18Z` forecast steps (`step=0..18`), native N320 physics. |
| **NSF NCAR ERA5 (`ds633.0`)** (`s3://nsf-ncar-era5`) | Keyless (`anon=True`) | AWS S3 (`us-west-2`), NetCDF4/HDF5 (`h5netcdf` HTTP Range) | Global `0.25° × 0.25°` (`721 × 1440`), `37` levels | `194001` – `202609` (`an.*`) / `202608` (`fc.sfc.*`); `invariant`: `197901` | `~2–3 months` | Single-var monthly/daily archives, `an.vinteg`, static `invariant` (`LSM`, `Z`), separate `cp`/`lsp`. Applies `BitGroom=7`. |
| **Copernicus CDS API v2** (`cds.climate.copernicus.eu/api/`) | Free PAT (`~/.cdsapirc`); **Catalogue API is keyless** | REST JSON (`catalogue/v1`, `retrieve/v1`) -> NetCDF4 / GRIB (`cdsapi >= 0.7`) | `0.25°` (`ERA5`), **`0.1°` (`ERA5-Land`)** | `ERA5`: `1940-01-01` – `2026-12-03T00Z`; `ERA5-Land`: `1950-01-01` – `2026-12-03T00Z` | `~5 days` (`ERA5T`) | Only route for **`0.1°` ERA5-Land**, monthly means, custom sub-regions, & official provenance (`CC-BY-4.0`). |
| **AWS Open Data (`s3://era5-pds`)** | Retired | Previously S3 Zarr/NetCDF | — | Retired (`Access Denied` checked `2026-12-09`) | Retired | **Do not use.** Migrate workflows to `s3://nsf-ncar-era5` or `ARCO-ERA5`. |

---

## 1. Google Research ARCO-ERA5 (`gs://gcp-public-data-arco-era5`)

Listed **`2026-12-09T16:48Z`** (`token="anon"`):

### Analysis-Ready (`/ar/`, `19` stores)
- **Primary hourly 37-level store**: `gs://gcp-public-data-arco-era5/ar/full_37-1h-0p25deg-chunk-1.zarr-v3`
  - Dimensions: `{'time': 1323648, 'latitude': 721, 'longitude': 1440, 'level': 37}` (`273` data variables, `float32`).
  - Requires **`zarr >= 3`** (`3.4.2` verified); Zarr v2 clients cannot open `.zarr-v3` metadata.
- **Native model levels (hourly `0.25°`)**: `model-level-1h-0p25deg.zarr-v1`, `model-level-1h-0p25deg.zarr-v2` (`zarr >= 2` / `v3`).
- **Frozen / WeatherBench2 & coarse conservative grids (`1959–2022` / `1959–2023`)**:
  - `1959-2022-full_37-1h-0p25deg-chunk-1.zarr-v2`, `1959-2022-full_37-6h-0p25deg-chunk-1.zarr-v2`, `1959-2022-full_37-6h-0p25deg_derived.zarr`, `1959-2022-wb13-6h-0p25deg-chunk-1.zarr-v2`
  - `1959-2022-{1h,6h}-{512x256,360x181,240x121,128x64,64x32}_equiangular*.zarr`, `1959-2022-6h-1440x721.zarr`
  - `1959-2023_01_10-6h-64x32_equiangular_conservative.zarr`, `1959-2023_01_10-full_37-1h-0p25deg-chunk-1.zarr`, `1959-2023_01_10-full_37-1h-1440x721.zarr`

### Cloud-Optimized Native IFS (`/co/`, `10` stores)
- `single-level-reanalysis.zarr` (`1979-01-01..2021-08-31`, `38` vars) & `single-level-reanalysis.zarr-v2` (`1900..2050` coords, `38` vars)
- `single-level-forecast.zarr` & `single-level-forecast.zarr-v2` (`dims: time=110304 (1900-01-01T06Z..2050-12-31T18Z), step=19, values=542080`, `21` vars; pass explicit `decode_timedelta=True`/`False` in modern `xarray` to avoid step warnings)
- `single-level-surface.zarr{,-v2}`, `model-level-wind.zarr{,-v2}`, `model-level-moisture.zarr{,-v2}`

```python
import xarray as xr

ds = xr.open_zarr(
    "gs://gcp-public-data-arco-era5/ar/full_37-1h-0p25deg-chunk-1.zarr-v3",
    chunks=None,
    storage_options={"token": "anon"},
)
```

---

## 2. NSF NCAR ERA5 on AWS (`s3://nsf-ncar-era5`, RDA `ds633.0`)

DOI: `10.5065/BH6N-5N20` (`RDA ds633.0`). Keyless anonymous access via `s3fs.S3FileSystem(anon=True)` and HDF5/NetCDF4 HTTP Range reading (`engine="h5netcdf"`):

### Bucket Prefixes Verified (`2026-12-09`)
| Prefix | Description | Verified Year-Month Range | File Cadence |
| --- | --- | --- | --- |
| `e5.oper.an.sfc/` | Single-level hourly analyses (`VAR_2T`, `MSL`, `VAR_10U`, `VAR_10V`, ...) | `194001` – `202609` (`1041` months) | Monthly NetCDF4 (`time=744` for 31-day months) |
| `e5.oper.an.pl/` | Pressure-level hourly analyses (`Z`, `T`, `U`, `V`, `R`, `W`, ...) | `194001` – `202609` (`1041` months) | Daily NetCDF4 (`time=24, level=37`) |
| `e5.oper.an.vinteg/` | Vertically integrated budget diagnostics | `194001` – `202609` (`1041` months) | Monthly NetCDF4 |
| `e5.oper.fc.sfc.accumu/` | Forecast hourly accumulations (`128_142_lsp`, `128_143_cp`, `ssrd`, `sshf`, ...) | `194001` – `202608` (`1040` months) | Half-month (`01..16`, `16..01`), `init=06Z/18Z`, `forecast_hour=1..12` |
| `e5.oper.fc.sfc.instan/` | Instantaneous surface forecast fields | `194001` – `202608` (`1040` months) | Half-month |
| `e5.oper.fc.sfc.meanflux/` | Forecast hourly mean flux rates | `194001` – `202608` (`1040` months) | Half-month |
| `e5.oper.fc.sfc.minmax/` | Forecast min/max fields (e.g., `mx2t`, `mn2t`, `10fg`) | `194001` – `202608` (`1040` months) | Half-month |
| `e5.oper.invariant/` | Time-invariant masks/topography (`197901/`, `14` `.nc` files) | `197901` (static) | Single-step (`128_129_z`, `128_172_lsm`, `sdfor`, `slt`, `dl`, etc.) |

### NCAR Filename Convention & Quantization
- Filename pattern: `<collection>.<table_param_short>.ll025sc.<YYYYMMDDHH>_<YYYYMMDDHH>.nc`
  - Example surface analysis: `e5.oper.an.sfc/202405/e5.oper.an.sfc.128_167_2t.ll025sc.2024050100_2024053123.nc` (variable `VAR_2T`)
  - Example upper-air daily: `e5.oper.an.pl/202405/e5.oper.an.pl.128_129_z.ll025sc.2024050700_2024050723.nc` (variable `Z`)
  - Example forecast precip (split!): `128_143_cp` + `128_142_lsp` (no pre-summed `228_tp` file; `e5.oper.fc.sfc.accumu.128_143_cp.ll025sc.2024050106_2024051606.nc`).
- Every NCAR `ds633.0` file carries `QuantizeBitGroomNumberOfSignificantDigits: 7`, reducing file size via lossless-to-7-digits IEEE bit-grooming (`~5e-4 K` RMSE vs unquantized `ARCO-ERA5`).

```python
import s3fs, xarray as xr

s3 = s3fs.S3FileSystem(anon=True)
key = "nsf-ncar-era5/e5.oper.an.pl/202405/e5.oper.an.pl.128_129_z.ll025sc.2024050700_2024050723.nc"
with s3.open(key, mode="rb") as f:
    ds_z = xr.open_dataset(f, engine="h5netcdf")
    z500 = ds_z["Z"].sel(time="2024-05-07T00:00:00", level=500).compute()
```

---

## 3. Official Copernicus CDS API v2 (`cds.climate.copernicus.eu`)

The legacy CDS v1 API was retired in 2024; all programmatic requests use **CDS API v2** (`cdsapi >= 0.7`) with **`CC-BY-4.0`** attribution:
- **Keyless Catalogue Discovery (`HTTP 200` verified `2026-12-09T16:48Z`):**
  - `https://cds.climate.copernicus.eu/api/catalogue/v1/collections/reanalysis-era5-single-levels` (`1940-01-01T00:00:00+00:00` .. `2026-12-03T00:00:00+00:00`)
  - `.../reanalysis-era5-pressure-levels` (`1940-01-01` .. `2026-12-03`)
  - `.../reanalysis-era5-land` (`1950-01-01` .. `2026-12-03`, `0.1° × 0.1°`)
  - `.../reanalysis-era5-single-levels-monthly-means` (`1940-01-01` .. `2026-11-01`)
  - `.../reanalysis-era5-pressure-levels-monthly-means` (`1940-01-01` .. `2026-11-01`)
- **Authenticated Retrieval (`POST /api/retrieve/v1/processes/<collection>/execution`):**
  - Unauthenticated requests return `HTTP 401 {"type": "permission denied", "detail": "authentication required"}`.
  - Requires a free Copernicus account and `~/.cdsapirc` containing `url: https://cds.climate.copernicus.eu/api` and a Personal Access Token (`key: <PAT>`, **no `<UID>:` prefix** in v2).
  - Never commit `.cdsapirc` or tokens into code, logs, or Markdown fixtures.
