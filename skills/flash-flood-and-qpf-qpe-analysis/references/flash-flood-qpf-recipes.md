# Flash flood, MRMS FLASH, Stage IV, and WPC QPF recipes

Executed and syntax-verified Python recipes (`numpy` + stdlib) for separating NOAA MRMS `FLASH` (`-999.0`, `unknown`/`unknown`) from MRMS `QPE` (`-3.0`) no-coverage sentinels, intersecting timestamp-matched `MultiSensor_Pass2` vs `RadarOnly` QPE over wet cells, validating NCEP Stage IV `(881, 1121)` `bitmapPresent=1` grids, clamping WPC `5km_qpf` `(689, 1073)` GRIB1 `-0.01 mm` dry bit-packing jitter while preserving domain masks, and guarding WPC QPF MapServer `Layer 0` group queries (`Inches` vs `mm`). See [flash-flood and QPF/QPE sources](flash-flood-qpf-sources.md) for verified byte digests and endpoints.

## 1. MRMS `FLASH` (`-999.0`) vs `QPE` (`-3.0`) sentinels & paired timestamp comparison

MRMS `FLASH` CREST/ARI/FFG GRIB2 files encode `bitmapPresent=0` and write **`-999.0`** across ocean/outside-domain cells (with `0` `-3.0` cells), whereas MRMS `MultiSensor_QPE_01H_Pass2` and `RadarOnly_QPE_01H` write **`-3.0`**. Because `ecCodes` returns `shortName="unknown"` and `units="unknown"` for MRMS local tables, bind product metadata from the S3 key before masking.

