# IMERG and regional precipitation Python recipes

Executed and syntax-verified Python workflows for NASA GPM IMERG V07 HDF5 rate-to-depth integration, cosine-latitude area weighting, African daily `TAMSAT v3.1` / `NOAA CPC ARC2` masking, and authenticated/keyless URL construction. Keep missing intervals separate from valid `0.0 mm` rates, and mask `_FillValue` before converting rates (`mm/h`) to interval depths (`mm`).

## 1. Decode IMERG V07 HDF5 and integrate half-hour depths

IMERG `3IMERGHH` V07 HDF5 granules store `/Grid/precipitation` (calibrated multi-satellite + gauge rate in `mm/hr`), `/Grid/HQprecipitation`, and `/Grid/precipitationQualityIndex` with array shape `(time, lon, lat)` and `_FillValue = -9999.9` (`float32`). Always transpose `(lon, lat)` to `(lat, lon)` so axis 0 aligns with `lat` and axis 1 with `lon`, mask `_FillValue` before multiplying by `0.5 h`, and keep incomplete intervals explicit when any granule is missing.

The runnable check below creates two synthetic IMERG-layout HDF5 files in a temporary directory via `netCDF4` (`NETCDF4` = HDF5) reproducing the `imerg-checks.md` one-hour example (`6.0 mm/h` + `2.0 mm/h` -> `4.0 mm`), valid `0.0 mm`, and masked `_FillValue`.

```python
import pathlib
import tempfile
import netCDF4 as nc
import numpy as np


def read_imerg_halfhour_nc(path: pathlib.Path, var_name: str = "precipitation") -> dict:
    """Decode one IMERG-layout HDF5/NetCDF4 half-hour granule to (lat, lon) mm/h and mm."""
    with nc.Dataset(path, "r") as ds:
        grid = ds["Grid"]
        var = grid[var_name]
        var.set_auto_maskandscale(False)
        raw = np.asarray(var[0], dtype=np.float32).T  # (lon, lat) -> (lat, lon)
        fill_val = float(getattr(var, "_FillValue", -9999.9))
        lat = np.asarray(grid["lat"][:], dtype=np.float64)
        lon = np.asarray(grid["lon"][:], dtype=np.float64)

    valid = np.isfinite(raw) & (raw != np.float32(fill_val)) & (raw >= 0.0)
    rate_mm_hr = np.where(valid, raw.astype(np.float64), np.nan)
    depth_mm = rate_mm_hr * 0.5  # 30-minute interval duration in hours
    return {
        "lat": lat,
        "lon": lon,
        "rate_mm_hr": rate_mm_hr,
        "depth_mm": depth_mm,
        "valid_mask": valid,
        "fill_value": fill_val,
    }


def integrate_halfhour_depths(depth_stack: list[np.ndarray], expected_slots: int) -> dict:
    """Sum non-overlapping half-hour depths while preserving missing-slot accounting."""
    arr = np.stack(depth_stack, axis=0)
    valid_slots = np.sum(np.isfinite(arr), axis=0)
    partial_sum = np.nansum(arr, axis=0)
    # Require at least one valid slot for a partial sum; flag incomplete pixels separately
    total_mm = np.where(valid_slots > 0, partial_sum, np.nan)
    complete_mask = valid_slots == expected_slots
    return {
        "total_mm": total_mm,
        "valid_slots": valid_slots,
        "complete_mask": complete_mask,
    }


with tempfile.TemporaryDirectory() as td:
    tmp = pathlib.Path(td)
    f1, f2 = tmp / "imerg_1200Z.h5", tmp / "imerg_1230Z.h5"
    for path, rate in [(f1, 6.0), (f2, 2.0)]:
        with nc.Dataset(path, "w", format="NETCDF4") as ds:
            g = ds.createGroup("Grid")
            g.createDimension("time", 1)
            g.createDimension("lon", 4)
            g.createDimension("lat", 3)
            g.createVariable("lat", "f4", ("lat",))[:] = [-0.05, 0.05, 0.15]
            g.createVariable("lon", "f4", ("lon",))[:] = [9.95, 10.05, 10.15, 10.25]
            pv = g.createVariable("precipitation", "f4", ("time", "lon", "lat"), fill_value=-9999.9)
            pv.units = "mm/hr"
            data = np.full((1, 4, 3), rate, dtype="f4")
            data[0, 0, 0] = -9999.9  # masked cell
            data[0, 3, 2] = 0.0      # valid zero cell
            pv[:] = data

    g1 = read_imerg_halfhour_nc(f1)
    g2 = read_imerg_halfhour_nc(f2)
    full_hour = integrate_halfhour_depths([g1["depth_mm"], g2["depth_mm"]], expected_slots=2)
    missing_second = integrate_halfhour_depths([g1["depth_mm"]], expected_slots=2)

    print("Full hour [1,1] mm:", float(full_hour["total_mm"][1, 1]), "complete:", bool(full_hour["complete_mask"][1, 1]))
    print("Valid zero [2,3] mm:", float(full_hour["total_mm"][2, 3]), "complete:", bool(full_hour["complete_mask"][2, 3]))
    print("Fill cell [0,0] masked:", bool(np.isnan(full_hour["total_mm"][0, 0])))
    print("Missing 2nd half-hour [1,1] mm:", float(missing_second["total_mm"][1, 1]), "complete:", bool(missing_second["complete_mask"][1, 1]))
```

