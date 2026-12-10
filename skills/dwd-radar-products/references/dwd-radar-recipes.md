# DWD radar Python recipes

Executed and syntax-verified Python workflows for decoding DWD ODIM `H5rad 2.3` composites (`HX` `uint16` `DBZH`, `RADVOR/RV` `uint32` `ACRR` inside `.tar` lead bundles), sorting non-monotonic DWD single-site `sweep_vol_z` tilts by `elangle`, projecting DWD polar stereographic coordinates (`pyproj`), and constructing operational / CDC `RADKLIM` routes.

## 1. Decode DWD ODIM `H5rad 2.3` composites (`HX` `uint16` and `RV` `uint32`)

DWD's `composite/hx/` (`4800×4400` `uint16` `DBZH` at `250 m`) and `composite/rv/` (`1200×1100` `uint32` `ACRR` at `1 km`) store `gain`, `offset`, `nodata`, and `undetect` in `dataset1/data1/what` (always check `dataset1/what` and root `/what` as fallbacks). Test `nodata` and `undetect` on the raw integer codes BEFORE applying `raw * gain + offset`.

The runnable check below decodes synthetic ODIM 2.3 HDF5 files via `netCDF4` (`NETCDF4` = HDF5) in a temporary directory, reproducing the verified `RV _060-hd5` calibration (`gain=0.0009999999317806213`, `offset=-0.0009999999317806213`, `nodata=4294967295`, `undetect=0`, `raw=2886 -> 2.885000 mm`, `raw=1 -> 0.000000 mm` valid zero) alongside a `uint16` `DBZH` test preserving valid `0.0 dBZ`.

```python
import pathlib
import tempfile
import netCDF4 as nc
import numpy as np


def _read_attr_with_fallback(groups: list, name: str, default=None):
    for grp in groups:
        if grp is not None and name in grp.ncattrs():
            return grp.getncattr(name)
    return default


def decode_dwd_odim_composite_nc(path: pathlib.Path, dataset: str = "dataset1", data: str = "data1") -> dict:
    """Decode a DWD ODIM H5rad 2.3 composite from NetCDF4/HDF5 preserving flags."""
    with nc.Dataset(path, "r") as ds:
        root_what = ds["what"] if "what" in ds.groups else None
        dset_grp = ds[dataset]
        dset_what = dset_grp["what"] if "what" in dset_grp.groups else None
        data_grp = dset_grp[data]
        data_what = data_grp["what"] if "what" in data_grp.groups else None
        groups = [data_what, dset_what, root_what]

        var = data_grp["data"]
        var.set_auto_maskandscale(False)
        raw = np.asarray(var[:])

        nodata = int(_read_attr_with_fallback(groups, "nodata"))
        undetect = int(_read_attr_with_fallback(groups, "undetect"))
        gain = float(_read_attr_with_fallback(groups, "gain", 1.0))
        offset = float(_read_attr_with_fallback(groups, "offset", 0.0))
        quantity = str(_read_attr_with_fallback(groups, "quantity", "UNKNOWN"))
        start_time = f"{_read_attr_with_fallback(groups, 'startdate', '')} {_read_attr_with_fallback(groups, 'starttime', '')}".strip()
        end_time = f"{_read_attr_with_fallback(groups, 'enddate', '')} {_read_attr_with_fallback(groups, 'endtime', '')}".strip()

    nodata_mask = raw == nodata
    undetect_mask = raw == undetect
    valid_mask = (~nodata_mask) & (~undetect_mask)
    phys = np.where(valid_mask, raw.astype(np.float64) * gain + offset, np.nan)
    return {
        "quantity": quantity,
        "start_time": start_time,
        "end_time": end_time,
        "phys": phys,
        "valid_mask": valid_mask,
        "nodata_mask": nodata_mask,
        "undetect_mask": undetect_mask,
    }


with tempfile.TemporaryDirectory() as td:
    tmp = pathlib.Path(td)
    hx_path = tmp / "composite_hx_sample.h5"
    with nc.Dataset(hx_path, "w", format="NETCDF4") as ds:
        ds.Conventions = "ODIM_H5/V2_3"
        w = ds.createGroup("what")
        w.object, w.version = "COMP", "H5rad 2.3"
        d1 = ds.createGroup("dataset1")
        dw = d1.createGroup("what")
        dw.startdate, dw.starttime = "20261208", "110003"
        dw.enddate, dw.endtime = "20261208", "110034"
        da = d1.createGroup("data1")
        daw = da.createGroup("what")
        daw.quantity, daw.gain, daw.offset = "DBZH", 0.01, -327.68
        daw.nodata, daw.undetect = 65535, 0
        da.createDimension("y", 2)
        da.createDimension("x", 3)
        v = da.createVariable("data", "u2", ("y", "x"))
        v.set_auto_maskandscale(False)
        # 32768 -> 0.00 dBZ valid zero; 33566 -> 7.98 dBZ
        v[:] = np.array([[65535, 0, 32768], [33566, 37768, 0]], dtype="u2")

    hx_out = decode_dwd_odim_composite_nc(hx_path)
    print("HX window:", hx_out["start_time"], "to", hx_out["end_time"])
    print("HX valid 0.0 dBZ at [0,2]:", float(hx_out["phys"][0, 2]), "nodata [0,0]:", bool(hx_out["nodata_mask"][0, 0]), "undetect [0,1]:", bool(hx_out["undetect_mask"][0, 1]))
    print("HX [1,0] dBZ:", round(float(hx_out["phys"][1, 0]), 2), "[1,1] dBZ:", round(float(hx_out["phys"][1, 1]), 2))
```

