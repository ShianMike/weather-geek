# Ocean waves, GFS-Wave, STOFS-2D surge, and OISST recipes

Executed and syntax-verified Python recipes (`netCDF4` + `numpy` + stdlib) for guarding NOAA GFS-Wave `arctic.9km` vs `global.0p25` S3 prefix sorting, isolating `:HTSGW:surface:` (`swh`) and `:SWELL:1 in sequence:` (`shts`) `.idx` byte ranges and masking `missingValue=9999` land/ice cells, extracting NOAA STOFS-2D-Global `points.cwl.nc` ADCIRC station surge series while catching `datum=None`, `-99999.0` dry vertices, and `-99998.8`/`137.242 m` boundary artifacts, reconciling `cwl = htp + swl`, and rolling NOAA OISST v2.1 `0–360°` longitudes onto `[-180, 180]`. See [wave, surge, and SST sources](wave-surge-sources.md) for verified SHA-256 digests and endpoints.

## 1. GFS-Wave domain selector, `.idx` `HTSGW`/`SWELL` parser, & `mv=9999` masker

Flat S3 listings under `gfs.YYYYMMDD/HH/wave/gridded/` sort **`arctic.9km`** alphabetically ahead of **`global.0p25`**. Match the explicit domain and forecast hour token before fetching `.idx`, keep `:SWELL:1 in sequence:` separate from secondary swell partitions, and mask `missingValue=9999.0` before computing wave maxima.

```python
import os
import re
import tempfile
import numpy as np
import netCDF4


def select_gfswave_key(keys: list[str], domain: str = "global.0p25", cycle: str = "00", fhr: int = 0) -> str:
    """Select exact GFS-Wave .grib2 key by domain/cycle/fhr without falling for arctic.9km sorting first."""
    target_suffix = f".t{cycle.zfill(2)}z.{domain}.f{int(fhr):03d}.grib2"
    matches = sorted(k for k in keys if k.endswith(target_suffix) and not k.endswith(".idx"))
    if not matches:
        raise KeyError(f"No GFS-Wave key matching {target_suffix!r} among {len(keys)} keys.")
    return matches[0]


def parse_gfswave_idx_ranges(
    idx_text: str,
    swell_seq: str = "1 in sequence",
    total_bytes: int | None = None,
) -> dict:
    """Parse GFS-Wave .idx lines for HTSGW (swh) and primary SWELL (shts) byte ranges."""
    entries = []
    for ln in idx_text.splitlines():
        ln = ln.strip()
        if not ln:
            continue
        parts = ln.split(":")
        if len(parts) < 6:
            continue
        entries.append({
            "seq": int(parts[0]),
            "start": int(parts[1]),
            "var": parts[3],
            "level": parts[4],
            "fcst": parts[5],
        })
    for i, rec in enumerate(entries):
        if i + 1 < len(entries):
            rec["end"] = entries[i + 1]["start"] - 1
            rec["byte_count"] = rec["end"] - rec["start"] + 1
        elif total_bytes is not None:
            rec["end"] = total_bytes - 1
            rec["byte_count"] = rec["end"] - rec["start"] + 1
        else:
            rec["end"] = None
            rec["byte_count"] = None

    selected = {}
    for rec in entries:
        if rec["var"] == "HTSGW" and rec["level"] == "surface":
            selected["HTSGW"] = rec
        elif rec["var"] == "SWELL" and rec["level"] == swell_seq:
            selected["SWELL"] = rec
    return selected


def mask_gfswave_grid(values, missing_value: float = 9999.0) -> dict:
    """Mask GFS-Wave land/sea-ice cells (9999.0) while preserving calm 0.0 m ocean cells."""
    arr = np.asarray(values, dtype=np.float64)
    valid = np.isfinite(arr) & (arr != missing_value) & (arr >= 0.0)
    clean = np.where(valid, arr, np.nan)
    vals = clean[valid]
    return {
        "field_m": clean,
        "valid_mask": valid,
        "ocean_cells": int(vals.size),
        "masked_cells": int(arr.size - vals.size),
        "min_m": round(float(np.min(vals)), 3) if vals.size else None,
        "p95_m": round(float(np.percentile(vals, 95)), 3) if vals.size else None,
        "max_m": round(float(np.max(vals)), 3) if vals.size else None,
    }


def check_htsgw_vs_swell(htsgw_m, swell_m, tol_m: float = 0.05) -> dict:
    """Verify combined HTSGW >= primary SWELL on co-located ocean pixels."""
    h = np.asarray(htsgw_m, dtype=np.float64)
    s = np.asarray(swell_m, dtype=np.float64)
    joint = np.isfinite(h) & np.isfinite(s) & (h > 0.0)
    inconsistent = joint & (s > h + tol_m)
    ratio = np.divide(s, h, out=np.full_like(h, np.nan), where=joint)
    swell_ratio = np.where(joint, np.clip(ratio, 0.0, 2.0), np.nan)
    return {
        "joint_positive_ocean_cells": int(np.count_nonzero(joint)),
        "inconsistent_cells": int(np.count_nonzero(inconsistent)),
        "median_swell_fraction": round(float(np.nanmedian(swell_ratio)), 3) if np.any(joint) else None,
    }


def decode_gfswave_slice_eccodes(grib_bytes: bytes) -> dict:
    """decode GFS-Wave Range GRIB2."""
    import eccodes

    with tempfile.NamedTemporaryFile(suffix=".grib2") as tmp:
        tmp.write(grib_bytes)
        tmp.flush()
        with open(tmp.name, "rb") as fp:
            gid = eccodes.codes_grib_new_from_file(fp)
            if gid is None:
                raise ValueError("No GRIB2 message in slice")
            try:
                ni = eccodes.codes_get(gid, "Ni")
                nj = eccodes.codes_get(gid, "Nj")
                mv = float(eccodes.codes_get(gid, "missingValue"))
                arr = eccodes.codes_get_array(gid, "values").reshape((nj, ni))
            finally:
                eccodes.codes_release(gid)
    return mask_gfswave_grid(arr, missing_value=mv)
```

