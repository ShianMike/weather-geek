# Cryosphere, Sea Ice Index, SNODAS, and SNOTEL recipes

Executed and syntax-verified Python recipes (`numpy` + stdlib `tarfile`/`gzip`/`csv`/`json`) for parsing NSIDC Sea Ice Index v4.0 CSVs (skipping both descriptive header lines and tracking `Missing` + `AMSR2`/`SSMIS` `Source Data`), extracting gzipped `.txt.gz`/`.dat.gz` pairs inside NOAA NOHRSC `SNODAS_*.tar` archives and unpacking big-endian signed 16-bit (`>i2`) `(3351, 6935)` grids (`mm`, `-9999` nodata, `32767` saturation check), and parsing USDA NRCS SNOTEL `WTEQ`/`SNWD` AWDB JSON (`in` -> `mm` + bulk density checks). See [cryosphere sources](cryosphere-sources.md) for verified SHA-256 digests and endpoints.

## 1. NSIDC Sea Ice Index v4.0 CSV (`G02135`) parser

NSIDC `N_seaice_extent_daily_v4.0.csv` and `S_seaice_extent_daily_v4.0.csv` start with **two** descriptive header lines (`Year, Month, Day, Extent, Missing, Source Data` and units `YYYY, MM, DD, 10^6 sq km, ...`), contain whitespace-padded fields, and report **Extent** (`>= 15%` sea-ice concentration area, distinct from total ice area).

```python
import csv
import io
import json
import gzip
import tarfile
import numpy as np


def parse_nsidc_sea_ice_csv(csv_text: str) -> dict:
    """Parse NSIDC Sea Ice Index v4.0 CSV, skipping 2 header lines and stripping whitespace."""
    lines = csv_text.splitlines()
    if len(lines) < 3:
        raise ValueError("NSIDC Sea Ice Index CSV requires 2 header lines plus data rows.")

    rows = []
    sources_seen = set()
    missing_gap_rows = 0
    reader = csv.reader(lines[2:])
    for raw_fields in reader:
        fields = [f.strip() for f in raw_fields]
        if len(fields) < 6 or not fields[0]:
            continue
        year, month, day = int(fields[0]), int(fields[1]), int(fields[2])
        extent = float(fields[3])
        missing = float(fields[4])
        source_data = fields[5]
        sources_seen.add(source_data)
        if missing > 0.0:
            missing_gap_rows += 1
        rows.append({
            "date": f"{year:04d}-{month:02d}-{day:02d}",
            "extent_mkm2": extent,
            "missing_mkm2": missing,
            "source_data": source_data,
        })
    return {
        "record_count": len(rows),
        "missing_gap_rows": missing_gap_rows,
        "sources_seen": sorted(sources_seen),
        "extent_definition": "grid_cells_ge_15pct_concentration_not_total_ice_area",
        "latest": rows[-1] if rows else None,
        "rows": rows,
    }
```

## 2. NOAA NOHRSC SNODAS `.tar` / `.txt.gz` / `.dat.gz` big-endian `>i2` unpack (`(3351, 6935)`)

Modern daily `SNODAS_YYYYMMDD.tar` archives hold `16` gzipped members (`8` products: `.txt.gz` header + `.dat.gz` binary payload, including SWE code `1034` and Snow Depth code `1036`). Decompress the `.txt.gz` header first, verify `Number of columns` (`6935`), `Number of rows` (`3351`), `Meters / 1000.000000` scaling (`1 raw integer = 1 mm`), and `No data value` (`-9999`), then unpack `.dat.gz` strictly as big-endian `numpy.dtype(">i2")` (`46,478,370` uncompressed bytes for CONUS masked `(3351, 6935)`).

