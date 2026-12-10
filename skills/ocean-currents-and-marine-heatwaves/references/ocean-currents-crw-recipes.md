# Ocean currents, NOAA RTOFS tripolar, CRW DHW, and PSMSL/UHSLC sea-level recipes

Executed and syntax-verified Python recipes (`netCDF4` + `numpy` + stdlib) for indexing NOAA RTOFS `1/12°` curvilinear tripolar `(Y, X)` `Latitude`/`Longitude` grids cleanly across `> 360°` seams while masking land `_FillValue` and computing scalar speed (`m/s` & `kt`) and oceanographic toward-bearing, classifying NOAA Coral Reef Watch v3.1 `5 km` `degree_heating_week` (`DHW >= 4` & `DHW >= 8`) grids and Virtual Station `.txt` logs, subtracting PSMSL RLR's **`7000 mm`** arbitrary baseline offset (`-99999` & `flags != '000'` filtering + `mm/yr` relative trend), and masking UHSLC Fast Delivery `-32767` hourly tide levels. See [ocean currents, CRW, and sea-level sources](ocean-currents-crw-sources.md) for verified SHA-256 digests and endpoints.

## 1. NOAA RTOFS `1/12°` tripolar `(Y, X)` curvilinear indexing & `u, v` -> speed/bearing

NOAA RTOFS (`3298 × 4500`) uses a tripolar curvilinear `(Y, X)` grid whose 2D `Longitude[Y, X]` values can exceed `360°` in high-latitude seams. Never slice `(Y, X)` as 1D regular lat/lon axes: wrap longitude differences modulo `360°` into `[-180, 180)`, restrict nearest-point searches to valid ocean cells (`valid_mask`), and compute scalar current magnitude `hypot(u_velocity, v_velocity)` (`1 m/s = 1.9438445 kt`) plus oceanographic **toward** bearing (`atan2(u, v)`).

```python
import os
import tempfile
import numpy as np
import netCDF4

MS_TO_KT = 1.9438445


def find_rtofs_tripolar_yx(
    lat_2d,
    lon_2d,
    target_lat: float,
    target_lon: float,
    valid_mask=None,
) -> dict:
    """Locate nearest ocean (y, x) index on RTOFS 2D curvilinear tripolar grid (handles lon > 360)."""
    lats = np.asarray(lat_2d, dtype=np.float64)
    lons = np.asarray(lon_2d, dtype=np.float64)
    if lats.shape != lons.shape or lats.ndim != 2:
        raise ValueError(f"Expected matching 2D Latitude/Longitude grids, got {lats.shape} and {lons.shape}.")

    p1 = np.radians(float(target_lat))
    p2 = np.radians(lats)
    dp = p2 - p1
    dl = np.radians(((lons - float(target_lon) + 180.0) % 360.0) - 180.0)
    a = np.sin(dp / 2.0) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2.0) ** 2
    dist_km = 2.0 * 6371.0 * np.arcsin(np.sqrt(np.clip(a, 0.0, 1.0)))

    eligible = np.isfinite(lats) & np.isfinite(lons)
    if valid_mask is not None:
        eligible &= np.asarray(valid_mask, dtype=bool)
    if not np.any(eligible):
        raise ValueError("No eligible ocean cells available in RTOFS search domain.")

    masked_dist = np.where(eligible, dist_km, np.inf)
    y_idx, x_idx = np.unravel_index(int(np.argmin(masked_dist)), lats.shape)
    lon_wrapped = ((float(lons[y_idx, x_idx]) + 180.0) % 360.0) - 180.0
    return {
        "y": int(y_idx),
        "x": int(x_idx),
        "grid_lat": round(float(lats[y_idx, x_idx]), 4),
        "grid_lon_wrapped": round(lon_wrapped, 4),
        "distance_km": round(float(masked_dist[y_idx, x_idx]), 2),
    }


def extract_rtofs_currents(
    nc_path: str,
    target_lat: float | None = None,
    target_lon: float | None = None,
    time_idx: int = 0,
    layer_idx: int = 0,
) -> dict:
    """Decode RTOFS 2ds_prog u_velocity/v_velocity on 2D tripolar (Y, X) grid."""
    with netCDF4.Dataset(nc_path, "r") as ds:
        lats = np.ma.filled(ds.variables["Latitude"][:], np.nan).astype(np.float64)
        lons = np.ma.filled(ds.variables["Longitude"][:], np.nan).astype(np.float64)
        u_var = ds.variables["u_velocity"]
        v_var = ds.variables["v_velocity"]

        def _slice_2d(var):
            if var.ndim == 4:
                return np.ma.filled(var[time_idx, layer_idx, :, :], np.nan).astype(np.float64)
            if var.ndim == 3:
                return np.ma.filled(var[time_idx, :, :], np.nan).astype(np.float64)
            return np.ma.filled(var[:, :], np.nan).astype(np.float64)

        u = _slice_2d(u_var)
        v = _slice_2d(v_var)

    valid_ocean = np.isfinite(u) & np.isfinite(v) & (np.abs(u) < 50.0) & (np.abs(v) < 50.0)
    speed_ms = np.where(valid_ocean, np.hypot(u, v), np.nan)
    speed_kt = speed_ms * MS_TO_KT
    toward_deg = np.where(valid_ocean, np.degrees(np.arctan2(u, v)) % 360.0, np.nan)

    vals = speed_ms[valid_ocean]
    result = {
        "grid_shape": lats.shape,
        "valid_ocean_cells": int(vals.size),
        "max_speed_ms": round(float(np.max(vals)), 3) if vals.size else None,
        "max_speed_kt": round(float(np.max(vals) * MS_TO_KT), 2) if vals.size else None,
        "speed_ms": speed_ms,
        "speed_kt": speed_kt,
        "toward_bearing_deg": toward_deg,
    }

    if target_lat is not None and target_lon is not None:
        hit = find_rtofs_tripolar_yx(lats, lons, target_lat, target_lon, valid_mask=valid_ocean)
        yy, xx = hit["y"], hit["x"]
        hit.update({
            "u_ms": round(float(u[yy, xx]), 4),
            "v_ms": round(float(v[yy, xx]), 4),
            "speed_ms": round(float(speed_ms[yy, xx]), 3),
            "speed_kt": round(float(speed_kt[yy, xx]), 2),
            "toward_bearing_deg": round(float(toward_deg[yy, xx]), 1),
            "bearing_convention": "oceanographic_toward_clockwise_from_north",
        })
        result["point_sample"] = hit
    return result
```

