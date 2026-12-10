# Reanalysis and Gridded Climate Dataset Recipes

Standalone Python recipes (`stdlib` + `numpy` + `xarray`) for separating NOAA `nClimGrid-Daily` `-scaled` vs. `-prelim` NetCDFs and finding populated timesteps without indexing masked trailing days, masking undocumented `-9999.0` ocean sentinels in UCSB `CHIRPS v3.0` GeoTIFFs, resolving NCI `BARRA-R2` (`ob53`) CORDEX-CMIP6 THREDDS paths and dataset licenses (`CC BY 4.0` vs. `CC BY-NC-SA 4.0`), and computing `cos(lat)` area-weighted regional means. See [reanalysis and gridded climate sources](reanalysis-sources.md) for verified December 2026 checks and checksums.

## 1. NOAA `nClimGrid-Daily` (`-scaled` vs. `-prelim`) selector & populated-day scanner

Monthly `nClimGrid-Daily` NetCDFs (`(time, 596, 1385)`) pre-allocate the full calendar month (`31` days in December) even inside an active `-prelim.nc` release, leaving trailing days completely masked (`arr[-1]` has `0` valid cells!). Always prefer `-scaled` when available and scan populated timesteps explicitly.

```python
import re
import numpy as np


def select_nclimgrid_monthly_file(filenames, yyyymm):
    """Prefer finalized ncdd-<YYYYMM>-grd-scaled.nc over preliminary -prelim.nc."""
    scaled = f"ncdd-{yyyymm}-grd-scaled.nc"
    prelim = f"ncdd-{yyyymm}-grd-prelim.nc"
    names = {fn.rsplit("/", 1)[-1]: fn for fn in filenames}
    if scaled in names:
        return {"filename": names[scaled], "tier": "final_scaled", "is_prelim": False}
    if prelim in names:
        return {"filename": names[prelim], "tier": "preliminary", "is_prelim": True}
    raise FileNotFoundError(f"Neither {scaled} nor {prelim} found in candidates")


def scan_populated_timesteps(arr_3d):
    """Scan (time, lat, lon) MaskedArray or ndarray to avoid empty trailing -prelim slices."""
    is_ma = np.ma.isMaskedArray(arr_3d)
    n_times = int(arr_3d.shape[0])
    valid_counts = []
    for t in range(n_times):
        sl = arr_3d[t]
        if is_ma:
            mask = np.ma.getmaskarray(sl)
            data = np.asarray(sl.data, dtype=float)
            valid = (~mask) & np.isfinite(data)
        else:
            data = np.asarray(sl, dtype=float)
            valid = np.isfinite(data)
        valid_counts.append(int(np.count_nonzero(valid)))

    populated_indices = [i for i, cnt in enumerate(valid_counts) if cnt > 0]
    last_idx = populated_indices[-1] if populated_indices else None
    return {
        "allocated_days": n_times,
        "populated_days": len(populated_indices),
        "populated_indices": populated_indices,
        "last_populated_idx": last_idx,
        "trailing_unpopulated_days": (n_times - 1 - last_idx) if last_idx is not None else n_times,
        "last_index_is_empty": valid_counts[-1] == 0 if n_times > 0 else True,
        "valid_cells_per_day": valid_counts,
    }


def load_nclimgrid_latest_valid(nc_path, var_name="tavg"):
    """read latest populated day via netCDF4."""
    import netCDF4

    with netCDF4.Dataset(nc_path, "r") as ds:
        arr = ds.variables[var_name][:]
        scan = scan_populated_timesteps(arr)
        if scan["last_populated_idx"] is None:
            raise ValueError(f"No populated timesteps in {nc_path}:{var_name}")
        idx = scan["last_populated_idx"]
        return arr[idx], scan
```

## 2. UCSB `CHIRPS v3.0` (`-9999.0` undocumented mask) sanitizer & URL guard

`chirps-v3.0.rnl.<YYYY>.<MM>.<DD>.tif` GeoTIFFs (`0.05°`, `2400 × 7200` spanning `60°S–60°N`) frequently report `src.nodata = None` while encoding ocean/masked pixels as `-9999.0`. Filter `<= -9990.0` explicitly while keeping valid dry-land `0.0 mm/day` cells distinct from masked ocean cells.