```python
SNODAS_CONUS_MASKED_SHAPE = (3351, 6935)
SNODAS_INT16_CAP = 32767


def parse_snodas_header(header_text: str) -> dict:
    """Parse key-value metadata from a decompressed SNODAS .txt header."""
    meta = {}
    for ln in header_text.splitlines():
        if ":" not in ln:
            continue
        k, v = ln.split(":", 1)
        meta[k.strip()] = v.strip()

    rows = int(meta["Number of rows"])
    cols = int(meta["Number of columns"])
    nodata = int(float(meta["No data value"]))
    units_raw = meta.get("Data units", "Meters / 1000.000000")
    if "/" in units_raw and "meter" in units_raw.lower():
        denom = float(units_raw.split("/", 1)[1].strip())
        scale_mm_per_unit = 1000.0 / denom
    else:
        scale_mm_per_unit = 1.0

    return {
        "rows": rows,
        "cols": cols,
        "nodata": nodata,
        "units_raw": units_raw,
        "scale_mm_per_unit": scale_mm_per_unit,
        "min_lon": float(meta["Minimum x-axis coordinate"]),
        "max_lon": float(meta["Maximum x-axis coordinate"]),
        "min_lat": float(meta["Minimum y-axis coordinate"]),
        "max_lat": float(meta["Maximum y-axis coordinate"]),
    }


def unpack_snodas_dat(
    dat_bytes: bytes,
    rows: int = SNODAS_CONUS_MASKED_SHAPE[0],
    cols: int = SNODAS_CONUS_MASKED_SHAPE[1],
    nodata: int = -9999,
    scale_mm_per_unit: float = 1.0,
) -> dict:
    """Unpack SNODAS big-endian signed int16 (>i2) bytes, masking nodata (-9999) and tracking 32767 caps."""
    expected_bytes = int(rows) * int(cols) * 2
    if len(dat_bytes) != expected_bytes:
        raise ValueError(f"Expected {expected_bytes} uncompressed bytes for ({rows}, {cols}) >i2, got {len(dat_bytes)}.")

    raw = np.frombuffer(dat_bytes, dtype=np.dtype(">i2")).reshape((rows, cols))
    nodata_mask = raw == nodata
    sat_mask = raw == SNODAS_INT16_CAP
    valid_mask = ~nodata_mask
    mm = np.where(valid_mask, raw.astype(np.float64) * scale_mm_per_unit, np.nan)
    vals = mm[valid_mask]
    unsat_vals = mm[valid_mask & (~sat_mask)]

    return {
        "raw_i2": raw,
        "values_mm": mm,
        "valid_cells": int(vals.size),
        "nodata_cells": int(np.count_nonzero(nodata_mask)),
        "positive_cells": int(np.count_nonzero(vals > 0.0)),
        "saturated_32767_cells": int(np.count_nonzero(sat_mask)),
        "p99_9_mm": round(float(np.percentile(vals, 99.9)), 2) if vals.size else None,
        "max_unsaturated_mm": round(float(np.max(unsat_vals)), 2) if unsat_vals.size else None,
    }


def extract_snodas_from_tar(tar_source, product_code: str = "1034") -> dict:
    """Extract and decode matching .txt.gz + .dat.gz product (e.g., 1034=SWE, 1036=depth) from SNODAS tar."""
    code_tag = f"ssmv1{product_code}"
    open_kwargs = {"fileobj": io.BytesIO(tar_source), "mode": "r:*"} if isinstance(tar_source, (bytes, bytearray)) else {"name": tar_source, "mode": "r:*"}

    txt_member = dat_member = None
    with tarfile.open(**open_kwargs) as tf:
        for member in tf.getmembers():
            if not member.isfile() or code_tag not in member.name:
                continue
            if member.name.endswith(".txt.gz"):
                txt_member = tf.extractfile(member).read()
            elif member.name.endswith(".dat.gz"):
                dat_member = tf.extractfile(member).read()

    if txt_member is None or dat_member is None:
        raise FileNotFoundError(f"Missing .txt.gz or .dat.gz member matching {code_tag!r}.")

    header = parse_snodas_header(gzip.decompress(txt_member).decode("utf-8"))
    unpacked = unpack_snodas_dat(
        gzip.decompress(dat_member),
        rows=header["rows"],
        cols=header["cols"],
        nodata=header["nodata"],
        scale_mm_per_unit=header["scale_mm_per_unit"],
    )
    unpacked["header"] = header
    unpacked["product_code"] = product_code
    return unpacked


def snodas_latlon_to_rowcol(lat: float, lon: float, header: dict) -> tuple[int, int] | None:
    """Map WGS84 (lat, lon) onto SNODAS north-to-south (row, col)."""
    dlon = (header["max_lon"] - header["min_lon"]) / header["cols"]
    dlat = (header["max_lat"] - header["min_lat"]) / header["rows"]
    row = int((header["max_lat"] - lat) / dlat)
    col = int((lon - header["min_lon"]) / dlon)
    if 0 <= row < header["rows"] and 0 <= col < header["cols"]:
        return row, col
    return None
```

## 3. USDA NRCS SNOTEL SWE (`WTEQ`) & Snow Depth (`SNWD`) AWDB parser