## 2. NOAA Coral Reef Watch v3.1 `5 km` `DHW` (`>= 4` / `>= 8`) & Virtual Station parser

Coral Reef Watch v3.1 `5 km` daily `degree_heating_week` NetCDF4 grids (`3600 × 7200`, `°C-weeks`) track cumulative thermal bleaching stress: **`DHW >= 4`** corresponds to Bleaching Alert Level 1 (significant bleaching likely) and **`DHW >= 8`** corresponds to Alert Level 2 (severe bleaching and significant mortality likely).

```python
def classify_crw_dhw(nc_or_arr, var_name: str = "degree_heating_week") -> dict:
    """Classify CRW 5 km DHW ocean pixels into Alert Level 1 (>=4) and Alert Level 2 (>=8)."""
    if isinstance(nc_or_arr, str):
        with netCDF4.Dataset(nc_or_arr, "r") as ds:
            raw = np.ma.filled(ds.variables[var_name][:], np.nan).astype(np.float64)
            if raw.ndim == 3:
                raw = raw[0]
    else:
        raw = np.asarray(nc_or_arr, dtype=np.float64)
        if raw.ndim == 3:
            raw = raw[0]

    valid = np.isfinite(raw) & (raw >= 0.0) & (raw < 1000.0)
    vals = raw[valid]
    ge_4 = vals >= 4.0
    ge_8 = vals >= 8.0
    return {
        "grid_shape": raw.shape,
        "valid_ocean_pixels": int(vals.size),
        "max_dhw_c_weeks": round(float(np.max(vals)), 2) if vals.size else None,
        "ge_4_alert1_plus_pixels": int(np.count_nonzero(ge_4)),
        "ge_8_alert2_pixels": int(np.count_nonzero(ge_8)),
        "tier_4_to_8_only_pixels": int(np.count_nonzero(ge_4 & (~ge_8))),
        "below_4_pixels": int(np.count_nonzero(~ge_4)),
    }


def parse_crw_virtual_station(vs_text: str) -> dict:
    """Parse CRW Virtual Station daily .txt log (YYYY MM DD ... DHW BAA_7day_max)."""
    rows = []
    baa_ge_2_days = 0
    max_dhw = -1.0
    for raw_ln in vs_text.splitlines():
        ln = raw_ln.strip()
        if not ln:
            continue
        parts = ln.split()
        if len(parts) < 9 or not (parts[0].isdigit() and len(parts[0]) == 4):
            continue
        yr, mo, dy = int(parts[0]), int(parts[1]), int(parts[2])
        sst_90th = float(parts[5])
        ssta_90th = float(parts[6])
        dhw = float(parts[8])
        baa = int(float(parts[9])) if len(parts) >= 10 else None
        if baa is not None and baa >= 2:
            baa_ge_2_days += 1
        if dhw > max_dhw:
            max_dhw = dhw
        rows.append({
            "date": f"{yr:04d}-{mo:02d}-{dy:02d}",
            "sst_90th_hs_c": sst_90th,
            "ssta_90th_hs_c": ssta_90th,
            "dhw_c_weeks": dhw,
            "baa_7day_max": baa,
        })

    return {
        "row_count": len(rows),
        "baa_ge_2_days": baa_ge_2_days,
        "max_dhw_c_weeks": round(max_dhw, 4) if rows else None,
        "latest": rows[-1] if rows else None,
        "rows": rows,
    }
```

