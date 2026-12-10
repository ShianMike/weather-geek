# Fire weather outlook and danger index recipes

Standalone Python recipes (`shapely` optional + stdlib) for parsing Canadian CWFIS FWI station CSVs (stripping duplicated headers and honoring literal `NULL` / `CALCSTATUS=0` / `SOG > 0` overwintering suspensions), cross-checking Van Wagner (1987) `ISI`/`BUI`/`FWI`/`DSR` equations, computing **Fosberg FFWI** and **Haines Index** (`low`/`mid`/`high`), and querying **NOAA SPC Fire Weather** GeoJSON (`day1fw_windrh` / `day1fw_dryt`) while guarding against retired/unavailable endpoints. See [fire weather and danger sources](fire-danger-sources.md) for verified checks and endpoints.

## 1. CWFIS FWI CSV parser (`NULL` / `CALCSTATUS=0` / duplicate-header guard) & Van Wagner FWI math

CWFIS `downloads/fwi_obs/current/cwfis_fwi_<YYYYMMDD>.csv` files can repeat the CSV header line twice and emit literal `"NULL"` strings for `BUI`, `ISI`, `FWI`, and `DSR` when snow on ground (`SOG > 0`) or overwintering suspends calculation (`CALCSTATUS=0` or negative). Never coerce `NULL` to `0.0`.

```python
import csv
import io
import math

CWFIS_NUMERIC_COLS = ("TEMP", "RH", "WS", "PRECIP", "SOG", "FFMC", "DMC", "DC", "ISI", "BUI", "FWI", "DSR")


def _cwfis_float(raw):
    s = (raw or "").strip()
    if s == "" or s.upper() == "NULL":
        return None
    return float(s)


def parse_cwfis_fwi_csv(csv_text):
    """Parse CWFIS daily FWI CSV, stripping duplicate headers and preserving NULLs."""
    lines = [ln for ln in csv_text.splitlines() if ln.strip()]
    if not lines:
        return []
    header_line = lines[0].strip()
    cleaned = [lines[0]]
    for ln in lines[1:]:
        # CWFIS current/ CSVs frequently emit the header line twice consecutively
        if ln.strip() == header_line:
            continue
        cleaned.append(ln)

    reader = csv.DictReader(io.StringIO("\n".join(cleaned)))
    rows = []
    for rec in reader:
        calc_raw = (rec.get("CALCSTATUS") or "").strip()
        calcstatus = int(calc_raw) if calc_raw and calc_raw.lstrip("-").isdigit() else None
        vals = {col.lower(): _cwfis_float(rec.get(col)) for col in CWFIS_NUMERIC_COLS}
        sog = vals.get("sog")
        overwinter_suspended = (calcstatus is not None and calcstatus <= 0) or (sog is not None and sog > 0.0)
        rows.append({
            "name": (rec.get("NAME") or "").strip(),
            "agency": (rec.get("AGENCY") or "").strip(),
            "aes": (rec.get("AES") or "").strip(),
            "wmo": (rec.get("WMO") or "").strip(),
            "calcstatus": calcstatus,
            "calc_active": calcstatus == 1 and not (sog is not None and sog > 0.0),
            "overwinter_or_snow_suspended": overwinter_suspended,
            **vals,
        })
    return rows


def compute_van_wagner_fwi(ffmc, dmc, dc, wind_kmh):
    """Compute Van Wagner (1987) ISI, BUI, FWI, and DSR from FFMC, DMC, DC, and 10-m wind (km/h)."""
    m = 147.2 * (101.0 - float(ffmc)) / (59.5 + float(ffmc))
    f_w = math.exp(0.05039 * float(wind_kmh))
    f_f = 91.9 * math.exp(-0.1386 * m) * (1.0 + (m ** 5.31) / 4.93e7)
    isi = 0.208 * f_w * f_f

    dmc_f, dc_f = float(dmc), float(dc)
    if dmc_f == 0.0 and dc_f == 0.0:
        bui = 0.0
    elif dmc_f <= 0.4 * dc_f:
        bui = 0.8 * dmc_f * dc_f / (dmc_f + 0.4 * dc_f)
    else:
        bui = dmc_f - (1.0 - 0.8 * dc_f / (dmc_f + 0.4 * dc_f)) * (0.92 + (0.0114 * dmc_f) ** 1.7)
    bui = max(bui, 0.0)

    if bui <= 80.0:
        f_d = 0.626 * (bui ** 0.809) + 2.0
    else:
        f_d = 1000.0 / (25.0 + 108.64 * math.exp(-0.023 * bui))
    b = 0.1 * isi * f_d
    fwi = math.exp(2.72 * (0.434 * math.log(b)) ** 0.647) if b > 1.0 else b
    dsr = 0.0272 * (fwi ** 1.77)
    return {
        "ISI": round(isi, 2),
        "BUI": round(bui, 2),
        "FWI": round(fwi, 2),
        "DSR": round(dsr, 2),
    }
```