Hosted `h5py` reader for real downloaded DWD HDF5 files (`Documented, Replay pending` — requires `h5py`):

```python
import h5py
import numpy as np


def decode_dwd_odim_h5py(path: str, dataset: str = "dataset1", data: str = "data1") -> dict:
    """Decode the DWD HX, RV, and site sweep HDF5 files."""
    with h5py.File(path, "r") as f:
        dset = f[dataset]
        raw = dset[data]["data"][:]
        attrs = {}
        for grp_name in (None, dataset, f"{dataset}/{data}"):
            grp = f if grp_name is None else f[grp_name]
            if "what" in grp:
                attrs.update(dict(grp["what"].attrs))
        nodata = int(attrs["nodata"])
        undetect = int(attrs["undetect"])
        gain = float(attrs.get("gain", 1.0))
        offset = float(attrs.get("offset", 0.0))
    valid = (raw != nodata) & (raw != undetect)
    phys = np.where(valid, raw.astype(np.float64) * gain + offset, np.nan)
    return {"phys": phys, "valid_mask": valid, "nodata_mask": raw == nodata, "undetect_mask": raw == undetect, "attrs": attrs}
```

## 2. Extract and decode DWD RADVOR/RV `.tar` nowcast bundles

DWD packages 25 5-minute RADVOR/RV extrapolated precipitation leads (`_000-hd5` to `_120-hd5`) into one `.tar` archive (`composite_rv_YYYYMMDD_HHMM.tar`). Always keep the issue timestamp (`what/date`, `what/time`), forecast lead minutes (from `_LLL-hd5`), and valid 5-minute `ACRR` accumulation bounds (`dataset1/what/startdate..endtime`) distinct.