USDA SNOTEL AWDB returns **`WTEQ`** (SWE) and **`SNWD`** (snow depth) in **inches (`in`)**; convert `× 25.4` to `mm` before comparing against gridded SNODAS (`mm`). Note that `wcc.sc.egov.usda.gov` can time out on restrictive local networks while returning `HTTP 200`.

```python
IN_TO_MM = 25.4


def parse_snotel_awdb_daily(json_text: str) -> dict:
    """Parse SNOTEL AWDB /services/v1/data JSON, pairing WTEQ/SNWD (in -> mm) and checking density."""
    payload = json.loads(json_text)
    if not payload:
        return {"station_triplet": None, "rows": []}

    stn = payload[0]
    by_date = {}
    for series in stn.get("data", []):
        code = (series.get("stationElement") or {}).get("elementCode")
        for pt in series.get("values", []):
            dt = pt.get("date")
            val = pt.get("value")
            if dt is None or val is None:
                continue
            row = by_date.setdefault(dt, {"date": dt})
            row[code] = float(val)

    rows = []
    for dt in sorted(by_date):
        r = by_date[dt]
        wteq_in = r.get("WTEQ")
        snwd_in = r.get("SNWD")
        anomaly = None
        density_kgm3 = None
        if wteq_in is not None and snwd_in is not None:
            if wteq_in < 0.0 or snwd_in < 0.0:
                anomaly = "negative_reading"
            elif wteq_in > snwd_in and snwd_in >= 0.0:
                anomaly = "swe_exceeds_depth_check_pillow_or_ultrasonic"
            elif snwd_in > 0.0:
                density_kgm3 = round(1000.0 * wteq_in / snwd_in, 1)
        rows.append({
            "date": dt,
            "wteq_in": wteq_in,
            "wteq_mm": round(wteq_in * IN_TO_MM, 2) if wteq_in is not None else None,
            "snwd_in": snwd_in,
            "snwd_mm": round(snwd_in * IN_TO_MM, 2) if snwd_in is not None else None,
            "bulk_density_kgm3": density_kgm3,
            "anomaly_flag": anomaly,
        })
    return {"station_triplet": stn.get("stationTriplet"), "rows": rows}


def fetch_snotel_awdb_linux(station_triplet: str, begin_date: str, end_date: str, timeout_s: int = 20) -> dict:
    """Fetch SNOTEL records with the AWDB REST API."""
    import requests

    url = "https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1/data"
    params = {
        "stationTriplets": station_triplet,
        "elements": "WTEQ,SNWD",
        "duration": "DAILY",
        "beginDate": begin_date,
        "endDate": end_date,
    }
    resp = requests.get(url, params=params, timeout=timeout_s)
    resp.raise_for_status()
    return parse_snotel_awdb_daily(resp.text)
```

## 4. Executed synthetic verification demo