Hosted `h5py` reader for real NASA IMERG V07 `.HDF5` files (`Documented, Replay pending` — requires `h5py` and NASA Earthdata credentials):

```python
import h5py
import numpy as np


def read_imerg_v07_h5py(path: str, field: str = "precipitation") -> dict:
    """Read NASA GPM_3IMERGHH.07 HDF5 granules."""
    with h5py.File(path, "r") as f:
        grid = f["Grid"]
        dset = grid[field]
        fill_val = float(dset.attrs.get("_FillValue", -9999.9))
        raw = dset[0, :, :].T  # (lon, lat) -> (lat, lon)
        lat = grid["lat"][:]
        lon = grid["lon"][:]
    valid = np.isfinite(raw) & (raw != np.float32(fill_val)) & (raw >= 0.0)
    rate = np.where(valid, raw.astype(np.float64), np.nan)
    return {"lat": lat, "lon": lon, "rate_mm_hr": rate, "depth_mm": rate * 0.5, "valid_mask": valid}
```

## 2. Cosine-latitude area mean and coverage accounting

On regular lat/lon grids (`0.1°` IMERG, `0.1°` ARC2, `~0.0375°` TAMSAT), cell areas shrink away from the equator proportional to $\cos(\phi)$. Compute area means only over finite unmasked cells and always report the valid fraction alongside the mean so masked ocean or missing pixels are not conflated with zero rain.

```python
import numpy as np


def area_weighted_precip_mean(
    field_2d: np.ndarray,
    lat_1d: np.ndarray,
    lon_1d: np.ndarray,
    bbox: tuple[float, float, float, float] | None = None,
) -> dict:
    """Compute cos(lat)-weighted mean rainfall while tracking valid coverage and zero cells."""
    lat_2d, lon_2d = np.meshgrid(lat_1d, lon_1d, indexing="ij")
    in_box = np.ones_like(field_2d, dtype=bool)
    if bbox is not None:
        lat_min, lat_max, lon_min, lon_max = bbox
        in_box = (lat_2d >= lat_min) & (lat_2d <= lat_max) & (lon_2d >= lon_min) & (lon_2d <= lon_max)

    valid = in_box & np.isfinite(field_2d)
    weights = np.cos(np.deg2rad(lat_2d))
    box_cells = int(np.sum(in_box))
    valid_cells = int(np.sum(valid))
    if valid_cells == 0:
        return {"mean_mm": np.nan, "valid_fraction": 0.0, "valid_cells": 0, "zero_cells": 0}

    mean_val = float(np.sum(field_2d[valid] * weights[valid]) / np.sum(weights[valid]))
    zero_cells = int(np.sum(field_2d[valid] == 0.0))
    return {
        "mean_mm": mean_val,
        "valid_fraction": valid_cells / box_cells,
        "valid_cells": valid_cells,
        "zero_cells": zero_cells,
        "max_mm": float(np.max(field_2d[valid])),
    }


lat = np.array([-0.05, 0.05, 0.15])
lon = np.array([9.95, 10.05, 10.15, 10.25])
hour_mm = np.full((3, 4), 4.0, dtype=np.float64)
hour_mm[0, 0] = np.nan  # missing pixel
hour_mm[2, 3] = 0.0     # valid zero pixel
stats = area_weighted_precip_mean(hour_mm, lat, lon)
print(
    f"mean={stats['mean_mm']:.6f} mm, valid={stats['valid_cells']}/12 "
    f"({stats['valid_fraction']:.4f}), zeros={stats['zero_cells']}, max={stats['max_mm']:.1f} mm"
)
```