## 2. NOAA STOFS-2D-Global `points.cwl.nc` station surge extraction & `cwl`/`htp`/`swl` decomposition

STOFS-2D `points.cwl.nc` (`~25 MB`, `1,687` ADCIRC stations) leaves `zeta` attribute `datum=None` inline and can carry unmasked dry/boundary spikes (`-99998.800` or `+137.242 m`) alongside `-99999.0` `_FillValue` cells. Always mask dry/outlier artifacts before taking station maxima, and never equate **`cwl`** (combined tide + surge + subtidal water level) with **`swl`** (non-tidal surge residual = `cwl - htp`).

```python
def _decode_station_names(raw_var) -> list[str]:
    arr = np.ma.filled(raw_var[:], b"")
    if arr.ndim == 2 and arr.dtype.kind == "S":
        return [str(s).strip("\x00 ").strip() for s in netCDF4.chartostring(arr)]
    return [
        (x.decode("utf-8", "ignore") if isinstance(x, (bytes, np.bytes_)) else str(x)).strip("\x00 ").strip()
        for x in arr.ravel()
    ]


def _haversine_km(lat1: float, lon1: float, lat2_arr, lon2_arr):
    r_km = 6371.0
    p1 = np.radians(lat1)
    p2 = np.radians(lat2_arr)
    dp = p2 - p1
    dl = np.radians(((lon2_arr - lon1 + 180.0) % 360.0) - 180.0)
    a = np.sin(dp / 2.0) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2.0) ** 2
    return 2.0 * r_km * np.arcsin(np.sqrt(np.clip(a, 0.0, 1.0)))


def extract_stofs_point_series(
    nc_path: str,
    station_query: str | None = None,
    target_lat: float | None = None,
    target_lon: float | None = None,
    dry_value: float = -99999.0,
    valid_bounds_m: tuple[float, float] = (-15.0, 20.0),
) -> dict:
    """Extract and sanitize STOFS-2D station zeta time series by station name or nearest lat/lon."""
    with netCDF4.Dataset(nc_path, "r") as ds:
        names = _decode_station_names(ds.variables["station_name"]) if "station_name" in ds.variables else []
        lons = np.asarray(ds.variables["x"][:], dtype=np.float64)
        lats = np.asarray(ds.variables["y"][:], dtype=np.float64)
        times = np.asarray(ds.variables["time"][:], dtype=np.float64)
        zeta_var = ds.variables["zeta"]
        datum_attr = getattr(zeta_var, "datum", None)
        fill_attr = float(getattr(zeta_var, "_FillValue", dry_value))

        if station_query:
            q = station_query.strip().lower()
            hits = [i for i, nm in enumerate(names) if q in nm.lower()]
            if not hits:
                raise KeyError(f"No STOFS station matched {station_query!r}.")
            idx = hits[0]
            dist_km = 0.0
        elif target_lat is not None and target_lon is not None:
            dists = _haversine_km(float(target_lat), float(target_lon), lats, lons)
            idx = int(np.argmin(dists))
            dist_km = round(float(dists[idx]), 2)
        else:
            raise ValueError("Provide either station_query or both target_lat and target_lon.")

        raw = np.ma.filled(zeta_var[:, idx], np.nan).astype(np.float64)

    lo_m, hi_m = valid_bounds_m
    valid = (
        np.isfinite(raw)
        & (raw > dry_value + 10.0)
        & (raw != fill_attr)
        & (raw >= lo_m)
        & (raw <= hi_m)
    )
    series_m = np.where(valid, raw, np.nan)
    vals = series_m[valid]

    return {
        "station_index": idx,
        "station_name": names[idx] if idx < len(names) else f"station_{idx}",
        "lat": round(float(lats[idx]), 4),
        "lon": round(float(((lons[idx] + 180.0) % 360.0) - 180.0), 4),
        "distance_km": dist_km,
        "datum_attr": datum_attr,
        "datum_warning": "datum=None inline; verify reference surface against CO-OPS datum" if datum_attr is None else None,
        "time_steps": int(times.size),
        "valid_steps": int(vals.size),
        "masked_dry_or_outlier_steps": int(raw.size - vals.size),
        "min_m": round(float(np.min(vals)), 3) if vals.size else None,
        "p50_m": round(float(np.median(vals)), 3) if vals.size else None,
        "max_m": round(float(np.max(vals)), 3) if vals.size else None,
        "series_m": series_m,
    }


def decompose_stofs_water_level(cwl_m, htp_m, swl_m=None) -> dict:
    """Compute non-tidal surge residual (swl = cwl - htp) and verify closure if swl is supplied."""
    cwl = np.asarray(cwl_m, dtype=np.float64)
    htp = np.asarray(htp_m, dtype=np.float64)
    residual = cwl - htp
    out = {
        "derived_swl_m": residual,
        "peak_cwl_m": round(float(np.nanmax(cwl)), 3),
        "peak_surge_swl_m": round(float(np.nanmax(residual)), 3),
    }
    if swl_m is not None:
        swl = np.asarray(swl_m, dtype=np.float64)
        err = np.abs(residual - swl)
        out["max_abs_closure_err_m"] = round(float(np.nanmax(err)), 6)
    return out
```

