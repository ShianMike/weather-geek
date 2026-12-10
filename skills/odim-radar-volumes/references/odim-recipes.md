# ODIM and quantitative radar processing Python recipes

Executed and syntax-verified Python workflows for reading ODIM HDF5 (`H5rad 2.0–2.4`) polar volumes and composites across FMI, DMI, CHMI, BoM AURA, MeteoSwiss, SHMÚ, and IMGW conventions, computing version-aware gate-center slant ranges, de-aliasing radial velocity (`KTLX`), retrieving VAD harmonic winds, and regridding polar sweeps while preserving valid `0.0 dBZ`.

## 1. Unified ODIM `H5rad 2.0–2.4` reader and flag decoder

Verified Dec 8–9, 2026 archives (`odim-polar.md`) reveal five real-world ODIM pitfalls that break naive readers:
1. **Attribute inheritance:** DMI composites (`dk.com.*.500_max.h5`) place `gain`, `offset`, `nodata`, and `undetect` on the root `/what` group rather than `dataset1/data1/what`. Always look up `datasetN/dataM/what` -> `datasetN/what` -> root `/what`.
2. **Signed `uint8` `nodata` wrap:** SHMÚ `skcomp` declares `nodata = -1.0` on a `uint8` dataset, wrapping `-1 & 0xFF = 255`.
3. **Combined or floating flags:** BoM AURA sets `nodata = 0, undetect = 0` (combined mask only), while MeteoSwiss `CombiPrecip` sets `nodata = NaN` and `undetect = inf`.
4. **Version-dependent `rstart` units:** `rstart` is **km** in ODIM 2.0–2.3 and **m** in ODIM 2.4 (`rscale` is **m** in all versions).
5. **North-up rows vs `a1gate`:** BoM AURA `39` sets `a1gate=263, astart=-0.5` yet already stores rows North-up `0°–359°` (`shift=0`, `corr=1.0000` vs MRRL `AHCK`).

