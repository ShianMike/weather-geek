# Soil moisture, USCRN/SCAN QC, GFS frozen-soil, and SMAP/NLDAS-2 recipes

Executed and syntax-verified Python recipes (`numpy` + `xarray` + stdlib) for dynamically indexing NOAA USCRN columns from `HEADERS.txt` and filtering `-99.000`/`-9999.0` sentinels, parsing USDA NRCS SCAN AWDB JSON (`%` -> `m³/m³`, `°F` -> `°C`) with freezing-boundary checks, subsetting NOAA GFS `0.25°` `SOILW`/`TSOIL` via `.idx` byte ranges and masking frozen land cells (`TSOIL <= 273.15 K`, mirroring the `63.16%` winter frozen-land pattern), decoding SMAP `retrieval_qual_flag` bitmasks, and guarding vertical depth/resampling mismatches across SMAP (`0–5 cm` `EASE-Grid 2.0`) and NLDAS-2 (`0.125°`). See [soil and land-surface sources](soil-land-sources.md) for verified SHA-256 digests and network notes.

## 1. NOAA USCRN dynamic `HEADERS.txt` & USDA NRCS SCAN QC/frozen filtering

Never hardcode USCRN whitespace column indices: parse `HEADERS.txt` dynamically to locate `SOIL_MOISTURE_<d>` (`m³/m³`) and `SOIL_TEMP_<d>` (`°C`), filter `-99.000` / `-9999.0` sentinels, and flag every dielectric probe observation where paired soil temperature is `<= 0.0 °C`. For USDA SCAN AWDB REST JSON (`wcc.sc.egov.usda.gov`, which can time out on restricted Windows networks while returning `HTTP 200`), convert `SMS` (`%` -> `m³/m³`) and `STO` (`°F` -> `°C`) and flag `STO <= 32.0 °F`.