## 2. Fosberg Fire Weather Index (`FFWI`, Fosberg 1978)

Fosberg `FFWI` captures instantaneous atmospheric drying and wind-driven spread potential (`0–100+` typical range) independently of long-term fuel accumulation.

```python
def compute_fosberg_ffwi(temp_f, rh_pct, wind_mph):
    """Compute Fosberg Fire Weather Index from temperature (degF), RH (%), and wind (mph)."""
    t = float(temp_f)
    rh = max(0.0, min(100.0, float(rh_pct)))
    u = max(0.0, float(wind_mph))

    if rh < 10.0:
        m = 0.03229 + 0.281073 * rh - 0.000578 * rh * t
    elif rh <= 50.0:
        m = 2.22749 + 0.160107 * rh - 0.01478 * t
    else:
        m = 21.0606 + 0.005565 * (rh ** 2) - 0.00035 * rh * t - 0.483199 * rh

    m = max(m, 0.0)
    r = m / 30.0
    eta = 1.0 - 2.0 * r + 1.5 * (r ** 2) - 0.5 * (r ** 3)
    ffwi = (eta * math.sqrt(1.0 + u ** 2)) / 0.3002
    return round(max(0.0, ffwi), 2)


def compute_fosberg_ffwi_si(temp_c, rh_pct, wind_ms):
    """Convenience wrapper accepting degC, RH (%), and 10-m wind (m/s)."""
    return compute_fosberg_ffwi(temp_c * 9.0 / 5.0 + 32.0, rh_pct, wind_ms * 2.236936)
```

## 3. Haines Index (Lower Atmosphere Severity Index, `low` / `mid` / `high`)

The Haines Index (`2–6`) scores lower-tropospheric static stability (`A`: `1–3`) plus dewpoint depression (`B`: `1–3`) using elevation-specific pressure layers (`low`: `950–850 hPa` with `Td850`; `mid`: `850–700 hPa` with `Td850`; `high`: `700–500 hPa` with `Td700`).

```python
HAINES_THRESHOLDS = {
    "low": {"layers": "950-850 hPa (Td850)", "a": (4.0, 8.0), "b": (6.0, 10.0)},
    "mid": {"layers": "850-700 hPa (Td850)", "a": (6.0, 11.0), "b": (6.0, 13.0)},
    "high": {"layers": "700-500 hPa (Td700)", "a": (18.0, 22.0), "b": (15.0, 21.0)},
}

HAINES_RISK = {2: "Very Low", 3: "Very Low", 4: "Low", 5: "Moderate", 6: "High"}


def _score_3tier(val, lo_cut, hi_cut):
    if val < lo_cut:
        return 1
    if val < hi_cut:
        return 2
    return 3


def compute_haines_index(t_low_c, t_high_c, td_moist_c, elevation_variant="mid", t_moist_c=None):
    """Compute Haines Index (2..6) for 'low', 'mid', or 'high' elevation regimes.

    For 'low' (950-850), moisture depression uses T850 - Td850 (pass t_moist_c=T850).
    For 'mid' (850-700) and 'high' (700-500), moisture depression uses t_low_c - td_moist_c.
    """
    var = elevation_variant.lower()
    if var not in HAINES_THRESHOLDS:
        raise ValueError(f"Unsupported Haines variant {elevation_variant!r}")
    spec = HAINES_THRESHOLDS[var]
    lapse_c = float(t_low_c) - float(t_high_c)
    t_for_dd = float(t_moist_c) if t_moist_c is not None else (float(t_high_c) if var == "low" else float(t_low_c))
    dd_c = t_for_dd - float(td_moist_c)

    a_score = _score_3tier(lapse_c, *spec["a"])
    b_score = _score_3tier(dd_c, *spec["b"])
    hi = a_score + b_score
    return {
        "variant": var,
        "layers": spec["layers"],
        "lapse_c": round(lapse_c, 2),
        "dewpoint_depression_c": round(dd_c, 2),
        "A": a_score,
        "B": b_score,
        "haines_index": hi,
        "potential_for_large_fire_growth": HAINES_RISK[hi],
    }
```