```python
import datetime as dt
import io
import pathlib
import re
import tarfile
import tempfile
import netCDF4 as nc
import numpy as np


def parse_rv_member_name(member_name: str) -> tuple[dt.datetime, int] | None:
    """Extract issue UTC datetime and lead minutes from a DWD RV member filename."""
    m = re.search(r"composite_rv_(\d{8})_(\d{4})_(\d{3})-hd5$", member_name)
    if not m:
        return None
    issue_utc = dt.datetime.strptime(m.group(1) + m.group(2), "%Y%m%d%H%M").replace(tzinfo=dt.timezone.utc)
    return issue_utc, int(m.group(3))


with tempfile.TemporaryDirectory() as td:
    tmp = pathlib.Path(td)
    h5_060 = tmp / "composite_rv_20261209_1425_060-hd5"
    with nc.Dataset(h5_060, "w", format="NETCDF4") as ds:
        ds.Conventions = "ODIM_H5/V2_3"
        w = ds.createGroup("what")
        w.object, w.version, w.date, w.time = "COMP", "H5rad 2.3", "20261209", "142500"
        d1 = ds.createGroup("dataset1")
        dw = d1.createGroup("what")
        dw.startdate, dw.starttime = "20261209", "152000"
        dw.enddate, dw.endtime = "20261209", "152500"
        da = d1.createGroup("data1")
        daw = da.createGroup("what")
        daw.quantity = "ACRR"
        daw.gain = 0.0009999999317806213
        daw.offset = -0.0009999999317806213
        daw.nodata = 4294967295
        daw.undetect = 0
        da.createDimension("y", 2)
        da.createDimension("x", 3)
        var = da.createVariable("data", "u4", ("y", "x"))
        var.set_auto_maskandscale(False)
        var[:] = np.array([[4294967295, 0, 1], [101, 2886, 501]], dtype="u4")

    tar_path = tmp / "composite_rv_20261209_1425.tar"
    with tarfile.open(tar_path, "w") as tf:
        tf.add(h5_060, arcname=h5_060.name)
        for lead in (0, 5, 120):
            info = tarfile.TarInfo(f"composite_rv_20261209_1425_{lead:03d}-hd5")
            stub = b"placeholder"
            info.size = len(stub)
            tf.addfile(info, io.BytesIO(stub))

    with tarfile.open(tar_path, "r") as tf:
        leads = [parse_rv_member_name(m) for m in sorted(tf.getnames()) if parse_rv_member_name(m)]
        target = [m for m in tf.getnames() if m.endswith("_060-hd5")][0]
        extracted = tmp / "lead_060.h5"
        extracted.write_bytes(tf.extractfile(target).read())

    out = decode_dwd_odim_composite_nc(extracted)
    issue_utc, lead_min = parse_rv_member_name(target)
    print(f"TAR leads parsed: {[l[1] for l in leads]} min; selected issue={issue_utc.isoformat()}, +{lead_min}m")
    print(f"RV valid window: {out['start_time']} to {out['end_time']}, raw=2886 -> {out['phys'][1, 1]:.6f} mm, raw=1 -> {out['phys'][0, 2]:.6f} mm")
```

## 3. Sort non-monotonic DWD single-site `sweep_vol_z` tilts by `elangle`

Verified on December 9, 2026 (`dwd-open-radar.md`): DWD single-site volume sweep suffixes `_00.._09` under `sweep_vol_z/<site>/hdf5/filter_simple/` are **not** ordered bottom-up (`_00=5.50°`, `_04=1.50°`, `_05=0.50°`, `_06=8.00°`, `_09=25.00°`), whereas MRRL `ESS_` reorders sweeps bottom-up (`sweep 0 = 0.483°`). Always sort DWD sweep files by their decoded `dataset1/where/elangle` attribute instead of assuming `_00` is the lowest tilt.

```python
import re


def parse_dwd_sweep_filename(filename: str) -> dict | None:
    """Parse product, moment, sweep index, timestamp, and site from a DWD site HDF5 filename."""
    m = re.match(
        r"^(?P<prod>.+)_sweeph5onem_(?P<moment>[a-z0-9]+)_(?P<idx>\d{2})-(?P<ts>\d{16})-(?P<site>[a-z]{3})-(?P<wmo>\d+)-hd5$",
        filename,
    )
    if not m:
        return None
    d = m.groupdict()
    d["sweep_idx"] = int(d["idx"])
    return d


# Simulated decoded metadata from a 10-sweep DWD volume (non-monotonic _00.._09 order)
dwd_sweeps = [
    {"filename": "ras07-stqual-vol5minng01_sweeph5onem_dbzh_00-2026120914380100-ess-10410-hd5", "elangle": 5.50},
    {"filename": "ras07-stqual-vol5minng01_sweeph5onem_dbzh_04-2026120914380100-ess-10410-hd5", "elangle": 1.50},
    {"filename": "ras07-stqual-vol5minng01_sweeph5onem_dbzh_05-2026120914380100-ess-10410-hd5", "elangle": 0.50},
    {"filename": "ras07-stqual-vol5minng01_sweeph5onem_dbzh_06-2026120914380100-ess-10410-hd5", "elangle": 8.00},
    {"filename": "ras07-stqual-vol5minng01_sweeph5onem_dbzh_09-2026120914380100-ess-10410-hd5", "elangle": 25.00},
]
ordered = sorted(dwd_sweeps, key=lambda rec: rec["elangle"])
for rank, rec in enumerate(ordered):
    meta = parse_dwd_sweep_filename(rec["filename"])
    print(f"rank={rank}: el={rec['elangle']:5.2f} deg, file_idx=_{meta['idx']}, site={meta['site']}")
```