```python
def build_chirps_v3_url(year, month, day, product="rnl", tier="final"):
    """Build active UCSB CHIRPS v3.0 daily GeoTIFF URL (avoiding 404 CHIRPS-2.0 NetCDF paths)."""
    if product not in ("rnl", "sat"):
        raise ValueError(f"Expected CHIRPS v3 product 'rnl' or 'sat', got {product!r}")
    return (
        f"https://data.chc.ucsb.edu/products/CHIRPS/v3.0/daily/{tier}/{product}/"
        f"{int(year):04d}/chirps-v3.0.{product}.{int(year):04d}.{int(month):02d}.{int(day):02d}.tif"
    )


def mask_chirps_v3_array(raw_arr, declared_nodata=None, sentinel=-9999.0):
    """Mask -9999.0 CHIRPS v3.0 sentinels even when GeoTIFF src.nodata is None."""
    arr = np.asarray(raw_arr, dtype=float)
    naive_mean = float(np.nanmean(arr))
    valid = np.isfinite(arr) & (arr > (sentinel + 9.0)) & (arr >= 0.0)
    if declared_nodata is not None:
        valid &= arr != float(declared_nodata)

    cleaned = np.where(valid, arr, np.nan)
    land_vals = cleaned[valid]
    return {
        "precip_mm": cleaned,
        "declared_nodata": declared_nodata,
        "valid_land_cells": int(land_vals.size),
        "wet_cells_gt0": int(np.count_nonzero(land_vals > 0.0)),
        "dry_land_cells_eq0": int(np.count_nonzero(land_vals == 0.0)),
        "masked_cells": int(arr.size - land_vals.size),
        "mean_land_mm": round(float(np.mean(land_vals)), 3) if land_vals.size else None,
        "max_mm": round(float(np.max(land_vals)), 3) if land_vals.size else None,
        "naive_unmasked_mean_mm": round(naive_mean, 2),
    }


def load_chirps_v3_geotiff(tif_path):
    """read CHIRPS v3.0 GeoTIFF with rasterio."""
    import rasterio

    with rasterio.open(tif_path) as src:
        raw = src.read(1)
        return mask_chirps_v3_array(raw, declared_nodata=src.nodata)
```

## 3. NCI `BARRA-R2` (`ob53`) THREDDS builder, units & license check

Australia BoM **BARRA-R2 (`AUS-11`, ~12 km)** on NCI THREDDS (`ob53`, `CC BY 4.0`, DOI `10.25914/1x6g-2v48`) follows the CORDEX-CMIP6 NetCDF4 directory reference syntax (`1hr`, `3hr`, `day`, `fx`, `mon`). Always verify dataset license restrictions (`CC BY 4.0` vs. non-commercial `JRA-3Q` `CC BY-NC-SA 4.0`) before commercial redistribution.

```python
DATASET_LICENSES = {
    "nClimGrid-Daily": {"license": "U.S. Public Domain", "commercial_ok": True},
    "CHIRPS-v3.0": {"license": "Public (attribute CHC/UCSB)", "commercial_ok": True},
    "ERA5": {"license": "CC BY 4.0", "commercial_ok": True},
    "BARRA-R2": {"license": "CC BY 4.0 (DOI: 10.25914/1x6g-2v48)", "commercial_ok": True},
    "JRA-3Q": {"license": "CC BY-NC-SA 4.0 (non-commercial; commercial via JMBSC)", "commercial_ok": False},
}

BARRA_VALID_FREQS = {"1hr", "3hr", "day", "fx", "mon"}


def build_barra_r2_thredds_url(var, freq, start_yyyymm, end_yyyymm=None, service="dodsC"):
    """Build NCI ob53 BARRA-R2 CORDEX-CMIP6 THREDDS URL (OPeNDAP dodsC or HTTP fileServer)."""
    if freq not in BARRA_VALID_FREQS:
        raise ValueError(f"Unsupported BARRA-R2 freq {freq!r}; expected one of {sorted(BARRA_VALID_FREQS)}")
    if service not in ("dodsC", "fileServer"):
        raise ValueError(f"service must be 'dodsC' or 'fileServer', got {service!r}")
    end_tag = end_yyyymm or start_yyyymm
    base = "https://thredds.nci.org.au/thredds"
    drs = f"ob53/output/reanalysis/AUS-11/BOM/ERA5/historical/hres/BARRA-R2/v1/{freq}/{var}/latest"
    fname = f"{var}_AUS-11_ERA5_historical_hres_BOM_BARRA-R2_v1_{freq}_{start_yyyymm}-{end_tag}.nc"
    return {
        "url": f"{base}/{service}/{drs}/{fname}",
        "license": DATASET_LICENSES["BARRA-R2"]["license"],
        "commercial_ok": True,
    }


def normalize_barra_variable(values, var, freq="day"):
    """Convert BARRA-R2 SI variables (tas K, pr kg m-2 s-1, psl Pa) to degC, mm, or hPa."""
    arr = np.asarray(values, dtype=float)
    v = var.lower()
    if v in ("tas", "tasmax", "tasmin"):
        return arr - 273.15, "degC"
    if v == "psl":
        return arr / 100.0, "hPa"
    if v == "pr":
        if freq == "1hr":
            return arr * 3600.0, "mm/hr"
        if freq == "3hr":
            return arr * 10800.0, "mm/3hr"
        return arr * 86400.0, "mm/day"
    raise ValueError(f"Unsupported BARRA-R2 variable {var!r}")


def check_dataset_license(dataset_name, require_commercial=False):
    """Guard against unintentional commercial use of CC BY-NC-SA datasets such as JRA-3Q."""
    info = DATASET_LICENSES.get(dataset_name)
    if info is None:
        raise KeyError(f"Unknown dataset license policy: {dataset_name!r}")
    if require_commercial and not info["commercial_ok"]:
        raise PermissionError(f"{dataset_name} ({info['license']}) prohibits unapproved commercial use")
    return info
```

