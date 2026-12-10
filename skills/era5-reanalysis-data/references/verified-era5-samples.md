# Verified ERA5 Samples and Replay

The samples below were checked on December 9, 2026, from 16:47 to 16:53 UTC.

## Environment Versions

- **Runtime**: `Python 3.13.18`
- **Packages**: `xarray 2025.12.0`, `zarr 3.4.2`, `gcsfs 2026.7.0`, `s3fs 2026.9.0`, `h5netcdf 1.8.3`, `netCDF4 1.7.5.1.post1`, `matplotlib 3.10.0`, `numpy 2.4.6`, `scipy 1.16.3`, `requests 2.34.2`

---

## 1. Provider Endpoint & Access Matrix (`2026-12-09`)

| Route / Endpoint | Method / Evidence | Observed Result |
| --- | --- | --- |
| `https://cds.climate.copernicus.eu/api/catalogue/v1/collections/reanalysis-era5-single-levels` | **Endpoint checked** (`GET`, keyless) | `HTTP 200`, `CC-BY-4.0`, temporal extent `['1940-01-01T00:00:00+00:00', '2026-12-03T00:00:00+00:00']` |
| `.../collections/reanalysis-era5-pressure-levels` | **Endpoint checked** (`GET`, keyless) | `HTTP 200`, `CC-BY-4.0`, extent `['1940-01-01T00:00:00+00:00', '2026-12-03T00:00:00+00:00']` |
| `.../collections/reanalysis-era5-land` | **Endpoint checked** (`GET`, keyless) | `HTTP 200`, `CC-BY-4.0`, extent `['1950-01-01T00:00:00+00:00', '2026-12-03T00:00:00+00:00']` |
| `.../collections/reanalysis-era5-single-levels-monthly-means` & `pressure-levels-monthly-means` | **Endpoint checked** (`GET`, keyless) | `HTTP 200`, `CC-BY-4.0`, extent `['1940-01-01T00:00:00+00:00', '2026-11-01T00:00:00+00:00']` |
| `.../api/retrieve/v1/processes/reanalysis-era5-single-levels/execution` | **Blocked (`HTTP 401`)** (`POST`, unauthenticated) | `HTTP 401 {"type":"permission denied","title":"permission denied","status":401,"detail":"authentication required"}` |
| `gs://gcp-public-data-arco-era5/ar/full_37-1h-0p25deg-chunk-1.zarr-v3` | **Decoded** (`token="anon"`, `8.05 s` open) | `{'time': 1323648, 'latitude': 721, 'longitude': 1440, 'level': 37}`, `273` vars; populated `[1940-01-01T00Z..2026-12-03T00Z]`; `1900-01-01` & `2026-12-04..09` = `NaN` |
| `gs://gcp-public-data-arco-era5/co/` | **Endpoint checked** (`10` stores) | `single-level-reanalysis.zarr` (`1979..2021-08`, `38` vars), `single-level-forecast.zarr-v2` (`step=19`, `21` vars, `values=542080`), `.zarr-v2` variants |
| `s3://nsf-ncar-era5/` (`ds633.0`, anonymous S3) | **Decoded** (`h5netcdf` HTTP Range) | `8` collections: `an.{sfc,pl,vinteg}` (`194001..202609`), `fc.sfc.{accumu,instan,meanflux,minmax}` (`194001..202608`), `e5.oper.invariant/197901` (`14` files) |
| `s3://era5-pds/` | **Retired (`Access Denied`)** | Legacy AWS Open Data bucket denied anonymous listing (`Access Denied`). |

---

## 2. Quantitative Decode: `2024-05-07T00:00:00Z` & Cross-Mirror Check

### Global Grid Statistics (`721 × 1440`, `0` NaNs across all 10 fields)
- `2m_temperature`: `min = 205.915 K`, `max = 313.906 K` | unweighted mean = **`279.6049 K` (`6.4549°C`)** vs `cos(lat)`-weighted mean = **`288.5082 K` (`15.3582°C`)** (`bias = -8.9033 K`)
- `mean_sea_level_pressure`: `95481.3 .. 103773 Pa`
- `10m_u` / `10m_v`: `-21.0416 .. 23.2714 m s⁻¹` / `-21.078 .. 17.2989 m s⁻¹`
- `total_precipitation` (1-h): `0 .. 0.0419397 m` (`41.94 mm`)
- `ssrd`: `0.25 .. 3.73225e+06 J m⁻²` | `sshf`: `-1.39954e+06 .. 823149 J m⁻²`
- `500 hPa geopotential`: `46402.1 .. 58232.4 m² s⁻²` | `250 hPa u/v`: `-30.322 .. 84.9594` / `-47.9511 .. 61.3088 m s⁻¹`