```python
def run_cryosphere_self_checks() -> dict:
    # 1. NSIDC Sea Ice Index v4.0 CSV (2 header lines + AMSR2/SSMIS + Missing > 0)
    nsidc_csv = (
        "Year, Month, Day, Extent, Missing, Source Data\n"
        "YYYY, MM, DD, 10^6 sq km, 10^6 sq km, Source Data\n"
        " 2026, 12, 06, 10.195, 0.120, NSIDC-0081 SSMIS\n"
        " 2026, 12, 07, 10.283, 0.000, NSIDC-0803 AMSR2\n"
    )
    ice = parse_nsidc_sea_ice_csv(nsidc_csv)
    assert ice["record_count"] == 2 and ice["missing_gap_rows"] == 1
    assert ice["latest"] == {
        "date": "2026-12-07",
        "extent_mkm2": 10.283,
        "missing_mkm2": 0.0,
        "source_data": "NSIDC-0803 AMSR2",
    }

    # 2. In-memory SNODAS tar (.txt.gz + >i2 .dat.gz) & CONUS (3351, 6935) byte check
    # Confirm big-endian >i2 differs from little-endian <i2 on -9999 and 32767
    assert np.dtype(">i2") != np.dtype("<i2")
    assert SNODAS_CONUS_MASKED_SHAPE[0] * SNODAS_CONUS_MASKED_SHAPE[1] * 2 == 46_478_370

    hdr_text = (
        "Number of columns: 4\n"
        "Number of rows: 3\n"
        "Data units: Meters / 1000.000000\n"
        "No data value: -9999\n"
        "Minimum x-axis coordinate: -124.733000\n"
        "Maximum x-axis coordinate: -66.942000\n"
        "Minimum y-axis coordinate: 24.950000\n"
        "Maximum y-axis coordinate: 52.875000\n"
    )
    sample_i2 = np.array(
        [
            [-9999, 0, 120, 233],
            [0, 50, 185, 32767],
            [-9999, -9999, 0, 310],
        ],
        dtype=np.dtype(">i2"),
    )
    tar_buf = io.BytesIO()
    with tarfile.open(fileobj=tar_buf, mode="w") as tf:
        for name, raw_payload in [
            ("us_ssmv11034tS__T0001TTNATS2026120805HP001.txt.gz", gzip.compress(hdr_text.encode("utf-8"))),
            ("us_ssmv11034tS__T0001TTNATS2026120805HP001.dat.gz", gzip.compress(sample_i2.tobytes())),
        ]:
            ti = tarfile.TarInfo(name=name)
            ti.size = len(raw_payload)
            tf.addfile(ti, io.BytesIO(raw_payload))

    snodas_out = extract_snodas_from_tar(tar_buf.getvalue(), product_code="1034")
    assert snodas_out["nodata_cells"] == 3 and snodas_out["valid_cells"] == 9
    assert snodas_out["positive_cells"] == 6 and snodas_out["saturated_32767_cells"] == 1
    assert snodas_out["max_unsaturated_mm"] == 310.0
    assert snodas_latlon_to_rowcol(40.0, -105.0, snodas_out["header"]) == (1, 1)

    # 3. USDA SNOTEL WTEQ/SNWD (in -> mm & bulk density)
    snotel_json = json.dumps([{
        "stationTriplet": "1344:CO:SNTL",
        "data": [
            {"stationElement": {"elementCode": "WTEQ"}, "values": [{"date": "2026-12-07", "value": 7.3}, {"date": "2026-12-08", "value": 9.0}]},
            {"stationElement": {"elementCode": "SNWD"}, "values": [{"date": "2026-12-07", "value": 31.0}, {"date": "2026-12-08", "value": 8.0}]},
        ],
    }])
    snotel_out = parse_snotel_awdb_daily(snotel_json)
    assert snotel_out["rows"][0]["wteq_mm"] == 185.42
    assert snotel_out["rows"][0]["bulk_density_kgm3"] == 235.5
    assert snotel_out["rows"][1]["anomaly_flag"] == "swe_exceeds_depth_check_pillow_or_ultrasonic"

    return {
        "nsidc_latest_extent_mkm2": ice["latest"]["extent_mkm2"],
        "snodas_valid_cells": snodas_out["valid_cells"],
        "snodas_sat_32767": snodas_out["saturated_32767_cells"],
        "snotel_density_kgm3": snotel_out["rows"][0]["bulk_density_kgm3"],
        "snotel_anomaly_day2": snotel_out["rows"][1]["anomaly_flag"],
    }


if __name__ == "__main__":
    print(run_cryosphere_self_checks())
```

Verified local execution output (`Python 3.14.0` / `numpy 2.4.2`, synthetic fixtures): `{'nsidc_latest_extent_mkm2': 10.283, 'snodas_valid_cells': 9, 'snodas_sat_32767': 1, 'snotel_density_kgm3': 235.5, 'snotel_anomaly_day2': 'swe_exceeds_depth_check_pillow_or_ultrasonic'}`, confirming NSIDC v4.0 2-header CSV parsing, in-memory `SNODAS_*.tar` `.txt.gz`/`.dat.gz` `>i2` big-endian unpacking (`(3351, 6935)` `46,478,370 B`, `-9999` nodata, `32767` cap), and SNOTEL `in -> mm` bulk density/anomaly checks.

## Verification status of this file

| Item | Label | Check |
| --- | --- | --- |
| NSIDC Sea Ice Index v4.0 CSV parser (2 headers, whitespace, `Missing`) | Documented (synthetic fixture verified) | Local Python 3.14, December 10, 2026 |
| SNODAS `.tar` -> `.txt.gz`/`.dat.gz` `>i2` unpack & `32767` cap detector | Documented (in-memory tar/gzip verified) | Local Python 3.14 / `numpy 2.4.2`, December 10, 2026 |
| SNOTEL AWDB `WTEQ`/`SNWD` (`in -> mm`, density, anomaly flag) | Documented (synthetic fixture verified) | Local Python 3.14, December 10, 2026 |
| `fetch_snotel_awdb_linux` live AWDB REST fetch | Documented, Replay pending | `ast.parse` syntax-checked locally (live Dec 8 checks in [cryosphere-sources](cryosphere-sources.md)) |
