# Outlook GeoJSON parsing and point-in-polygon recipes

Standalone Python recipes (`shapely` with pure-Python ray-casting fallback) for decoding NOAA SPC Day 1 convective outlooks (`lyr` vs `nolyr`) and WPC Excessive Rainfall Outlooks (`Day1_Latest.geojson`), catching WPC `None Expected` placeholder `Point` geometries, evaluating point-in-polygon risk lookup across donut/hole rings, and selecting pre-event forecast issuances. See [outlook sources and verified checks](outlook-sources.md) for live MapServer/GeoJSON metadata and December 8, 2026 samples.

## 1. SPC `Day 1` & WPC `ERO` GeoJSON parser with placeholder guard

SPC (`DN` = `2, 3, 4, 5, 6, 8`) and WPC ERO (`dn` = `0, 1, 2, 3, 4`) use **different numeric `DN` scales**, and quiet WPC ERO days emit a single `Point` feature (`OUTLOOK="None Expected"`, `dn=0`) rather than polygons.

```python
import json
from datetime import datetime, timezone

SPC_CAT_SCALE = {
    0: ("NONE", "No Thunderstorms"),
    2: ("TSTM", "General Thunderstorms Risk"),
    3: ("MRGL", "Marginal Risk"),
    4: ("SLGT", "Slight Risk"),
    5: ("ENH", "Enhanced Risk"),
    6: ("MDT", "Moderate Risk"),
    8: ("HIGH", "High Risk"),
}

WPC_ERO_SCALE = {
    0: ("NONE", "None Expected"),
    1: ("MRGL", "Marginal Risk"),
    2: ("SLGT", "Slight Risk"),
    3: ("MDT", "Moderate Risk"),
    4: ("HIGH", "High Risk"),
}


def parse_spc_compact_utc(stamp):
    """Parse 'YYYYMMDDHHMM' or ISO-8601 into normalized UTC ISO string."""
    s = (stamp or "").strip()
    if not s:
        return None
    if len(s) == 12 and s.isdigit():
        dt = datetime.strptime(s, "%Y%m%d%H%M").replace(tzinfo=timezone.utc)
        return dt.isoformat().replace("+00:00", "Z")
    dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def parse_outlook_geojson(geojson_text, product="spc_day1_cat"):
    """Parse SPC or WPC ERO GeoJSON, separating polygon areas from placeholder Points."""
    fc = json.loads(geojson_text)
    is_wpc = product.startswith("wpc")
    scale_map = WPC_ERO_SCALE if is_wpc else SPC_CAT_SCALE

    polygons = []
    placeholders = []
    for feat in fc.get("features", []):
        props = feat.get("properties") or {}
        geom = feat.get("geometry")
        gtype = geom.get("type") if isinstance(geom, dict) else None

        dn_raw = props.get("DN") if "DN" in props else props.get("dn")
        dn = int(dn_raw) if dn_raw is not None else 0
        default_short, default_long = scale_map.get(dn, (str(dn), str(dn)))
        label = props.get("LABEL") or props.get("OUTLOOK") or default_short
        label2 = props.get("LABEL2") or props.get("OUTLOOK") or default_long

        record = {
            "product": product,
            "dn": dn,
            "label": label,
            "label2": label2,
            "issue_utc": parse_spc_compact_utc(props.get("ISSUE") or props.get("ISSUE_TIME")),
            "valid_utc": parse_spc_compact_utc(props.get("VALID_ISO") or props.get("VALID")),
            "expire_utc": parse_spc_compact_utc(props.get("EXPIRE_ISO") or props.get("EXPIRE")),
            "valid_time_text": props.get("VALID_TIME"),
            "geometry_type": gtype,
            "geometry": geom,
        }

        if gtype in ("Polygon", "MultiPolygon"):
            polygons.append(record)
        else:
            record["is_placeholder"] = True
            placeholders.append(record)

    return {
        "product": product,
        "polygon_count": len(polygons),
        "placeholder_count": len(placeholders),
        "polygons": sorted(polygons, key=lambda r: r["dn"]),
        "placeholders": placeholders,
    }
```

## 2. Point-in-polygon risk lookup (`lyr` vs `nolyr`, `shapely` + pure-Python fallback)

In `nolyr` GeoJSONs, higher-risk tiers carve out **interior holes** from lower-risk rings so categories stay mutually exclusive. Any polygon tester MUST subtract interior holes from the exterior ring (both `shapely.geometry.shape` and the pure-Python even-odd ray-caster below handle holes).

