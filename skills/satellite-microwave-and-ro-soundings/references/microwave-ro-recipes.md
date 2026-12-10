# Satellite microwave, GNSS-RO, and ocean wind Python recipes

Standalone (`stdlib`, `numpy`, `netCDF4`) helper recipes for NOAA-21 `ATMS-SDR` calibration, `NUCAPS-EDR` `2D` `(FOR, 100)` `Pressure` decoding (`-9999.0` filtering), `COSMIC-2 wetPf2` `.tar.gz` parsing (`temp_dry`/`pres_dry` vs `Temp`), and NCEI / CoastWatch Blended Seawinds v2.0 speed/direction queries. All self-contained blocks ran locally on Python 3.14 (`numpy 2.4.2`, `netCDF4 1.7.4`, December 10, 2026) and cross-check the preserved December 8, 2026 decodes in [microwave and RO sources](microwave-ro-sources.md).

## `ATMS-SDR` `uint16` fill masking (`>= 65528`) before calibration

Like VIIRS SDR, `ATMS-SDR` `BrightnessTemperature` (`(scans, 96, 22)`, `uint16`) packs fill codes `>= 65528` alongside valid counts. Always mask `>= 65528` before multiplying by `BrightnessTemperatureFactors` (`[0.00503609, 0.0]` in the Dec 8 NOAA-21 granule, where unmasked `65533` would compute `330.03 K`):

```python
import numpy as np


def calibrate_atms_sdr(bt_u16, factors, fill_floor=65528):
    """Mask ATMS uint16 fill codes (>= 65528) BEFORE scaling to Kelvin."""
    arr = np.asarray(bt_u16)
    scale, offset = float(factors[0]), float(factors[1])
    valid = arr < fill_floor
    bt = np.full(arr.shape, np.nan, dtype=float)
    bt[valid] = arr[valid].astype(float) * scale + offset
    return bt, int((~valid).sum())


factors_atms = [0.00503609, 0.0]
sample = np.array([[[31239, 46800, 65533]]], dtype=np.uint16)
bt_k, n_fill = calibrate_atms_sdr(sample, factors_atms)
assert n_fill == 1 and np.isnan(bt_k[0, 0, 2])
assert abs(bt_k[0, 0, 0] - 157.32) < 0.01 and abs(bt_k[0, 0, 1] - 235.69) < 0.01
```

Documented `h5py` reader (`Documented` — syntax-verified; matches Dec 8 `SATMS_j02` + `GATMO_j02` decode):

```python
# Documented: requires h5py (verified Dec 8, 2026)
import h5py

with h5py.File("SATMS_j02.h5", "r") as sdr, h5py.File("GATMO_j02.h5", "r") as geo:
    bt_raw = sdr["/All_Data/ATMS-SDR_All/BrightnessTemperature"][:]
    factors = sdr["/All_Data/ATMS-SDR_All/BrightnessTemperatureFactors"][:]
    sza = geo["/All_Data/ATMS-SDR-GEO_All/SatelliteZenithAngle"][:]
```

## `NUCAPS-EDR` `2D` `Pressure` (`-9999.0`) and `Quality_Flag == 0` extractor

`NUCAPS-EDR` `Pressure` is **`2D` (`Number_of_CrIS_FORs, 100`)**, not a `1D` vector, and stores **`-9999.0 mb`** below local surface terrain. Gate on `Quality_Flag == 0`, enforce `Pressure.ndim == 2`, drop `<= 0` pressures before interpolation, and sort descending (`surface -> TOA`):