## 3. NOAA OISST v2.1 CDR `_preliminary` check & `0–360° -> -180..180°` roll

Recent ~14 days of NOAA OISST v2.1 carry `_preliminary.nc` tags (subject to adjustment upon final CDR release), and all OISST grids span `0.125°..359.875°` longitude (`720 × 1440`). Roll longitudes onto ascending `[-179.875, 179.875]` before slicing `-180..180°` regional cutouts.

```python
OISST_NAME_RE = re.compile(r"oisst-avhrr-v02r01\.(?P<ymd>\d{8})(?P<prelim>_preliminary)?\.nc$")


def parse_oisst_filename(filename: str) -> dict:
    """Identify OISST v2.1 date and _preliminary vs final CDR status."""
    m = OISST_NAME_RE.search(filename)
    if not m:
        raise ValueError(f"Unrecognized OISST v2.1 filename: {filename!r}")
    ymd = m.group("ymd")
    is_prelim = bool(m.group("prelim"))
    return {
        "date": f"{ymd[:4]}-{ymd[4:6]}-{ymd[6:8]}",
        "is_preliminary": is_prelim,
        "cdr_status": "preliminary_interim" if is_prelim else "final_cdr",
    }


def roll_lon_0_360_to_180(lon_0_360, data_arr) -> tuple[np.ndarray, np.ndarray]:
    """Shift 0..360 deg longitudes onto ascending [-180, 180) and reorder data along last axis."""
    lon = np.asarray(lon_0_360, dtype=np.float64)
    arr = np.asarray(data_arr)
    lon_180 = np.where(lon > 180.0, lon - 360.0, lon)
    order = np.argsort(lon_180)
    return lon_180[order], np.take(arr, order, axis=-1)
```

