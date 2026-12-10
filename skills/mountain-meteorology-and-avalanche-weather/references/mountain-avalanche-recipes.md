# Mountain meteorology, avalanche bulletins, HRRR freezing-level, and SNOTEL inversion recipes

Executed and syntax-verified Python recipes (`numpy` + stdlib) for parsing U.S. National Avalanche Center (`NAC`) GeoJSON and Avalanche Canada (`AvCan`) `alp`/`tln`/`btl` elevation-band JSON danger ratings, guarding against NOAA HRRR `3 km` `HGT:0C isotherm` `0.0 gpm` underground clamping over mountain terrain (plus `3,995 m` peak smoothing offsets), screening `700 hPa` ridge winds (`>= 15 m s⁻¹` wind-slab loading), and detecting valley cold-pool temperature inversions across multi-elevation USDA SNOTEL pairs. See [mountain and avalanche sources](mountain-avalanche-sources.md) for verified byte digests and endpoints.

## 1. U.S. NAC GeoJSON & Avalanche Canada (`alp`/`tln`/`btl`) danger rating parsers

`api.avalanche.org/v2/public/products/map-layer` encodes unrated zones as `danger_level = -1` and seasonal shutdowns as `off_season = True`, whereas `api.avalanche.ca/forecasts/en/products` separates ratings across **Alpine (`alp`)**, **Treeline (`tln`)**, and **Below Treeline (`btl`)** elevation bands inside `report.dangerRatings[0].ratings`.

```python
import json
import numpy as np

NAC_DANGER_LABELS = {
    -1: "No Rating",
    1: "Low",
    2: "Moderate",
    3: "Considerable",
    4: "High",
    5: "Extreme",
}

AVCAN_RANK_MAP = {
    "no_rating": -1,
    "norating": -1,
    "early_season": -1,
    "1_low": 1,
    "low": 1,
    "2_moderate": 2,
    "moderate": 2,
    "3_considerable": 3,
    "considerable": 3,
    "4_high": 4,
    "high": 4,
    "5_extreme": 5,
    "extreme": 5,
}


def parse_nac_avalanche_geojson(geojson_text: str) -> dict:
    """Parse U.S. NAC Map Layer GeoJSON, isolating off_season and danger_level == -1 zones."""
    fc = json.loads(geojson_text)
    tier_counts = {k: 0 for k in NAC_DANGER_LABELS}
    off_season_count = 0
    active_zones = []

    for feat in fc.get("features", []):
        props = feat.get("properties") or {}
        off_season = bool(props.get("off_season", False))
        if off_season:
            off_season_count += 1
        raw_lvl = props.get("danger_level")
        lvl = int(raw_lvl) if raw_lvl is not None else -1
        tier_counts[lvl] = tier_counts.get(lvl, 0) + 1

        if not off_season and lvl >= 1:
            active_zones.append({
                "zone_name": props.get("name"),
                "center": props.get("center"),
                "danger_level": lvl,
                "danger_label": NAC_DANGER_LABELS.get(lvl, "Unknown"),
                "travel_advice": props.get("travel_advice"),
                "start_date": props.get("start_date"),
                "end_date": props.get("end_date"),
            })

    active_zones.sort(key=lambda z: (-z["danger_level"], str(z["zone_name"])))
    return {
        "total_zones": len(fc.get("features", [])),
        "off_season_count": off_season_count,
        "tier_counts": tier_counts,
        "active_zones": active_zones,
    }


def _normalize_avcan_band(band_obj: dict | None) -> dict:
    if not isinstance(band_obj, dict):
        return {"value": "no_rating", "display": "No Rating", "rank": -1}
    raw_val = str(band_obj.get("value") or "no_rating").strip().lower().replace(" ", "_")
    display = band_obj.get("display") or raw_val
    rank = AVCAN_RANK_MAP.get(raw_val, -1)
    return {"value": raw_val, "display": display, "rank": rank}


def parse_avcan_forecast_products(json_text: str) -> dict:
    """Parse Avalanche Canada /forecasts/en/products preserving separate alp/tln/btl tiers."""
    payload = json.loads(json_text)
    items = payload if isinstance(payload, list) else payload.get("products", [])
    regions = []
    decoupled_count = 0

    for item in items:
        report = item.get("report") or {}
        dr_list = report.get("dangerRatings") or []
        ratings = (dr_list[0].get("ratings") if dr_list else None) or {}
        alp = _normalize_avcan_band(ratings.get("alp"))
        tln = _normalize_avcan_band(ratings.get("tln"))
        btl = _normalize_avcan_band(ratings.get("btl"))
        valid_ranks = {b["rank"] for b in (alp, tln, btl) if b["rank"] >= 1}
        decoupled = len(valid_ranks) > 1
        if decoupled:
            decoupled_count += 1
        regions.append({
            "id": item.get("id"),
            "region": (item.get("area") or {}).get("name") or item.get("title"),
            "date_issued": report.get("dateIssued"),
            "valid_until": report.get("validUntil"),
            "alp": alp,
            "tln": tln,
            "btl": btl,
            "elevation_bands_decoupled": decoupled,
        })

    return {
        "region_count": len(regions),
        "decoupled_region_count": decoupled_count,
        "regions": regions,
    }
```