## 4. SPC Fire Weather GeoJSON route guard & point-in-polygon lookup

Use `day1fw_windrh.lyr.geojson` / `day1fw_dryt.lyr.geojson` (not `day1otlk_fire.lyr.geojson` which returns `404`, nor `SPC_firewx/MapServer` which returned `HTTP 502` on Dec 8, 2026), and handle `DN=0` `"No Areas"` features cleanly.

```python
import json

SPC_FIRE_BASE = "https://www.spc.noaa.gov/products/fire_wx"
SPC_FIRE_TIERS = {
    0: "No Areas",
    5: "Elevated",
    8: "Critical",
    10: "Extremely Critical",
}


def build_spc_fire_geojson_url(day=1, layer="windrh"):
    """Build live SPC Fire Weather GeoJSON URL while guarding retired/502 routes."""
    if day not in (1, 2):
        raise ValueError("Live GeoJSON feeds cover Day 1 and Day 2 (use day38 archive/page for Days 3-8)")
    norm = layer.lower()
    if norm not in ("windrh", "dryt"):
        raise ValueError(f"Layer must be 'windrh' or 'dryt', got {layer!r}")
    return f"{SPC_FIRE_BASE}/day{day}fw_{norm}.lyr.geojson"


def _point_in_ring(lon, lat, ring):
    inside = False
    n = len(ring)
    if n < 3:
        return False
    j = n - 1
    for i in range(n):
        xi, yi = ring[i][0], ring[i][1]
        xj, yj = ring[j][0], ring[j][1]
        if ((yi > lat) != (yj > lat)) and (
            lon <= (xj - xi) * (lat - yi) / ((yj - yi) if (yj - yi) != 0.0 else 1e-15) + xi
        ):
            inside = not inside
        j = i
    return inside


def parse_spc_fire_geojson(geojson_text, layer="windrh"):
    """Parse SPC Fire Weather GeoJSON, separating DN=0 'No Areas' from active polygons."""
    fc = json.loads(geojson_text)
    areas = []
    no_area_meta = []
    for feat in fc.get("features", []):
        p = feat.get("properties") or {}
        geom = feat.get("geometry")
        gtype = geom.get("type") if isinstance(geom, dict) else None
        dn = int(p.get("DN", 0))
        rec = {
            "layer": layer,
            "dn": dn,
            "label": p.get("LABEL") or SPC_FIRE_TIERS.get(dn, str(dn)),
            "valid_iso": p.get("VALID_ISO") or p.get("VALID"),
            "expire_iso": p.get("EXPIRE_ISO") or p.get("EXPIRE"),
            "forecaster": p.get("FORECASTER"),
            "geometry_type": gtype,
            "geometry": geom,
        }
        if dn == 0 or gtype not in ("Polygon", "MultiPolygon"):
            no_area_meta.append(rec)
        else:
            areas.append(rec)
    return {"layer": layer, "active_areas": sorted(areas, key=lambda r: r["dn"]), "no_area_records": no_area_meta}


def lookup_fire_outlook_point(lon, lat, parsed_fire):
    """Evaluate highest SPC Fire Weather tier at (lon, lat)."""
    matched = []
    for rec in parsed_fire["active_areas"]:
        geom = rec["geometry"]
        coords = geom.get("coordinates") or []
        polys = [coords] if geom.get("type") == "Polygon" else coords
        hit = any(
            poly and _point_in_ring(lon, lat, poly[0]) and not any(_point_in_ring(lon, lat, h) for h in poly[1:])
            for poly in polys
        )
        if hit:
            matched.append(rec)
    if not matched:
        return {"lon": lon, "lat": lat, "dn": 0, "label": "No Areas"}
    top = matched[-1]
    return {"lon": lon, "lat": lat, "dn": top["dn"], "label": top["label"], "valid_iso": top["valid_iso"]}
```

## 5. Executed synthetic verification demo