## 4. DWD polar stereographic projection and URL builders

Project WGS84 coordinates into DWD's spherical polar stereographic CRS (`+proj=stere +lat_0=90 +lat_ts=60 +lon_0=10 +R=6370040`) and construct DWD Open Data / CDC `RADKLIM` URLs cleanly. Live HTTP downloads are `Documented, Replay pending` (see [DWD RADOLAN precipitation](../../dwd-radolan-precipitation/SKILL.md) for RADOLAN binary and HDF5 `RW` decoders).

```python
import pyproj


DWD_STERE_PROJ4 = "+proj=stere +lat_0=90 +lat_ts=60 +lon_0=10 +R=6370040 +units=m +no_defs"


def wgs84_to_dwd_stere(lat: float, lon: float) -> tuple[float, float]:
    """Transform WGS84 (lat, lon) degrees to DWD polar stereographic (x_m, y_m)."""
    tf = pyproj.Transformer.from_crs("EPSG:4326", DWD_STERE_PROJ4, always_xy=True)
    x_m, y_m = tf.transform(lon, lat)
    return float(x_m), float(y_m)


def build_dwd_routes(site: str = "ess", year: int = 2023, month: int = 1) -> dict[str, str]:
    """Construct verified DWD Open Data and CDC RADKLIM 2017.002 route URLs."""
    return {
        "site_sweep_vol_z": f"https://opendata.dwd.de/weather/radar/sites/sweep_vol_z/{site}/hdf5/filter_simple/",
        "composite_hx": "https://opendata.dwd.de/weather/radar/composite/hx/",
        "composite_rv": "https://opendata.dwd.de/weather/radar/composite/rv/",
        "radolan_rw_hdf5": "https://opendata.dwd.de/weather/radar/radolan/rw/",
        "radklim_rw_tar": (
            f"https://opendata.dwd.de/climate_environment/CDC/grids_germany/hourly/"
            f"radolan/reproc/2017_002/bin/{year}/RW2017.002_{year}{month:02d}.tar.gz"
        ),
    }


x_ess, y_ess = wgs84_to_dwd_stere(51.40565, 6.96711)
print(f"DWD Essen (51.40565N, 6.96711E) -> stere x={x_ess:.1f} m, y={y_ess:.1f} m")
print("RADKLIM 2023-01 TAR URL:", build_dwd_routes()["radklim_rw_tar"])
```

## Verification status

| Recipe / Check | Evidence tier | Verification notes |
| --- | --- | --- |
| DWD ODIM 2.3 composite decode (`HX` `uint16` + `RV` `uint32` `ACRR`) | `Documented` (executed locally) | Python 3.14.0 / `netCDF4 1.7.4` / `numpy 2.4.2`, Dec 10, 2026 (`RV raw=2886 -> 2.885000 mm`, `raw=1 -> 0.000000 mm`). |
| `composite_rv_*.tar` extraction & lead-time parsing | `Documented` (executed locally) | Python 3.14.0 / `tarfile`, Dec 10, 2026 (`_060-hd5` -> `15:20:00–15:25:00`). |
| Non-monotonic `sweep_vol_z` elevation sorting (`_05 = 0.50°`) | `Documented` (executed locally) | Python 3.14.0, Dec 10, 2026. |
| DWD polar stereographic projection & URL builders | `Documented` (executed locally) | Python 3.14.0 / `pyproj 3.7.2`, Dec 10, 2026. |
| Live DWD HTTP fetch + `h5py` / `RADKLIM` TAR extraction | `Documented, Replay pending` | `HX`, `RV _060-hd5`, and `sweep_vol_z/ess` already **Decoded** Dec 8–9 (`dwd-open-radar.md`); `RADKLIM 2017.002` is `Endpoint checked`. |
