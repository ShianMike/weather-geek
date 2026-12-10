# Regional NWP and polar radar decoding recipes

Executed and syntax-verified Python workflows for decoding five regional meteorological model and radar systems documented in [model access and verification](model-sources.md):
1. **DWD `ICON` / `ICON-EU` / `ICON-D2`**: `.bz2` decompression, icosahedral unstructured cell counts (`2,949,120` / `768,608` / `542,040`), `uuidOfHGrid` pairing with `CLAT`/`CLON`, 3D unit-sphere chord `cKDTree` k-NN lookup, and `eccodes` extraction.
2. **ECCC `HRDPS 2.5 km` / `RDPS 10 km` / `GDPS 15 km`**: `decode_times=False` + `cftime` `proleptic_gregorian` calendar decoding, rotated lat-lon (`ob_tran`) and CMC polar-stereographic reprojection (`pyproj`), and retired-path guards.
3. **JMA `RISH MSM`/`GSM` NetCDF & `NICT DRT 200` RLE polar radar (`GDT 50120`)**: descending-latitude `scale_factor`/`add_offset` RISH NetCDF extraction plus a pure-Python **GRIB2 `DRT 200` run-length decoder** (`lngu = 2**nbit - 1 - maxv`, base-`lngu` multi-digit runs, and sign-bit `32768` Doppler velocity unpacking) with `eccodes` Section 5/7 fallback.
4. **Météo-France `AROME 0.01°` / `ARPEGE 0.1°`**: MF Portail WCS 2.0.1 / keyless `meteofrance-pnt` subset builders, `xarray` regular lat-lon slicing, and `cfgrib`/`eccodes` level-type filtering.
5. **UK Met Office `UKV 2 km` / AWS `global-deterministic-10km` NetCDF4 & `NIMROD` binary**: `CF-1.7 / UKMO-1.0` NetCDF4 point lookup (`EPSG:27700` British National Grid for `UKV` vs `0–360°`/lat-lon for `10 km`) and a complete **`NIMROD` big-endian `512 B` header (`struct.unpack`) + `>i2`/`>f4` grid unpacker**.

## 1. DWD `ICON` / `ICON-EU` / `ICON-D2` icosahedral unstructured cell grids

DWD distributes versioned GRIB2 streams under `https://opendata.dwd.de/weather/nwp/v1/m/` (`gridType=unstructured_grid` without `Ni`/`Nj`) as well as `.grib2.bz2` invariant files (`CLAT`, `CLON` cell centers). Always verify both the **point count** and **`uuidOfHGrid`** match between the forecast GRIB2 message and the `CLAT`/`CLON` grid coordinates, and perform nearest/k-NN lookups in **3D Cartesian ECEF chord space** (`(cos(lat)*cos(lon), cos(lat)*sin(lon), sin(lat))`) so poleward convergence never distorts Euclidean distances.

```python
import bz2
import numpy as np
from scipy.spatial import cKDTree

ICON_GRID_COUNTS = {
    "icon": 2_949_120,     # Global ~13 km icosahedral grid
    "icon-eu": 768_608,    # Europe nested icosahedral grid
    "icon-d2": 542_040,    # Germany/Alps ~2.2 km convection-permitting grid
}


def decompress_dwd_bz2(raw_bz2: bytes) -> bytes:
    """Decompress a DWD .grib2.bz2 payload and verify GRIB2 magic header."""
    data = bz2.decompress(raw_bz2)
    if not data.startswith(b"GRIB"):
        raise ValueError(f"Expected GRIB magic after bz2 decompression, got {data[:8]!r}")
    return data


def _latlon_to_unit_xyz(lat_deg: np.ndarray, lon_deg: np.ndarray) -> np.ndarray:
    lat_r = np.radians(lat_deg)
    lon_r = np.radians(lon_deg)
    cos_lat = np.cos(lat_r)
    return np.column_stack([cos_lat * np.cos(lon_r), cos_lat * np.sin(lon_r), np.sin(lat_r)])


def icon_knn_lookup(
    clat_deg: np.ndarray,
    clon_deg: np.ndarray,
    field_values: np.ndarray,
    target_lat: float,
    target_lon: float,
    k: int = 4,
    r_earth_km: float = 6371.229,
) -> dict:
    """Find k nearest ICON icosahedral cells on a 3D sphere and compute IDW + nearest values."""
    if clat_deg.shape != clon_deg.shape or clat_deg.shape != field_values.shape:
        raise ValueError("CLAT, CLON, and field_values must share identical 1D cell count")
    xyz_grid = _latlon_to_unit_xyz(clat_deg, clon_deg)
    xyz_tgt = _latlon_to_unit_xyz(np.array([target_lat]), np.array([target_lon]))
    tree = cKDTree(xyz_grid)
    chord_dists, idxs = tree.query(xyz_tgt[0], k=k)
    chord_dists = np.atleast_1d(chord_dists)
    idxs = np.atleast_1d(idxs)

    # Convert unit-sphere chord length c to great-circle arc length: 2 * R * arcsin(c / 2)
    arc_km = 2.0 * r_earth_km * np.arcsin(np.clip(chord_dists / 2.0, 0.0, 1.0))
    vals = field_values[idxs].astype(np.float64)
    valid = np.isfinite(vals)
    if not np.any(valid):
        idw_val = float("nan")
    elif arc_km[valid][0] < 1e-6:
        idw_val = float(vals[valid][0])
    else:
        w = 1.0 / (arc_km[valid] ** 2)
        idw_val = float(np.sum(w * vals[valid]) / np.sum(w))

    return {
        "nearest_idx": int(idxs[0]),
        "nearest_dist_km": float(arc_km[0]),
        "nearest_value": float(vals[0]),
        "knn_idw_value": idw_val,
        "knn_indices": [int(i) for i in idxs],
        "knn_arc_km": [round(float(d), 3) for d in arc_km],
    }


# 1. Verify .bz2 round-trip + GRIB magic check
fake_grib = b"GRIB\x00\x00\x00\x02" + b"\x00" * 16
assert decompress_dwd_bz2(bz2.compress(fake_grib)) == fake_grib

# 2. Synthetic icosahedral patch around Berlin (52.52 N, 13.405 E)
rng = np.random.default_rng(42)
n_cells = 500
clat = 52.52 + rng.uniform(-0.25, 0.25, n_cells)
clon = 13.405 + rng.uniform(-0.35, 0.35, n_cells)
pmsl_hpa = 1018.0 + 2.5 * (clat - 52.52) - 1.5 * (clon - 13.405)

# Compare ICON catalog expected sizes
assert ICON_GRID_COUNTS == {"icon": 2_949_120, "icon-eu": 768_608, "icon-d2": 542_040}
res_icon = icon_knn_lookup(clat, clon, pmsl_hpa, target_lat=52.52, target_lon=13.405, k=4)
assert res_icon["nearest_dist_km"] < 5.0 and abs(res_icon["knn_idw_value"] - 1018.0) < 0.1
print("ICON k-NN Berlin lookup:", res_icon)
```