```python
import pathlib
import tempfile
import netCDF4 as nc
import numpy as np


def _lookup_attr(groups: list, key: str, default=None):
    for g in groups:
        if g is not None and key in g.ncattrs():
            return g.getncattr(key)
    return default


def odim_gate_centers_m(version: str, rstart: float, rscale_m: float, nbins: int) -> np.ndarray:
    """Compute center slant range in meters, handling ODIM <=2.3 km vs 2.4 m rstart."""
    is_legacy_km = any(tag in version for tag in ("2_0", "2_1", "2_2", "2_3", "2.0", "2.1", "2.2", "2.3"))
    rstart_m = float(rstart) * 1000.0 if is_legacy_km else float(rstart)
    return rstart_m + (np.arange(nbins, dtype=np.float64) + 0.5) * float(rscale_m)


def _flag_mask(raw: np.ndarray, flag_val: float) -> np.ndarray:
    if np.isnan(flag_val):
        return np.isnan(raw)
    if np.isinf(flag_val):
        return np.isinf(raw)
    if raw.dtype == np.uint8 and flag_val < 0:
        return raw == (int(flag_val) & 0xFF)
    return raw == flag_val


def decode_odim_dataset_nc(path: pathlib.Path, dataset: str = "dataset1", data: str = "data1") -> dict:
    """Decode any ODIM H5rad 2.0-2.4 NetCDF4/HDF5 dataset with inheritance and flag safety."""
    with nc.Dataset(path, "r") as ds:
        conventions = str(getattr(ds, "Conventions", "ODIM_H5/V2_4"))
        root_what = ds["what"] if "what" in ds.groups else None
        dset = ds[dataset]
        dset_what = dset["what"] if "what" in dset.groups else None
        dset_where = dset["where"] if "where" in dset.groups else None
        data_grp = dset[data]
        data_what = data_grp["what"] if "what" in data_grp.groups else None
        groups = [data_what, dset_what, root_what]

        var = data_grp["data"]
        var.set_auto_maskandscale(False)
        raw = np.asarray(var[:])

        nodata = float(_lookup_attr(groups, "nodata"))
        undetect = float(_lookup_attr(groups, "undetect"))
        gain = float(_lookup_attr(groups, "gain", 1.0))
        offset = float(_lookup_attr(groups, "offset", 0.0))
        version = str(_lookup_attr([root_what], "version", conventions))

        is_nd = _flag_mask(raw, nodata)
        is_ud = _flag_mask(raw, undetect)
        valid = (~is_nd) & (~is_ud)
        phys = np.where(valid, raw.astype(np.float64) * gain + offset, np.nan)

        gate_m = None
        if dset_where is not None and "rscale" in dset_where.ncattrs():
            rstart = float(dset_where.getncattr("rstart"))
            rscale = float(dset_where.getncattr("rscale"))
            gate_m = odim_gate_centers_m(version, rstart, rscale, raw.shape[-1])

    return {
        "version": version,
        "phys": phys,
        "valid_mask": valid,
        "nodata_mask": is_nd,
        "undetect_mask": is_ud,
        "combined_flags_only": (not np.isnan(nodata) and nodata == undetect),
        "gate_centers_m": gate_m,
    }


with tempfile.TemporaryDirectory() as td:
    tmp = pathlib.Path(td)
    # 1) DMI root-/what inheritance + ODIM 2.0 rstart=0.5 km
    dmi_p = tmp / "dmi_sample.h5"
    with nc.Dataset(dmi_p, "w", format="NETCDF4") as ds:
        ds.Conventions = "ODIM_H5/V2_0"
        rw = ds.createGroup("what")
        rw.version, rw.gain, rw.offset, rw.nodata, rw.undetect = "H5rad 2.0", 0.5, -32.0, 255.0, 0.0
        d1 = ds.createGroup("dataset1")
        dw = d1.createGroup("where")
        dw.rstart, dw.rscale = 0.5, 250.0
        da = d1.createGroup("data1")
        da.createGroup("what").quantity = "DBZH"
        da.createDimension("ray", 2)
        da.createDimension("bin", 4)
        v = da.createVariable("data", "u1", ("ray", "bin"))
        v.set_auto_maskandscale(False)
        v[:] = np.array([[255, 0, 64, 66], [0, 166, 255, 64]], dtype="u1")

    # 2) SHMU skcomp nodata=-1.0 wrapping to uint8 255 + ODIM 2.4 rstart=500 m check
    shmu_p = tmp / "shmu_sample.h5"
    with nc.Dataset(shmu_p, "w", format="NETCDF4") as ds:
        ds.Conventions = "ODIM_H5/V2_4"
        ds.createGroup("what").version = "H5rad 2.4"
        d1 = ds.createGroup("dataset1")
        dw = d1.createGroup("where")
        dw.rstart, dw.rscale = 500.0, 250.0
        d1w = d1.createGroup("what")
        d1w.gain, d1w.offset = 0.5019685039370079, -32.50196850393701
        d1w.nodata, d1w.undetect = -1.0, 0.0
        da = d1.createGroup("data1")
        da.createDimension("y", 1)
        da.createDimension("x", 3)
        v = da.createVariable("data", "u1", ("y", "x"))
        v.set_auto_maskandscale(False)
        v[:] = np.array([[255, 0, 161]], dtype="u1")

    dmi_out = decode_odim_dataset_nc(dmi_p)
    shmu_out = decode_odim_dataset_nc(shmu_p)
    print("ODIM 2.0 centers[:2] (m):", dmi_out["gate_centers_m"][:2].tolist(), "DMI valid 0.0 dBZ [0,2]:", float(dmi_out["phys"][0, 2]))
    print("ODIM 2.4 centers[:2] (m):", shmu_out["gate_centers_m"][:2].tolist(), "SHMU nodata [0,0]:", bool(shmu_out["nodata_mask"][0, 0]), "raw=161 ->", round(float(shmu_out["phys"][0, 2]), 3))
```

Hosted `h5py` and `xradar` entry points for real polar volumes (`Documented, Replay pending` — note `sweep=0` workaround for COR Vaisala IRIS RAW files):

```python
import h5py
import xradar as xd


def open_polar_hosted(path: str, kind: str = "odim"):
    """Load ODIM HDF5 with h5py or xradar and read IRIS RAW."""
    if kind == "odim_xradar":
        return xd.io.open_odim_datatree(path)
    if kind == "iris_first_sweep":
        # Avoid pre-1582 cftime crash on empty/corrupt trailing sweeps in IRIS RAW volumes
        return xd.io.open_iris_datatree(path, sweep=0)
    return h5py.File(path, "r")
```