## 2. HRRR `HGT:0C isotherm` clamped `0.0 gpm` guard, terrain smoothing, & `700 hPa` ridge winds

NOAA HRRR `3 km` `HGT:0C isotherm` reports **`0` `NaN`s** over winter CONUS terrain, clamping sub-freezing columns directly to **`0.0 gpm`**. Over `2,500–3,995 m` Rockies terrain, `HGT_0C - HGT_sfc` drops as low as **`-3,545.49 m`**. Never treat `0.0 gpm` above `3,500 m` mountains as a free-air `0 m` melting layer; clamp AGL clearance to `np.maximum(0.0, hgt_0c - hgt_sfc)`, cross-check `T_2m`, and compare MSL `HGT:0C` directly against true summit elevation (because `3 km` HRRR terrain caps around `3,995 m`).

```python
MS_TO_KT = 1.9438445


def select_hrrr_mountain_idx_ranges(idx_text: str, total_bytes: int | None = None) -> dict:
    """Parse HRRR .idx for HGT:surface, HGT:0C isotherm, PRES:0C isotherm, and 700 mb winds/temp."""
    wanted = {
        ("HGT", "surface"): "hgt_sfc",
        ("HGT", "0C isotherm"): "hgt_0c",
        ("PRES", "0C isotherm"): "pres_0c",
        ("TMP", "700 mb"): "tmp_700",
        ("UGRD", "700 mb"): "u_700",
        ("VGRD", "700 mb"): "v_700",
        ("TMP", "2 m above ground"): "t2m",
    }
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
        alias = wanted.get((rec["var"], rec["level"]))
        if alias:
            selected[alias] = rec
    return selected


def diagnose_hrrr_freezing_level(
    hgt_0c_gpm,
    hgt_sfc_m,
    t2m_k=None,
    point_true_elev_m: float | None = None,
) -> dict:
    """Guard against HRRR 0.0 gpm sub-terrain 0C clamping and 3 km peak terrain smoothing."""
    h0c = np.asarray(hgt_0c_gpm, dtype=np.float64)
    hsfc = np.asarray(hgt_sfc_m, dtype=np.float64)
    if h0c.shape != hsfc.shape:
        raise ValueError(f"HGT_0C shape {h0c.shape} != HGT_sfc shape {hsfc.shape}")

    raw_diff_m = h0c - hsfc
    clamped_underground = (h0c <= 0.5) & (hsfc > 1.0)
    agl_le_1m = raw_diff_m <= 1.0
    agl_0c_m = np.maximum(0.0, raw_diff_m)

    summary = {
        "nan_count_hgt_0c": int(np.count_nonzero(~np.isfinite(h0c))),
        "hgt_sfc_min_m": round(float(np.nanmin(hsfc)), 2),
        "hgt_sfc_max_m": round(float(np.nanmax(hsfc)), 2),
        "raw_diff_min_m": round(float(np.nanmin(raw_diff_m)), 2),
        "clamped_0gpm_over_terrain_cells": int(np.count_nonzero(clamped_underground)),
        "agl_le_1m_cells": int(np.count_nonzero(agl_le_1m)),
        "agl_0c_max_m": round(float(np.nanmax(agl_0c_m)), 2),
    }

    if t2m_k is not None:
        t2m = np.asarray(t2m_k, dtype=np.float64)
        subfreezing_surface = (agl_0c_m == 0.0) & (t2m <= 273.15)
        summary["subfreezing_2m_when_agl0_cells"] = int(np.count_nonzero(subfreezing_surface))

    if point_true_elev_m is not None:
        true_clearance_m = np.maximum(0.0, h0c - float(point_true_elev_m))
        summary["true_point_elev_m"] = float(point_true_elev_m)
        summary["true_point_max_clearance_m"] = round(float(np.nanmax(true_clearance_m)), 2)

    return {"agl_0c_m": agl_0c_m, "raw_diff_m": raw_diff_m, "clamped_mask": clamped_underground, "summary": summary}


def screen_hrrr_700hpa_winds(u700_ms, v700_ms, t700_k=None, slab_threshold_ms: float = 15.0) -> dict:
    """Compute 700 hPa ridge wind speed/direction and count >= 15 m/s wind-slab transport cells."""
    u = np.asarray(u700_ms, dtype=np.float64)
    v = np.asarray(v700_ms, dtype=np.float64)
    speed_ms = np.hypot(u, v)
    speed_kt = speed_ms * MS_TO_KT
    wdir_from_deg = np.degrees(np.arctan2(-u, -v)) % 360.0
    slab_mask = speed_ms >= slab_threshold_ms

    out = {
        "speed_ms": speed_ms,
        "speed_kt": speed_kt,
        "wdir_from_deg": wdir_from_deg,
        "slab_loading_mask": slab_mask,
        "slab_loading_cells": int(np.count_nonzero(slab_mask)),
        "p50_ms": round(float(np.nanpercentile(speed_ms, 50)), 2),
        "p95_ms": round(float(np.nanpercentile(speed_ms, 95)), 2),
        "max_ms": round(float(np.nanmax(speed_ms)), 2),
        "max_kt": round(float(np.nanmax(speed_kt)), 1),
    }
    if t700_k is not None:
        t700_c = np.asarray(t700_k, dtype=np.float64) - 273.15
        out["t700_min_c"] = round(float(np.nanmin(t700_c)), 2)
        out["t700_max_c"] = round(float(np.nanmax(t700_c)), 2)
    return out


def decode_hrrr_mountain_eccodes(grib_bytes: bytes) -> np.ndarray:
    """decode HRRR Range GRIB2 slice."""
    import tempfile
    import eccodes

    with tempfile.NamedTemporaryFile(suffix=".grib2") as tmp:
        tmp.write(grib_bytes)
        tmp.flush()
        with open(tmp.name, "rb") as fp:
            gid = eccodes.codes_grib_new_from_file(fp)
            if gid is None:
                raise ValueError("Empty HRRR GRIB2 slice")
            try:
                ni = eccodes.codes_get(gid, "Ni")
                nj = eccodes.codes_get(gid, "Nj")
                return eccodes.codes_get_array(gid, "values").reshape((nj, ni))
            finally:
                eccodes.codes_release(gid)
```