```python
import re
from datetime import datetime, timezone
import numpy as np

MRMS_HYDRO_CATALOG = {
    "FLASH_CREST_MAXUNITSTREAMFLOW": {
        "sentinel": -999.0,
        "physical_name": "crest_max_unit_streamflow",
        "units": "m3 s-1 km-2",
        "bitmap_present": 0,
    },
    "FLASH_CREST_MAXSOILSAT": {
        "sentinel": -999.0,
        "physical_name": "crest_max_soil_saturation",
        "units": "%",
        "bitmap_present": 0,
    },
    "FLASH_QPE_ARI01H": {
        "sentinel": -999.0,
        "physical_name": "qpe_ari_01h",
        "units": "years",
        "bitmap_present": 0,
    },
    "FLASH_QPE_FFG01H": {
        "sentinel": -999.0,
        "physical_name": "qpe_to_ffg_ratio_01h",
        "units": "ratio",
        "bitmap_present": 0,
    },
    "MultiSensor_QPE_01H_Pass2": {
        "sentinel": -3.0,
        "physical_name": "multisensor_qpe_01h_pass2",
        "units": "mm",
        "bitmap_present": 0,
    },
    "RadarOnly_QPE_01H": {
        "sentinel": -3.0,
        "physical_name": "radar_only_qpe_01h",
        "units": "mm",
        "bitmap_present": 0,
    },
}

MRMS_KEY_RE = re.compile(
    r"MRMS_(?P<product>[A-Za-z0-9_]+)_(?P<level>\d{2}\.\d{2})_(?P<stamp>\d{8}-\d{6})\.grib2(?:\.gz)?$"
)


def parse_mrms_hydro_filename(key_or_filename: str) -> dict:
    """Extract MRMS hydrologic product name, level, and exact UTC timestamp."""
    m = MRMS_KEY_RE.search(key_or_filename)
    if not m:
        raise ValueError(f"Unrecognized MRMS hydrologic filename: {key_or_filename!r}")
    dt = datetime.strptime(m.group("stamp"), "%Y%m%d-%H%M%S").replace(tzinfo=timezone.utc)
    product = m.group("product")
    meta = MRMS_HYDRO_CATALOG.get(product, {})
    return {
        "product": product,
        "level": m.group("level"),
        "stamp": m.group("stamp"),
        "valid_utc": dt.isoformat().replace("+00:00", "Z"),
        "expected_sentinel": meta.get("sentinel"),
        "units": meta.get("units", "unknown"),
    }


def mask_mrms_hydro_field(raw_arr, product_name: str) -> dict:
    """Mask MRMS FLASH (-999.0) or QPE (-3.0) sentinels without dropping valid 0.0 cells."""
    if product_name not in MRMS_HYDRO_CATALOG:
        raise ValueError(f"Unsupported MRMS hydrologic product: {product_name!r}")
    spec = MRMS_HYDRO_CATALOG[product_name]
    sentinel = spec["sentinel"]
    other_sentinel = -3.0 if sentinel == -999.0 else -999.0

    arr = np.asarray(raw_arr, dtype=np.float64)
    sentinel_mask = arr == sentinel
    other_leak_count = int(np.count_nonzero(arr == other_sentinel))
    valid_mask = np.isfinite(arr) & (~sentinel_mask) & (arr >= 0.0)
    phys = np.where(valid_mask, arr, np.nan)
    vals = phys[valid_mask]

    summary = {
        "product": product_name,
        "physical_name": spec["physical_name"],
        "units": spec["units"],
        "sentinel_used": sentinel,
        "sentinel_count": int(np.count_nonzero(sentinel_mask)),
        "other_sentinel_leak_count": other_leak_count,
        "valid_count": int(vals.size),
        "positive_count": int(np.count_nonzero(vals > 0.0)),
    }
    if vals.size > 0:
        summary.update({
            "p50": round(float(np.percentile(vals, 50)), 4),
            "p95": round(float(np.percentile(vals, 95)), 4),
            "p99": round(float(np.percentile(vals, 99)), 4),
            "max": round(float(np.max(vals)), 4),
        })
    return {"phys": phys, "valid_mask": valid_mask, "summary": summary}


def compare_paired_mrms_qpe(ms_raw, ro_raw, ms_stamp: str, ro_stamp: str, wet_thresh_mm: float = 0.1) -> dict:
    """Pair timestamp-matched MultiSensor_Pass2 vs RadarOnly QPE on intersected coverage."""
    if ms_stamp != ro_stamp:
        raise ValueError(
            f"Timestamp mismatch between MultiSensor ({ms_stamp}) and RadarOnly ({ro_stamp}); align YYYYMMDD-HHMMSS first."
        )
    ms = mask_mrms_hydro_field(ms_raw, "MultiSensor_QPE_01H_Pass2")
    ro = mask_mrms_hydro_field(ro_raw, "RadarOnly_QPE_01H")

    ms_phys, ro_phys = ms["phys"], ro["phys"]
    if ms_phys.shape != ro_phys.shape:
        raise ValueError(f"Grid shape mismatch: {ms_phys.shape} vs {ro_phys.shape}")

    joint_valid = ms["valid_mask"] & ro["valid_mask"]
    wet_mask = joint_valid & ((ms_phys > wet_thresh_mm) | (ro_phys > wet_thresh_mm))
    diff_wet = ms_phys[wet_mask] - ro_phys[wet_mask]

    result = {
        "stamp": ms_stamp,
        "ms_no_cov_count": ms["summary"]["sentinel_count"],
        "ro_no_cov_count": ro["summary"]["sentinel_count"],
        "joint_valid_cells": int(np.count_nonzero(joint_valid)),
        "wet_cells": int(diff_wet.size),
        "ms_max_mm": round(float(np.nanmax(ms_phys)), 3) if ms["summary"]["valid_count"] else None,
        "ro_max_mm": round(float(np.nanmax(ro_phys)), 3) if ro["summary"]["valid_count"] else None,
    }
    if diff_wet.size > 0:
        result.update({
            "mean_diff_mm": round(float(np.mean(diff_wet)), 3),
            "min_diff_mm": round(float(np.min(diff_wet)), 3),
            "max_diff_mm": round(float(np.max(diff_wet)), 3),
        })
    return result


def decode_mrms_hydro_eccodes(gz_bytes: bytes, product_name: str) -> dict:
    """gunzip & decode MRMS GRIB2."""
    import gzip
    import tempfile
    import eccodes

    raw_grib = gzip.decompress(gz_bytes)
    with tempfile.NamedTemporaryFile(suffix=".grib2") as tmp:
        tmp.write(raw_grib)
        tmp.flush()
        with open(tmp.name, "rb") as fp:
            gid = eccodes.codes_grib_new_from_file(fp)
            if gid is None:
                raise ValueError("No GRIB2 message found after gunzip")
            try:
                ni = eccodes.codes_get(gid, "Ni")
                nj = eccodes.codes_get(gid, "Nj")
                short_name = eccodes.codes_get(gid, "shortName")
                units = eccodes.codes_get(gid, "units")
                bitmap_present = eccodes.codes_get(gid, "bitmapPresent")
                values = eccodes.codes_get_array(gid, "values").reshape((nj, ni))
            finally:
                eccodes.codes_release(gid)

    masked = mask_mrms_hydro_field(values, product_name)
    masked["summary"].update({
        "eccodes_shortName": short_name,
        "eccodes_units": units,
        "eccodes_bitmapPresent": bitmap_present,
        "shape": (nj, ni),
    })
    return masked
```