Hosted `eccodes` extractor for DWD `v1/m/` unstructured GRIB2 + `CLAT`/`CLON` `uuidOfHGrid` verification (`Documented, Replay pending` — requires `eccodes` and live/cached DWD GRIB2 files):

```python
import eccodes
import numpy as np


def extract_dwd_icon_unstructured(data_grib2_path: str, clat_grib2_path: str, clon_grib2_path: str) -> dict:
    """Read DWD unstructured GRIB2 field alongside CLAT/CLON verifying uuidOfHGrid match."""
    def _read_single(path: str) -> tuple[np.ndarray, dict]:
        with open(path, "rb") as f:
            gid = eccodes.codes_grib_new_from_file(f)
            if gid is None:
                raise ValueError(f"Empty GRIB2 file: {path}")
            try:
                vals = eccodes.codes_get_values(gid)
                meta = {
                    "shortName": eccodes.codes_get(gid, "shortName"),
                    "gridType": eccodes.codes_get(gid, "gridType"),
                    "npts": int(eccodes.codes_get(gid, "numberOfDataPoints")),
                    "uuidOfHGrid": eccodes.codes_get(gid, "uuidOfHGrid"),
                    "units": eccodes.codes_get(gid, "units"),
                }
                return np.asarray(vals, dtype=np.float64), meta
            finally:
                eccodes.codes_release(gid)

    vals, d_meta = _read_single(data_grib2_path)
    clat, lat_meta = _read_single(clat_grib2_path)
    clon, lon_meta = _read_single(clon_grib2_path)
    if d_meta["gridType"] != "unstructured_grid":
        raise ValueError(f"Expected unstructured_grid, got {d_meta['gridType']}")
    if len({d_meta["uuidOfHGrid"], lat_meta["uuidOfHGrid"], lon_meta["uuidOfHGrid"]}) != 1:
        raise ValueError("uuidOfHGrid mismatch between forecast variable and CLAT/CLON files")
    return {"values": vals, "clat": clat, "clon": clon, "meta": d_meta}
```

## 2. ECCC `HRDPS 2.5 km` / `RDPS 10 km` / `GDPS 15 km` (`cftime` + rotated / polar grids)

Opening ECCC GRIB2 products (`HRDPS 2.5 km`, `HRDPA 2.5 km`, `RDPS 10 km`, `RDPA 10 km`) with `cfgrib` fails under standard numpy datetime decoding because of **`proleptic_gregorian`** calendar encoding; always pass `decode_times=False` and decode numeric time offsets explicitly via **`cftime.num2date(..., calendar="proleptic_gregorian")`**. Also guard against retired legacy MSC Datamart paths (`model_gem_regional/` and `analysis/precip/hrdpa/` return `HTTP 404` -> use `model_rdps/10km/` and `model_hrdpa/2.5km/`).

For horizontal coordinates, ECCC rotated lat-lon (`HRDPS`/`RDPS`/`RDPA`) uses spherical `ob_tran` while legacy regional/polar grids use CMC North Polar Stereographic (`+proj=stere +lat_0=90 +lat_ts=60 +lon_0=-111 +R=6371229`). Always transform on a matching spherical CRS (`+proj=longlat +R=6371229 +no_defs`).

```python
import pathlib
import tempfile
import cftime
import netCDF4 as nc
import numpy as np
import pyproj
import xarray as xr

SPHERE_LONLAT = pyproj.CRS.from_proj4("+proj=longlat +R=6371229 +no_defs")
ECCC_ROTATED_CRS = pyproj.CRS.from_proj4(
    "+proj=ob_tran +o_proj=longlat +o_lat_p=36.08852 +o_lon_p=0 +lon_0=-114.695 +R=6371229 +no_defs"
)
ECCC_POLAR_STERE_CRS = pyproj.CRS.from_proj4(
    "+proj=stere +lat_0=90 +lat_ts=60 +lon_0=-111 +R=6371229 +units=m +no_defs"
)


def decode_cftime_coords(raw_time_values: np.ndarray, units: str, calendar: str = "proleptic_gregorian") -> list:
    """Decode numeric CF time offsets using cftime without pandas nanosecond overflow."""
    return list(cftime.num2date(raw_time_values, units=units, calendar=calendar))


def build_eccc_model_url(model: str, yyyymmdd: str, cycle_hh: int, filename: str) -> str:
    """Build active MSC Datamart URLs while rejecting legacy 404 tree names."""
    key = model.strip().lower()
    active_roots = {
        "gdps": f"https://dd.weather.gc.ca/{yyyymmdd}/WXO-DD/model_gdps/15km/{cycle_hh:02d}/",
        "rdps": f"https://dd.weather.gc.ca/today/model_rdps/10km/{cycle_hh:02d}/",
        "hrdps": f"https://dd.weather.gc.ca/today/model_hrdps/continental/2.5km/{cycle_hh:02d}/",
        "rdpa": f"https://dd.weather.gc.ca/today/model_rdpa/10km/{cycle_hh:02d}/",
        "hrdpa": f"https://dd.weather.gc.ca/today/model_hrdpa/2.5km/{cycle_hh:02d}/",
    }
    if key in ("gem_regional", "model_gem_regional", "analysis/precip/hrdpa"):
        raise ValueError(f"Retired ECCC path {model!r} returns HTTP 404; use 'rdps' or 'hrdpa'")
    if key not in active_roots:
        raise KeyError(f"Unknown ECCC model key: {model!r}")
    return active_roots[key] + filename


def transform_eccc_coordinates(lat_deg: float, lon_deg: float) -> dict[str, tuple[float, float]]:
    """Transform geographic (lat, lon) to ECCC rotated lat-lon and CMC polar stereographic (x_m, y_m)."""
    tf_rot = pyproj.Transformer.from_crs(SPHERE_LONLAT, ECCC_ROTATED_CRS, always_xy=True)
    inv_rot = pyproj.Transformer.from_crs(ECCC_ROTATED_CRS, SPHERE_LONLAT, always_xy=True)
    rlon, rlat = tf_rot.transform(lon_deg, lat_deg)
    lon_back, lat_back = inv_rot.transform(rlon, rlat)
    if abs(lon_back - lon_deg) > 1e-6 or abs(lat_back - lat_deg) > 1e-6:
        raise RuntimeError("Rotated lat-lon round-trip failed tolerance")

    tf_stere = pyproj.Transformer.from_crs(SPHERE_LONLAT, ECCC_POLAR_STERE_CRS, always_xy=True)
    x_m, y_m = tf_stere.transform(lon_deg, lat_deg)
    return {
        "rotated_lon_lat_deg": (round(float(rlon), 6), round(float(rlat), 6)),
        "polar_stere_xy_m": (round(float(x_m), 2), round(float(y_m), 2)),
    }


# 1. Synthetic proleptic_gregorian decode_times=False -> cftime test in TemporaryDirectory
with tempfile.TemporaryDirectory() as td:
    nc_path = pathlib.Path(td) / "eccc_hrdps_synth.nc"
    with nc.Dataset(nc_path, "w") as ds:
        ds.createDimension("step", 2)
        ds.createDimension("rlat", 3)
        ds.createDimension("rlon", 3)
        tvar = ds.createVariable("valid_time", "i8", ("step",))
        tvar.units = "hours since 2026-12-08 00:00:00"
        tvar.calendar = "proleptic_gregorian"
        tvar[:] = [0, 6]
        rlat_v = ds.createVariable("rlat", "f8", ("rlat",))
        rlon_v = ds.createVariable("rlon", "f8", ("rlon",))
        rlat_v[:] = [-1.0, -0.372, 0.5]
        rlon_v[:] = [27.0, 27.4524, 28.0]
        t2m = ds.createVariable("t2m", "f4", ("step", "rlat", "rlon"))
        t2m[:] = np.full((2, 3, 3), 268.5, dtype=np.float32)

    ds_raw = xr.open_dataset(nc_path, decode_times=False)
    try:
        times = decode_cftime_coords(
            ds_raw["valid_time"].values,
            units=ds_raw["valid_time"].attrs["units"],
            calendar=ds_raw["valid_time"].attrs["calendar"],
        )
    finally:
        ds_raw.close()

    assert times[1] == cftime.DatetimeProlepticGregorian(2026, 12, 8, 6, 0, 0)

# 2. Coordinate transforms for Montreal & Vancouver
mtl = transform_eccc_coordinates(45.5017, -73.5673)
yvr = transform_eccc_coordinates(49.2827, -123.1207)
print("ECCC cftime:", times[1].isoformat(), "| Montreal rotated/stere:", mtl, "| Vancouver:", yvr)
```