## 4. `cos(lat)` area-weighted regional means (`numpy` & `xarray.weighted`)

Regular lat/lon grids converge meridionally toward the poles proportional to $\cos(\phi)$. Never take unweighted `np.nanmean()` over multi-latitude boxes or continents (`60°N` grid cells carry half the surface area of `0°` cells!). Mask invalid/`NaN` cells **before** normalizing the weight sum so masked ocean pixels never dilute land averages.

```python
import xarray as xr


def cosine_lat_weighted_mean(field, lat_deg, region_mask=None):
    """Compute cos(lat) area-weighted mean in NumPy over 1D or 2D latitude grids, masking NaNs."""
    data = np.asarray(field, dtype=float)
    lat = np.asarray(lat_deg, dtype=float)
    if lat.ndim == 1:
        if data.shape[-2] != lat.size:
            raise ValueError(f"1D lat length {lat.size} does not match axis -2 ({data.shape[-2]})")
        weights_2d = np.broadcast_to(np.cos(np.deg2rad(lat))[:, None], data.shape[-2:])
    elif lat.shape == data.shape[-2:]:
        weights_2d = np.cos(np.deg2rad(lat))
    else:
        raise ValueError(f"Incompatible lat shape {lat.shape} for data shape {data.shape}")

    weights_2d = np.maximum(weights_2d, 0.0)
    if region_mask is not None:
        weights_2d = np.where(np.asarray(region_mask, dtype=bool), weights_2d, 0.0)

    valid = np.isfinite(data) & (np.broadcast_to(weights_2d, data.shape) > 0.0)
    w_full = np.where(valid, np.broadcast_to(weights_2d, data.shape), 0.0)
    w_sum = np.sum(w_full, axis=(-2, -1))
    val_sum = np.sum(np.where(valid, data * w_full, 0.0), axis=(-2, -1))
    return np.where(w_sum > 0.0, val_sum / w_sum, np.nan)


def xarray_coslat_weighted_mean(da, lat_dim="lat", lon_dim="lon"):
    """Equivalent xarray.DataArray cos(lat) weighted spatial mean."""
    weights = np.cos(np.deg2rad(da[lat_dim])).clip(min=0.0)
    return da.weighted(weights).mean(dim=(lat_dim, lon_dim))
```

## 5. Executed synthetic verification demo

