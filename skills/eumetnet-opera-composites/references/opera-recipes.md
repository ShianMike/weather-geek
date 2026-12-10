# OPERA composite Python recipes

Executed and syntax-verified Python workflows for building EUMETNET MeteoGate Open Radar Data (ORD) queries (enforcing the 24-hour rolling cache guard and the `ACRR` interval-start vs filename-end rule), parsing CoverageJSON links, decoding ODIM `H5rad 2.4` `CIRRUS`/`NIMBUS`/`QIND` arrays, and projecting WGS84 coordinates onto the OPERA LAEA grid.

## 1. Build MeteoGate ORD queries and parse CoverageJSON asset links

Two ORD invariants verified in [opera-access.md](opera-access.md) prevent silent bugs:
1. **24-hour rolling cache:** Live MeteoGate ORD (`observations`) and `openradar-24h` S3 retain only 24 hours; older requests return `HTTP 204` with empty content and require EUMETNET's request-based composite archive (ODYSSEY 2012–present).
2. **`ACRR` start-vs-end timestamps:** Query `ACRR` by the **start** of the one-hour accumulation window (`2026-12-08T01:00Z`), whereas the linked ODIM object name carries the **end** timestamp (`OPERA@20261208T0200@0@ACRR.h5`).

```python
import datetime as dt
import json
import urllib.parse


def build_ord_query(
    location_id: str,
    standard_name: str,
    start_utc: dt.datetime,
    now_utc: dt.datetime | None = None,
    window_minutes: int = 15,
) -> dict:
    """Build a MeteoGate ORD CoverageJSON request with 24-h rolling and ACRR naming checks."""
    start_utc = start_utc.astimezone(dt.timezone.utc)
    end_q = start_utc + dt.timedelta(minutes=window_minutes)
    params = {
        "datetime": f"{start_utc:%Y-%m-%dT%H:%MZ}/{end_q:%Y-%m-%dT%H:%MZ}",
        "f": "CoverageJSON",
        "standard_name": standard_name,
        "format": "ODIM",
    }
    url = (
        f"https://api.meteogate.eu/eu-eumetnet-weather-radar/collections/"
        f"observations/locations/{location_id}?{urllib.parse.urlencode(params)}"
    )
    age_h = None if now_utc is None else (now_utc.astimezone(dt.timezone.utc) - start_utc).total_seconds() / 3600.0
    expected_obj_time = start_utc + dt.timedelta(hours=1) if standard_name == "ACRR" else start_utc
    return {
        "url": url,
        "within_24h_rolling": None if age_h is None else (0.0 <= age_h <= 24.0),
        "expected_object_stamp": f"{expected_obj_time:%Y%m%dT%H%M}",
    }


def extract_odim_links_from_coveragejson(payload_text: str) -> list[dict[str, str]]:
    """Extract downloadable ODIM object URLs and timestamps from an ORD CoverageJSON response."""
    doc = json.loads(payload_text)
    coverages = doc.get("coverages", [doc] if "domain" in doc else [])
    results = []
    for cov in coverages:
        times = cov.get("domain", {}).get("axes", {}).get("t", {}).get("values", [])
        for link in cov.get("eumetnet:links", cov.get("links", [])):
            href = link.get("href", "")
            if href.endswith(".h5") or "ODIM" in str(link.get("title", "")).upper():
                results.append({"href": href, "time": times[0] if times else ""})
    return results


q = build_ord_query(
    "0-20010-0-OPERA",
    "ACRR",
    dt.datetime(2026, 12, 8, 1, 0, tzinfo=dt.timezone.utc),
    now_utc=dt.datetime(2026, 12, 8, 12, 0, tzinfo=dt.timezone.utc),
)
sample_covjson = json.dumps({
    "type": "CoverageCollection",
    "coverages": [{
        "domain": {"axes": {"t": {"values": ["2026-12-08T02:00:00Z"]}}},
        "eumetnet:links": [{"href": "https://s3.r1.cloud.eumetsat.int/openradar-24h/OPERA@20261208T0200@0@ACRR.h5"}],
    }],
})
print("Within 24h cache:", q["within_24h_rolling"], "expected ACRR stamp:", q["expected_object_stamp"])
print("Extracted links:", extract_odim_links_from_coveragejson(sample_covjson))
```

## 2. Decode OPERA ODIM `H5rad 2.4` composites, `/how/nodes`, and `QIND` quality layers

CIRRUS `DBZH` and NIMBUS `RATE`/`ACRR` composites use floating-point or packed integer datasets with explicit `nodata` (for example `-9999000.0` in CIRRUS `DBZH`) and `undetect` (`-8888000.0`). Decode `/how/nodes` for radar contributor lineage and decode `dataset1/quality1` (`QIND`, normalized `0..1`) using its own `gain`, `offset`, `nodata`, and `undetect`.