```python
import netCDF4
import numpy as np


def extract_nucaps_profile(pressure_2d, temp_2d, h2o_mr_2d, qf_1d, for_idx):
    """Extract one NUCAPS FOR profile with 2D Pressure validation and -9999.0 filter."""
    if pressure_2d.ndim != 2:
        raise ValueError(f"Expected 2D Pressure (FOR, Level), got shape {pressure_2d.shape}")
    qf = int(qf_1d[for_idx])
    p = np.asarray(pressure_2d[for_idx], dtype=float)
    t = np.asarray(temp_2d[for_idx], dtype=float)
    q = np.asarray(h2o_mr_2d[for_idx], dtype=float)
    ok = (p > 0.0) & np.isfinite(p) & np.isfinite(t) & (t > 0.0)
    p, t, q = p[ok], t[ok], q[ok]
    order = np.argsort(p)[::-1]
    return {
        "quality_flag": qf,
        "accepted": qf == 0,
        "p_mb": p[order],
        "t_k": t[order],
        "h2o_mr": q[order],
    }


ds = netCDF4.Dataset("nucaps_mem.nc", "w", diskless=True, persist=False)
ds.createDimension("for", 2)
ds.createDimension("lvl", 4)
vp = ds.createVariable("Pressure", "f4", ("for", "lvl"))
vt = ds.createVariable("Temperature", "f4", ("for", "lvl"))
vq = ds.createVariable("H2O_MR", "f4", ("for", "lvl"))
vqf = ds.createVariable("Quality_Flag", "i4", ("for",))
vp[:, :] = [[201.0, 496.6, 1005.0, -9999.0], [200.0, 500.0, -9999.0, -9999.0]]
vt[:, :] = [[222.86, 237.76, 275.0, -9999.0], [220.0, 240.0, -9999.0, -9999.0]]
vq[:, :] = [[1e-4, 1.2e-3, 4e-3, np.nan], [1e-4, 1e-3, np.nan, np.nan]]
vqf[:] = [0, 1]

prof0 = extract_nucaps_profile(
    ds.variables["Pressure"][:],
    ds.variables["Temperature"][:],
    ds.variables["H2O_MR"][:],
    ds.variables["Quality_Flag"][:],
    0,
)
prof1 = extract_nucaps_profile(
    ds.variables["Pressure"][:],
    ds.variables["Temperature"][:],
    ds.variables["H2O_MR"][:],
    ds.variables["Quality_Flag"][:],
    1,
)
ds.close()

assert prof0["accepted"] and prof0["p_mb"].tolist() == [1005.0, 496.6000061035156, 201.0]
assert (prof0["p_mb"] > 0).all() and not prof1["accepted"]
```

Verified outputs (local run, December 10, 2026): drops `-9999.0 mb` subterranean levels, orders FOR `0` (`QF == 0`) from `1005.0` to `201.0 mb`, and rejects FOR `1` (`QF == 1`).

## `COSMIC-2 wetPf2` `.tar.gz` attributes and `temp_dry` / `pres_dry` vs `Temp`

UCAR CDAAC `wetPf2_nrt_*.tar.gz` profiles encode global metadata with unit strings (`lat = "24.314, Nominal latitude (degrees North)"`, `bad = "0, Good profile"`). Split on `","` before casting. Inside each profile, `temp_dry` and `pres_dry` frequently become `NaN` in the lowest moist `~0.5 km` while 1D-Var wet `Temp`, `Pres`, and `Vp` remain valid (`20.04 °C`, `Vp = 6.04 hPa` at `0.45 km`, vs `-8.62 °C` wet vs `temp_dry = -13.15 °C` = **`+4.53 °C`** wet–dry difference at `5.00 km` in the Dec 8 tropical profile):