## 3. Masking African daily products: TAMSAT v3.1 and CPC ARC2

The verified Dec 9, 2026 decodes in [imerg-checks.md](imerg-checks.md) highlight two distinct masking rules for African daily rainfall:
- **TAMSAT v3.1 (`rfeYYYY_MM_DD.v3.1.nc`):** Stores `_FillValue = -9999.0` to separate ocean/masked cells (`1,650,303` cells on `2026-12-05`) from valid land cells (`2,088,453`, including valid `0.0 mm`).
- **NOAA CPC ARC2 (`africa_arc.YYYYMMDD.tif.zip`):** Publishes `EPSG:4035` GeoTIFF grids (`-20.05..55.05°E`, `-40.05..40.05°N`, shape `(801, 751)`) with `nodata=None` in the TIFF header (`601,551` valid cells); mask non-finite or `< 0.0` values explicitly rather than trusting `src.nodata`.

```python
import numpy as np


def mask_tamsat_daily(raw_rfe: np.ndarray, fill_value: float = -9999.0) -> tuple[np.ndarray, np.ndarray]:
    """Mask TAMSAT v3.1 ocean/fill cells separately from valid 0.0 mm land cells."""
    valid = np.isfinite(raw_rfe) & (raw_rfe != fill_value) & (raw_rfe >= 0.0)
    return np.where(valid, raw_rfe.astype(np.float64), np.nan), valid


def mask_arc2_daily(raw_arc2: np.ndarray, declared_nodata: float | None = None) -> tuple[np.ndarray, np.ndarray]:
    """Handle ARC2 GeoTIFF arrays where the TIFF tag sets nodata=None."""
    valid = np.isfinite(raw_arc2) & (raw_arc2 >= 0.0)
    if declared_nodata is not None:
        valid &= raw_arc2 != declared_nodata
    return np.where(valid, raw_arc2.astype(np.float64), np.nan), valid


tamsat_sample = np.array([[-9999.0, 0.0, 12.4], [-9999.0, 62.1, 0.0]], dtype=np.float32)
t_clean, t_valid = mask_tamsat_daily(tamsat_sample)
arc2_sample = np.array([[0.0, 14.5, 135.0], [0.0, -999.0, 2.0]], dtype=np.float32)
a_clean, a_valid = mask_arc2_daily(arc2_sample, declared_nodata=None)
print("TAMSAT valid:", int(t_valid.sum()), "zeros:", int((t_clean[t_valid] == 0.0).sum()), "max:", round(float(np.nanmax(t_clean)), 2))
print("ARC2 valid:", int(a_valid.sum()), "zeros:", int((a_clean[a_valid] == 0.0).sum()), "max:", round(float(np.nanmax(a_clean)), 2))
```

Hosted `rasterio` + `zipfile` snippet for real `africa_arc.YYYYMMDD.tif.zip` downloads (`Documented, Replay pending` — requires `rasterio` and live HTTP):

```python
import io
import zipfile
import numpy as np
import rasterio
import requests


def fetch_and_decode_arc2(date_yyyymmdd: str) -> dict:
    """Download and decode keyless NOAA CPC ARC2 daily GeoTIFF ZIP."""
    url = f"https://ftp.cpc.ncep.noaa.gov/fews/fewsdata/africa/arc2/geotiff/africa_arc.{date_yyyymmdd}.tif.zip"
    resp = requests.get(url, timeout=30)
    resp.raise_for_status()
    with zipfile.ZipFile(io.BytesIO(resp.content)) as zf:
        tif_name = [n for n in zf.namelist() if n.lower().endswith(".tif")][0]
        with rasterio.open(io.BytesIO(zf.read(tif_name))) as src:
            raw = src.read(1)
            clean, valid = mask_arc2_daily(raw, src.nodata)
            return {"crs": str(src.crs), "bounds": src.bounds, "data": clean, "valid_count": int(valid.sum())}
```