## 2. NCEP Stage IV `4 km` `(881, 1121)` filename parser & `bitmapPresent=1` masker

NCEP NOMADS `pcpanl/prod/` Stage IV CONUS hourly files (`st4_conus.YYYYMMDDHH.01h.grb2`) decode on a `(881, 1121)` polar-stereographic grid (`987,601` total cells) with `bitmapPresent=1` masking `~513,111` outside-CONUS/ocean cells while retaining valid `0.0 mm` precipitation cells.

```python
STAGE4_CONUS_SHAPE = (881, 1121)
STAGE4_NAME_RE = re.compile(r"st4_(?P<domain>[a-z]+)\.(?P<stamp>\d{10})\.(?P<accum>\d{2}h)\.grb2$")


def parse_stage4_filename(filename: str) -> dict:
    """Parse NCEP Stage IV filename into domain, valid end UTC, and accumulation window."""
    m = STAGE4_NAME_RE.search(filename)
    if not m:
        raise ValueError(f"Unrecognized Stage IV filename: {filename!r}")
    dt = datetime.strptime(m.group("stamp"), "%Y%m%d%H").replace(tzinfo=timezone.utc)
    return {
        "domain": m.group("domain"),
        "accum_window": m.group("accum"),
        "valid_end_utc": dt.isoformat().replace("+00:00", "Z"),
    }


def mask_stage4_qpe(
    raw_mm,
    bitmap=None,
    expected_shape: tuple[int, int] = STAGE4_CONUS_SHAPE,
    missing_value: float = 9999.0,
    enforce_shape: bool = True,
) -> dict:
    """Apply Stage IV GRIB2 bitmapPresent=1 mask on (881, 1121) grid while keeping 0.0 mm valid."""
    arr = np.asarray(raw_mm, dtype=np.float64)
    if enforce_shape and arr.shape != expected_shape:
        raise ValueError(f"Expected Stage IV CONUS shape {expected_shape}, got {arr.shape}")

    valid = np.isfinite(arr) & (arr != missing_value) & (arr >= 0.0)
    if bitmap is not None:
        bmap = np.asarray(bitmap)
        if bmap.shape != arr.shape:
            raise ValueError(f"Bitmap shape {bmap.shape} != array shape {arr.shape}")
        valid &= bmap.astype(bool)

    qpe_mm = np.where(valid, arr, np.nan)
    vals = qpe_mm[valid]
    return {
        "qpe_mm": qpe_mm,
        "valid_mask": valid,
        "total_cells": int(arr.size),
        "unmasked_valid_cells": int(vals.size),
        "masked_cells": int(arr.size - vals.size),
        "min_mm": round(float(np.min(vals)), 4) if vals.size else None,
        "max_mm": round(float(np.max(vals)), 4) if vals.size else None,
    }
```