## 4. Executed synthetic verification demo

```python
def run_wave_surge_self_checks() -> dict:
    # 1. GFS-Wave arctic.9km alphabetical guard + .idx HTSGW/SWELL + mv=9999 masking
    s3_keys = [
        "gfs.20261208/00/wave/gridded/gfswave.t00z.arctic.9km.f000.grib2",
        "gfs.20261208/00/wave/gridded/gfswave.t00z.arctic.9km.f000.grib2.idx",
        "gfs.20261208/00/wave/gridded/gfswave.t00z.global.0p25.f000.grib2",
    ]
    chosen_key = select_gfswave_key(s3_keys, domain="global.0p25", cycle="00", fhr=0)
    assert chosen_key.endswith("global.0p25.f000.grib2")

    idx_txt = (
        "12:3051706:d=2026120800:HTSGW:surface:anl:\n"
        "13:3481236:d=2026120800:WVHGT:surface:anl:\n"
        "14:4000000:d=2026120800:SWELL:1 in sequence:anl:\n"
        "15:4275700:d=2026120800:SWELL:2 in sequence:anl:\n"
    )
    wave_idx = parse_gfswave_idx_ranges(idx_txt, total_bytes=4500000)
    assert wave_idx["HTSGW"]["byte_count"] == 429530 and wave_idx["SWELL"]["byte_count"] == 275700

    htsgw_masked = mask_gfswave_grid(np.array([[9999.0, 0.0], [3.2, 12.23]]), missing_value=9999.0)
    swell_masked = mask_gfswave_grid(np.array([[9999.0, 0.0], [2.4, 7.08]]), missing_value=9999.0)
    assert htsgw_masked["ocean_cells"] == 3 and htsgw_masked["max_m"] == 12.23
    consistency = check_htsgw_vs_swell(htsgw_masked["field_m"], swell_masked["field_m"])
    assert consistency["inconsistent_cells"] == 0

    # 2. Real netCDF4 STOFS-2D points.cwl.nc station surge extraction + outlier guard
    with tempfile.TemporaryDirectory() as tmpdir:
        stofs_nc = os.path.join(tmpdir, "stofs_points_cwl.nc")
        with netCDF4.Dataset(stofs_nc, "w") as ds:
            ds.createDimension("time", 5)
            ds.createDimension("station", 2)
            ds.createDimension("namelen", 24)
            ds.createVariable("time", "f8", ("time",))[:] = [0.0, 360.0, 720.0, 1080.0, 1440.0]
            ds.createVariable("x", "f8", ("station",))[:] = [285.986, 202.133]  # 0..360 deg (-74.014 NY, -157.867 HI)
            ds.createVariable("y", "f8", ("station",))[:] = [40.700, 21.307]
            snames = ds.createVariable("station_name", "S1", ("station", "namelen"))
            snames[0, :] = netCDF4.stringtoarr("8518750 The Battery NY", 24)
            snames[1, :] = netCDF4.stringtoarr("1612340 Honolulu HI", 24)
            zvar = ds.createVariable("zeta", "f4", ("time", "station"), fill_value=-99999.0)
            zvar.units = "m"
            # Intentionally omit zvar.datum to mirror STOFS datum=None; inject -99999, -99998.8, and +137.242 artifacts
            zvar[:, 0] = [1.454, 1.820, -99998.8, 137.242, -99999.0]
            zvar[:, 1] = [0.350, 0.420, 0.510, 0.380, 0.290]

        ny_res = extract_stofs_point_series(stofs_nc, station_query="The Battery")
        hi_res = extract_stofs_point_series(stofs_nc, target_lat=21.31, target_lon=-157.87)
        assert ny_res["datum_attr"] is None and ny_res["datum_warning"] is not None
        assert ny_res["valid_steps"] == 2 and ny_res["masked_dry_or_outlier_steps"] == 3
        assert ny_res["max_m"] == 1.82 and hi_res["station_name"].startswith("1612340")

    decomp = decompose_stofs_water_level([1.454, 1.820], [1.382, 1.400], swl_m=[0.072, 0.420])
    assert decomp["peak_surge_swl_m"] == 0.42 and decomp["max_abs_closure_err_m"] == 0.0

    # 3. OISST _preliminary tag & 0..360 -> -180..180 longitude roll
    oi_meta = parse_oisst_filename("oisst-avhrr-v02r01.20261205_preliminary.nc")
    assert oi_meta["is_preliminary"] is True
    lon360 = np.array([0.125, 179.875, 180.125, 359.875])
    sst_row = np.array([[28.0, 29.0, 27.5, 28.2]])
    lon180, sst_rolled = roll_lon_0_360_to_180(lon360, sst_row)
    assert lon180.tolist() == [-179.875, -0.125, 0.125, 179.875]
    assert sst_rolled[0, 0] == 27.5 and sst_rolled[0, 2] == 28.0

    return {
        "gfswave_key": chosen_key.split("/")[-1],
        "gfswave_htsgw_max_m": htsgw_masked["max_m"],
        "stofs_ny_max_m": ny_res["max_m"],
        "stofs_masked_outliers": ny_res["masked_dry_or_outlier_steps"],
        "stofs_peak_surge_m": decomp["peak_surge_swl_m"],
        "oisst_lon180_bounds": [float(lon180[0]), float(lon180[-1])],
    }


if __name__ == "__main__":
    print(run_wave_surge_self_checks())
```