## 3. Multi-elevation SNOTEL cold-pool temperature inversion checker

Run USDA SNOTEL AWDB REST queries if local Windows connections time out. Compare paired high/low stations (`elevation` in `ft`, `TOBS` in `°F`, `SNWD`/`WTEQ` in `in`) to detect valley cold-air drainage inversions (`TOBS_low < TOBS_high`) that alter snow-surface radiation recrystallization and rain-snow elevation lines.

```python
FT_TO_M = 0.3048


def check_snotel_elevation_inversion(stations: list[dict]) -> dict:
    """Sort mountain SNOTEL sites high-to-low and flag pairwise cold-pool inversions."""
    if len(stations) < 2:
        raise ValueError("Need at least two SNOTEL stations at distinct elevations.")

    ordered = sorted(stations, key=lambda s: float(s["elevation_ft"]), reverse=True)
    pairs = []
    inversions = []
    for i in range(len(ordered)):
        for j in range(i + 1, len(ordered)):
            hi, lo = ordered[i], ordered[j]
            dz_ft = float(hi["elevation_ft"]) - float(lo["elevation_ft"])
            if dz_ft <= 0.0:
                continue
            dz_m = dz_ft * FT_TO_M
            dt_f = float(hi["tobs_f"]) - float(lo["tobs_f"])  # > 0 means upper site is warmer (inversion!)
            dt_c = dt_f * 5.0 / 9.0
            lapse_c_per_km = round((-dt_c) / (dz_m / 1000.0), 2)  # standard positive lapse = cools upward
            is_inversion = dt_f > 0.0
            pair_rec = {
                "upper_station": hi["name"],
                "lower_station": lo["name"],
                "elev_diff_ft": round(dz_ft, 1),
                "elev_diff_m": round(dz_m, 1),
                "upper_tobs_f": float(hi["tobs_f"]),
                "lower_tobs_f": float(lo["tobs_f"]),
                "inversion_magnitude_f": round(dt_f, 2) if is_inversion else 0.0,
                "lapse_c_per_km": lapse_c_per_km,
                "inversion_detected": is_inversion,
            }
            pairs.append(pair_rec)
            if is_inversion:
                inversions.append(pair_rec)

    return {
        "station_count": len(ordered),
        "inversion_count": len(inversions),
        "pairs": pairs,
        "inversions": inversions,
    }
```

