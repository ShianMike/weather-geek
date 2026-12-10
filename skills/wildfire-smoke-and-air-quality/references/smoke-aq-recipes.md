# Wildfire Smoke and Air-Quality Python Recipes

Standalone (`stdlib`, `numpy`, `shapely`) helper recipes for intersecting **NOAA OSPO HMS** smoke GeoJSON polygons (handling overlapping multi-satellite tiers and early-UTC zero-feature archives), subsetting **NOAA HRRR-Smoke** `MASSDEN` / `COLMD` / `AOTK` via `.idx` HTTP `Range` offsets (`kg m⁻³ -> µg m⁻³` via `* 1e9`), decoding Section 4 `discipline=0, category=20, number=0` messages in `eccodes` despite `shortName='unknown'`, and enforcing **EPA AirNow** API-key authentication guards. See [smoke and air-quality sources](smoke-aq-sources.md) for preserved December 8, 2026 decodes.

## 1. NOAA OSPO HMS Smoke Polygon GeoJSON Intersection & Overlapping Tiers

HMS smoke Shapefiles (`hms_smokeYYYYMMDD.zip`, `GCS_WGS_1984`) frequently contain **overlapping polygons** from multiple geostationary satellites (`GOES-WEST` + `GOES-EAST`) and daylight time windows, and early-UTC same-day files can validly contain **`0` features**. Never sum heuristic density midpoints (`5/16/27 µg m⁻³`) across overlapping polygons—take the **maximum categorical tier** (`Heavy > Medium > Light`), preserve analyst `Start`/`End` (`YYYYDDD HHMM`) timestamps in UTC, and treat HMS tiers strictly as column-integrated visible smoke rather than surface regulatory `PM₂.₅`.