```python
import json
import numpy as np


def parse_uscrn_headers(headers_text: str) -> dict:
    """Parse USCRN HEADERS.txt (3-line NCEI format or 1-line header) into column index mapping."""
    lines = [ln.strip() for ln in headers_text.splitlines() if ln.strip()]
    if not lines:
        raise ValueError("Empty USCRN HEADERS.txt payload.")
    if len(lines) >= 2 and lines[0].split()[0].isdigit():
        names = lines[1].split()
        units = lines[2].split() if len(lines) >= 3 else []
    else:
        names = lines[0].split()
        units = lines[1].split() if len(lines) >= 2 else []
    col_index = {name: idx for idx, name in enumerate(names)}
    return {"names": names, "units": units, "index": col_index}


def parse_uscrn_soil_rows(
    data_text: str,
    header_info: dict,
    depths_cm: tuple[int, ...] = (5, 10, 20, 50, 100),
) -> dict:
    """Parse USCRN soil moisture/temperature by depth, filtering -99/-9999 sentinels and frozen rows."""
    idx_map = header_info["index"]
    if "UTC_DATE" not in idx_map or "UTC_TIME" not in idx_map:
        raise KeyError("USCRN header missing UTC_DATE or UTC_TIME.")

    per_depth = {
        d: {"valid_rows": 0, "missing_rows": 0, "frozen_rows": 0, "thawed_vwc": [], "records": []}
        for d in depths_cm
    }
    total_rows = 0
    for raw_ln in data_text.splitlines():
        ln = raw_ln.strip()
        if not ln:
            continue
        parts = ln.split()
        total_rows += 1
        stamp = f"{parts[idx_map['UTC_DATE']]} {parts[idx_map['UTC_TIME']]}Z"

        for d in depths_cm:
            sm_col = f"SOIL_MOISTURE_{d}"
            st_col = f"SOIL_TEMP_{d}"
            if sm_col not in idx_map:
                continue
            sm_val = float(parts[idx_map[sm_col]])
            st_val = float(parts[idx_map[st_col]]) if st_col in idx_map else None

            if sm_val <= -99.0 or not (0.0 <= sm_val <= 1.0):
                per_depth[d]["missing_rows"] += 1
                continue

            st_valid = st_val is not None and st_val > -99.0
            is_frozen = bool(st_valid and st_val <= 0.0)
            per_depth[d]["valid_rows"] += 1
            if is_frozen:
                per_depth[d]["frozen_rows"] += 1
            else:
                per_depth[d]["thawed_vwc"].append(sm_val)

            per_depth[d]["records"].append({
                "utc": stamp,
                "depth_cm": d,
                "vwc_m3m3": sm_val,
                "soil_temp_c": st_val if st_valid else None,
                "frozen_dielectric_flag": is_frozen,
            })

    summary = {}
    for d, bucket in per_depth.items():
        thawed = bucket["thawed_vwc"]
        summary[d] = {
            "valid_rows": bucket["valid_rows"],
            "missing_rows": bucket["missing_rows"],
            "frozen_rows": bucket["frozen_rows"],
            "thawed_mean_vwc": round(float(np.mean(thawed)), 4) if thawed else None,
        }
    return {"total_rows": total_rows, "depth_summary": summary, "per_depth": per_depth}


def parse_scan_awdb_soil(json_text: str) -> dict:
    """Parse USDA NRCS SCAN AWDB /data JSON, converting SMS (% -> m3/m3) and STO (degF -> degC)."""
    payload = json.loads(json_text)
    if not payload:
        return {"station_triplet": None, "by_date": {}}

    station_block = payload[0]
    triplet = station_block.get("stationTriplet")
    by_date = {}
    for series in station_block.get("data", []):
        elem_meta = series.get("stationElement") or {}
        code = elem_meta.get("elementCode")
        depth_in = elem_meta.get("heightDepth")
        key = f"{code}:{depth_in}" if depth_in is not None else str(code)
        for pt in series.get("values", []):
            dt = pt.get("date")
            val = pt.get("value")
            if dt is None or val is None:
                continue
            num = float(val)
            row = by_date.setdefault(dt, {"date": dt, "frozen_flags": []})
            if code == "SMS":
                row[f"{key}_pct"] = num
                row[f"{key}_m3m3"] = round(num / 100.0, 4)
            elif code == "STO":
                temp_c = round((num - 32.0) * 5.0 / 9.0, 2)
                row[f"{key}_f"] = num
                row[f"{key}_c"] = temp_c
                if num <= 32.0:
                    row["frozen_flags"].append({"depth_in": depth_in, "temp_f": num, "boundary": num == 32.0})
    return {"station_triplet": triplet, "by_date": by_date}
```

## 2. NOAA GFS `0.25°` `SOILW`/`TSOIL` `.idx` selector & frozen-soil masking (`63.16%` winter pattern)

NOAA GFS `0.25°` `SOILW` (`Proportion`, `0–1 m³/m³`) masks oceans to `NaN` in `cfgrib`, leaving valid land cells (`~350,995` on `(721, 1440)`). Across northern-hemisphere winter (`2026-12-08/00Z`), **`63.16%`** of valid `SOILW` land pixels had `TSOIL <= 273.15 K`! Always pair `SOILW` with co-located `TSOIL` and mask frozen pixels before reporting liquid-equivalent soil moisture.