Hosted `cfgrib` open wrapper (`Documented, Replay pending`):

```python
import cftime
import xarray as xr


def open_eccc_grib2_safe(grib2_path: str, filter_by_keys: dict | None = None) -> tuple[xr.Dataset, list]:
    """Open ECCC rotated/polar GRIB2 with decode_times=False and decode valid_time via cftime."""
    kwargs = {"filter_by_keys": filter_by_keys} if filter_by_keys else {}
    ds = xr.open_dataset(grib2_path, engine="cfgrib", decode_times=False, backend_kwargs=kwargs)
    vtime = ds["valid_time"]
    decoded = list(cftime.num2date(vtime.values, units=vtime.attrs["units"], calendar=vtime.attrs.get("calendar", "proleptic_gregorian")))
    return ds, decoded
```

## 3. JMA `RISH MSM`/`GSM` NetCDF & `NICT DRT 200` RLE polar radar (`GDT 50120`)

### 3A. RISH Kyoto JMA `MSM` / `GSM` NetCDF (`Pressure` / `Surface`) decoder
Kyoto University's RISH archive (`https://database.rish.kyoto-u.ac.jp/arch/jmadata/data/gpv/netcdf/` and `original/` GRIB2) provides `MSM-S` (`0.05° × 0.0625°`), `MSM-P` (`0.1° × 0.125°`), and `GSM` (`0.5°` / `0.25°`) files. Note two common traps in RISH NetCDF files: **descending latitudes** (`lat` runs North-to-South, e.g., `47.6°N` down to `22.4°N`, so `ds.sel(lat=slice(lat_max, lat_min))` or nearest lookup must be orientation-aware) and **`int16` packed fields** (`scale_factor` / `add_offset`, which `xarray` auto-applies when `mask_and_scale=True` is kept).

```python
import pathlib
import tempfile
import netCDF4 as nc
import numpy as np
import xarray as xr


def extract_rish_nc_point(nc_path: pathlib.Path, var_name: str, target_lat: float, target_lon: float) -> dict:
    """Safely extract a point from a descending-latitude RISH MSM/GSM NetCDF file."""
    with xr.open_dataset(nc_path) as ds:
        da = ds[var_name]
        lat_vals = ds["lat"].values
        lon_vals = ds["lon"].values
        is_descending_lat = bool(lat_vals[0] > lat_vals[-1])
        pt = da.sel(lat=target_lat, lon=target_lon, method="nearest")
        return {
            "var": var_name,
            "units": da.attrs.get("units", ""),
            "is_descending_lat": is_descending_lat,
            "matched_lat": float(pt["lat"].values),
            "matched_lon": float(pt["lon"].values),
            "value": float(np.asarray(pt.values).ravel()[0]),
        }


with tempfile.TemporaryDirectory() as td:
    rish_nc = pathlib.Path(td) / "msm_s_synth.nc"
    with nc.Dataset(rish_nc, "w") as ds:
        ds.createDimension("time", 1)
        ds.createDimension("lat", 5)
        ds.createDimension("lon", 5)
        lat_v = ds.createVariable("lat", "f4", ("lat",))
        lon_v = ds.createVariable("lon", "f4", ("lon",))
        # Descending North->South latitude grid (typical RISH MSM/GSM layout)
        lat_v[:] = [35.80, 35.75, 35.70, 35.65, 35.60]
        lon_v[:] = [139.5625, 139.625, 139.6875, 139.75, 139.8125]
        psea = ds.createVariable("psea", "i2", ("time", "lat", "lon"), fill_value=-32768)
        psea.set_auto_maskandscale(False)
        psea.units = "Pa"
        psea.scale_factor = 1.0
        psea.add_offset = 100000.0
        arr = np.full((1, 5, 5), 1500, dtype=np.int16)
        arr[0, 2, 2] = 1531  # 101531.0 Pa at Tokyo (35.70 N, 139.6875 E)
        psea[:] = arr

    out = extract_rish_nc_point(rish_nc, "psea", 35.700, 139.688)
    assert out["is_descending_lat"] and out["value"] == 101531.0
    print("RISH MSM NetCDF Tokyo check:", out)
```