## 3. PSMSL RLR (`7000 mm` offset subtraction, `-99999`, `flags != '000'`) & UHSLC `-32767` parser

PSMSL Revised Local Reference (`*.rlrdata`) stores monthly relative sea level with an arbitrary **`7000 mm`** datum offset so historical records stay positive. Subtract `7000.0 mm` to express heights relative to the RLR zero datum (never absolute MSL or geocentric ocean height, as RLR combines ocean steric/dynamic changes with local vertical land motion!), filter `-99999` and flagged rows (`flags != '000'`), and compute linear relative sea-level rise (`mm/yr`). UHSLC Fast Delivery hourly CSVs (`YYYY,MM,DD,HH,level_mm`) encode missing values as **`-32767`**.

```python
def parse_psmsl_rlr(
    rlr_text: str,
    rlr_offset_mm: float = 7000.0,
    drop_flagged: bool = True,
    missing_sentinel: int = -99999,
) -> dict:
    """Parse PSMSL ; -delimited RLR monthly data, subtract 7000 mm offset, and fit mm/yr trend."""
    rows = []
    missing_count = 0
    flagged_count = 0

    for raw_ln in rlr_text.splitlines():
        ln = raw_ln.strip()
        if not ln:
            continue
        parts = [p.strip() for p in ln.split(";")]
        if len(parts) < 4:
            continue
        dec_yr = float(parts[0])
        raw_mm = float(parts[1])
        missing_days = int(parts[2])
        flags = parts[3]

        if int(round(raw_mm)) == missing_sentinel:
            missing_count += 1
            continue
        if flags != "000":
            flagged_count += 1
            if drop_flagged:
                continue

        rows.append({
            "decimal_year": dec_yr,
            "raw_rlr_mm": raw_mm,
            "height_rel_rlr_mm": round(raw_mm - rlr_offset_mm, 3),
            "missing_days": missing_days,
            "flags": flags,
        })

    trend_mm_per_yr = None
    if len(rows) >= 2:
        x = np.array([r["decimal_year"] for r in rows], dtype=np.float64)
        y = np.array([r["height_rel_rlr_mm"] for r in rows], dtype=np.float64)
        slope, _ = np.polyfit(x, y, 1)
        trend_mm_per_yr = round(float(slope), 3)

    return {
        "valid_rows": len(rows),
        "missing_99999_rows": missing_count,
        "flagged_nonzero_rows": flagged_count,
        "rlr_offset_subtracted_mm": rlr_offset_mm,
        "trend_mm_per_yr": trend_mm_per_yr,
        "datum_note": "relative_to_PSMSL_RLR_datum_includes_vertical_land_motion",
        "rows": rows,
    }


def parse_uhslc_hourly_csv(csv_text: str, missing_sentinel: int = -32767) -> dict:
    """Parse headerless UHSLC Fast Delivery hourly CSV (YYYY,MM,DD,HH,level_mm), masking -32767."""
    rows = []
    valid_vals = []
    missing_count = 0
    for raw_ln in csv_text.splitlines():
        ln = raw_ln.strip()
        if not ln:
            continue
        parts = [p.strip() for p in ln.split(",")]
        if len(parts) < 5:
            continue
        yr, mo, dy, hr, lvl = int(parts[0]), int(parts[1]), int(parts[2]), int(parts[3]), int(parts[4])
        is_missing = lvl == missing_sentinel
        if is_missing:
            missing_count += 1
        else:
            valid_vals.append(lvl)
        rows.append({
            "time_utc": f"{yr:04d}-{mo:02d}-{dy:02d}T{hr:02d}:00:00Z",
            "level_mm": None if is_missing else lvl,
        })

    return {
        "total_rows": len(rows),
        "valid_rows": len(valid_vals),
        "missing_32767_rows": missing_count,
        "min_mm": min(valid_vals) if valid_vals else None,
        "max_mm": max(valid_vals) if valid_vals else None,
        "rows": rows,
    }
```