## 4. Provider URL builders (Earthdata `.netrc` vs keyless routes)

Use exact UTC date/time stamps for NASA GES DISC OPeNDAP `GPM_3IMERGHH.07` (Earthdata auth via `~/.netrc`), PPS `jsimpsonhttps` (`~/.netrc`, never store credentials in code or Markdown), keyless NOAA CPC ARC2, and keyless TAMSAT v3.1.

```python
import datetime as dt


def build_precip_urls(utc_start: dt.datetime) -> dict[str, str]:
    """Construct dated URLs for IMERG V07, TAMSAT v3.1, and NOAA CPC ARC2."""
    utc_start = utc_start.astimezone(dt.timezone.utc)
    utc_end = utc_start + dt.timedelta(minutes=29, seconds=59)
    doy = utc_start.strftime("%j")
    ymd = utc_start.strftime("%Y%m%d")
    min_of_day = utc_start.hour * 60 + utc_start.minute
    imerg_granule = (
        f"3B-HHR.MS.MRG.3IMERG.{ymd}-S{utc_start:%H%M%S}-E{utc_end:%H%M%S}"
        f".{min_of_day:04d}.V07B.HDF5"
    )
    return {
        "imerg_opendap_meta": (
            f"https://gpm1.gesdisc.eosdis.nasa.gov/opendap/GPM_L3/GPM_3IMERGHH.07/"
            f"{utc_start:%Y}/{doy}/{imerg_granule}.dmr.html"
        ),
        "imerg_pps_early": (
            f"https://jsimpsonhttps.pps.eosdis.nasa.gov/imerg/early/{utc_start:%Y%m}/"
            f"3B-HHR-E.MS.MRG.3IMERG.{ymd}-S{utc_start:%H%M%S}-E{utc_end:%H%M%S}.{min_of_day:04d}.V07B.RT-H5"
        ),
        "tamsat_daily_nc": (
            f"https://gws-access.jasmin.ac.uk/public/tamsat/rfe/data/v3.1/daily/"
            f"{utc_start:%Y}/{utc_start:%m}/rfe{utc_start:%Y_%m_%d}.v3.1.nc"
        ),
        "arc2_daily_zip": (
            f"https://ftp.cpc.ncep.noaa.gov/fews/fewsdata/africa/arc2/geotiff/"
            f"africa_arc.{ymd}.tif.zip"
        ),
    }


urls = build_precip_urls(dt.datetime(2026, 12, 8, 12, 0, tzinfo=dt.timezone.utc))
for key, val in urls.items():
    print(f"{key}: {val}")
```

## Verification status

| Recipe / Check | Evidence tier | Verification notes |
| --- | --- | --- |
| IMERG HDF5 synthetic half-hour decode & interval sum (`netCDF4`) | `Documented` (executed locally) | Python 3.14.0 / `netCDF4 1.7.4` / `numpy 2.4.2`, Dec 10, 2026; verified `6 + 2 mm/h -> 4.0 mm`, valid `0.0 mm`, and `_FillValue = -9999.9` masking. |
| Cosine-latitude area mean & coverage fraction | `Documented` (executed locally) | Python 3.14.0 / `numpy 2.4.2`, Dec 10, 2026 (`mean=3.636364 mm`, `valid=11/12`, `zeros=1`). |
| TAMSAT v3.1 & ARC2 masking logic | `Documented` (executed locally) | Python 3.14.0 / `numpy 2.4.2`, Dec 10, 2026 (`-9999.0` vs `nodata=None`). |
| URL builder (`GPM_3IMERGHH.07`, PPS, TAMSAT, ARC2) | `Documented` (executed locally) | Python 3.14.0, Dec 10, 2026. |
| Live `h5py` IMERG V07 & `rasterio` ARC2 HTTP downloads | `Documented, Replay pending` | Syntax-verified (`ast.parse`); requires `h5py`/`rasterio` + Earthdata `~/.netrc` (for IMERG). |