```python
def run_reanalysis_self_checks():
    # 1. nClimGrid-Daily -scaled vs -prelim selection and masked trailing days
    files = ["ncdd-202611-grd-scaled.nc", "ncdd-202611-grd-prelim.nc", "ncdd-202612-grd-prelim.nc"]
    assert select_nclimgrid_monthly_file(files, "202611")["tier"] == "final_scaled"
    assert select_nclimgrid_monthly_file(files, "202612")["is_prelim"] is True

    prelim_data = np.ma.masked_all((31, 4, 5), dtype=float)
    prelim_data[:4] = 12.5
    scan_prelim = scan_populated_timesteps(prelim_data)
    assert scan_prelim["populated_days"] == 4 and scan_prelim["last_populated_idx"] == 3
    assert scan_prelim["trailing_unpopulated_days"] == 27 and scan_prelim["last_index_is_empty"] is True

    # 2. CHIRPS v3.0 -9999.0 masking when src.nodata=None
    chirps_url = build_chirps_v3_url(2025, 1, 22)
    assert chirps_url.endswith("CHIRPS/v3.0/daily/final/rnl/2025/chirps-v3.0.rnl.2025.01.22.tif")
    chirps_raw = np.array([[-9999.0, -9999.0, 0.0], [0.0, 12.4, 170.94]])
    chirps_clean = mask_chirps_v3_array(chirps_raw, declared_nodata=None)
    assert chirps_clean["valid_land_cells"] == 4 and chirps_clean["masked_cells"] == 2
    assert chirps_clean["wet_cells_gt0"] == 2 and chirps_clean["dry_land_cells_eq0"] == 2
    assert chirps_clean["mean_land_mm"] == 45.835 and chirps_clean["naive_unmasked_mean_mm"] < -3000.0

    # 3. NCI BARRA-R2 URL + units + JRA-3Q commercial license guard
    barra_meta = build_barra_r2_thredds_url("psl", "day", "202401", "202401")
    assert "BARRA-R2/v1/day/psl/latest/psl_AUS-11_ERA5_historical_hres_BOM_BARRA-R2_v1_day_202401-202401.nc" in barra_meta["url"]
    syd_hpa, u = normalize_barra_variable([102570.0], "psl")
    assert abs(float(syd_hpa[0]) - 1025.7) < 1e-6 and u == "hPa"
    try:
        check_dataset_license("JRA-3Q", require_commercial=True)
        raise AssertionError("JRA-3Q CC BY-NC-SA should block commercial flag")
    except PermissionError:
        pass

    # 4. cos(lat) weighted mean vs unweighted poleward bias + xarray equivalence
    lats = np.array([20.0, 40.0, 60.0, 80.0])
    lons = np.array([0.0, 10.0, 20.0])
    # Synthetic warming anomaly strongly amplified in the Arctic (20N=+0.5, 80N=+5.0)
    field = np.array([
        [0.5, 0.5, 0.5],
        [1.2, 1.2, 1.2],
        [2.5, 2.5, 2.5],
        [5.0, np.nan, 5.0],
    ])
    w_np = float(cosine_lat_weighted_mean(field, lats))
    da = xr.DataArray(field, coords={"lat": lats, "lon": lons}, dims=["lat", "lon"])
    w_xr = float(xarray_coslat_weighted_mean(da).item())
    unweighted = float(np.nanmean(field))
    assert abs(w_np - w_xr) < 1e-12
    assert unweighted > w_np + 0.4  # unweighted over-weights Arctic NaN/high-lat cells

    return {
        "prelim_last_idx": scan_prelim["last_populated_idx"],
        "chirps_land_mean_mm": chirps_clean["mean_land_mm"],
        "chirps_unmasked_trap": chirps_clean["naive_unmasked_mean_mm"],
        "barra_syd_hpa": round(float(syd_hpa[0]), 1),
        "coslat_mean": round(w_np, 4),
        "unweighted_mean": round(unweighted, 4),
    }


if __name__ == "__main__":
    print(run_reanalysis_self_checks())
```

Verified local execution output (`Python 3.14.0` / `numpy 2.4.2` / `xarray 2026.2.0`, synthetic fixtures): `{'prelim_last_idx': 3, 'chirps_land_mean_mm': 45.835, 'chirps_unmasked_trap': -3302.44, 'barra_syd_hpa': 1025.7, 'coslat_mean': 1.3861, 'unweighted_mean': 2.0545}`, confirming `-prelim` populated-day scanning, CHIRPS `-9999.0` masking (`nodata=None`), BARRA-R2 URL/license checks, and `cos(lat)` weighted mean equivalence.

## Verification status of this file

| Item | Label | Check |
| --- | --- | --- |
| `scan_populated_timesteps` (`nClimGrid` `-prelim` vs `-scaled`) | Documented (synthetic `MaskedArray` verified) | Local Python 3.14, December 10, 2026 |
| `mask_chirps_v3_array` (`-9999` with `nodata=None`) | Documented (synthetic fixture verified) | Local Python 3.14, December 10, 2026 |
| `build_barra_r2_thredds_url`, units, & `check_dataset_license` | Documented (URL/unit/policy assertions verified) | Local Python 3.14, December 10, 2026 |
| `cosine_lat_weighted_mean` vs. `xarray.weighted` | Documented (exact equivalence `< 1e-12` verified) | Local Python 3.14 / `xarray 2026.2.0`, December 10, 2026 |
| `load_nclimgrid_latest_valid` & `load_chirps_v3_geotiff` | Documented, Replay pending | `ast.parse` verified (`rasterio` absent locally; Dec 8–9 checks in [reanalysis-sources.md](reanalysis-sources.md)) |