## 4. Executed synthetic verification demo

```python
def run_ocean_crw_self_checks() -> dict:
    # 1. Real netCDF4 RTOFS tripolar (Y, X) curvilinear indexing across >360 seam & land mask
    with tempfile.TemporaryDirectory() as tmpdir:
        rtofs_nc = os.path.join(tmpdir, "rtofs_glo_2ds_n000_prog.nc")
        with netCDF4.Dataset(rtofs_nc, "w") as ds:
            ds.createDimension("MT", 1)
            ds.createDimension("Layer", 1)
            ds.createDimension("Y", 3)
            ds.createDimension("X", 4)
            lat_2d = ds.createVariable("Latitude", "f4", ("Y", "X"))
            lon_2d = ds.createVariable("Longitude", "f4", ("Y", "X"))
            lat_2d[:] = [[24.5, 24.6, 24.7, 24.8], [25.5, 25.6, 25.7, 25.8], [26.5, 26.6, 26.7, 26.8]]
            # Include tripolar longitudes > 360 deg (360.5 == 0.5 deg E) and Western Hem (280.0 == -80.0)
            lon_2d[:] = [[279.8, 280.0, 359.8, 360.5], [279.8, 280.0, 359.8, 360.5], [279.8, 280.0, 359.8, 360.5]]

            u_var = ds.createVariable("u_velocity", "f4", ("MT", "Layer", "Y", "X"), fill_value=1.2676506e30)
            v_var = ds.createVariable("v_velocity", "f4", ("MT", "Layer", "Y", "X"), fill_value=1.2676506e30)
            u_arr = np.full((1, 1, 3, 4), 1.2676506e30, dtype=np.float32)
            v_arr = np.full((1, 1, 3, 4), 1.2676506e30, dtype=np.float32)
            # Gulf Stream core at (y=1, x=1) (~25.6N, -80.0E): u=0.0, v=2.1 m/s -> 0.0 deg toward North
            u_arr[0, 0, 1, 1] = 0.0
            v_arr[0, 0, 1, 1] = 2.1
            # Peak synthetic jet at (y=2, x=3) across 360.5 deg seam: speed=3.183 m/s
            u_arr[0, 0, 2, 3] = 2.2507
            v_arr[0, 0, 2, 3] = 2.2507
            u_var[:] = u_arr
            v_var[:] = v_arr

        # Query near (26.6N, 0.49E) -> must wrap across 360.5 deg seam to (y=2, x=3)
        rtofs_seam = extract_rtofs_currents(rtofs_nc, target_lat=26.6, target_lon=0.49)
        assert rtofs_seam["valid_ocean_cells"] == 2
        assert rtofs_seam["max_speed_ms"] == 3.183 and rtofs_seam["max_speed_kt"] == 6.19
        assert rtofs_seam["point_sample"]["y"] == 2 and rtofs_seam["point_sample"]["x"] == 3
        assert rtofs_seam["point_sample"]["toward_bearing_deg"] == 45.0

        # Query near (25.6N, -80.0E) -> Gulf Stream point flowing due North (0.0 deg toward)
        rtofs_gs = extract_rtofs_currents(rtofs_nc, target_lat=25.6, target_lon=-80.0)
        assert rtofs_gs["point_sample"]["toward_bearing_deg"] == 0.0

        # 2. Real netCDF4 CRW 5 km degree_heating_week (>= 4 / >= 8) & Virtual Station parser
        crw_nc = os.path.join(tmpdir, "ct5km_dhw_v3.1_test.nc")
        with netCDF4.Dataset(crw_nc, "w") as ds:
            ds.createDimension("lat", 2)
            ds.createDimension("lon", 3)
            dhw_var = ds.createVariable("degree_heating_week", "f4", ("lat", "lon"), fill_value=-5.0)
            dhw_var[:] = [[-5.0, 2.62, 5.5], [8.1, 12.4, 98.76]]

        crw_res = classify_crw_dhw(crw_nc)
        assert crw_res["valid_ocean_pixels"] == 5
        assert crw_res["ge_4_alert1_plus_pixels"] == 4 and crw_res["ge_8_alert2_pixels"] == 3

    vs_txt = (
        "NOAA Coral Reef Watch Virtual Station: Florida Keys\n"
        "YYYY MM DD SST_MIN SST_MAX SST@90th_HS SSTA@90th_HS 90th_HS>0 DHW_from_90th_HS>1 BAA_7day_max\n"
        "2023 08 15 30.10 31.80 31.50 1.95 1.90 12.4000 4\n"
        "2026 12 06 25.10 26.20 26.00 0.45 0.00 2.6200 0\n"
    )
    vs_res = parse_crw_virtual_station(vs_txt)
    assert vs_res["baa_ge_2_days"] == 1 and vs_res["latest"]["dhw_c_weeks"] == 2.62

    # 3. PSMSL RLR 7000 mm offset subtraction + -99999 + flag filter + linear mm/yr trend
    psmsl_txt = (
        "1900.0417;  6700; 0; 000\n"
        "1950.0417; -99999; 31; 000\n"
        "1980.0417;  7250; 2; 001\n"
        "2000.0417;  7000; 0; 000\n"
    )
    psmsl = parse_psmsl_rlr(psmsl_txt)
    assert psmsl["valid_rows"] == 2 and psmsl["missing_99999_rows"] == 1 and psmsl["flagged_nonzero_rows"] == 1
    assert psmsl["rows"][0]["height_rel_rlr_mm"] == -300.0 and psmsl["rows"][1]["height_rel_rlr_mm"] == 0.0
    assert psmsl["trend_mm_per_yr"] == 3.0  # +300 mm over 100.0 yr = 3.0 mm/yr

    # 4. UHSLC -32767 hourly CSV parser
    uhslc = parse_uhslc_hourly_csv("2026,10,31,22,-32767\n2026,10,31,23,1124\n")
    assert uhslc["valid_rows"] == 1 and uhslc["missing_32767_rows"] == 1 and uhslc["max_mm"] == 1124

    return {
        "rtofs_max_kt": rtofs_seam["max_speed_kt"],
        "rtofs_seam_yx": [rtofs_seam["point_sample"]["y"], rtofs_seam["point_sample"]["x"]],
        "crw_dhw_ge8": crw_res["ge_8_alert2_pixels"],
        "psmsl_trend_mm_yr": psmsl["trend_mm_per_yr"],
        "uhslc_valid_rows": uhslc["valid_rows"],
    }


if __name__ == "__main__":
    print(run_ocean_crw_self_checks())
```