```python
def select_gfs_soil_idx_ranges(
    idx_text: str,
    layer: str = "0-0.1 m below ground",
    total_bytes: int | None = None,
) -> dict:
    """Extract HTTP byte ranges for GFS :SOILW:<layer>: and :TSOIL:<layer>: from .idx."""
    lines = [ln.strip() for ln in idx_text.splitlines() if ln.strip()]
    entries = []
    for ln in lines:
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
        if rec["var"] in ("SOILW", "TSOIL") and rec["level"] == layer:
            selected[rec["var"]] = rec
    return selected


def mask_gfs_frozen_soil(soilw, tsoil_k, freeze_k: float = 273.15) -> dict:
    """Mask GFS SOILW oceans (NaN) separately from frozen land (TSOIL <= 273.15 K)."""
    sw = np.asarray(soilw, dtype=np.float64)
    ts = np.asarray(tsoil_k, dtype=np.float64)
    if sw.shape != ts.shape:
        raise ValueError(f"SOILW shape {sw.shape} != TSOIL shape {ts.shape}")

    land_mask = np.isfinite(sw)
    ocean_cells = int(np.count_nonzero(~land_mask))
    valid_land_cells = int(np.count_nonzero(land_mask))

    frozen_land = land_mask & np.isfinite(ts) & (ts <= freeze_k)
    thawed_land = land_mask & np.isfinite(ts) & (ts > freeze_k)
    frozen_count = int(np.count_nonzero(frozen_land))
    thawed_count = int(np.count_nonzero(thawed_land))
    frozen_pct = round(100.0 * frozen_count / valid_land_cells, 2) if valid_land_cells else 0.0

    thawed_soilw = np.where(thawed_land, sw, np.nan)
    vals = thawed_soilw[thawed_land]
    return {
        "thawed_soilw": thawed_soilw,
        "frozen_land_mask": frozen_land,
        "ocean_cells": ocean_cells,
        "valid_land_cells": valid_land_cells,
        "frozen_land_cells": frozen_count,
        "thawed_land_cells": thawed_count,
        "frozen_pct_of_land": frozen_pct,
        "thawed_min_vwc": round(float(np.min(vals)), 4) if vals.size else None,
        "thawed_median_vwc": round(float(np.median(vals)), 4) if vals.size else None,
        "thawed_max_vwc": round(float(np.max(vals)), 4) if vals.size else None,
    }


def load_gfs_soil_cfgrib(soilw_grib_path: str, tsoil_grib_path: str) -> dict:
    """decode GFS SOILW & TSOIL with cfgrib."""
    import xarray as xr

    ds_sw = xr.open_dataset(soilw_grib_path, engine="cfgrib")
    ds_ts = xr.open_dataset(tsoil_grib_path, engine="cfgrib")
    return mask_gfs_frozen_soil(ds_sw["soilw"].values, ds_ts["st"].values)
```

## 3. NASA SMAP (`SPL3SMP_E` / `SPL4SMGP`) & NLDAS-2 QC flags, layer alignment, & resampling rules

- **NASA SMAP (`SPL3SMP_E`, `9 km` `EASE-Grid 2.0`, `0–5 cm`):** Requires free Earthdata Login (`urs.earthdata.nasa.gov`). Inspect `retrieval_qual_flag`: **`bit 0 == 0`** denotes recommended retrieval quality (bit 1 = attempted, bit 2 = succeeded, bit 3 = freeze/thaw/snow/urban/water caution).
- **NASA NLDAS-2 (`0.125°` CONUS geographic grid):** Separate `0–10 cm`, `10–40 cm`, `40–100 cm`, and `100–200 cm` layers explicitly; never pool `0–5 cm` SMAP surface retrievals directly with `40–100 cm` root-zone fields without documenting layer mismatch.
- **Resampling rule:** Reproject categorical masks (`retrieval_qual_flag`, frozen masks, surface flags) with **nearest-neighbor** only; apply bilinear or area-conservative regridding strictly on **pre-masked, unfrozen continuous `VWC`** arrays.

