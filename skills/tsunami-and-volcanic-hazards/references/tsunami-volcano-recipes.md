# Tsunami bulletins, NDBC DART detiding, and USGS HANS/FDSN recipes

Standalone Python recipes (`numpy` + stdlib `xml.etree.ElementTree`, `json`) for parsing NOAA NTWC/PTWC Atom and `PAAQCAP.xml` CAP 1.2 tsunami alerts, decoding NOAA NDBC `.dart` tsunameter files (`T=1/2/3` sampling regimes and `9999.000` sentinels) with harmonic tidal detiding to isolate centimeter-scale tsunami waves from `~4,195 m` ocean depth, separating USGS HANS Aviation Color Codes from Ground Volcano Alert Levels, and parsing USGS FDSN Earthquake `tsunami` trigger flags. See [tsunami and volcanic hazard sources](tsunami-volcano-sources.md) for live feed endpoints and verified samples.

## 1. NTWC/PTWC Atom (`PAAQAtom.xml`) & CAP 1.2 (`PAAQCAP.xml`) parser

NTWC/PTWC Information Statements use `severity="Minor"` while carrying structured seismic/tsunami parameters inside `<parameter>` tags (`EventLocationName`, `EventPreliminaryMagnitude`, `EventDepth`, `EventLatLon`, `EventOriginTime`). Always extract `<parameter>` pairs rather than relying only on Atom feed titles.

```python
import xml.etree.ElementTree as ET

ATOM_NS = "http://www.w3.org/2005/Atom"
CAP_NS = "urn:oasis:names:tc:emergency:cap:1.2"


def parse_tsunami_atom(atom_xml):
    """Parse NTWC PAAQAtom.xml / PTWC PHEBAtom.xml entries and linked CAP URLs."""
    root = ET.fromstring(atom_xml)
    entries = []
    for entry in root.findall(f"{{{ATOM_NS}}}entry"):
        cap_href = None
        for link in entry.findall(f"{{{ATOM_NS}}}link"):
            href = link.attrib.get("href", "")
            ltype = link.attrib.get("type", "")
            if "cap" in ltype.lower() or href.endswith("CAP.xml"):
                cap_href = href
                break
        id_el = entry.find(f"{{{ATOM_NS}}}id")
        title_el = entry.find(f"{{{ATOM_NS}}}title")
        upd_el = entry.find(f"{{{ATOM_NS}}}updated")
        entries.append({
            "id": id_el.text.strip() if id_el is not None and id_el.text else None,
            "title": title_el.text.strip() if title_el is not None and title_el.text else None,
            "updated": upd_el.text.strip() if upd_el is not None and upd_el.text else None,
            "cap_url": cap_href,
        })
    return entries


def parse_tsunami_cap(cap_xml):
    """Decode NTWC/PTWC CAP 1.2 XML bulletin and tsunami seismic <parameter> fields."""
    root = ET.fromstring(cap_xml)
    ns = root.tag[1:].split("}", 1)[0] if root.tag.startswith("{") else CAP_NS

    def txt(parent, tag):
        el = parent.find(f"{{{ns}}}{tag}")
        return el.text.strip() if el is not None and el.text else None

    info = root.find(f"{{{ns}}}info")
    params = {}
    areas = []
    if info is not None:
        for prm in info.findall(f"{{{ns}}}parameter"):
            vn = txt(prm, "valueName")
            vv = txt(prm, "value")
            if vn:
                params[vn] = vv
        for area in info.findall(f"{{{ns}}}area"):
            areas.append(txt(area, "areaDesc"))

    return {
        "identifier": txt(root, "identifier"),
        "sender": txt(root, "sender"),
        "sent": txt(root, "sent"),
        "msgType": txt(root, "msgType"),
        "event": txt(info, "event") if info is not None else None,
        "severity": txt(info, "severity") if info is not None else None,
        "urgency": txt(info, "urgency") if info is not None else None,
        "certainty": txt(info, "certainty") if info is not None else None,
        "headline": txt(info, "headline") if info is not None else None,
        "parameters": params,
        "areas": [a for a in areas if a],
    }
```

## 2. NDBC `.dart` parser (`T=1/2/3` sampling regimes, `9999.000` guard) & harmonic detiding

NDBC DART `.dart` files store `#YY MM DD hh mm ss T HEIGHT` with bottom-pressure-derived water-column depth in meters (`~4,195 m`), missing sentinel `'9999.000'`, and sampling code `T` (`1` = 15-min standard, `2` = 1-min transition/event, `3` = 15-sec triggered event mode). Never report raw `~4,195 m` depth or `~3–4 m` astronomical tide as tsunami amplitude without detiding first.