```python
def _point_in_ring(lon, lat, ring):
    """Ray-casting point-in-ring test (ignores closure vertex duplicate automatically)."""
    inside = False
    n = len(ring)
    if n < 3:
        return False
    j = n - 1
    for i in range(n):
        xi, yi = ring[i][0], ring[i][1]
        xj, yj = ring[j][0], ring[j][1]
        # Boundary edge check is treated conservatively as inside when crossing horizontally
        intersects = ((yi > lat) != (yj > lat)) and (
            lon <= (xj - xi) * (lat - yi) / ((yj - yi) if (yj - yi) != 0.0 else 1e-15) + xi
        )
        if intersects:
            inside = not inside
        j = i
    return inside


def _point_in_polygon_coords(lon, lat, rings):
    if not rings or not _point_in_ring(lon, lat, rings[0]):
        return False
    for hole in rings[1:]:
        if _point_in_ring(lon, lat, hole):
            return False
    return True


def point_in_geojson_geometry(lon, lat, geom, use_shapely=True):
    """Test whether (lon, lat) lies inside a GeoJSON Polygon or MultiPolygon (with holes)."""
    if not isinstance(geom, dict):
        return False
    if use_shapely:
        try:
            from shapely.geometry import Point, shape
            return bool(shape(geom).covers(Point(lon, lat)))
        except ImportError:
            pass

    gtype = geom.get("type")
    coords = geom.get("coordinates") or []
    if gtype == "Polygon":
        return _point_in_polygon_coords(lon, lat, coords)
    if gtype == "MultiPolygon":
        return any(_point_in_polygon_coords(lon, lat, poly) for poly in coords)
    return False


def lookup_point_risk(lon, lat, parsed_outlook, mode="lyr", use_shapely=True):
    """Resolve all matched risk tiers and the highest categorical risk at (lon, lat)."""
    matched = [
        {k: v for k, v in rec.items() if k != "geometry"}
        for rec in parsed_outlook["polygons"]
        if point_in_geojson_geometry(lon, lat, rec["geometry"], use_shapely=use_shapely)
    ]
    matched.sort(key=lambda r: r["dn"])
    highest = matched[-1] if matched else None
    return {
        "lon": lon,
        "lat": lat,
        "mode": mode,
        "overlap_warning": (mode == "nolyr" and len(matched) > 1),
        "matched_tiers": [m["label"] for m in matched],
        "highest_dn": highest["dn"] if highest else 0,
        "highest_label": highest["label"] if highest else "NONE",
    }
```

## 3. Pre-event issuance selector (`ISSUE <= event_utc < EXPIRE`)

```python
def select_pre_event_issuance(issuances, event_utc):
    """Return the latest outlook cycle issued before event_utc whose validity covers event_utc."""
    target = datetime.fromisoformat(event_utc.replace("Z", "+00:00"))
    eligible = []
    for item in issuances:
        issue = datetime.fromisoformat(item["issue_utc"].replace("Z", "+00:00"))
        valid = datetime.fromisoformat(item["valid_utc"].replace("Z", "+00:00"))
        expire = datetime.fromisoformat(item["expire_utc"].replace("Z", "+00:00"))
        if issue <= target and valid <= target < expire:
            eligible.append((issue, item))
    if not eligible:
        return None
    eligible.sort(key=lambda pair: pair[0])
    return eligible[-1][1]
```

## 4. Executed synthetic verification demo