Verified local execution output (`Python 3.14.0` / `netCDF4 1.7.4` / `numpy 2.4.2`, synthetic fixtures): `{'rtofs_max_kt': 6.19, 'rtofs_seam_yx': [2, 3], 'crw_dhw_ge8': 3, 'psmsl_trend_mm_yr': 3.0, 'uhslc_valid_rows': 1}`, confirming RTOFS NetCDF4 tripolar `(Y, X)` `> 360°` seam lookup and `u, v` speed/toward-bearing calculation, CRW `5 km` `DHW` (`>= 4`/`>= 8`) and Virtual Station parsing, PSMSL `7000 mm` RLR offset subtraction and trend fitting, and UHSLC `-32767` masking.

## Verification status of this file

| Item | Label | Check |
| --- | --- | --- |
| NOAA RTOFS `1/12°` curvilinear tripolar `(Y, X)` indexing & `u,v` -> speed/bearing | Documented (synthetic NetCDF4 round-trip verified) | Local Python 3.14 / `netCDF4 1.7.4`, December 10, 2026 |
| NOAA CRW v3.1 `5 km` `DHW` (`>= 4`/`>= 8`) & Virtual Station parser | Documented (synthetic NetCDF4 + VS fixture verified) | Local Python 3.14 / `netCDF4 1.7.4`, December 10, 2026 |
| PSMSL RLR `7000 mm` offset subtraction + trend & UHSLC `-32767` parser | Documented (synthetic fixture verified) | Local Python 3.14 / `numpy 2.4.2`, December 10, 2026 |
| Live RTOFS / CRW STAR / PSMSL / UHSLC HTTP downloads | Documented (Dec 8 checks preserved in sibling ref) | See [ocean currents, CRW, and sea-level sources](ocean-currents-crw-sources.md) |