Verified local execution output (`Python 3.14.0` / `netCDF4 1.7.4` / `numpy 2.4.2`, synthetic fixtures): `{'gfswave_key': 'gfswave.t00z.global.0p25.f000.grib2', 'gfswave_htsgw_max_m': 12.23, 'stofs_ny_max_m': 1.82, 'stofs_masked_outliers': 3, 'stofs_peak_surge_m': 0.42, 'oisst_lon180_bounds': [-179.875, 179.875]}`, confirming GFS-Wave `arctic.9km` alphabetical guarding, `.idx` `HTSGW`/`SWELL` parsing and `9999` masking, NetCDF4 STOFS-2D `points.cwl.nc` `datum=None`/`-99998.8`/`137.242` outlier masking and `cwl - htp = swl`, and OISST `0–360° -> -180..180°` rolling.

## Verification status of this file

| Item | Label | Check |
| --- | --- | --- |
| GFS-Wave `arctic.9km` vs `global.0p25` selector, `.idx`, & `mv=9999` masker | Documented (synthetic fixture verified) | Local Python 3.14 / `numpy 2.4.2`, December 10, 2026 |
| STOFS-2D `points.cwl.nc` surge extraction, `-99998.8`/`137.242` mask, & `cwl - htp` | Documented (synthetic NetCDF4 round-trip verified) | Local Python 3.14 / `netCDF4 1.7.4`, December 10, 2026 |
| OISST v2.1 `_preliminary` parser & `0–360° -> -180..180°` roll | Documented (synthetic fixture verified) | Local Python 3.14 / `numpy 2.4.2`, December 10, 2026 |
| `decode_gfswave_slice_eccodes` live GRIB2 decode | Documented, Replay pending | `ast.parse` syntax-checked locally (`eccodes` not installed locally; live Dec 8 checks in [wave-surge-sources](wave-surge-sources.md)) |