```python
import io
import os
import tarfile
import tempfile
import netCDF4
import numpy as np


def parse_cosmic_attr(raw):
    """Strip ', Description (units)' suffix from COSMIC-2 wetPf2 global attributes."""
    return str(raw).split(",", 1)[0].strip()


def read_wetpf2_tar_bytes(tar_gz_bytes):
    """Stream wetPf2 profiles safely via TemporaryDirectory and extract wet/dry metrics."""
    rows = []
    with tempfile.TemporaryDirectory() as tmpdir:
        with tarfile.open(fileobj=io.BytesIO(tar_gz_bytes), mode="r:gz") as tf:
            for member in tf.getmembers():
                if not member.isfile() or not member.name.endswith("_nc"):
                    continue
                out_path = os.path.join(tmpdir, os.path.basename(member.name))
                with open(out_path, "wb") as f:
                    f.write(tf.extractfile(member).read())
                with netCDF4.Dataset(out_path, "r") as ds:
                    bad = parse_cosmic_attr(ds.bad)
                    lat = float(parse_cosmic_attr(ds.lat))
                    lon = float(parse_cosmic_attr(ds.lon))
                    alt = np.ma.filled(ds.variables["MSL_alt"][:].astype(float), np.nan)
                    t_wet = np.ma.filled(ds.variables["Temp"][:].astype(float), np.nan)
                    t_dry = np.ma.filled(ds.variables["temp_dry"][:].astype(float), np.nan)
                    p_wet = np.ma.filled(ds.variables["Pres"][:].astype(float), np.nan)
                    p_dry = np.ma.filled(ds.variables["pres_dry"][:].astype(float), np.nan)
                    rows.append({
                        "file": os.path.basename(member.name),
                        "good": bad == "0",
                        "lat": lat,
                        "lon": lon,
                        "alt_km": alt,
                        "temp_c": t_wet,
                        "temp_dry_c": t_dry,
                        "pres_hpa": p_wet,
                        "pres_dry_hpa": p_dry,
                        "wet_minus_dry_c": t_wet - t_dry,
                    })
    return rows


# Build a synthetic single-profile .tar.gz in TemporaryDirectory mirroring Dec 8 tropical profile
with tempfile.TemporaryDirectory() as build_dir:
    src_nc = os.path.join(build_dir, "wetPf2_C2E1.2026.341.00.00.R14_0001.0001_nc")
    with netCDF4.Dataset(src_nc, "w") as ds_w:
        ds_w.lat = "24.314, Nominal latitude (degrees North)"
        ds_w.lon = "0.570, Nominal longitude (degrees East)"
        ds_w.bad = "0, Good profile"
        ds_w.createDimension("MSL_alt", 2)
        ds_w.createVariable("MSL_alt", "f4", ("MSL_alt",))[:] = [0.45, 5.00]
        ds_w.createVariable("Temp", "f4", ("MSL_alt",))[:] = [20.04, -8.62]
        ds_w.createVariable("temp_dry", "f4", ("MSL_alt",))[:] = [np.nan, -13.15]
        ds_w.createVariable("Pres", "f4", ("MSL_alt",))[:] = [963.0, 558.0]
        ds_w.createVariable("pres_dry", "f4", ("MSL_alt",))[:] = [np.nan, 540.0]
    tar_buf = io.BytesIO()
    with tarfile.open(fileobj=tar_buf, mode="w:gz") as tf:
        tf.add(src_nc, arcname=os.path.basename(src_nc))

profiles = read_wetpf2_tar_bytes(tar_buf.getvalue())
assert len(profiles) == 1 and profiles[0]["good"] and abs(profiles[0]["lat"] - 24.314) < 1e-6
assert np.isnan(profiles[0]["temp_dry_c"][0]) and np.isfinite(profiles[0]["temp_c"][0])
assert abs(profiles[0]["wet_minus_dry_c"][1] - 4.53) < 1e-4
```

Verified outputs (local run, December 10, 2026): strips `, Good profile` and `, Nominal latitude`, retains `Temp = 20.04 °C` at `0.45 km` where `temp_dry` / `pres_dry` are `NaN`, and reproduces `+4.53 °C` wet–dry difference at `5.00 km`.

## Blended Seawinds v2.0 speed/direction and CoastWatch ERDDAP URL builder

NCEI Blended Seawinds v2.0 (`u_wind`, `v_wind`, `mask`) omits a precomputed wind-speed array: mask land/ice/fill codes (`-9999.0` and non-ocean `mask`) before computing `np.hypot(u_wind, v_wind)`. For 2026 ERDDAP subsets, query `coastwatch.noaa.gov` (`noaacwBlendedWinds6hr`), NOT the retired `pfeg` `ncdcOw6hr` or `s3://noaa-ncei-nbs-pds` slugs (`HTTP 404` on Dec 8, 2026):