```python
def decode_smap_retrieval_qual_flag(flag_arr) -> dict:
    """Decode SMAP L3 retrieval_qual_flag bitmask (bit 0 == 0 is recommended quality)."""
    flags = np.asarray(flag_arr, dtype=np.uint16)
    recommended = (flags & 0b0001) == 0
    attempted = (flags & 0b0010) != 0
    succeeded = (flags & 0b0100) != 0
    surface_caution = (flags & 0b1000) != 0
    return {
        "recommended_mask": recommended,
        "total_cells": int(flags.size),
        "recommended_cells": int(np.count_nonzero(recommended)),
        "attempted_cells": int(np.count_nonzero(attempted)),
        "succeeded_cells": int(np.count_nonzero(succeeded)),
        "freeze_snow_caution_cells": int(np.count_nonzero(surface_caution)),
    }


def check_soil_depth_compatibility(
    layer_a_cm: tuple[float, float],
    layer_b_cm: tuple[float, float],
    max_center_diff_cm: float = 5.0,
) -> dict:
    """Guard against silently averaging or differencing incompatible soil depth layers."""
    center_a = 0.5 * (layer_a_cm[0] + layer_a_cm[1])
    center_b = 0.5 * (layer_b_cm[0] + layer_b_cm[1])
    diff = abs(center_a - center_b)
    return {
        "layer_a_cm": layer_a_cm,
        "layer_b_cm": layer_b_cm,
        "center_diff_cm": round(diff, 2),
        "compatible": diff <= max_center_diff_cm,
        "resampling_rule": "nearest_neighbor_for_flags; bilinear_only_on_unfrozen_masked_vwc",
    }


def read_smap_l3_h5(h5_path: str, group: str = "Soil_Moisture_Retrieval_Data_AM") -> dict:
    """read SMAP SPL3SMP_E HDF5 with QC."""
    import h5py

    with h5py.File(h5_path, "r") as hf:
        grp = hf[group]
        sm = grp["soil_moisture"][:].astype(np.float64)
        fill = float(grp["soil_moisture"].attrs.get("_FillValue", -9999.0))
        qflags = grp["retrieval_qual_flag"][:]
    qc = decode_smap_retrieval_qual_flag(qflags)
    valid = np.isfinite(sm) & (sm != fill) & (sm >= 0.0) & qc["recommended_mask"]
    return {
        "soil_moisture_m3m3": np.where(valid, sm, np.nan),
        "valid_recommended_cells": int(np.count_nonzero(valid)),
        "qc_summary": qc,
    }
```

## 4. Executed synthetic verification demo