## 3. WPC `5km_qpf` GRIB1 `-0.01 mm` zero-jitter guard & WPC MapServer layer guard

WPC `5km_qpf` GRIB1 grids (`(689, 1073)` Lambert Conformal, `kg m⁻²` = `mm`) shift zero-rain cells to **`-0.01 mm`** due to GRIB1 decimal packing (`p50 = -0.01`). Clamp tiny negative packing jitter in `[jitter_floor, 0.0)` up to `0.0` while preserving outside-domain `bitmapPresent=1` `NaN`s and flagging corrupt values below `jitter_floor`. On the WPC QPF MapServer (`wpc_qpf/MapServer`), block `Layer 0` (`QPF_24_48 hours` group layer returning `0` features) and convert polygon contours from **`Inches`** to `mm`.

```python
import json
from urllib.parse import urlencode

WPC_5KM_SHAPE = (689, 1073)
WPC_MAPSERVER_BASE = "https://mapservices.weather.noaa.gov/vector/rest/services/precip/wpc_qpf/MapServer"
INCHES_TO_MM = 25.4


def clamp_wpc_5km_qpf(
    raw_mm,
    bitmap=None,
    expected_shape: tuple[int, int] = WPC_5KM_SHAPE,
    jitter_floor: float = -0.02,
    enforce_shape: bool = True,
) -> dict:
    """Clamp WPC 5km_qpf GRIB1 -0.01 mm decimal-packing jitter without erasing domain masks."""
    arr = np.asarray(raw_mm, dtype=np.float64)
    if enforce_shape and arr.shape != expected_shape:
        raise ValueError(f"Expected WPC 5km_qpf shape {expected_shape}, got {arr.shape}")

    domain_mask = np.isfinite(arr)
    if bitmap is not None:
        bmap = np.asarray(bitmap)
        if bmap.shape != arr.shape:
            raise ValueError(f"Bitmap shape {bmap.shape} != array shape {arr.shape}")
        domain_mask &= bmap.astype(bool)

    corrupt_mask = domain_mask & (arr < jitter_floor)
    if np.any(corrupt_mask):
        raise ValueError(
            f"Found {int(np.count_nonzero(corrupt_mask))} WPC cells below jitter_floor={jitter_floor} mm "
            f"(min={float(np.min(arr[corrupt_mask])):.4f} mm)."
        )

    jitter_mask = domain_mask & (arr >= jitter_floor) & (arr < 0.0)
    raw_vals = arr[domain_mask]
    clamped = np.where(domain_mask, np.maximum(arr, 0.0), np.nan)
    clamped_vals = clamped[domain_mask]

    return {
        "qpf_mm": clamped,
        "domain_mask": domain_mask,
        "valid_cells": int(clamped_vals.size),
        "masked_cells": int(arr.size - clamped_vals.size),
        "jitter_cells_clamped": int(np.count_nonzero(jitter_mask)),
        "raw_min_mm": round(float(np.min(raw_vals)), 4) if raw_vals.size else None,
        "clamped_min_mm": round(float(np.min(clamped_vals)), 4) if clamped_vals.size else None,
        "p50_mm": round(float(np.percentile(clamped_vals, 50)), 4) if clamped_vals.size else None,
        "p95_mm": round(float(np.percentile(clamped_vals, 95)), 4) if clamped_vals.size else None,
        "max_mm": round(float(np.max(clamped_vals)), 3) if clamped_vals.size else None,
        "max_in": round(float(np.max(clamped_vals) / INCHES_TO_MM), 3) if clamped_vals.size else None,
    }


def build_wpc_qpf_mapserver_url(layer_id: int = 1, where: str = "1=1", limit: int = 1000) -> str:
    """Build WPC QPF MapServer query URL, blocking group Layer 0 (which returns 0 features)."""
    if int(layer_id) == 0:
        raise ValueError(
            "WPC MapServer Layer 0 ('QPF_24_48 hours') is a group layer returning 0 features; query Layer 1..5."
        )
    params = {"where": where, "outFields": "*", "resultRecordCount": int(limit), "f": "geojson"}
    return f"{WPC_MAPSERVER_BASE}/{int(layer_id)}/query?{urlencode(params)}"


def parse_wpc_qpf_mapserver_geojson(geojson_text: str) -> dict:
    """Parse WPC QPF MapServer polygon features (native Inches) and add mm equivalents."""
    fc = json.loads(geojson_text)
    records = []
    for feat in fc.get("features", []):
        props = feat.get("properties") or {}
        qpf_in = props.get("qpf") if "qpf" in props else props.get("QPF")
        units = props.get("units") or "Inches"
        qpf_val = float(qpf_in) if qpf_in is not None else None
        records.append({
            "qpf_in": qpf_val,
            "qpf_mm": round(qpf_val * INCHES_TO_MM, 2) if qpf_val is not None else None,
            "units": units,
            "valid_time": props.get("valid_time") or props.get("VALID_TIME"),
        })
    return {"polygon_count": len(records), "records": records}
```