## 4. Executed synthetic verification demo

```python
def run_mountain_avalanche_self_checks() -> dict:
    # 1. NAC GeoJSON & Avalanche Canada alp/tln/btl elevation-band parsing
    nac_geojson = json.dumps({
        "type": "FeatureCollection",
        "features": [
            {"type": "Feature", "properties": {"name": "Zone Closed", "off_season": True, "danger_level": -1}},
            {"type": "Feature", "properties": {"name": "Early Zone", "off_season": False, "danger_level": -1}},
            {
                "type": "Feature",
                "properties": {
                    "name": "Togwotee Pass",
                    "center": "Bridger-Teton Avalanche Center",
                    "off_season": False,
                    "danger_level": 2,
                    "travel_advice": "Heightened avalanche conditions on specific terrain features.",
                },
            },
        ],
    })
    nac = parse_nac_avalanche_geojson(nac_geojson)
    assert nac["off_season_count"] == 1 and nac["tier_counts"][-1] == 2
    assert len(nac["active_zones"]) == 1 and nac["active_zones"][0]["danger_label"] == "Moderate"

    avcan_json = json.dumps([
        {
            "id": "south-coast",
            "area": {"name": "South Coast"},
            "report": {
                "dateIssued": "2026-12-08T14:00:00Z",
                "validUntil": "2026-12-09T14:00:00Z",
                "dangerRatings": [{
                    "ratings": {
                        "alp": {"value": "3_considerable", "display": "Considerable"},
                        "tln": {"value": "2_moderate", "display": "Moderate"},
                        "btl": {"value": "1_low", "display": "Low"},
                    }
                }],
            },
        }
    ])
    avcan = parse_avcan_forecast_products(avcan_json)
    assert avcan["decoupled_region_count"] == 1
    assert avcan["regions"][0]["alp"]["rank"] == 3 and avcan["regions"][0]["btl"]["rank"] == 1

    # 2. HRRR .idx selection, HGT:0C 0.0 gpm underground clamping, & 700 hPa wind-slab check
    hrrr_idx = (
        "10:100000:d=2026120812:HGT:surface:anl:\n"
        "11:2253695:d=2026120812:HGT:0C isotherm:anl:\n"
        "12:4482207:d=2026120812:UGRD:700 mb:anl:\n"
        "13:5500000:d=2026120812:VGRD:700 mb:anl:\n"
    )
    idx_sel = select_hrrr_mountain_idx_ranges(hrrr_idx, total_bytes=6600000)
    assert idx_sel["hgt_sfc"]["byte_count"] == 2153695 and idx_sel["hgt_0c"]["byte_count"] == 2228512

    hgt_sfc = np.array([[-81.14, 1500.0], [3545.49, 3995.08]])
    hgt_0c = np.array([[1200.0, 2800.0], [0.0, 0.0]])  # 0.0 gpm clamped below Rockies peaks!
    t2m = np.array([[283.15, 278.15], [263.15, 258.15]])
    frz = diagnose_hrrr_freezing_level(hgt_0c, hgt_sfc, t2m_k=t2m, point_true_elev_m=4350.0)
    assert frz["summary"]["nan_count_hgt_0c"] == 0
    assert frz["summary"]["raw_diff_min_m"] == -3995.08
    assert frz["summary"]["clamped_0gpm_over_terrain_cells"] == 2
    assert float(np.min(frz["agl_0c_m"])) == 0.0
    assert frz["summary"]["subfreezing_2m_when_agl0_cells"] == 2
    assert frz["summary"]["true_point_max_clearance_m"] == 0.0

    w700 = screen_hrrr_700hpa_winds(
        u700_ms=np.array([[12.0, 9.0], [20.0, 27.0]]),
        v700_ms=np.array([[9.0, 5.0], [15.0, 26.2]]),
        t700_k=np.array([[268.15, 270.15], [260.15, 253.04]]),
    )
    assert w700["slab_loading_cells"] == 3 and w700["max_ms"] == 37.62

    # 3. Colorado SNOTEL cold-pool inversion check (Alta Lakes vs Park Reservoir)
    inv = check_snotel_elevation_inversion([
        {"station_triplet": "1344:CO:SNTL", "name": "Alta Lakes", "elevation_ft": 11290, "tobs_f": 6.3, "snwd_in": 31, "wteq_in": 7.3},
        {"station_triplet": "682:CO:SNTL", "name": "Park Reservoir", "elevation_ft": 9990, "tobs_f": 0.7, "snwd_in": 24, "wteq_in": 5.7},
    ])
    assert inv["inversion_count"] == 1
    assert inv["inversions"][0]["inversion_magnitude_f"] == 5.6

    return {
        "nac_active_zones": len(nac["active_zones"]),
        "avcan_decoupled": avcan["decoupled_region_count"],
        "hrrr_clamped_cells": frz["summary"]["clamped_0gpm_over_terrain_cells"],
        "hrrr_700hpa_max_ms": w700["max_ms"],
        "snotel_inversion_f": inv["inversions"][0]["inversion_magnitude_f"],
    }


if __name__ == "__main__":
    print(run_mountain_avalanche_self_checks())
```