```python
import pathlib
import tempfile
import netCDF4 as nc
import numpy as np


def _get_attr(groups: list, key: str, default=None):
    for g in groups:
        if g is not None and key in g.ncattrs():
            return g.getncattr(key)
    return default


def decode_opera_odim_nc(path: pathlib.Path) -> dict:
    """Decode an OPERA-layout ODIM HDF5 composite including /how/nodes and QIND quality."""
    with nc.Dataset(path, "r") as ds:
        root_what = ds["what"] if "what" in ds.groups else None
        how_grp = ds["how"] if "how" in ds.groups else None
        nodes_raw = str(how_grp.getncattr("nodes")) if (how_grp is not None and "nodes" in how_grp.ncattrs()) else ""
        nodes = [n.strip() for n in nodes_raw.split(",") if n.strip()]

        d1 = ds["dataset1"]
        d1_what = d1["what"] if "what" in d1.groups else None
        data1 = d1["data1"]
        data1_what = data1["what"] if "what" in data1.groups else None
        groups = [data1_what, d1_what, root_what]

        var = data1["data"]
        var.set_auto_maskandscale(False)
        raw = np.asarray(var[:], dtype=np.float64)
        nodata = float(_get_attr(groups, "nodata"))
        undetect = float(_get_attr(groups, "undetect"))
        gain = float(_get_attr(groups, "gain", 1.0))
        offset = float(_get_attr(groups, "offset", 0.0))

        is_nodata = np.isnan(raw) if np.isnan(nodata) else (raw == nodata)
        is_undetect = np.isinf(raw) if np.isinf(undetect) else (raw == undetect)
        valid = (~is_nodata) & (~is_undetect)
        phys = np.where(valid, raw * gain + offset, np.nan)

        qind = None
        if "quality1" in d1.groups:
            q1 = d1["quality1"]
            q1_w = q1["what"]
            qv = q1["data"]
            qv.set_auto_maskandscale(False)
            qraw = np.asarray(qv[:], dtype=np.float64)
            q_nd = float(_get_attr([q1_w], "nodata", 255.0))
            q_ud = float(_get_attr([q1_w], "undetect", 0.0))
            q_g = float(_get_attr([q1_w], "gain", 1.0))
            q_o = float(_get_attr([q1_w], "offset", 0.0))
            q_valid = (qraw != q_nd) & (qraw != q_ud)
            qind = np.where(q_valid, qraw * q_g + q_o, np.nan)

    return {
        "nodes": nodes,
        "phys": phys,
        "valid_mask": valid,
        "nodata_mask": is_nodata,
        "undetect_mask": is_undetect,
        "qind": qind,
    }


with tempfile.TemporaryDirectory() as td:
    h5p = pathlib.Path(td) / "OPERA_CIRRUS_sample.h5"
    with nc.Dataset(h5p, "w", format="NETCDF4") as ds:
        ds.Conventions = "ODIM_H5/V2_4"
        ds.createGroup("what").object = "COMP"
        ds.createGroup("how").nodes = "deess,czbrd,skjav,nohur"
        d1 = ds.createGroup("dataset1")
        da = d1.createGroup("data1")
        daw = da.createGroup("what")
        daw.quantity, daw.gain, daw.offset = "DBZH", 1.0, 0.0
        daw.nodata, daw.undetect = -9999000.0, -8888000.0
        da.createDimension("y", 2)
        da.createDimension("x", 3)
        v = da.createVariable("data", "f4", ("y", "x"))
        v.set_auto_maskandscale(False)
        v[:] = np.array([[-9999000.0, -8888000.0, 0.0], [12.5, 65.5, -8888000.0]], dtype="f4")

        q1 = d1.createGroup("quality1")
        qw = q1.createGroup("what")
        qw.quantity, qw.gain, qw.offset = "QIND", 0.01, 0.0
        qw.nodata, qw.undetect = 255.0, 0.0
        q1.createDimension("y", 2)
        q1.createDimension("x", 3)
        qv = q1.createVariable("data", "u1", ("y", "x"))
        qv.set_auto_maskandscale(False)
        qv[:] = np.array([[255, 100, 100], [95, 80, 100]], dtype="u1")

    res = decode_opera_odim_nc(h5p)
    print("Nodes:", res["nodes"])
    print("Valid DBZH cells:", int(res["valid_mask"].sum()), "valid zero [0,2]:", float(res["phys"][0, 2]), "max:", float(np.nanmax(res["phys"])))
    print("QIND at [1,0]:", float(res["qind"][1, 0]), "nodata at [0,0]:", bool(np.isnan(res["qind"][0, 0])))
```