```python
def run_fire_self_checks():
    # 1. CWFIS duplicate-header + NULL/CALCSTATUS=0/SOG guard
    cwfis_csv = (
        "NAME,AGENCY,AES,WMO,CALCSTATUS,TEMP,RH,WS,PRECIP,SOG,FFMC,DMC,DC,ISI,BUI,FWI,DSR\n"
        "NAME,AGENCY,AES,WMO,CALCSTATUS,TEMP,RH,WS,PRECIP,SOG,FFMC,DMC,DC,ISI,BUI,FWI,DSR\n"
        "ARGENTIA (AUT),NL,8400104,71807,0,12.8,95,25.5,0.0,44.46,36.0,2.3,26.5,NULL,NULL,NULL,NULL\n"
        "KAMLOOPS,BC,1123970,71887,1,29.5,22,25.0,0.0,0.0,87.69,6.55,19.01,10.85,7.04,9.32,1.41\n"
    )
    fwi_rows = parse_cwfis_fwi_csv(cwfis_csv)
    assert len(fwi_rows) == 2
    arg, kam = fwi_rows
    assert arg["overwinter_or_snow_suspended"] is True and arg["fwi"] is None and arg["bui"] is None
    assert kam["calc_active"] is True

    vw = compute_van_wagner_fwi(kam["ffmc"], kam["dmc"], kam["dc"], kam["ws"])
    assert vw == {"ISI": 10.85, "BUI": 7.04, "FWI": 9.32, "DSR": 1.41}

    # 2. Fosberg FFWI & Haines Index
    assert compute_fosberg_ffwi(90.0, 15.0, 20.0) == 53.2
    assert compute_fosberg_ffwi(70.0, 60.0, 5.0) == 7.77
    h_high = compute_haines_index(t_low_c=24.0, t_high_c=11.0, td_moist_c=8.0, elevation_variant="mid")
    assert h_high["haines_index"] == 6 and h_high["potential_for_large_fire_growth"] == "High"
    h_low = compute_haines_index(t_low_c=28.0, t_high_c=22.0, td_moist_c=14.0, elevation_variant="low")
    assert h_low["A"] == 2 and h_low["B"] == 2 and h_low["haines_index"] == 4

    # 3. SPC Fire Weather GeoJSON URL & DN=0 vs active DN=8 lookup
    assert build_spc_fire_geojson_url(1, "windrh").endswith("day1fw_windrh.lyr.geojson")
    no_area = parse_spc_fire_geojson(json.dumps({
        "type": "FeatureCollection",
        "features": [{"type": "Feature", "geometry": None, "properties": {"DN": 0, "LABEL": "No Areas"}}],
    }), "windrh")
    assert lookup_fire_outlook_point(-105.0, 35.0, no_area)["label"] == "No Areas"

    active_fire = parse_spc_fire_geojson(json.dumps({
        "type": "FeatureCollection",
        "features": [{
            "type": "Feature",
            "geometry": {"type": "Polygon", "coordinates": [[[-106, 33], [-102, 33], [-102, 36], [-106, 36], [-106, 33]]]},
            "properties": {"DN": 8, "LABEL": "Critical", "VALID_ISO": "2026-04-15T12:00:00+00:00"},
        }],
    }), "windrh")
    hit = lookup_fire_outlook_point(-104.0, 34.5, active_fire)
    assert hit["dn"] == 8 and hit["label"] == "Critical"
    return {
        "cwfis_rows": len(fwi_rows),
        "argentia_fwi": arg["fwi"],
        "van_wagner_kamloops": vw["FWI"],
        "fosberg_hot_dry": compute_fosberg_ffwi(90.0, 15.0, 20.0),
        "haines_mid": h_high["haines_index"],
        "spc_fire_hit": hit["label"],
    }


if __name__ == "__main__":
    print(run_fire_self_checks())
```

Verified local execution output (`Python 3.14.0`, synthetic fixtures): `{'cwfis_rows': 2, 'argentia_fwi': None, 'van_wagner_kamloops': 9.32, 'fosberg_hot_dry': 53.2, 'haines_mid': 6, 'spc_fire_hit': 'Critical'}`, confirming CWFIS duplicate-header stripping, `CALCSTATUS=0`/`NULL` overwintering protection, Van Wagner (1987) FWI alignment, Fosberg FFWI, Haines Index, and SPC `DN=0` vs active polygon lookup.

## Verification status of this file

| Item | Label | Check |
| --- | --- | --- |
| CWFIS CSV guard & Van Wagner FWI math | Documented (arithmetic + fixture verified) | Local Python 3.14, December 10, 2026 |
| Fosberg FFWI & Haines Index (`low`/`mid`/`high`) | Documented (arithmetic cross-checked) | Local Python 3.14, December 10, 2026 |
| SPC Fire Weather URL guard & polygon lookup | Documented (synthetic fixture verified) | Local Python 3.14, December 10, 2026 |
| Live CWFIS, SPC Fire, & NIFC WFIGS queries | Documented (Dec 8 checks preserved in sibling ref) | See [fire danger sources](fire-danger-sources.md) |