```python
import json
from datetime import datetime, timezone
from shapely.geometry import Point, box, shape

HMS_DENSITY_RANK = {"Light": 1, "Medium": 2, "Heavy": 3}
HMS_COLUMN_MIDPOINT_UGM3_APPROX = {"Light": 5.0, "Medium": 16.0, "Heavy": 27.0}


def parse_hms_timestamp(ts_str):
    """Convert HMS 'YYYYDDD HHMM' (UTC day-of-year) string to ISO-8601 UTC."""
    dt = datetime.strptime(ts_str.strip(), "%Y%j %H%M").replace(tzinfo=timezone.utc)
    return dt.isoformat()


def _parse_hms_features(geojson_obj):
    fc = json.loads(geojson_obj) if isinstance(geojson_obj, str) else geojson_obj
    features = fc.get("features") or []
    parsed = []
    for feat in features:
        geom = feat.get("geometry")
        if not geom:
            continue
        props = feat.get("properties") or {}
        density = (props.get("Density") or "").strip().title()
        parsed.append({
            "geom": shape(geom),
            "satellite": props.get("Satellite"),
            "density": density,
            "rank": HMS_DENSITY_RANK.get(density, 0),
            "start_utc": parse_hms_timestamp(props["Start"]) if props.get("Start") else None,
            "end_utc": parse_hms_timestamp(props["End"]) if props.get("End") else None,
        })
    return len(features), parsed


def intersect_hms_point(geojson_obj, lon, lat):
    """Intersect (lon, lat) against HMS GeoJSON polygons, resolving overlaps by max tier."""
    raw_count, feats = _parse_hms_features(geojson_obj)
    if raw_count == 0:
        return {
            "lon": lon,
            "lat": lat,
            "empty_archive_early_utc": True,
            "matching_polygons": 0,
            "max_density": None,
            "quantity": "column_visible_smoke_tier",
        }
    pt = Point(lon, lat)
    hits = [f for f in feats if f["geom"].covers(pt)]
    if not hits:
        return {
            "lon": lon,
            "lat": lat,
            "empty_archive_early_utc": False,
            "matching_polygons": 0,
            "max_density": None,
            "quantity": "column_visible_smoke_tier",
        }
    top = max(hits, key=lambda h: h["rank"])
    return {
        "lon": lon,
        "lat": lat,
        "empty_archive_early_utc": False,
        "matching_polygons": len(hits),
        "max_density": top["density"],
        "heuristic_column_approx_ugm3": HMS_COLUMN_MIDPOINT_UGM3_APPROX.get(top["density"]),
        "satellites": sorted({h["satellite"] for h in hits if h["satellite"]}),
        "quantity": "column_visible_smoke_tier",
    }


def intersect_hms_bbox(geojson_obj, min_lon, min_lat, max_lon, max_lat):
    """Find HMS polygons intersecting an AOI bounding box and report max tier."""
    raw_count, feats = _parse_hms_features(geojson_obj)
    aoi = box(min_lon, min_lat, max_lon, max_lat)
    hits = [f for f in feats if f["geom"].intersects(aoi)]
    top_tier = max(hits, key=lambda h: h["rank"])["density"] if hits else None
    return {
        "empty_archive_early_utc": raw_count == 0,
        "intersecting_polygons": len(hits),
        "max_density": top_tier,
        "tiers": [h["density"] for h in hits],
    }


# 1. Early-UTC empty HMS archive check
empty_fc = {"type": "FeatureCollection", "features": []}
res_empty = intersect_hms_point(empty_fc, -120.5, 38.5)
assert res_empty["empty_archive_early_utc"] is True and res_empty["max_density"] is None

# 2. Overlapping GOES-WEST Light (with interior hole) + GOES-EAST Heavy polygons
hms_fc = {
    "type": "FeatureCollection",
    "features": [
        {
            "type": "Feature",
            "geometry": {
                "type": "Polygon",
                "coordinates": [
                    [[-122.0, 37.0], [-118.0, 37.0], [-118.0, 41.0], [-122.0, 41.0], [-122.0, 37.0]],
                    [[-121.0, 38.0], [-120.0, 38.0], [-120.0, 39.0], [-121.0, 39.0], [-121.0, 38.0]],
                ],
            },
            "properties": {"Satellite": "GOES-WEST", "Start": "2026341 1300", "End": "2026341 1600", "Density": "Light"},
        },
        {
            "type": "Feature",
            "geometry": {"type": "Polygon", "coordinates": [[[-120.0, 39.0], [-118.5, 39.0], [-118.5, 40.5], [-120.0, 40.5], [-120.0, 39.0]]]},
            "properties": {"Satellite": "GOES-EAST", "Start": "2026341 1400", "End": "2026341 1700", "Density": "Heavy"},
        },
    ],
}
assert parse_hms_timestamp("2026341 1300") == "2026-12-07T13:00:00+00:00"
overlap_pt = intersect_hms_point(hms_fc, -119.2, 39.8)
hole_pt = intersect_hms_point(hms_fc, -120.5, 38.5)
bbox_res = intersect_hms_bbox(hms_fc, -119.5, 39.2, -119.0, 40.0)
assert overlap_pt["matching_polygons"] == 2 and overlap_pt["max_density"] == "Heavy"
assert hole_pt["matching_polygons"] == 0 and hole_pt["max_density"] is None
assert bbox_res["intersecting_polygons"] == 2 and bbox_res["max_density"] == "Heavy"
print({"overlap_pt": overlap_pt, "hole_pt_hits": hole_pt["matching_polygons"], "bbox_res": bbox_res})
```

Verified output (local Python 3.14 / shapely 2.1.2, December 10, 2026): converts `2026341 1300` to `2026-12-07T13:00:00+00:00`, flags zero-feature archives as `empty_archive_early_utc=True`, resolves overlapping `Light` + `Heavy` polygons to `Heavy`, and respects interior polygon holes.

## 2. NOAA `HRRR-Smoke` `MASSDEN` (`kg m⁻³ -> µg m⁻³`, `* 1e9`) HTTP `Range` & `eccodes` Decoder