## 4. Executed synthetic verification demo

```python
def run_flash_flood_self_checks() -> dict:
    # 1. MRMS filename parsing + FLASH (-999.0) vs QPE (-3.0) sentinel isolation
    meta_flash = parse_mrms_hydro_filename(
        "CONUS/FLASH_CREST_MAXUNITSTREAMFLOW_00.00/20261208/MRMS_FLASH_CREST_MAXUNITSTREAMFLOW_00.00_20261208-153000.grib2.gz"
    )
    assert meta_flash["expected_sentinel"] == -999.0 and meta_flash["valid_utc"] == "2026-12-08T15:30:00Z"

    flash_grid = np.array([[-999.0, -999.0, 0.0], [0.25, 0.5, 24.3]])
    flash_out = mask_mrms_hydro_field(flash_grid, "FLASH_CREST_MAXUNITSTREAMFLOW")
    assert flash_out["summary"]["sentinel_count"] == 2
    assert flash_out["summary"]["other_sentinel_leak_count"] == 0
    assert flash_out["summary"]["valid_count"] == 4 and flash_out["summary"]["max"] == 24.3

    # 2. Paired MultiSensor_Pass2 vs RadarOnly timestamp guard & intersected wet-cell bias
    ms_grid = np.array([[-3.0, 0.0, 12.0], [20.5, 43.6, 5.0]])
    ro_grid = np.array([[-3.0, -3.0, 10.5], [19.0, 38.6, -3.0]])
    try:
        compare_paired_mrms_qpe(ms_grid, ro_grid, "20261208-030000", "20261208-040000")
        raise AssertionError("Mismatched MRMS timestamps should raise ValueError")
    except ValueError as exc:
        assert "Timestamp mismatch" in str(exc)

    paired = compare_paired_mrms_qpe(ms_grid, ro_grid, "20261208-030000", "20261208-030000")
    assert paired["ms_no_cov_count"] == 1 and paired["ro_no_cov_count"] == 3
    assert paired["joint_valid_cells"] == 3 and paired["wet_cells"] == 3
    assert paired["mean_diff_mm"] == 2.667  # (1.5 + 1.5 + 5.0) / 3

    # 3. NCEP Stage IV (881, 1121) full-grid bitmap validation (keeps valid 0.0 mm)
    st4_meta = parse_stage4_filename("st4_conus.2026120814.01h.grb2")
    assert st4_meta["accum_window"] == "01h" and st4_meta["valid_end_utc"] == "2026-12-08T14:00:00Z"
    st4_raw = np.zeros(STAGE4_CONUS_SHAPE, dtype=np.float64)
    st4_bmap = np.ones(STAGE4_CONUS_SHAPE, dtype=np.uint8)
    st4_bmap[:500, :] = 0
    st4_raw[:500, :] = 9999.0
    st4_raw[600, 700] = 7.375
    st4_out = mask_stage4_qpe(st4_raw, bitmap=st4_bmap, enforce_shape=True)
    assert st4_out["unmasked_valid_cells"] == 381 * 1121
    assert st4_out["min_mm"] == 0.0 and st4_out["max_mm"] == 7.375

    # 4. WPC 5km_qpf (689, 1073) -0.01 mm dry jitter clamp preserving NaN mask
    wpc_raw = np.full(WPC_5KM_SHAPE, -0.01, dtype=np.float64)
    wpc_bmap = np.ones(WPC_5KM_SHAPE, dtype=np.uint8)
    wpc_bmap[:7, :1060] = 0  # 7,420 outside-domain masked cells
    wpc_raw[0, 0] = -999.0  # outside bitmap, must NOT trip corrupt check
    wpc_raw[300, 500] = 59.865
    wpc_out = clamp_wpc_5km_qpf(wpc_raw, bitmap=wpc_bmap, enforce_shape=True)
    assert wpc_out["raw_min_mm"] == -0.01 and wpc_out["clamped_min_mm"] == 0.0
    assert wpc_out["p50_mm"] == 0.0 and wpc_out["max_mm"] == 59.865
    assert np.isnan(wpc_out["qpf_mm"][0, 0])

    # 5. WPC MapServer Layer 0 block & Layer 1 Inches -> mm conversion
    try:
        build_wpc_qpf_mapserver_url(layer_id=0)
        raise AssertionError("Layer 0 group layer should be rejected")
    except ValueError as exc:
        assert "group layer" in str(exc)
    assert "/1/query" in build_wpc_qpf_mapserver_url(layer_id=1)

    wpc_poly = parse_wpc_qpf_mapserver_geojson(json.dumps({
        "type": "FeatureCollection",
        "features": [{"type": "Feature", "properties": {"qpf": 1.0, "units": "Inches"}}],
    }))
    assert wpc_poly["records"][0]["qpf_mm"] == 25.4

    return {
        "flash_max_streamflow": flash_out["summary"]["max"],
        "paired_wet_mean_diff_mm": paired["mean_diff_mm"],
        "stage4_valid_cells": st4_out["unmasked_valid_cells"],
        "wpc_clamped_min_mm": wpc_out["clamped_min_mm"],
        "wpc_poly_mm": wpc_poly["records"][0]["qpf_mm"],
    }


if __name__ == "__main__":
    print(run_flash_flood_self_checks())
```