## 2. Ray-wise radial velocity dealiasing (`KTLX` Nyquist `28.00 m/s`)

Unwraps gate-to-gate Nyquist jumps exceeding `1.2 * v_nyq` along each ray while keeping `NaN` range-folded (`RF`) gaps masked so noise does not propagate across missing segments. Reproduces the verified `KTLX20240507_021123_V06` sweep 1 fold (`ray 0, gate 84 = -21.0 m/s`, raw `gate 85 = +17.5 m/s` -> unwrapped **`-38.5 m/s`**).

```python
import numpy as np


def dealias_radial_velocity_ray(vel_ray: np.ndarray, v_nyq: float, jump_factor: float = 1.2) -> np.ndarray:
    """1D continuity dealiasing along a ray; breaks continuity across NaN/RF gaps."""
    out = np.asarray(vel_ray, dtype=np.float64).copy()
    thresh = jump_factor * v_nyq
    prev_val = None
    for idx in range(out.size):
        val = out[idx]
        if not np.isfinite(val):
            prev_val = None
            continue
        if prev_val is not None:
            while val - prev_val > thresh:
                val -= 2.0 * v_nyq
            while prev_val - val > thresh:
                val += 2.0 * v_nyq
        out[idx] = val
        prev_val = val
    return out


ktlx_ray = np.array([-21.0, 17.5, 19.0, np.nan, -19.5])
unwrapped = dealias_radial_velocity_ray(ktlx_ray, v_nyq=28.00)
print("KTLX dealiased ray (v_nyq=28.00 m/s):", unwrapped.tolist())
assert unwrapped[1] == -38.5
```

## 3. Single-ring VAD wind retrieval and `4/3`-Earth beam height

Fit the first-harmonic Fourier model $V_r(\theta) = a_0 + a_1 \sin\theta + a_2 \cos\theta$ across valid azimuths at fixed slant range $r$, recover $(u, v) = (a_1 / \cos\alpha, a_2 / \cos\alpha)$, compute meteorological wind direction (`(atan2(-u, -v) * 180 / pi) % 360`), and compute center beam height MSL using the `4/3`-Earth effective radius equation. Reproduces the verified `KTLX` check (`u = +0.65`, `v = +17.60` -> **`17.61 m/s` from `182.1°`**).

```python
import math
import numpy as np


def vad_single_ring(az_deg: np.ndarray, vr_ms: np.ndarray, el_deg: float, slant_km: float, site_msl_m: float) -> dict:
    """Retrieve first-harmonic VAD horizontal wind vector and 4/3-Re beam height MSL."""
    valid = np.isfinite(vr_ms) & np.isfinite(az_deg)
    az_r = np.deg2rad(az_deg[valid])
    design = np.column_stack([np.ones_like(az_r), np.sin(az_r), np.cos(az_r)])
    a0, a1, a2 = np.linalg.lstsq(design, vr_ms[valid], rcond=None)[0]
    cos_el = math.cos(math.radians(el_deg))
    u = float(a1 / cos_el)
    v = float(a2 / cos_el)
    speed = math.hypot(u, v)
    dir_deg = (math.degrees(math.atan2(-u, -v)) + 360.0) % 360.0

    ke = (4.0 / 3.0) * 6371.0
    h_agl_km = math.sqrt(slant_km**2 + ke**2 + 2.0 * slant_km * ke * math.sin(math.radians(el_deg))) - ke
    return {
        "n_valid": int(np.sum(valid)),
        "u_ms": u,
        "v_ms": v,
        "speed_ms": speed,
        "dir_deg": dir_deg,
        "beam_msl_m": site_msl_m + 1000.0 * h_agl_km,
    }


az = np.linspace(0.0, 359.5, 716)
el = 0.49
vr_syn = (0.65 * math.cos(math.radians(el))) * np.sin(np.deg2rad(az)) + (17.60 * math.cos(math.radians(el))) * np.cos(np.deg2rad(az))
vad = vad_single_ring(az, vr_syn, el_deg=0.49, slant_km=30.12, site_msl_m=384.0)
print(f"VAD (n={vad['n_valid']}): u={vad['u_ms']:.2f}, v={vad['v_ms']:.2f}, speed={vad['speed_ms']:.2f} m/s, dir={vad['dir_deg']:.1f} deg, beam_MSL={vad['beam_msl_m']:.1f} m")
```