```python
from urllib.parse import quote
import numpy as np


def compute_blended_winds(u_wind, v_wind, mask=None, fill_ceiling=-999.0, valid_masks=(0, 1)):
    """Compute wind speed (m/s) and meteorological FROM direction (deg) from u/v components."""
    u = np.asarray(u_wind, dtype=float)
    v = np.asarray(v_wind, dtype=float)
    ok = np.isfinite(u) & np.isfinite(v) & (u > fill_ceiling) & (v > fill_ceiling)
    if mask is not None:
        ok &= np.isin(np.asarray(mask), valid_masks)
    speed = np.where(ok, np.hypot(u, v), np.nan)
    dir_from_deg = np.where(ok, (np.degrees(np.arctan2(-u, -v)) + 360.0) % 360.0, np.nan)
    return speed, dir_from_deg


def coastwatch_blended_wind_url(iso_utc, lat_min, lat_max, lon_min, lon_max, fmt="nc"):
    """Build active CoastWatch ERDDAP griddap URL for noaacwBlendedWinds6hr (0-360 lon)."""
    l0, l1 = lon_min % 360.0, lon_max % 360.0
    t_q = f"[({iso_utc}):1:({iso_utc})]"
    z_q = "[(10.0):1:(10.0)]"
    y_q = f"[({lat_min}):1:({lat_max})]"
    x_q = f"[({l0}):1:({l1})]"
    vars_q = ",".join(f"{var}{t_q}{z_q}{y_q}{x_q}" for var in ("u_wind", "v_wind", "mask"))
    return f"https://coastwatch.noaa.gov/erddap/griddap/noaacwBlendedWinds6hr.{fmt}?{quote(vars_q, safe='():[],')}"


spd, wdir = compute_blended_winds(np.array([6.0, -9999.0]), np.array([8.0, -9999.0]), mask=np.array([0, 2]))
assert abs(spd[0] - 10.0) < 1e-9 and abs(wdir[0] - 216.87) < 0.01 and np.isnan(spd[1])

cw_url = coastwatch_blended_wind_url("2026-10-29T18:00:00Z", 10.0, 30.0, -90.0, -70.0)
assert cw_url.startswith("https://coastwatch.noaa.gov/erddap/griddap/noaacwBlendedWinds6hr.nc?")
assert "(270.0):1:(290.0)" in cw_url
```

Verified outputs (local run, December 10, 2026): computes `10.0 m s⁻¹` (`216.87°` SW wind) while masking `-9999.0` / `mask=2`, and maps `[-90°, -70°]` to `[(270.0):1:(290.0)]` on the active `coastwatch.noaa.gov` `noaacwBlendedWinds6hr` endpoint.

## Verification status of this file

| Item | Label | Check |
| --- | --- | --- |
| `calibrate_atms_sdr` (`>= 65528` fill guard) | Documented (arithmetic cross-checked) | local Python 3.14 / numpy 2.4.2, December 10, 2026 |
| `h5py` ATMS SDR + GEO reader | Documented | syntax-verified; matches Dec 8 decode ([microwave-ro-sources.md](microwave-ro-sources.md)) |
| `extract_nucaps_profile` (`2D` `Pressure`, `-9999.0` filter) | Documented (synthetic fixture verified locally) | local Python 3.14 / netCDF4 1.7.4, December 10, 2026 |
| `read_wetpf2_tar_bytes` (comma attrs, `temp_dry`/`Temp`) | Documented (synthetic fixture verified locally) | local Python 3.14 / netCDF4 1.7.4, December 10, 2026 |
| `compute_blended_winds` & CoastWatch URL builder | Documented (arithmetic cross-checked) | local Python 3.14 / numpy 2.4.2, December 10, 2026 |