```python
def run_outlook_self_checks():
    outer_ring = [[-99.0, 34.0], [-95.0, 34.0], [-95.0, 37.0], [-99.0, 37.0], [-99.0, 34.0]]
    inner_ring = [[-98.0, 35.0], [-96.5, 35.0], [-96.5, 36.2], [-98.0, 36.2], [-98.0, 35.0]]

    # Nested lyr polygons vs mutually exclusive nolyr donut polygon
    spc_lyr = json.dumps({
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "Polygon", "coordinates": [outer_ring]},
                "properties": {"DN": 4, "LABEL": "SLGT", "LABEL2": "Slight Risk", "ISSUE": "202605211300", "VALID": "202605211300", "EXPIRE": "202605221200"},
            },
            {
                "type": "Feature",
                "geometry": {"type": "Polygon", "coordinates": [inner_ring]},
                "properties": {"DN": 5, "LABEL": "ENH", "LABEL2": "Enhanced Risk", "ISSUE": "202605211300", "VALID": "202605211300", "EXPIRE": "202605221200"},
            },
        ],
    })
    spc_nolyr = json.dumps({
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "Polygon", "coordinates": [outer_ring, inner_ring]},
                "properties": {"DN": 4, "LABEL": "SLGT", "LABEL2": "Slight Risk", "ISSUE": "202605211300", "VALID": "202605211300", "EXPIRE": "202605221200"},
            },
            {
                "type": "Feature",
                "geometry": {"type": "Polygon", "coordinates": [inner_ring]},
                "properties": {"DN": 5, "LABEL": "ENH", "LABEL2": "Enhanced Risk", "ISSUE": "202605211300", "VALID": "202605211300", "EXPIRE": "202605221200"},
            },
        ],
    })

    parsed_lyr = parse_outlook_geojson(spc_lyr, "spc_day1_cat")
    parsed_nolyr = parse_outlook_geojson(spc_nolyr, "spc_day1_cat")

    # Point inside inner ENH (-97.2, 35.5), inside SLGT donut (-95.5, 35.5), and outside (-101.0, 35.5)
    for use_shp in (True, False):
        r_enh_lyr = lookup_point_risk(-97.2, 35.5, parsed_lyr, mode="lyr", use_shapely=use_shp)
        r_enh_nolyr = lookup_point_risk(-97.2, 35.5, parsed_nolyr, mode="nolyr", use_shapely=use_shp)
        r_slgt = lookup_point_risk(-95.5, 35.5, parsed_nolyr, mode="nolyr", use_shapely=use_shp)
        r_out = lookup_point_risk(-101.0, 35.5, parsed_nolyr, mode="nolyr", use_shapely=use_shp)
        assert r_enh_lyr["matched_tiers"] == ["SLGT", "ENH"] and r_enh_lyr["highest_label"] == "ENH"
        assert r_enh_nolyr["matched_tiers"] == ["ENH"] and r_enh_nolyr["overlap_warning"] is False
        assert r_slgt["matched_tiers"] == ["SLGT"] and r_slgt["highest_dn"] == 4
        assert r_out["matched_tiers"] == [] and r_out["highest_label"] == "NONE"

    # WPC ERO placeholder Point guard
    wpc_none = json.dumps({
        "type": "FeatureCollection",
        "features": [{
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [-97.0, 38.0]},
            "properties": {"dn": 0, "OUTLOOK": "None Expected", "VALID_TIME": "12Z 12/08/26 - 12Z 12/09/26"},
        }],
    })
    parsed_wpc = parse_outlook_geojson(wpc_none, "wpc_ero_day1")
    assert parsed_wpc["polygon_count"] == 0 and parsed_wpc["placeholder_count"] == 1
    assert lookup_point_risk(-97.0, 38.0, parsed_wpc)["highest_label"] == "NONE"

    # Pre-event issuance selection (event at 17:45Z should pick 1630Z cycle, not 2000Z)
    cycles = [
        {"cycle": "1300Z", "issue_utc": "2026-05-21T12:55:00Z", "valid_utc": "2026-05-21T13:00:00Z", "expire_utc": "2026-05-22T12:00:00Z"},
        {"cycle": "1630Z", "issue_utc": "2026-05-21T16:28:00Z", "valid_utc": "2026-05-21T16:30:00Z", "expire_utc": "2026-05-22T12:00:00Z"},
        {"cycle": "2000Z", "issue_utc": "2026-05-21T19:58:00Z", "valid_utc": "2026-05-21T20:00:00Z", "expire_utc": "2026-05-22T12:00:00Z"},
    ]
    picked = select_pre_event_issuance(cycles, "2026-05-21T17:45:00Z")
    assert picked["cycle"] == "1630Z"
    return {
        "lyr_inner_tiers": r_enh_lyr["matched_tiers"],
        "nolyr_inner_tiers": r_enh_nolyr["matched_tiers"],
        "wpc_placeholder_count": parsed_wpc["placeholder_count"],
        "picked_cycle": picked["cycle"],
    }


if __name__ == "__main__":
    print(run_outlook_self_checks())
```

Verified local execution output (`Python 3.14.0` / `shapely 2.1.2` + pure-Python fallback, synthetic fixtures): `{'lyr_inner_tiers': ['SLGT', 'ENH'], 'nolyr_inner_tiers': ['ENH'], 'wpc_placeholder_count': 1, 'picked_cycle': '1630Z'}`, confirming exact parity between `shapely` and the ray-casting hole-aware fallback, `Point` placeholder separation, and pre-event cycle selection.

## Verification status of this file

| Item | Label | Check |
| --- | --- | --- |
| SPC `lyr`/`nolyr` & WPC placeholder GeoJSON parser | Documented (synthetic fixture verified) | Local Python 3.14 / `shapely 2.1.2`, December 10, 2026 |
| Hole-aware point-in-polygon (`shapely` + pure-Python fallback) | Documented (parity cross-checked) | Local Python 3.14 / `shapely 2.1.2`, December 10, 2026 |
| Live SPC / WPC / MapServer HTTP endpoints | Documented (Dec 8 checks preserved in sibling ref) | See [outlook sources](outlook-sources.md) |