```python
from datetime import datetime, timezone
import numpy as np

# Primary semidiurnal & diurnal tidal periods in seconds
TIDAL_PERIODS_SEC = {
    "M2": 12.4206012 * 3600.0,
    "S2": 12.0000000 * 3600.0,
    "K1": 23.9344696 * 3600.0,
    "O1": 25.8193417 * 3600.0,
}

DART_SAMPLING_MODES = {
    1: "standard_15min",
    2: "event_or_transition_1min",
    3: "triggered_15sec",
}


def parse_ndbc_dart(dart_text):
    """Parse NDBC .dart text into UTC times, T-mode arrays, and NaN-masked depths (m)."""
    times_iso, epochs_sec, t_codes, heights = [], [], [], []
    missing_count = 0
    regime_counts = {1: 0, 2: 0, 3: 0, "other": 0}

    for line in dart_text.splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        parts = s.split()
        if len(parts) < 8:
            continue
        yy, mo, dd, hh, mm, ss = (int(parts[i]) for i in range(6))
        t_code = int(parts[6])
        h_raw = float(parts[7])
        dt = datetime(yy, mo, dd, hh, mm, ss, tzinfo=timezone.utc)

        if t_code in regime_counts:
            regime_counts[t_code] += 1
        else:
            regime_counts["other"] += 1

        if h_raw >= 9999.0:
            missing_count += 1
            h_val = float("nan")
        else:
            h_val = h_raw

        times_iso.append(dt.isoformat().replace("+00:00", "Z"))
        epochs_sec.append(dt.timestamp())
        t_codes.append(t_code)
        heights.append(h_val)

    return {
        "row_count": len(heights),
        "missing_count": missing_count,
        "regime_counts": regime_counts,
        "times_utc": times_iso,
        "epochs_sec": np.asarray(epochs_sec, dtype=float),
        "t_codes": np.asarray(t_codes, dtype=int),
        "heights_m": np.asarray(heights, dtype=float),
    }


def detide_dart_series(epochs_sec, heights_m, t_codes, min_fit_points=48):
    """Fit M2/S2/K1/O1 + mean depth on valid T=1 background points and subtract tide."""
    t_rel = epochs_sec - epochs_sec[0]
    valid = np.isfinite(heights_m)
    fit_mask = valid & (t_codes == 1)
    if np.count_nonzero(fit_mask) < min_fit_points:
        fit_mask = valid

    def _design_matrix(t_arr):
        cols = [np.ones_like(t_arr)]
        for period in TIDAL_PERIODS_SEC.values():
            omega = 2.0 * np.pi / period
            cols.append(np.cos(omega * t_arr))
            cols.append(np.sin(omega * t_arr))
        return np.column_stack(cols)

    a_fit = _design_matrix(t_rel[fit_mask])
    coef, _, _, _ = np.linalg.lstsq(a_fit, heights_m[fit_mask], rcond=None)
    tide_pred = _design_matrix(t_rel) @ coef
    residual_m = np.where(valid, heights_m - tide_pred, np.nan)
    return {
        "mean_depth_m": round(float(coef[0]), 3),
        "tide_pred_m": tide_pred,
        "residual_m": residual_m,
        "max_abs_residual_m": round(float(np.nanmax(np.abs(residual_m))), 4) if np.any(valid) else None,
    }
```

## 3. USGS HANS Volcano Alerts (`alert_level` vs `color_code`) & USGS FDSN Earthquake parser

USGS HANS carries two independent scales: **Ground Volcano Alert Level** (`NORMAL`/`ADVISORY`/`WATCH`/`WARNING`) and **Aviation Color Code** (`GREEN`/`YELLOW`/`ORANGE`/`RED`). USGS FDSN `tsunami=1` reflects rapid seismic tsunami-potential screening, not confirmed shoreline inundation.