Verified local execution output (`Python 3.14.0` / `numpy 2.4.2`, synthetic fixtures): `{'flash_max_streamflow': 24.3, 'paired_wet_mean_diff_mm': 2.667, 'stage4_valid_cells': 427101, 'wpc_clamped_min_mm': 0.0, 'wpc_poly_mm': 25.4}`, confirming `-999.0` vs `-3.0` sentinel separation, paired timestamp/wet-cell intersection, Stage IV `(881, 1121)` bitmap masking, WPC `(689, 1073)` `-0.01 mm` clamping preserving domain masks, and MapServer `Layer 0` blocking (`Inches -> mm`).

## Verification status of this file

| Item | Label | Check |
| --- | --- | --- |
| MRMS `FLASH` `-999.0` vs `QPE` `-3.0` masker & paired wet-cell diff | Documented (synthetic fixture verified) | Local Python 3.14 / `numpy 2.4.2`, December 10, 2026 |
| Stage IV `(881, 1121)` bitmap & WPC `5km_qpf` `(689, 1073)` `-0.01 mm` clamp | Documented (synthetic fixture verified) | Local Python 3.14 / `numpy 2.4.2`, December 10, 2026 |
| WPC MapServer `Layer 0` guard & `Inches -> mm` parser | Documented (synthetic fixture verified) | Local Python 3.14, December 10, 2026 |
| `decode_mrms_hydro_eccodes` live GRIB2 decoder | Documented, Replay pending | `ast.parse` syntax-checked locally (`eccodes` not installed locally; live Dec 8 decodes in [flash-flood-qpf-sources](flash-flood-qpf-sources.md)) |