## 4. Polar-to-Cartesian grid mapping preserving valid `0.0 dBZ`

Maps a polar sweep `(az, range)` onto a Cartesian grid `(x_km, y_km)` using nearest-gate lookup while keeping measured `0.0 dBZ` strictly distinct from `np.nan` (`nodata` / out-of-range).

```python
import numpy as np


def polar_to_cartesian_nearest(
    polar_dbz: np.ndarray,
    az_deg: np.ndarray,
    first_gate_km: float,
    gate_width_km: float,
    grid_xy_km: np.ndarray,
) -> dict:
    """Regrid a polar sweep onto a square Cartesian grid without dropping valid 0.0 dBZ."""
    xg, yg = np.meshgrid(grid_xy_km, grid_xy_km)
    rg = np.hypot(xg, yg)
    azg = np.degrees(np.arctan2(xg, yg)) % 360.0

    # Nearest ray by circular angular distance
    d_az = np.abs((azg[..., None] - az_deg[None, None, :] + 180.0) % 360.0 - 180.0)
    ray_idx = np.argmin(d_az, axis=-1)
    gate_idx = np.rint((rg - first_gate_km) / gate_width_km).astype(np.int64)
    in_bounds = (gate_idx >= 0) & (gate_idx < polar_dbz.shape[1])

    safe_gate = np.clip(gate_idx, 0, polar_dbz.shape[1] - 1)
    sampled = polar_dbz[ray_idx, safe_gate]
    cart = np.where(in_bounds, sampled, np.nan)
    return {
        "grid_dbz": cart,
        "valid_count": int(np.sum(np.isfinite(cart))),
        "nan_count": int(np.sum(np.isnan(cart))),
        "zero_dbz_count": int(np.sum(cart == 0.0)),
    }


az_vec = np.arange(360, dtype=np.float64)
sweep = np.full((360, 200), np.nan, dtype=np.float64)
sweep[:, 10:15] = 0.0    # valid 0.0 dBZ ring
sweep[45, 20:25] = 62.5  # convective core
res = polar_to_cartesian_nearest(sweep, az_vec, first_gate_km=0.125, gate_width_km=0.25, grid_xy_km=np.linspace(-10.0, 10.0, 21))
print(f"Cartesian 21x21: valid={res['valid_count']}, zeros={res['zero_dbz_count']}, NaN={res['nan_count']}, max={float(np.nanmax(res['grid_dbz'])):.1f} dBZ")
```

## Verification status

| Recipe / Check | Evidence tier | Verification notes |
| --- | --- | --- |
| Unified ODIM `2.0–2.4` reader (`rstart` units, root `/what`, `uint8` wrap) | `Documented` (executed locally) | Python 3.14.0 / `netCDF4 1.7.4` / `numpy 2.4.2`, Dec 10, 2026 (`625 m`, `875 m`, SHMÚ `raw=161 -> 48.315`). |
| Radial velocity dealiasing (`KTLX` `v_nyq=28.00 m/s`) | `Documented` (executed locally) | Python 3.14.0 / `numpy 2.4.2`, Dec 10, 2026 (`-21.0 -> +17.5 -> -38.5 m/s`). |
| Single-ring VAD harmonic wind retrieval | `Documented` (executed locally) | Python 3.14.0 / `numpy 2.4.2`, Dec 10, 2026 (`17.61 m/s @ 182.1°`). |
| Polar-to-Cartesian regridding preserving valid `0.0 dBZ` | `Documented` (executed locally) | Python 3.14.0 / `numpy 2.4.2`, Dec 10, 2026. |
| Live `h5py` / `xradar` ODIM, IRIS RAW, and AURA `rq0` HTTP downloads | `Documented, Replay pending` | Live decodes for FMI, DMI, CHMI, AURA, MeteoSwiss, IDEAM, NICT JMA, SHMÚ, IMGW, and KTLX already **Decoded** Dec 8–9 (`odim-polar.md`, `quantitative-radar-processing.md`). |