```python
import json

HANS_GROUND_RANK = {"UNASSIGNED": 0, "NORMAL": 1, "ADVISORY": 2, "WATCH": 3, "WARNING": 4}
HANS_AVIATION_RANK = {"UNASSIGNED": 0, "GREEN": 1, "YELLOW": 2, "ORANGE": 3, "RED": 4}


def parse_usgs_hans(json_text):
    """Parse USGS HANS getElevatedVolcanoes / getMonitoredVolcanoes JSON cleanly."""
    items = json.loads(json_text)
    rows = []
    for v in items:
        alert = (v.get("alert_level") or "UNASSIGNED").upper()
        color = (v.get("color_code") or "UNASSIGNED").upper()
        rows.append({
            "vnum": v.get("vnum"),
            "volcano_name": v.get("volcano_name"),
            "obs_abbr": v.get("obs_abbr"),
            "ground_alert_level": alert,
            "ground_rank": HANS_GROUND_RANK.get(alert, 0),
            "aviation_color_code": color,
            "aviation_rank": HANS_AVIATION_RANK.get(color, 0),
            "sent_utc": v.get("sent_utc"),
            "notice_url": v.get("notice_url"),
        })
    return sorted(rows, key=lambda r: (r["aviation_rank"], r["ground_rank"]), reverse=True)


def parse_usgs_fdsn_geojson(geojson_text):
    """Parse USGS FDSN earthquake GeoJSON, converting epoch-ms UTC and labeling tsunami flag."""
    fc = json.loads(geojson_text)
    events = []
    for feat in fc.get("features", []):
        p = feat.get("properties") or {}
        coords = (feat.get("geometry") or {}).get("coordinates") or [None, None, None]
        t_ms = p.get("time")
        origin_utc = (
            datetime.fromtimestamp(float(t_ms) / 1000.0, tz=timezone.utc).isoformat().replace("+00:00", "Z")
            if t_ms is not None
            else None
        )
        t_flag = int(p.get("tsunami") or 0)
        events.append({
            "id": feat.get("id"),
            "mag": p.get("mag"),
            "magType": p.get("magType"),
            "place": p.get("place"),
            "origin_utc": origin_utc,
            "lon": coords[0],
            "lat": coords[1],
            "depth_km": coords[2],
            "tsunami_flag": t_flag,
            "tsunami_note": (
                "Initial seismic tsunami-potential screening flag (verify CAP bulletins & DART/tide gauges)"
                if t_flag == 1
                else "No seismic tsunami flag triggered"
            ),
        })
    return events
```

## 4. Executed synthetic verification demo

```python
def run_tsunami_volcano_self_checks():
    # 1. NTWC PAAQAtom -> PAAQCAP XML parsing
    paaq_atom = """<?xml version="1.0" encoding="UTF-8"?>
    <feed xmlns="http://www.w3.org/2005/Atom">
      <entry>
        <id>urn:uuid:paaq-1-tpjows</id>
        <title>Tsunami Information Statement: Haines, Alaska</title>
        <updated>2026-12-04T23:55:43Z</updated>
        <link type="application/cap+xml" href="https://www.tsunami.gov/events/PAAQ/2026/12/04/tpjows/1/WEAK53/PAAQCAP.xml"/>
      </entry>
    </feed>"""
    atom_entries = parse_tsunami_atom(paaq_atom)
    assert atom_entries[0]["cap_url"].endswith("PAAQCAP.xml")

    paaq_cap = """<?xml version="1.0" encoding="UTF-8"?>
    <alert xmlns="urn:oasis:names:tc:emergency:cap:1.2">
      <identifier>PAAQ-1-tpjows</identifier>
      <sender>ntwc@noaa.gov</sender>
      <sent>2026-12-04T23:55:43Z</sent>
      <msgType>Alert</msgType>
      <info>
        <event>Tsunami Information</event>
        <urgency>Unknown</urgency>
        <severity>Minor</severity>
        <certainty>Unlikely</certainty>
        <headline>Tsunami Information Statement Number 1</headline>
        <parameter><valueName>EventLocationName</valueName><value>25 miles SW of Haines, Alaska</value></parameter>
        <parameter><valueName>EventPreliminaryMagnitude</valueName><value>4.0</value></parameter>
        <parameter><valueName>EventPreliminaryMagnitudeType</valueName><value>Mwp</value></parameter>
        <parameter><valueName>EventDepth</valueName><value>33 km</value></parameter>
        <parameter><valueName>EventLatLon</valueName><value>59.100,-136.100</value></parameter>
        <area><areaDesc>Alaska Coastal Areas</areaDesc></area>
      </info>
    </alert>"""
    cap = parse_tsunami_cap(paaq_cap)
    assert cap["identifier"] == "PAAQ-1-tpjows" and cap["severity"] == "Minor"
    assert cap["parameters"]["EventPreliminaryMagnitude"] == "4.0"

    # 2. Synthetic 48-hour NDBC DART record (4195.5 m mean + 1.2 m M2 + 0.5 m K1 + 0.080 m tsunami pulse + 9999.000)
    from datetime import timedelta
    t0 = datetime(2026, 12, 7, 0, 0, 0, tzinfo=timezone.utc)
    lines = ["#YY MM DD hh mm ss T HEIGHT", "#yr mo dy hr mn s - m"]
    for i in range(192):  # 48h at 15-min T=1
        dt = t0 + timedelta(minutes=15 * i)
        sec = 900.0 * i
        tide = 4195.5 + 1.2 * np.cos(2 * np.pi * sec / TIDAL_PERIODS_SEC["M2"]) + 0.5 * np.sin(2 * np.pi * sec / TIDAL_PERIODS_SEC["K1"])
        lines.append(f"{dt.year} {dt.month:02d} {dt.day:02d} {dt.hour:02d} {dt.minute:02d} 00 1 {tide:.3f}")
    # Inject triggered T=2, T=3 tsunami pulse (+0.080 m) and one 9999.000 missing sentinel
    for k, (t_code, pulse) in enumerate([(2, 0.030), (3, 0.080), (3, 0.060), (2, 9999.000)]):
        dt = t0 + timedelta(hours=48, seconds=15 * k)
        sec = (dt - t0).total_seconds()
        if pulse >= 9999.0:
            h = 9999.0
        else:
            h = 4195.5 + 1.2 * np.cos(2 * np.pi * sec / TIDAL_PERIODS_SEC["M2"]) + 0.5 * np.sin(2 * np.pi * sec / TIDAL_PERIODS_SEC["K1"]) + pulse
        lines.append(f"{dt.year} {dt.month:02d} {dt.day:02d} {dt.hour:02d} {dt.minute:02d} {dt.second:02d} {t_code} {h:.3f}")

    dart = parse_ndbc_dart("\n".join(lines))
    assert dart["row_count"] == 196 and dart["missing_count"] == 1
    assert dart["regime_counts"] == {1: 192, 2: 2, 3: 2, "other": 0}
    detided = detide_dart_series(dart["epochs_sec"], dart["heights_m"], dart["t_codes"])
    assert abs(detided["mean_depth_m"] - 4195.5) < 0.01
    assert abs(detided["max_abs_residual_m"] - 0.08) < 0.005

    # 3. USGS HANS & FDSN
    hans = parse_usgs_hans(json.dumps([
        {"vnum": "332010", "volcano_name": "Kilauea", "obs_abbr": "hvo", "alert_level": "ADVISORY", "color_code": "YELLOW"},
        {"vnum": "311120", "volcano_name": "Great Sitkin", "obs_abbr": "avo", "alert_level": "WATCH", "color_code": "ORANGE"},
    ]))
    assert hans[0]["volcano_name"] == "Great Sitkin"
    assert hans[0]["aviation_color_code"] == "ORANGE" and hans[0]["ground_alert_level"] == "WATCH"

    fdsn = parse_usgs_fdsn_geojson(json.dumps({
        "type": "FeatureCollection",
        "features": [
            {"id": "us6000ufaf", "geometry": {"type": "Point", "coordinates": [-179.9, 51.1, 17.966]}, "properties": {"mag": 5.7, "magType": "mww", "place": "262 km WSW of Adak, Alaska", "time": 1764759588966, "tsunami": 1}},
            {"id": "us6000ufsm", "geometry": {"type": "Point", "coordinates": [-178.4, -18.2, 571.0]}, "properties": {"mag": 6.4, "magType": "mww", "place": "Fiji region", "time": 1764800000000, "tsunami": 0}},
        ],
    }))
    assert fdsn[0]["tsunami_flag"] == 1 and "screening" in fdsn[0]["tsunami_note"]
    assert fdsn[1]["tsunami_flag"] == 0 and fdsn[1]["depth_km"] == 571.0
    return {
        "cap_id": cap["identifier"],
        "dart_regimes": dart["regime_counts"],
        "dart_mean_depth_m": detided["mean_depth_m"],
        "dart_peak_residual_m": detided["max_abs_residual_m"],
        "hans_top": f"{hans[0]['volcano_name']}:{hans[0]['ground_alert_level']}/{hans[0]['aviation_color_code']}",
    }


if __name__ == "__main__":
    print(run_tsunami_volcano_self_checks())
```