Subset `hrrr.tHHz.wrfsfcfFF.grib2.idx` on GCP or NOMADS to isolate `:MASSDEN:8 m above ground:`, `:COLMD:entire atmosphere (considered as a single layer):`, and `:AOTK:` without pulling full ~150 MB files, then multiply `MASSDEN` (`kg m⁻³`) by **`1e9`** for `µg m⁻³` and keep breathing-height smoke (`8 m`) strictly separate from column-integrated `COLMD` (`kg m⁻²`):

```python
import numpy as np


def parse_hrrr_smoke_idx(idx_text):
    """Parse HRRR wrfsfc .idx into records with exact HTTP Range byte spans."""
    lines = [ln.strip() for ln in idx_text.splitlines() if ln.strip()]
    recs = []
    for ln in lines:
        parts = ln.split(":")
        if len(parts) < 6:
            continue
        recs.append({
            "rec": int(parts[0]),
            "start": int(parts[1]),
            "ref_time": parts[2],
            "var": parts[3],
            "level": parts[4],
            "fcst": parts[5],
        })
    for i, rec in enumerate(recs):
        rec["end"] = (recs[i + 1]["start"] - 1) if (i + 1 < len(recs)) else None
        rec["range_header"] = f"bytes={rec['start']}-{rec['end']}" if rec["end"] is not None else f"bytes={rec['start']}-"
    return recs


def select_hrrr_smoke_ranges(records):
    """Extract MASSDEN (8 m AGL), COLMD, and AOTK (entire atmosphere) byte ranges."""
    picks = {}
    for rec in records:
        if rec["var"] == "MASSDEN" and rec["level"] == "8 m above ground":
            picks["MASSDEN_8m"] = rec
        elif rec["var"] == "COLMD" and "entire atmosphere" in rec["level"]:
            picks["COLMD"] = rec
        elif rec["var"] == "AOTK" and "entire atmosphere" in rec["level"]:
            picks["AOTK"] = rec
    return picks


def massden_kgm3_to_ugm3(massden_kgm3):
    """Convert HRRR-Smoke MASSDEN from kg m^-3 to ug m^-3 (* 1e9)."""
    arr = np.asarray(massden_kgm3, dtype=float)
    return np.where(np.isfinite(arr) & (arr >= 0.0), arr * 1e9, np.nan)


def summarize_hrrr_smoke_surface_vs_column(massden_kgm3, colmd_kgm2):
    """Summarize 8-m breathing-height PM (ug m^-3) separately from column load (mg m^-2)."""
    surf_ugm3 = massden_kgm3_to_ugm3(massden_kgm3)
    col_mgm2 = np.asarray(colmd_kgm2, dtype=float) * 1e6
    return {
        "surface_8m_ugm3_max": round(float(np.nanmax(surf_ugm3)), 3),
        "surface_8m_ugm3_p95": round(float(np.nanpercentile(surf_ugm3, 95)), 3),
        "column_mgm2_max": round(float(np.nanmax(col_mgm2)), 3),
        "aloft_only_cells": int(((surf_ugm3 < 1.0) & (col_mgm2 >= 50.0)).sum()),
    }


sample_hrrr_idx = "\n".join([
    "76:50295071:d=2026120813:MASSDEN:8 m above ground:1 hour fcst:",
    "77:51273398:d=2026120813:UGRD:80 m above ground:1 hour fcst:",
    "108:75100000:d=2026120813:AOTK:entire atmosphere (considered as a single layer):1 hour fcst:",
    "109:75550000:d=2026120813:COLMD:entire atmosphere (considered as a single layer):1 hour fcst:",
    "110:76200000:d=2026120813:HPBL:surface:1 hour fcst:",
])
idx_recs = parse_hrrr_smoke_idx(sample_hrrr_idx)
picks = select_hrrr_smoke_ranges(idx_recs)
assert picks["MASSDEN_8m"]["range_header"] == "bytes=50295071-51273397"
assert picks["AOTK"]["range_header"] == "bytes=75100000-75549999"
assert picks["COLMD"]["range_header"] == "bytes=75550000-76199999"

# Cross-check Dec 8 HRRR-Smoke MASSDEN max (2.09812e-07 kg m^-3 -> 209.812 ug m^-3) + aloft plume check
massden = np.array([1.039e-25, 0.2e-9, 1.5e-8, 2.09812e-07])
colmd = np.array([1.0e-7, 8.0e-5, 2.0e-5, 3.0e-4])  # cell 1 has aloft smoke (80 mg/m^2) with clean 8m air (0.2 ug/m^3)
summary = summarize_hrrr_smoke_surface_vs_column(massden, colmd)
assert summary["surface_8m_ugm3_max"] == 209.812
assert summary["aloft_only_cells"] == 1
print({"massden_range": picks["MASSDEN_8m"]["range_header"], "summary": summary})
```