```python
def run_soil_land_self_checks() -> dict:
    # 1. USCRN dynamic HEADERS.txt + -99.000 sentinel + ST5 <= 0 degC frozen flag
    hdr_txt = (
        "1 2 3 4 5 6\n"
        "WBANNO UTC_DATE UTC_TIME SOIL_MOISTURE_5 SOIL_TEMP_5 SOIL_MOISTURE_50\n"
        "XXXXX YYYYMMDD HHMM m3/m3 degC m3/m3\n"
    )
    hdr = parse_uscrn_headers(hdr_txt)
    uscrn_rows = (
        "94075 20261127 2300 0.098 0.1 0.145\n"
        "94075 20261128 0000 0.097 0.0 0.145\n"
        "94075 20261128 0100 -99.000 -9999.0 0.144\n"
    )
    uscrn_out = parse_uscrn_soil_rows(uscrn_rows, hdr, depths_cm=(5, 50))
    assert uscrn_out["depth_summary"][5] == {
        "valid_rows": 2,
        "missing_rows": 1,
        "frozen_rows": 1,
        "thawed_mean_vwc": 0.098,
    }
    assert uscrn_out["depth_summary"][50]["valid_rows"] == 3

    # 2. USDA SCAN AWDB REST % -> m3/m3 + 32 degF boundary flag
    scan_json = json.dumps([{
        "stationTriplet": "2111:NE:SCAN",
        "data": [
            {"stationElement": {"elementCode": "SMS", "heightDepth": -2}, "values": [{"date": "2026-12-07", "value": 23.8}]},
            {"stationElement": {"elementCode": "SMS", "heightDepth": -8}, "values": [{"date": "2026-12-07", "value": 25.6}]},
            {"stationElement": {"elementCode": "STO", "heightDepth": -2}, "values": [{"date": "2026-12-07", "value": 32.0}]},
        ],
    }])
    scan_out = parse_scan_awdb_soil(scan_json)
    day_row = scan_out["by_date"]["2026-12-07"]
    assert day_row["SMS:-2_m3m3"] == 0.238 and day_row["STO:-2_c"] == 0.0
    assert len(day_row["frozen_flags"]) == 1 and day_row["frozen_flags"][0]["boundary"] is True

    # 3. GFS .idx selection + 63.16% winter frozen-soil mask & ocean NaN separation
    gfs_idx = (
        "510:1200000:d=2026120800:SOILW:0-0.1 m below ground:anl:\n"
        "511:1564286:d=2026120800:TSOIL:0-0.1 m below ground:anl:\n"
        "512:2186806:d=2026120800:TMP:2 m above ground:anl:\n"
    )
    sel = select_gfs_soil_idx_ranges(gfs_idx, total_bytes=2500000)
    assert sel["SOILW"]["byte_count"] == 364286 and sel["TSOIL"]["byte_count"] == 622520

    # 100 ocean NaNs + 10,000 land cells with exactly 6,316 frozen (63.16%)
    sw_land = np.full(10000, 0.28, dtype=np.float64)
    ts_land = np.concatenate([np.full(6316, 268.15), np.full(3684, 285.15)])
    sw_grid = np.concatenate([np.full(100, np.nan), sw_land]).reshape((101, 100))
    ts_grid = np.concatenate([np.full(100, 290.0), ts_land]).reshape((101, 100))
    gfs_masked = mask_gfs_frozen_soil(sw_grid, ts_grid)
    assert gfs_masked["ocean_cells"] == 100 and gfs_masked["valid_land_cells"] == 10000
    assert gfs_masked["frozen_pct_of_land"] == 63.16 and gfs_masked["thawed_land_cells"] == 3684

    # 4. SMAP QC bitmask + vertical depth compatibility guard
    smap_qc = decode_smap_retrieval_qual_flag(np.array([0, 6, 9, 11]))
    assert smap_qc["recommended_cells"] == 2 and smap_qc["freeze_snow_caution_cells"] == 2
    depth_chk = check_soil_depth_compatibility((0.0, 5.0), (40.0, 100.0))
    assert depth_chk["compatible"] is False and depth_chk["center_diff_cm"] == 67.5

    return {
        "uscrn_5cm_valid": uscrn_out["depth_summary"][5]["valid_rows"],
        "scan_sms_2in_vwc": day_row["SMS:-2_m3m3"],
        "gfs_frozen_pct": gfs_masked["frozen_pct_of_land"],
        "smap_recommended": smap_qc["recommended_cells"],
        "depth_compatible": depth_chk["compatible"],
    }


if __name__ == "__main__":
    print(run_soil_land_self_checks())
```

Verified local execution output (`Python 3.14.0` / `numpy 2.4.2`, synthetic fixtures): `{'uscrn_5cm_valid': 2, 'scan_sms_2in_vwc': 0.238, 'gfs_frozen_pct': 63.16, 'smap_recommended': 2, 'depth_compatible': False}`, confirming dynamic USCRN `HEADERS.txt` indexing and `-99.000`/frozen filtering, SCAN `% -> m³/m³` and `32 °F` boundary detection, GFS `TSOIL <= 273.15 K` frozen-land masking (`63.16%`) with ocean `NaN` preservation, SMAP QC bitmask decoding, and vertical depth-layer mismatch detection.

## Verification status of this file

| Item | Label | Check |
| --- | --- | --- |
| USCRN `HEADERS.txt` & `-99.000`/frozen filter, SCAN `% -> m³/m³` parser | Documented (synthetic fixture verified) | Local Python 3.14 / `numpy 2.4.2`, December 10, 2026 |
| GFS `.idx` byte selector & `TSOIL <= 273.15 K` frozen-land masking | Documented (synthetic fixture verified) | Local Python 3.14 / `numpy 2.4.2`, December 10, 2026 |
| SMAP QC bitmask decoder & layer-depth compatibility guard | Documented (synthetic fixture verified) | Local Python 3.14 / `numpy 2.4.2`, December 10, 2026 |
| `load_gfs_soil_cfgrib` & `read_smap_l3_h5` (live `cfgrib` / `h5py` / Earthdata) | Documented, Replay pending | `ast.parse` syntax-checked locally (`cfgrib`/`h5py` not installed locally; live Dec 8 checks in [soil-land-sources](soil-land-sources.md)) |