Verified local execution output (`Python 3.14.0` / `numpy 2.4.2`, synthetic fixtures): `{'cap_id': 'PAAQ-1-tpjows', 'dart_regimes': {1: 192, 2: 2, 3: 2, 'other': 0}, 'dart_mean_depth_m': 4195.5, 'dart_peak_residual_m': 0.0802, 'hans_top': 'Great Sitkin:WATCH/ORANGE'}`, confirming CAP `<parameter>` decoding, `.dart` `9999.000` NaN masking, `T=1/2/3` regime tracking, exact recovery of a `0.080 m` tsunami wave (`0.0802 m` residual) above `4195.5 m` mean depth + tide, and independent HANS/FDSN tier decoding.

## Verification status of this file

| Item | Label | Check |
| --- | --- | --- |
| NTWC/PTWC Atom & CAP 1.2 XML parser | Documented (synthetic fixture verified) | Local Python 3.14, December 10, 2026 |
| NDBC `.dart` `T=1/2/3` parser & harmonic detiding | Documented (synthetic tidal + pulse verified) | Local Python 3.14 / `numpy 2.4.2`, December 10, 2026 |
| USGS HANS & FDSN Earthquake GeoJSON parsers | Documented (synthetic fixture verified) | Local Python 3.14, December 10, 2026 |
| Live NTWC / DART `46409` / HANS / FDSN / Hazel feeds | Documented (Dec 8 checks preserved in sibling ref) | See [tsunami and volcano sources](tsunami-volcano-sources.md) |