### Point Checks & Precipitation Reset Proof
- **Norman, OK (`35.25°N, 262.50°E / -97.50°E`)**:
  - Invariant (`e5.oper.invariant/197901/`): `Z = 3587.3579 m² s⁻²` (`365.81 m` elevation), `LSM = 0.9745`.
  - Surface & Upper-Air (`2024-05-07T00:00Z`): `t2m = 299.868 K (26.718°C)`, `msl = 999.09 hPa`, `u10 = -0.467 m s⁻¹`, `v10 = 9.628 m s⁻¹` (`spd = 9.639 m s⁻¹`), `z500 = 56192.12 m² s⁻² (Z = 5730.00 m)`, `250 hPa jet = 83.60 kt`, `tp = 0.0000 mm`, `ssrd = 844477.2 J m⁻² (234.58 W m⁻²)`, `sshf = +90745.1 J m⁻² (+25.21 W m⁻²)`.
- **Wet CONUS Point (`40.50°N, 262.75°E`, `2024-05-06T12Z..2024-05-07T12Z`)**:
  - Confirms non-cumulative 1-h step accumulations (`monotonic_inc = False`, `24-h sum = 21.9012 mm`): `23Z = 2.2081 mm` (NCAR `fh=5`: `2.2080 mm`), peak `00Z = 10.2294 mm` (NCAR `fh=6`: `10.2291 mm`), `01Z = 7.5358 mm`, dropping to `0.0 mm` at `07Z..12Z`.

### ARCO-ERA5 vs NSF NCAR `ds633.0` (`BitGroom=7`) 1:1 Global Comparison
| Variable (`2024-05-07T00:00Z`) | NCAR S3 Key (`nsf-ncar-era5/...`) | Grid `max_abs_diff` | Grid `RMSE` | Point Check (`ARCO` vs `NCAR`) |
| --- | --- | --- | --- | --- |
| `2m_temperature` (`VAR_2T`) | `e5.oper.an.sfc/202405/e5.oper.an.sfc.128_167_2t.ll025sc.2024050100_2024053123.nc` | `9.155273e-04 K` | `5.164087e-04 K` | `299.86752` vs `299.86670 K` |
| `500 hPa geopotential` (`Z`) | `e5.oper.an.pl/202405/e5.oper.an.pl.128_129_z.ll025sc.2024050700_2024050723.nc` | `9.765625e-02 m² s⁻²` | `5.586630e-02 m² s⁻²` | `56192.1250` vs `56192.1523 m² s⁻²` |
| `total_precipitation` vs `CP+LSP` | `e5.oper.fc.sfc.accumu/202405/e5.oper.fc.sfc.accumu.128_{143_cp,142_lsp}.ll025sc.2024050106_2024051606.nc` (`init 2024-05-06T18Z, fh=6`) | `1.961365e-06 m` | `3.094067e-07 m` | `10.2294` vs `10.2291 mm` |

### Rendered Synoptic Verification
- `/tmp/era5_synoptic_2panel.png`: valid PNG (`b'\x89PNG\r\n\x1a\n'`), **`2250 × 930` px**, **`763,020` bytes**, rendered in **`1.06 s`**.

---

## 3. Standalone replay script

```python
import numpy as np
import s3fs
import xarray as xr

T = "2024-05-07T00:00:00"
ds = xr.open_zarr(
    "gs://gcp-public-data-arco-era5/ar/full_37-1h-0p25deg-chunk-1.zarr-v3",
    chunks=None,
    storage_options={"token": "anon"},
)
t2m = ds["2m_temperature"].sel(time=T).compute()
z500 = ds["geopotential"].sel(time=T, level=500).compute()
w = xr.DataArray(np.cos(np.deg2rad(t2m.latitude)), coords={"latitude": t2m.latitude}, dims=["latitude"])

assert abs(float(t2m.weighted(w).mean(("latitude", "longitude"))) - 288.5082) < 1e-3
assert abs(float(z500.sel(latitude=35.25, longitude=262.5)) / 9.80665 - 5730.00) < 0.05

s3 = s3fs.S3FileSystem(anon=True)
with s3.open(
    "nsf-ncar-era5/e5.oper.an.sfc/202405/e5.oper.an.sfc.128_167_2t.ll025sc.2024050100_2024053123.nc",
    mode="rb",
) as f:
    ncar_2t = xr.open_dataset(f, engine="h5netcdf")["VAR_2T"].sel(time=T).values
assert float(np.max(np.abs(t2m.values - ncar_2t))) < 1e-3
```