### 3B. Pure-Python JMA/NICT `DRT 200` RLE polar radar decoder (`GDT 50120` / `PDT 51022`)

JMA single-site polar radar GRIB2 archives mirrored at NICT (`https://pawr.nict.go.jp/jmadata/JMA-PolarCoordsRadar/`, `N5` `Pze` reflectivity and `N6` `Pvr` Doppler velocity) use national templates **`GDT 50120`** (polar azimuth × range, e.g., `512 × 300` at `0.7° × 0.5 km`), **`PDT 51022`**, and **`DRT 200` (Run Length Packing with Level Values)**. Because standard `eccodes` raises `Key/value not found` on `GDT 50120`, implement direct GRIB2 Section 0/3/5/7 parsing in pure Python + `numpy`:
1. In **Section 5 (`DRT 200`)**: read `nbit` (octet 12, bits per packed symbol), `maxv` (octets 13–14, maximum level value `0..maxv`), `maxl` (octets 15–16, level lookup table size), `dec_sf` (octet 17, GRIB2 1-byte signed decimal scale factor: bit `0x80` = negative sign), and `maxl` big-endian `>u2` lookup codes (`octets 18..18+2*maxl`).
2. Compute **`lngu = (1 << nbit) - 1 - maxv`**. Any packed symbol `v <= maxv` emits `1` occurrence of level `v`; subsequent symbols `r_0, r_1, ... > maxv` repeat that previous level **`1 + sum((lngu**i) * (r_i - (maxv + 1)))`** total times.
3. For Doppler velocity (`Pvr`), decode lookup entries using **GRIB2 sign-bit `32768` (`0x8000`) sign-magnitude** (`-(raw16 & 0x7FFF) / 10**dec_sf` when `raw16 & 0x8000`, NOT two's complement `>h`), keeping `code == 0` as missing (`NaN`) and `code == 1` as no-echo/undetect!

```python
import struct
import numpy as np


def _read_grib2_signed_u8(byte_val: int) -> int:
    """Decode GRIB2 1-byte sign-magnitude integer (bit 7 = negative sign)."""
    return -(byte_val & 0x7F) if (byte_val & 0x80) else byte_val


def decode_grib2_sign_magnitude_u16(raw_u16: np.ndarray, dec_sf: int) -> np.ndarray:
    """Decode 16-bit GRIB2 sign-bit 32768 values (preserving 0=missing, 1=undetect)."""
    scale = 10.0 ** dec_sf
    mag = (raw_u16 & 0x7FFF).astype(np.float64) / scale
    return np.where((raw_u16 & 0x8000) != 0, -mag, mag)


def _unpack_nbit_stream(bitstream: bytes, nbit: int) -> list[int]:
    total_bits = len(bitstream) * 8
    count = total_bits // nbit
    bit_pos = 0
    out: list[int] = []
    # General MSB-first bit reader for arbitrary nbit (4, 6, 8, 10, 12, ...)
    acc = int.from_bytes(bitstream, "big")
    mask = (1 << nbit) - 1
    shift = len(bitstream) * 8 - nbit
    for _ in range(count):
        out.append((acc >> shift) & mask)
        shift -= nbit
    return out


def _pack_nbit_stream(symbols: list[int], nbit: int) -> bytes:
    acc = 0
    for s in symbols:
        acc = (acc << nbit) | s
    total_bits = len(symbols) * nbit
    pad = (8 - (total_bits % 8)) % 8
    acc <<= pad
    nbytes = (total_bits + pad) // 8
    return acc.to_bytes(nbytes, "big")


def decode_drt200_rle(sec5_payload: bytes, sec7_payload: bytes, n_points: int) -> dict:
    """Decode GRIB2 DRT 200 (Section 5 template + Section 7 RLE stream) into physical array."""
    # Section 5 body starts after 5-byte section header (len[4] + sec_num[1]) and 4-byte npts + 2-byte tmpl(=200)
    # Offset inside full Section 5 bytes:
    # bytes[0:4]=sec_len, [4]=5, [5:9]=npts, [9:11]=200 -> octet 12 is index 11
    nbit = sec5_payload[11]
    maxv, maxl = struct.unpack(">HH", sec5_payload[12:16])
    dec_sf = _read_grib2_signed_u8(sec5_payload[16])
    table_raw = np.frombuffer(sec5_payload[17 : 17 + 2 * maxl], dtype=">u2")
    lngu = (1 << nbit) - 1 - maxv
    if lngu < 2:
        raise ValueError(f"Invalid DRT 200 radix LNGU={lngu} (nbit={nbit}, maxv={maxv})")

    symbols = _unpack_nbit_stream(sec7_payload[5:], nbit)
    out_codes = np.empty(n_points, dtype=np.uint16)
    pos = 0
    i = 0
    n_sym = len(symbols)
    while i < n_sym and pos < n_points:
        sym = symbols[i]
        i += 1
        if sym > maxv:
            raise ValueError(f"Unexpected RLE token {sym} > maxv={maxv} without preceding level value")
        run_pow = 0
        run_extra = 0
        has_run = False
        while i < n_sym and symbols[i] > maxv:
            has_run = True
            digit = symbols[i] - (maxv + 1)
            run_extra += digit * (lngu ** run_pow)
            run_pow += 1
            i += 1
        total_run = (run_extra + 1) if has_run else 1
        end = min(pos + total_run, n_points)
        out_codes[pos:end] = sym
        pos = end

    if pos != n_points:
        raise ValueError(f"Decoded {pos} points != expected {n_points}")

    # Map level code -> raw 16-bit table word (code 0 reserved for missing, code 1 for no-echo/undetect)
    phys = np.full(n_points, np.nan, dtype=np.float64)
    echo_mask = out_codes > 1
    raw_words = np.zeros(n_points, dtype=np.uint16)
    raw_words[echo_mask] = table_raw[out_codes[echo_mask] - 1]
    phys[echo_mask] = decode_grib2_sign_magnitude_u16(raw_words[echo_mask], dec_sf)

    return {
        "nbit": nbit,
        "maxv": maxv,
        "maxl": maxl,
        "lngu": lngu,
        "dec_sf": dec_sf,
        "codes": out_codes,
        "phys": phys,
        "missing_mask": out_codes == 0,
        "undetect_mask": out_codes == 1,
    }


def encode_drt200_rle(codes: np.ndarray, table_raw_u16: np.ndarray, nbit: int = 8, maxv: int = 200, dec_sf: int = 2) -> tuple[bytes, bytes]:
    """Encode a 1D uint16 level array into GRIB2 Section 5 + Section 7 DRT 200 bytes for self-testing."""
    lngu = (1 << nbit) - 1 - maxv
    syms: list[int] = []
    flat = codes.ravel().tolist()
    i = 0
    while i < len(flat):
        val = int(flat[i])
        j = i + 1
        while j < len(flat) and int(flat[j]) == val:
            j += 1
        run_len = j - i
        syms.append(val)
        if run_len > 1:
            rem = run_len - 1
            while rem > 0:
                syms.append((maxv + 1) + (rem % lngu))
                rem //= lngu
        i = j

    sf_byte = (0x80 | abs(dec_sf)) if dec_sf < 0 else dec_sf
    sec5 = struct.pack(">IBIHBHHB", 17 + 2 * len(table_raw_u16), 5, len(flat), 200, nbit, maxv, len(table_raw_u16), sf_byte)
    sec5 += table_raw_u16.astype(">u2").tobytes()

    packed = _pack_nbit_stream(syms, nbit)
    sec7 = struct.pack(">IB", 5 + len(packed), 7) + packed
    return sec5, sec7


def parse_grib2_drt200_message(grib2_bytes: bytes) -> dict:
    """Scan GRIB2 sections 0..8 directly when eccodes raises Key/value not found on GDT 50120."""
    if not grib2_bytes.startswith(b"GRIB") or not grib2_bytes.endswith(b"7777"):
        raise ValueError("Invalid GRIB2 framing (GRIB...7777)")
    total_len = struct.unpack(">Q", grib2_bytes[8:16])[0]
    offset = 16
    sections: dict[int, bytes] = {}
    while offset < total_len - 4:
        sec_len = struct.unpack(">I", grib2_bytes[offset : offset + 4])[0]
        sec_num = grib2_bytes[offset + 4]
        sections[sec_num] = grib2_bytes[offset : offset + sec_len]
        offset += sec_len

    # Extract GDT 50120 dimensions (nrays, ngates) if Section 3 uses template 50120
    sec3 = sections[3]
    n_points = struct.unpack(">I", sec3[6:10])[0]
    gdt = struct.unpack(">H", sec3[12:14])[0]
    shape = struct.unpack(">II", sec3[14:22]) if gdt == 50120 and len(sec3) >= 22 else (n_points,)
    decoded = decode_drt200_rle(sections[5], sections[7], n_points)
    decoded["gdt"] = gdt
    decoded["shape"] = shape
    decoded["phys_2d"] = decoded["phys"].reshape(shape)
    return decoded


# Construct a full synthetic (512, 300) Pvr Doppler velocity GDT 50120 + DRT 200 GRIB2 message
table_u16 = np.zeros(10, dtype=np.uint16)
table_u16[0] = 0                 # level 1 -> undetect / clear
table_u16[1] = 32768 + 1250      # level 2 -> sign bit 32768 -> -12.50 m/s (dec_sf=2)
table_u16[2] = 1875              # level 3 -> +18.75 m/s

grid_codes = np.ones((512, 300), dtype=np.uint16)   # 153,600 no-echo gates (tests multi-digit RLE!)
grid_codes[0, 0:4] = 0                              # missing ring
grid_codes[100, 50:120] = 2                         # -12.50 m/s outbound/inbound leg
grid_codes[250, 200] = 3                            # +18.75 m/s single-gate echo

sec5_b, sec7_b = encode_drt200_rle(grid_codes, table_u16, nbit=8, maxv=10, dec_sf=2)
# Build minimal Section 0, 1, 3 (GDT 50120 with az=512, rng=300), 4, 5, 7, 8
sec1 = struct.pack(">IB", 21, 1) + b"\x00" * 16
sec3 = struct.pack(">IBB I BBH II", 22, 3, 0, 512 * 300, 0, 0, 50120, 512, 300)
sec4 = struct.pack(">IBHH", 9, 4, 0, 51022)
body = sec1 + sec3 + sec4 + sec5_b + sec7_b
total = 16 + len(body) + 4
sec0 = struct.pack(">4sHBB Q", b"GRIB", 0, 0, 2, total)
msg_bytes = sec0 + body + b"7777"

res_drt = parse_grib2_drt200_message(msg_bytes)
assert res_drt["shape"] == (512, 300) and res_drt["gdt"] == 50120 and res_drt["lngu"] == 245
assert bool(res_drt["missing_mask"].reshape(512, 300)[0, 0]) and np.isnan(res_drt["phys_2d"][0, 0])
assert bool(res_drt["undetect_mask"].reshape(512, 300)[1, 1])
assert res_drt["phys_2d"][100, 60] == -12.50
assert res_drt["phys_2d"][250, 200] == 18.75
print("DRT 200 GDT 50120 decoded:", res_drt["shape"], "lngu=", res_drt["lngu"], "Pvr[100,60]=", res_drt["phys_2d"][100, 60], "m/s")
```

Hosted `eccodes` fallback pattern (`Documented, Replay pending` — tries `eccodes` first on JMA/NICT TAR members and automatically falls back to `parse_grib2_drt200_message` when `eccodes` raises `Key/value not found` on `GDT 50120`):

```python
import eccodes


def decode_nict_polar_member_with_fallback(grib2_bytes: bytes) -> dict:
    """Attempt eccodes GRIB2 decode and fall back to pure-Python DRT 200 parser on GDT 50120."""
    try:
        gid = eccodes.codes_new_from_message(grib2_bytes)
        try:
            gdt = eccodes.codes_get(gid, "gridDefinitionTemplateNumber")
            if gdt == 50120:
                return parse_grib2_drt200_message(grib2_bytes)
            vals = eccodes.codes_get_values(gid)
            return {"backend": "eccodes", "values": vals}
        finally:
            eccodes.codes_release(gid)
    except eccodes.CodesInternalError:
        return parse_grib2_drt200_message(grib2_bytes)
```

## 4. Météo-France `AROME 0.01°` / `ARPEGE 0.1°`

Météo-France distributes **AROME (`0.01°` / `0.025°`)** and **ARPEGE (`0.1°` / `0.25°`)** under **Etalab Open Licence 2.0** via `meteo.data.gouv.fr` / Portail API (token-authenticated WCS `GetCoverage` and public object packages `SP1`, `SP2`, `IP1` containing stacked surface/pressure GRIB2 levels). When bounding regular lat-lon subsets (`subset=long(...)`, `subset=lat(...)`), validate domain coverage and check whether latitude runs North-to-South before slicing in `xarray`.

```python
from urllib.parse import urlencode
import numpy as np
import xarray as xr

MF_DOMAINS = {
    "AROME_001": {"lon_min": -8.0, "lon_max": 12.0, "lat_min": 37.5, "lat_max": 55.4, "res_deg": 0.01},
    "ARPEGE_01": {"lon_min": -32.0, "lon_max": 42.0, "lat_min": 20.0, "lat_max": 72.0, "res_deg": 0.10},
}


def build_mf_wcs_params(
    model_key: str,
    coverage_id: str,
    lon_bounds: tuple[float, float],
    lat_bounds: tuple[float, float],
    valid_iso_utc: str,
) -> dict:
    """Validate geographic domain and construct OGC WCS 2.0.1 GetCoverage query parameters."""
    dom = MF_DOMAINS[model_key]
    lon0, lon1 = min(lon_bounds), max(lon_bounds)
    lat0, lat1 = min(lat_bounds), max(lat_bounds)
    if lon0 < dom["lon_min"] or lon1 > dom["lon_max"] or lat0 < dom["lat_min"] or lat1 > dom["lat_max"]:
        raise ValueError(f"Subset ({lon0}..{lon1}, {lat0}..{lat1}) exceeds {model_key} domain {dom}")
    return {
        "service": "WCS",
        "version": "2.0.1",
        "request": "GetCoverage",
        "coverageId": coverage_id,
        "format": "application/wmo-grib",
        "subset": [
            f"long({lon0},{lon1})",
            f"lat({lat0},{lat1})",
            f"time(\"{valid_iso_utc}\")",
        ],
    }


def slice_regular_latlon_box(da: xr.DataArray, lat_min: float, lat_max: float, lon_min: float, lon_max: float) -> xr.DataArray:
    """Slice an AROME/ARPEGE DataArray safely regardless of ascending or descending latitude axis."""
    lats = da["latitude"].values
    lat_slice = slice(lat_max, lat_min) if lats[0] > lats[-1] else slice(lat_min, lat_max)
    return da.sel(latitude=lat_slice, longitude=slice(lon_min, lon_max))


wcs_q = build_mf_wcs_params("AROME_001", "TEMPERATURE__SPECIFIC_HEIGHT_LEVEL_ABOVE_GROUND", (1.5, 3.2), (48.5, 49.1), "2026-12-09T12:00:00Z")
assert "GetCoverage" == wcs_q["request"]

# Synthetic descending-lat AROME 0.01 deg grid over Paris (48.8566 N, 2.3522 E)
lats_desc = np.round(np.arange(49.00, 48.70 - 1e-9, -0.01), 2)
lons_asc = np.round(np.arange(2.10, 2.60 + 1e-9, 0.01), 2)
arome_da = xr.DataArray(
    np.full((len(lats_desc), len(lons_asc)), 280.4, dtype=np.float32),
    dims=("latitude", "longitude"),
    coords={"latitude": lats_desc, "longitude": lons_asc},
    attrs={"units": "K"},
)
sub = slice_regular_latlon_box(arome_da, 48.80, 48.90, 2.25, 2.45)
assert sub.shape == (11, 21) and float(sub.sel(latitude=48.86, longitude=2.35, method="nearest")) == np.float32(280.4)
print("AROME WCS params built; subset shape:", sub.shape)
```

Hosted `cfgrib` / `eccodes` filter for stacked Météo-France `SP1`/`IP1` GRIB2 bundles (`Documented, Replay pending` — filters explicitly on `typeOfLevel` and `level` to prevent `cfgrib.DatasetBuildError` across mixed surface/height levels):

```python
import xarray as xr


def open_mf_grib2_level(grib2_path: str, short_name: str, type_of_level: str, level: int | None = None) -> xr.Dataset:
    """Open one vertical level/type from a multi-field Météo-France AROME/ARPEGE GRIB2 package."""
    keys = {"shortName": short_name, "typeOfLevel": type_of_level}
    if level is not None:
        keys["level"] = int(level)
    return xr.open_dataset(grib2_path, engine="cfgrib", backend_kwargs={"filter_by_keys": keys})
```

## 5. UK Met Office `UKV 2 km` / AWS `global-deterministic-10km` NetCDF4 & `NIMROD` binary

### 5A. UKMO AWS (`uk-deterministic-2km` & `global-deterministic-10km`) NetCDF4 point lookup
UK Met Office AWS buckets (`s3://met-office-uk-deterministic-data` and `s3://met-office-global-deterministic-data`) publish `CF-1.7 / UKMO-1.0` NetCDF4 files:
- **`global-deterministic-10km`** (`(1920, 2560)`): regular `(latitude, longitude)` coordinates (check `0..360` vs `-180..180` wrap!).
- **`uk-deterministic-2km`** (`UKV`, `(970, 1042)`): OSGB British National Grid (`EPSG:27700`) `(projection_y_coordinate, projection_x_coordinate)` in meters — transform WGS84 `(lat, lon)` to `(easting, northing)` via `pyproj` before calling `.sel(..., method="nearest")`.

```python
import pathlib
import tempfile
import netCDF4 as nc
import numpy as np
import pyproj
import xarray as xr


def extract_ukmo_netcdf_point(nc_path: pathlib.Path, var_name: str, lat_deg: float, lon_deg: float) -> dict:
    """Extract nearest point from either UKV 2 km (EPSG:27700) or Global 10 km (lat/lon) UKMO NetCDF4."""
    with xr.open_dataset(nc_path) as ds:
        da = ds[var_name]
        if "projection_x_coordinate" in ds.coords and "projection_y_coordinate" in ds.coords:
            tf = pyproj.Transformer.from_crs("EPSG:4326", "EPSG:27700", always_xy=True)
            easting, northing = tf.transform(lon_deg, lat_deg)
            pt = da.sel(projection_x_coordinate=easting, projection_y_coordinate=northing, method="nearest")
            return {
                "grid": "UKV_EPSG27700",
                "target_xy_m": (round(easting, 1), round(northing, 1)),
                "matched_xy_m": (float(pt["projection_x_coordinate"].values), float(pt["projection_y_coordinate"].values)),
                "value": float(np.asarray(pt.values).ravel()[0]),
                "units": da.attrs.get("units", ""),
            }

        lon_coord = "longitude" if "longitude" in ds.coords else "lon"
        lat_coord = "latitude" if "latitude" in ds.coords else "lat"
        lons = ds[lon_coord].values
        q_lon = lon_deg % 360.0 if (lons.min() >= 0.0 and lon_deg < 0.0) else lon_deg
        pt = da.sel({lat_coord: lat_deg, lon_coord: q_lon}, method="nearest")
        return {
            "grid": "GLOBAL_LATLON",
            "matched_lat_lon": (float(pt[lat_coord].values), float(pt[lon_coord].values)),
            "value": float(np.asarray(pt.values).ravel()[0]),
            "units": da.attrs.get("units", ""),
        }


with tempfile.TemporaryDirectory() as td:
    ukv_nc = pathlib.Path(td) / "ukv_2km_synth.nc"
    with nc.Dataset(ukv_nc, "w", format="NETCDF4") as ds:
        ds.Conventions = "CF-1.7, UKMO-1.0"
        ds.createDimension("projection_y_coordinate", 4)
        ds.createDimension("projection_x_coordinate", 4)
        py = ds.createVariable("projection_y_coordinate", "f8", ("projection_y_coordinate",))
        px = ds.createVariable("projection_x_coordinate", "f8", ("projection_x_coordinate",))
        py[:] = [178000.0, 180000.0, 182000.0, 184000.0]
        px[:] = [528000.0, 530000.0, 532000.0, 534000.0]
        cape = ds.createVariable("cape", "f4", ("projection_y_coordinate", "projection_x_coordinate"))
        cape.units = "J kg-1"
        arr = np.zeros((4, 4), dtype=np.float32)
        arr[1, 1] = 245.5  # (530000 E, 180000 N) nearest to London (51.5074 N, -0.1278 E)
        cape[:] = arr

    london_ukv = extract_ukmo_netcdf_point(ukv_nc, "cape", 51.5074, -0.1278)
    assert london_ukv["grid"] == "UKV_EPSG27700" and london_ukv["value"] == 245.5
    print("UKV 2 km London check:", london_ukv)
```

### 5B. `NIMROD` big-endian `512 B` header (`struct.unpack`) & binary grid unpacker
UK Met Office **NIMROD** binary composites (archived at UK CEDA) wrap each field in big-endian (`>`) FORTRAN sequential record markers:
- **Header record**: `4-byte >I (= 512)` + **`512 B` header** + `4-byte >I (= 512)`.
  - `31h` (`62 B`): `vt_year..vt_second`, `dt_year..dt_minute`, `datum_type` (`0`=real `float32`, `1`=int `int16`, `2`=byte), `datum_len`, `experiment_num`, `horizontal_grid_type` (`0`=OSGB), `num_rows`, `num_cols`, `nimrod_version`, `field_code`, ..., `origin_corner` (`0`=NW top-left, `1`=SW bottom-left), `int_mdi` (`-32767`), `period_minutes`, ...
  - `28f` (`112 B`): `vertical_coord`, `reference_vertical_coord`, `y_origin`, `row_step`, `x_origin`, `column_step`, `float32_mdi`, `MKS_data_scaling`, `data_offset`, ...
  - `45f` (`180 B`): data-specific float32 metadata.
  - `56s` (`56 B`): `units` (`8 B`) + `data_source` (`24 B`) + `title` (`24 B`).
  - `51h` (`102 B`): data-specific int16 metadata.
  - Exact struct size: `62 + 112 + 180 + 56 + 102 == 512` bytes!
- **Data record**: `4-byte >I (nbytes)` + `(num_rows × num_cols)` array (`>i2`, `>f4`, or `u1`) + `4-byte >I (nbytes)`. Mask `int_mdi` / `float32_mdi` BEFORE dividing by `MKS_data_scaling` (often `32.0` on NIMROD rain rates stored in `1/32 mm/h`) or applying `data_offset`!

```python
import datetime as dt
import io
import struct
import numpy as np

NIMROD_HEADER_FMT = ">31h28f45f56s51h"
assert struct.calcsize(NIMROD_HEADER_FMT) == 512


def unpack_nimrod_binary(raw_bytes: bytes) -> dict:
    """Decode a big-endian UK Met Office NIMROD binary file (512 B header + FORTRAN grid record)."""
    buf = io.BytesIO(raw_bytes)
    hdr_rec_len = struct.unpack(">I", buf.read(4))[0]
    if hdr_rec_len != 512:
        raise ValueError(f"Expected 512-byte NIMROD header marker, got {hdr_rec_len}")
    hdr_bytes = buf.read(512)
    hdr_tail_len = struct.unpack(">I", buf.read(4))[0]
    if hdr_tail_len != 512:
        raise ValueError(f"Header trailing record marker mismatch: {hdr_tail_len}")

    unpacked = struct.unpack(NIMROD_HEADER_FMT, hdr_bytes)
    i16 = unpacked[0:31]
    f32_gen = unpacked[31:59]
    # f32_spec = unpacked[59:104]
    text_block = unpacked[104]
    # i16_spec = unpacked[105:156]

    vt = dt.datetime(i16[0], i16[1], i16[2], i16[3], i16[4], i16[5], tzinfo=dt.timezone.utc)
    datum_type = i16[11]   # 0=float32, 1=int, 2=byte
    datum_len = i16[12]    # bytes per element
    nrows = i16[15]
    ncols = i16[16]
    field_code = i16[18]
    origin_corner = i16[23]  # 0=top-left (NW), 1=bottom-left (SW)
    int_mdi = i16[24]

    y_origin, row_step = f32_gen[2], f32_gen[3]
    x_origin, col_step = f32_gen[4], f32_gen[5]
    float_mdi = f32_gen[6]
    mks_scale = f32_gen[7] if f32_gen[7] not in (0.0, float_mdi) else 1.0
    data_offset = f32_gen[8] if f32_gen[8] != float_mdi else 0.0

    units = text_block[0:8].decode("ascii", errors="replace").strip("\x00 ")
    source = text_block[8:32].decode("ascii", errors="replace").strip("\x00 ")
    title = text_block[32:56].decode("ascii", errors="replace").strip("\x00 ")

    expected_data_bytes = nrows * ncols * datum_len
    data_rec_len = struct.unpack(">I", buf.read(4))[0]
    if data_rec_len != expected_data_bytes:
        raise ValueError(f"Data record size {data_rec_len} != {expected_data_bytes}")
    raw_grid_bytes = buf.read(expected_data_bytes)
    data_tail_len = struct.unpack(">I", buf.read(4))[0]
    if data_tail_len != expected_data_bytes:
        raise ValueError(f"Data trailing marker mismatch: {data_tail_len}")

    dtype_map = {(0, 4): ">f4", (1, 2): ">i2", (1, 4): ">i4", (2, 1): "u1"}
    np_dtype = dtype_map[(datum_type, datum_len)]
    raw_arr = np.frombuffer(raw_grid_bytes, dtype=np_dtype).reshape((nrows, ncols))

    if datum_type == 0:
        valid = np.isfinite(raw_arr) & (raw_arr != float_mdi)
        phys = np.where(valid, raw_arr.astype(np.float64) / mks_scale + data_offset, np.nan)
    else:
        valid = raw_arr != int_mdi
        phys = np.where(valid, raw_arr.astype(np.float64) / mks_scale + data_offset, np.nan)

    # Coordinate vectors (NIMROD y_origin is top-left for origin_corner=0, bottom-left for 1)
    y_coords = (y_origin - np.arange(nrows) * row_step) if origin_corner == 0 else (y_origin + np.arange(nrows) * row_step)
    x_coords = x_origin + np.arange(ncols) * col_step

    return {
        "valid_time_utc": vt.isoformat().replace("+00:00", "Z"),
        "field_code": field_code,
        "units": units,
        "source": source,
        "title": title,
        "shape": (nrows, ncols),
        "origin_corner": origin_corner,
        "mks_scale": mks_scale,
        "y_coords": y_coords,
        "x_coords": x_coords,
        "raw": raw_arr,
        "phys": phys,
        "valid_mask": valid,
    }


def _build_synthetic_nimrod() -> bytes:
    i16 = [0] * 31
    i16[0:6] = [2026, 12, 9, 14, 0, 0]       # vt_year..vt_second
    i16[6:11] = [2026, 12, 9, 14, 0]         # dt_year..dt_minute
    i16[11], i16[12] = 1, 2                  # datum_type=1 (int), datum_len=2 (int16)
    i16[14] = 0                              # horizontal_grid_type=0 (OSGB)
    i16[15], i16[16] = 2, 3                  # nrows=2, ncols=3
    i16[18] = 213                            # field_code (rain rate)
    i16[23] = 0                              # origin_corner=0 (NW top-left)
    i16[24] = -32767                         # int_mdi

    f32_gen = [-32767.0] * 28
    f32_gen[2], f32_gen[3] = 200000.0, 1000.0  # y_origin, row_step (1 km)
    f32_gen[4], f32_gen[5] = 500000.0, 1000.0  # x_origin, col_step (1 km)
    f32_gen[6] = -32767.0                      # float32_mdi
    f32_gen[7] = 32.0                          # MKS_data_scaling -> raw / 32.0 = mm/h
    f32_gen[8] = 0.0                           # data_offset

    f32_spec = [-32767.0] * 45
    text_56 = f"{'mm/h*32':<8}{'NIMROD-UK':<24}{'RADAR RAIN RATE':<24}".encode("ascii")
    i16_spec = [-32767] * 51

    hdr = struct.pack(NIMROD_HEADER_FMT, *i16, *f32_gen, *f32_spec, text_56, *i16_spec)
    # Grid: [-32767 (MDI), 0 (valid 0.0 mm/h), 160 (5.0 mm/h)], [32 (1.0 mm/h), 64 (2.0 mm/h), 320 (10.0 mm/h)]
    arr = np.array([[-32767, 0, 160], [32, 64, 320]], dtype=">i2")
    data_b = arr.tobytes()
    return struct.pack(">I", 512) + hdr + struct.pack(">I", 512) + struct.pack(">I", len(data_b)) + data_b + struct.pack(">I", len(data_b))


nim = unpack_nimrod_binary(_build_synthetic_nimrod())
assert nim["shape"] == (2, 3) and nim["units"] == "mm/h*32"
assert np.isnan(nim["phys"][0, 0]) and not nim["valid_mask"][0, 0]
assert nim["phys"][0, 1] == 0.0 and nim["valid_mask"][0, 1]  # Valid 0.0 mm/h preserved!
assert nim["phys"][0, 2] == 5.0 and nim["phys"][1, 2] == 10.0
assert list(nim["y_coords"]) == [200000.0, 199000.0]
print("NIMROD 512 B unpacked:", nim["valid_time_utc"], nim["units"], "valid 0.0=", nim["phys"][0, 1], "peak=", np.nanmax(nim["phys"]))
```

## Verification status

| Recipe / Check | Evidence tier | Verification notes |
| --- | --- | --- |
| DWD ICON `.bz2` + `cKDTree` 3D spherical k-NN lookup | `Documented` (executed locally) | Python 3.14.0 / `scipy` / `numpy`, Dec 10, 2026 (`Berlin` IDW lookup & grid count checks). |
| `extract_dwd_icon_unstructured` (`eccodes` `uuidOfHGrid`) | `Documented, Replay pending` | Syntax-checked via `ast.parse`; live `ICON` (`2.95M`), `ICON-EU` (`768,608`), `ICON-D2` (`542,040`) verified Dec 8, 2026 ([model-sources.md](model-sources.md)). |
| ECCC `cftime` `proleptic_gregorian` + `ob_tran`/`stere` transforms | `Documented` (executed locally) | Python 3.14.0 / `xarray` / `cftime` / `pyproj`, Dec 10, 2026 (Montreal & Vancouver round-trips `< 1e-6°`); `open_eccc_grib2_safe` `Documented, Replay pending`. |
| JMA RISH descending-lat NetCDF & pure-Python `DRT 200` (`GDT 50120`) RLE decoder | `Documented` (executed locally) | Python 3.14.0 / `netCDF4` / `xarray`, Dec 10, 2026 (`(512, 300)` `Pvr` sign-bit `32768` `-12.50`/`+18.75 m/s` round-trip); `decode_nict_polar_member_with_fallback` `Documented, Replay pending`. |
| Météo-France `AROME 0.01°` / `ARPEGE 0.1°` WCS params & `xarray` subset | `Documented` (executed locally) | Python 3.14.0 / `xarray`, Dec 10, 2026 (Paris `(11, 21)` subset); `open_mf_grib2_level` `Documented, Replay pending`. |
| UKMO `UKV 2 km` (`EPSG:27700`) NetCDF4 & `NIMROD` `512 B` binary unpacker | `Documented` (executed locally) | Python 3.14.0 / `netCDF4` / `pyproj` / `struct`, Dec 10, 2026 (London UKV `245.5 J kg⁻¹` & `NIMROD` `512 B` header + `mm/h*32` grid unpack). |