## 3. Project WGS84 points onto OPERA LAEA grids (`pyproj`)

Read `/where/projdef`, corner coordinates, `xsize`, `ysize`, `xscale`, and `yscale` from the downloaded OPERA file, then transform WGS84 `(lat, lon)` into LAEA grid indices.

```python
import pyproj


OPERA_LAEA_PROJ4 = "+proj=laea +lat_0=55 +lon_0=10 +x_0=1950000 +y_0=-2100000 +ellps=WGS84 +units=m +no_defs"


def wgs84_to_opera_rc(
    lat: float,
    lon: float,
    projdef: str = OPERA_LAEA_PROJ4,
    ul_x_m: float = 0.0,
    ul_y_m: float = 4400000.0,
    xscale_m: float = 1000.0,
    yscale_m: float = 1000.0,
    ysize: int = 4400,
    xsize: int = 3800,
) -> tuple[int, int] | None:
    """Map WGS84 (lat, lon) to top-down (row, col) indices on an OPERA LAEA grid."""
    tf = pyproj.Transformer.from_crs("EPSG:4326", projdef, always_xy=True)
    x_m, y_m = tf.transform(lon, lat)
    col = int((x_m - ul_x_m) // xscale_m)
    row = int((ul_y_m - y_m) // yscale_m)
    if 0 <= row < ysize and 0 <= col < xsize:
        return row, col
    return None


tf = pyproj.Transformer.from_crs("EPSG:4326", OPERA_LAEA_PROJ4, always_xy=True)
x_eu, y_eu = tf.transform(10.0, 55.0)
print(f"OPERA LAEA projection origin (55.0N, 10.0E) -> x={x_eu:.1f} m, y={y_eu:.1f} m")
print("Sample grid lookup (50.0N, 14.4E Prague):", wgs84_to_opera_rc(50.0, 14.4, ul_y_m=0.0))
```

## 4. Live MeteoGate ORD fetch (`Documented, Replay pending`)

Handles `HTTP 204` (outside the 24-hour rolling cache) cleanly and supports an optional `METEOGATE_API_KEY` environment variable without hardcoding secrets.

```python
import os
import h5py
import numpy as np
import requests


def fetch_ord_odim_file(ord_url: str, out_h5_path: str) -> dict:
    """Download an OPERA ORD ODIM HDF5 file via MeteoGate CoverageJSON -> S3 link."""
    headers = {"User-Agent": "WeatherGeek/1.0"}
    api_key = os.environ.get("METEOGATE_API_KEY")
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    r = requests.get(ord_url, headers=headers, timeout=30)
    if r.status_code == 204:
        return {"status": 204, "note": "Outside 24-h ORD rolling cache; request ODYSSEY/archive via support.opera@eumetnet.eu."}
    r.raise_for_status()
    links = extract_odim_links_from_coveragejson(r.text)
    if not links:
        return {"status": r.status_code, "note": "No ODIM href found in CoverageJSON."}

    obj_resp = requests.get(links[0]["href"], headers=headers, timeout=60)
    obj_resp.raise_for_status()
    with open(out_h5_path, "wb") as fp:
        fp.write(obj_resp.content)

    with h5py.File(out_h5_path, "r") as f:
        raw = f["dataset1/data1/data"][:]
        w = dict(f["dataset1/data1/what"].attrs)
        valid = (raw != w["nodata"]) & (raw != w["undetect"])
        phys = np.where(valid, raw.astype(np.float64) * float(w.get("gain", 1.0)) + float(w.get("offset", 0.0)), np.nan)
    return {"status": 200, "href": links[0]["href"], "valid_cells": int(valid.sum()), "max_val": float(np.nanmax(phys))}
```

## Verification status

| Recipe / Check | Evidence tier | Verification notes |
| --- | --- | --- |
| ORD query builder (24-h cache & `ACRR` stamp check) + CoverageJSON parser | `Documented` (executed locally) | Python 3.14.0, Dec 10, 2026 (`01:00Z` -> `20261208T0200` end stamp). |
| ODIM `H5rad 2.4` `CIRRUS` + `/how/nodes` + `QIND` decode (`netCDF4`) | `Documented` (executed locally) | Python 3.14.0 / `netCDF4 1.7.4` / `numpy 2.4.2`, Dec 10, 2026. |
| OPERA LAEA CRS transformation (`pyproj`) | `Documented` (executed locally) | Python 3.14.0 / `pyproj 3.7.2`, Dec 10, 2026. |
| Live MeteoGate ORD HTTP download & `h5py` decode | `Documented, Replay pending` | Syntax-verified; live `CIRRUS`, `NIMBUS RATE`/`ACRR`, and `PVOL` decodes verified Dec 8–9 (`opera-access.md`). |