Verified local execution output (`Python 3.14.0` / `numpy 2.4.2`, synthetic fixtures): `{'nac_active_zones': 1, 'avcan_decoupled': 1, 'hrrr_clamped_cells': 2, 'hrrr_700hpa_max_ms': 37.62, 'snotel_inversion_f': 5.6}`, confirming NAC `-1`/`off_season`/active separation, Avalanche Canada `alp`/`tln`/`btl` decoupling, HRRR `HGT:0C` `0.0 gpm` underground clamp detection (`0.0 m AGL`), `700 hPa` `>= 15 m/s` screening, and SNOTEL elevation cold-pool inversion detection.

## Verification status of this file

| Item | Label | Check |
| --- | --- | --- |
| U.S. NAC GeoJSON & Avalanche Canada `alp`/`tln`/`btl` parsers | Documented (synthetic fixture verified) | Local Python 3.14, December 10, 2026 |
| HRRR `HGT:0C` `0.0 gpm` underground clamp, `3,995 m` offset, & `700 hPa` winds | Documented (synthetic fixture verified) | Local Python 3.14 / `numpy 2.4.2`, December 10, 2026 |
| Multi-elevation SNOTEL cold-pool inversion detector | Documented (synthetic fixture verified) | Local Python 3.14, December 10, 2026 |
| `decode_hrrr_mountain_eccodes` live HRRR GRIB2 decode | Documented, Replay pending | `ast.parse` syntax-checked locally (`eccodes` not installed locally; live Dec 8 checks in [mountain-avalanche-sources](mountain-avalanche-sources.md)) |