Verified output (local Python 3.14 / numpy 2.4.2, December 10, 2026): matches the Dec 8 `.idx` byte span `bytes=50295071-51273397`, converts `2.09812e-07 kg m⁻³` to `209.812 µg m⁻³`, and isolates `1` aloft smoke cell (`80 mg m⁻²` column load with `0.2 µg m⁻³` at `8 m`).

Syntax-verified **`eccodes`** Section 4 triplet decoder (because ecCodes maps `MASSDEN` to `shortName='unknown'`, verify `discipline=0, parameterCategory=20, parameterNumber=0`; requires the `eccodes` C library):

```python
# Documented: requires eccodes C library (syntax-verified; verified Dec 8, 2026)
import eccodes
import numpy as np


def decode_hrrr_massden_eccodes(grib_bytes):
    """Decode single HRRR-Smoke MASSDEN GRIB2 byte-range payload verifying Section 4 triplets."""
    gid = eccodes.codes_new_from_message(grib_bytes)
    try:
        discipline = int(eccodes.codes_get(gid, "discipline"))
        category = int(eccodes.codes_get(gid, "parameterCategory"))
        number = int(eccodes.codes_get(gid, "parameterNumber"))
        surf_val = int(eccodes.codes_get(gid, "scaledValueOfFirstFixedSurface"))
        if (discipline, category, number) != (0, 20, 0):
            raise ValueError(f"Expected MASSDEN triplet (0, 20, 0), got {(discipline, category, number)}")
        ni = int(eccodes.codes_get(gid, "Ni"))
        nj = int(eccodes.codes_get(gid, "Nj"))
        vals_kgm3 = np.asarray(eccodes.codes_get_array(gid, "values"), dtype=float).reshape((nj, ni))
        return {
            "grid": (nj, ni),
            "height_m_agl": surf_val,
            "massden_ugm3": vals_kgm3 * 1e9,
        }
    finally:
        eccodes.codes_release(gid)
```

## 3. EPA AirNow Auth-Gated Guard & Response Normalizer

EPA AirNow REST JSON endpoints require a registered `API_KEY`. Guard requests cleanly when `AIRNOW_API_KEY` is absent (never fabricate monitor values or print credentials), and keep concentration (`µg m⁻³`), categorical `AQI`, and `ParameterName` distinct when parsing monitor payloads:

```python
import json
import os
from urllib.parse import urlencode

AIRNOW_OBS_LATLON_URL = "https://www.airnowapi.org/aq/observation/latLong/current/"


def build_airnow_obs_request(lat, lon, api_key=None, distance_miles=25):
    """Build AirNow lat/lon observation request or return an explicit auth-required guard."""
    token = api_key or os.environ.get("AIRNOW_API_KEY")
    base_params = {
        "format": "application/json",
        "latitude": f"{lat:.4f}",
        "longitude": f"{lon:.4f}",
        "distance": int(distance_miles),
    }
    if not token:
        return {
            "status": "auth_required",
            "provider": "EPA AirNow",
            "env_var": "AIRNOW_API_KEY",
            "registration_url": "https://docs.airnowapi.org/",
            "endpoint": f"{AIRNOW_OBS_LATLON_URL}?{urlencode({**base_params, 'API_KEY': '<AIRNOW_API_KEY>'})}",
        }
    return {
        "status": "ready",
        "provider": "EPA AirNow",
        "request_url": f"{AIRNOW_OBS_LATLON_URL}?{urlencode({**base_params, 'API_KEY': token})}",
        "redacted_url": f"{AIRNOW_OBS_LATLON_URL}?{urlencode({**base_params, 'API_KEY': 'REDACTED'})}",
    }


def normalize_airnow_response(payload):
    """Normalize AirNow JSON records while keeping concentration distinct from AQI score."""
    rows = json.loads(payload) if isinstance(payload, str) else payload
    normalized = []
    for r in rows:
        cat = r.get("Category") or {}
        param = r.get("ParameterName")
        normalized.append({
            "reporting_area": r.get("ReportingArea"),
            "state": r.get("StateCode"),
            "date_observed": (r.get("DateObserved") or "").strip(),
            "hour_observed": r.get("HourObserved"),
            "local_tz": r.get("LocalTimeZone"),
            "parameter": param,
            "aqi": r.get("AQI"),
            "category": cat.get("Name"),
            "concentration": r.get("Concentration"),
            "units": "ug m^-3" if param in ("PM2.5", "PM10") else ("ppb" if param == "O3" else None),
            "quantity": "surface_regulatory_monitor",
        })
    return normalized


missing_auth = build_airnow_obs_request(38.5816, -121.4944, api_key=None)
assert missing_auth["status"] == "auth_required" and missing_auth["env_var"] == "AIRNOW_API_KEY"
ready_auth = build_airnow_obs_request(38.5816, -121.4944, api_key="DEMO-TEST-ONLY")
assert ready_auth["status"] == "ready" and "REDACTED" in ready_auth["redacted_url"]
assert "DEMO-TEST-ONLY" not in ready_auth["redacted_url"]

norm = normalize_airnow_response([{
    "DateObserved": "2026-12-08 ",
    "HourObserved": 13,
    "LocalTimeZone": "PST",
    "ReportingArea": "Sacramento",
    "StateCode": "CA",
    "ParameterName": "PM2.5",
    "AQI": 62,
    "Concentration": 15.8,
    "Category": {"Number": 2, "Name": "Moderate"},
}])
assert norm[0]["aqi"] == 62 and norm[0]["concentration"] == 15.8 and norm[0]["units"] == "ug m^-3"
print({"auth_guard": missing_auth["status"], "normalized": norm[0]})
```

Verified output (local Python 3.14, December 10, 2026): returns `status='auth_required'` with no key, redacts tokens in logged URLs when supplied, and keeps `AQI=62` cleanly separate from `15.8 µg m⁻³`.

## Verification status of this file

| Item | Label | Check |
| --- | --- | --- |
| `intersect_hms_point` / `intersect_hms_bbox` & `parse_hms_timestamp` | Documented (synthetic fixture verified) | local Python 3.14 / shapely 2.1.2, December 10, 2026 |
| `parse_hrrr_smoke_idx`, `massden_kgm3_to_ugm3`, & surface-vs-column summary | Documented (arithmetic + fixture verified) | local Python 3.14 / numpy 2.4.2, December 10, 2026 |
| `decode_hrrr_massden_eccodes` (`(0, 20, 0)` Section 4 triplet) | Documented (syntax-verified) | `ast.parse` locally; `eccodes` decode verified Dec 8, 2026 ([smoke-aq-sources.md](smoke-aq-sources.md)) |
| `build_airnow_obs_request` auth guard & `normalize_airnow_response` | Documented (synthetic fixture verified; Replay pending for authenticated key) | local Python 3.14, December 10, 2026 |
| Preserved HMS Shapefiles & HRRR-Smoke `MASSDEN` decodes | Preserved evidence | Dec 8, 2026 ([smoke-aq-sources.md](smoke-aq-sources.md)) |
