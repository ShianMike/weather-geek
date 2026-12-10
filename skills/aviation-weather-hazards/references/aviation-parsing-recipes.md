# Aviation weather hazard parsing and altitude normalization recipes

Standalone pure-Python (`stdlib`) recipes for decoding NOAA AWC `TAF` JSON, reconciling `100×` flight-level vs. MSL-feet conventions across `G-AIRMET`, `AIRSIGMET`, `ISIGMET`, live `PIREP` GeoJSON, and historical IEM `PIREP` CSV, and guarding against the discontinued `windtemp` endpoint (`SCN26-47` NAM retirement) and `HTTP 204` empty `mis` responses. See [aviation hazard sources](aviation-hazard-sources.md) for verified AWC and IEM endpoint checks.

## 1. `SCN26-47` `windtemp` discontinuation guard & ECCC `FXCN06` winds-aloft decoder

AWC discontinued `/api/data/windtemp` (`HTTP 400`) following the **November 3, 2026 retirement of the NAM model (`SCN26-47`)**. Reject `windtemp` queries explicitly and direct North American upper-wind table lookups to ECCC's `FXCN06` stream (`DDSS±TT` 6-digit encoding, where `9900` = light & variable and `DD >= 51` encodes speeds `>= 100 kt`).

```python
import re

AWC_BASE = "https://aviationweather.gov/api/data"


class DiscontinuedEndpointError(RuntimeError):
    """Raised when querying a retired AWC endpoint such as windtemp (SCN26-47)."""


def guard_awc_endpoint(endpoint):
    """Return safe AWC URL or raise DiscontinuedEndpointError for retired windtemp."""
    ep = endpoint.strip().lstrip("/").lower()
    if ep == "windtemp":
        raise DiscontinuedEndpointError(
            "AWC /api/data/windtemp is discontinued (HTTP 400, SCN26-47 Nov 3 2026 NAM retirement); "
            "use ECCC FXCN06 winds-aloft bulletins or upper-air soundings instead."
        )
    return f"{AWC_BASE}/{ep}"


def handle_awc_response(status_code, body_text):
    """Handle HTTP 204 empty responses (e.g. AWC /api/data/mis) cleanly."""
    if status_code == 204 or not (body_text or "").strip():
        return []
    if status_code == 400 and "SCN26-47" in body_text:
        raise DiscontinuedEndpointError(body_text.strip())
    return body_text


def decode_fd_wind_group(group_str, altitude_ft=None):
    """Decode a 4- or 6-digit FD/FXCN06 wind-temp group ('731960', '9900', '2815+02')."""
    s = (group_str or "").strip()
    m = re.fullmatch(r"(\d{2})(\d{2})([+-]?\d{2})?", s)
    if not m:
        raise ValueError(f"Unrecognized FD wind group: {group_str!r}")
    dd, ss, tt = int(m.group(1)), int(m.group(2)), m.group(3)

    if dd == 99 and ss == 0:
        wind_dir_deg, wind_kt, light_var = None, 0, True
    elif dd >= 51:
        wind_dir_deg = (dd - 50) * 10
        wind_kt = ss + 100
        light_var = False
    else:
        wind_dir_deg = dd * 10
        wind_kt = ss
        light_var = False

    temp_c = None
    if tt is not None:
        if tt[0] in ("+", "-"):
            temp_c = int(tt)
        elif altitude_ft is not None and altitude_ft > 24000:
            # Above 24,000 ft FD tables omit the leading minus sign because temps are negative
            temp_c = -int(tt)
        else:
            temp_c = int(tt)

    return {
        "raw": s,
        "wind_dir_deg": wind_dir_deg,
        "wind_kt": wind_kt,
        "light_and_variable": light_var,
        "temp_c": temp_c,
    }
```

## 2. AWC `TAF` JSON parser & FAA Flight-Category classifier

```python
import json
from datetime import datetime, timezone


def _parse_visib_sm(raw_vis):
    if raw_vis is None:
        return None
    if isinstance(raw_vis, (int, float)):
        return float(raw_vis)
    s = str(raw_vis).strip().upper().replace("SM", "")
    if s.startswith("P") or s.endswith("+"):
        return float(s.lstrip("P").rstrip("+"))
    if " " in s and "/" in s:
        whole, frac = s.split(" ", 1)
        num, den = frac.split("/", 1)
        return float(whole) + float(num) / float(den)
    if "/" in s:
        num, den = s.split("/", 1)
        return float(num) / float(den)
    return float(s)


def _lowest_ceiling_ft(clouds):
    ceilings = [
        int(c["base"])
        for c in (clouds or [])
        if c.get("cover") in ("BKN", "OVC", "VV") and c.get("base") is not None
    ]
    return min(ceilings) if ceilings else None


def classify_faa_flight_category(ceiling_ft, visib_sm):
    """Classify FAA LIFR / IFR / MVFR / VFR from ceiling (ft AGL) and visibility (SM)."""
    if (ceiling_ft is not None and ceiling_ft < 500) or (visib_sm is not None and visib_sm < 1.0):
        return "LIFR"
    if (ceiling_ft is not None and ceiling_ft < 1000) or (visib_sm is not None and visib_sm < 3.0):
        return "IFR"
    if (ceiling_ft is not None and ceiling_ft <= 3000) or (visib_sm is not None and visib_sm <= 5.0):
        return "MVFR"
    return "VFR"


def parse_awc_taf_json(json_text):
    """Parse AWC /api/data/taf?format=json forecasts and compute FAA flight categories."""
    items = json.loads(json_text)
    out = []
    for taf in items:
        groups = []
        for fc in taf.get("fcsts", []):
            ceil = _lowest_ceiling_ft(fc.get("clouds"))
            vis = _parse_visib_sm(fc.get("visib"))
            groups.append({
                "change": fc.get("fcstChange") or "BASE",
                "timeFrom": fc.get("timeFrom"),
                "timeTo": fc.get("timeTo"),
                "wdir": fc.get("wdir"),
                "wspd_kt": fc.get("wspd"),
                "wgst_kt": fc.get("wgst"),
                "visib_sm": vis,
                "ceiling_ft_agl": ceil,
                "flt_cat": classify_faa_flight_category(ceil, vis),
            })
        out.append({
            "icaoId": taf.get("icaoId"),
            "issueTime": taf.get("issueTime"),
            "validTimeFrom": taf.get("validTimeFrom"),
            "validTimeTo": taf.get("validTimeTo"),
            "rawTAF": taf.get("rawTAF"),
            "groups": groups,
        })
    return out
```

## 3. Unified `G-AIRMET` (`FL`) vs. `SIGMET`/`ISIGMET` (`ft`) altitude normalizer (`100×` guard)

`G-AIRMET` encodes `base`/`top` as **string flight levels** (`'300'` = `30,000 ft`), whereas `airsigmet` and `isigmet` GeoJSON encode numeric **feet MSL** (`15000` = `15,000 ft`). Never compare them without converting both to feet MSL and Flight Level (`FL`).

```python
def normalize_altitude_ft(raw_val, source_kind):
    """Normalize altitude across gairmet ('300' FL) vs sigmet/isigmet (15000 ft) vs pirep."""
    if raw_val is None or str(raw_val).strip() == "":
        return (None, "unspecified")
    s = str(raw_val).strip().upper()
    if s in ("SFC", "GND", "0", "000"):
        return (0, "surface")
    if s == "FZL":
        return (None, "freezing_level")

    val = float(s)
    if source_kind == "gairmet":
        return (int(round(val * 100.0)), "ft_msl_from_fl_str")
    if source_kind == "awc_pirep":
        # AWC PIREP GeoJSON fltlvl=290 is in hundreds of feet (FL290 -> 29,000 ft)
        return (int(round(val * 100.0)), "ft_msl_from_fl")
    if source_kind in ("airsigmet", "isigmet", "iem_pirep"):
        # AWC airsigmet/isigmet JSON numeric fields & IEM PIREP CSV 'FL' are already raw feet
        return (int(round(val)), "ft_msl")
    raise ValueError(f"Unknown aviation source_kind: {source_kind!r}")


def parse_awc_advisories_geojson(geojson_text, source_kind):
    """Parse AWC airsigmet, isigmet, or gairmet GeoJSON with unified feet/FL bounds."""
    fc = json.loads(geojson_text)
    rows = []
    for feat in fc.get("features", []):
        p = feat.get("properties") or {}
        if source_kind == "gairmet":
            base_raw, top_raw = p.get("base"), p.get("top")
        else:
            base_raw = p.get("base") if "base" in p else p.get("altitudeLow1")
            top_raw = p.get("top") if "top" in p else p.get("altitudeHi2")
        base_ft, base_note = normalize_altitude_ft(base_raw, source_kind)
        top_ft, top_note = normalize_altitude_ft(top_raw, source_kind)
        rows.append({
            "source_kind": source_kind,
            "hazard": p.get("hazard"),
            "severity": p.get("severity"),
            "fir_id": p.get("firId"),
            "fir_name": p.get("firName"),
            "air_sigmet_id": p.get("seriesId") or p.get("airSigmetId"),
            "valid_from": p.get("validTimeFrom") or p.get("validTime"),
            "valid_to": p.get("validTimeTo") or p.get("expireTime"),
            "base_ft": base_ft,
            "top_ft": top_ft,
            "base_fl": round(base_ft / 100.0, 1) if base_ft is not None else None,
            "top_fl": round(top_ft / 100.0, 1) if top_ft is not None else None,
            "alt_unit_basis": (base_note, top_note),
            "movement_dir": p.get("dir"),
            "movement_spd_kt": p.get("spd"),
            "geometry_type": (feat.get("geometry") or {}).get("type"),
        })
    return rows


def filter_by_fl_corridor(advisories, fl_min, fl_max):
    """Keep advisories overlapping [fl_min, fl_max] (inclusive) using normalized feet."""
    lo_ft, hi_ft = fl_min * 100, fl_max * 100
    matched = []
    for adv in advisories:
        b = 0 if adv["base_ft"] is None else adv["base_ft"]
        t = 999999 if adv["top_ft"] is None else adv["top_ft"]
        if b <= hi_ft and t >= lo_ft:
            matched.append(adv)
    return matched
```

## 4. AWC GeoJSON `PIREP` (`fltlvl=290`) vs. IEM `PIREP` CSV (`FL=30000`) parser

```python
import csv
import io


def parse_awc_pirep_geojson(geojson_text):
    """Parse live AWC /api/data/pirep GeoJSON (fltlvl in hundreds of feet)."""
    fc = json.loads(geojson_text)
    out = []
    for feat in fc.get("features", []):
        p = feat.get("properties") or {}
        coords = (feat.get("geometry") or {}).get("coordinates") or [None, None]
        alt_ft, _ = normalize_altitude_ft(p.get("fltlvl"), "awc_pirep")
        out.append({
            "source": "awc_live_geojson",
            "obs_time": p.get("obsTime"),
            "aircraft": p.get("acType"),
            "alt_ft": alt_ft,
            "fl": int(round(alt_ft / 100.0)) if alt_ft is not None else None,
            "turbulence": p.get("tbInt1"),
            "icing": p.get("icgInt1"),
            "lat": coords[1],
            "lon": coords[0],
            "raw": p.get("rawOb"),
        })
    return out


def parse_iem_pirep_csv(csv_text):
    """Parse historical IEM pireps.php CSV (FL column is already raw feet, e.g. 30000)."""
    reader = csv.DictReader(io.StringIO(csv_text))
    out = []
    for row in reader:
        alt_ft, _ = normalize_altitude_ft(row.get("FL"), "iem_pirep")
        out.append({
            "source": "iem_archive_csv",
            "obs_time": row.get("VALID"),
            "aircraft": row.get("AIRCRAFT"),
            "alt_ft": alt_ft,
            "fl": int(round(alt_ft / 100.0)) if alt_ft is not None else None,
            "turbulence": row.get("TURBULENCE"),
            "icing": row.get("ICING"),
            "lat": float(row["LAT"]) if row.get("LAT") else None,
            "lon": float(row["LON"]) if row.get("LON") else None,
            "raw": row.get("REPORT"),
        })
    return out
```

## 5. Executed synthetic verification demo

```python
def run_aviation_self_checks():
    # 1. SCN26-47 windtemp guard, HTTP 204 mis handler, & FXCN06 winds-aloft decoder
    try:
        guard_awc_endpoint("windtemp")
        raise AssertionError("windtemp should raise DiscontinuedEndpointError")
    except DiscontinuedEndpointError as exc:
        assert "SCN26-47" in str(exc)
    assert handle_awc_response(204, "") == []

    fd_hi = decode_fd_wind_group("731960", altitude_ft=34000)
    assert fd_hi["wind_dir_deg"] == 230 and fd_hi["wind_kt"] == 119 and fd_hi["temp_c"] == -60
    fd_lv = decode_fd_wind_group("9900+05", altitude_ft=6000)
    assert fd_lv["light_and_variable"] is True and fd_lv["wind_kt"] == 0 and fd_lv["temp_c"] == 5

    # 2. AWC TAF JSON + FAA flight category
    taf_json = json.dumps([{
        "icaoId": "KJFK",
        "issueTime": "2026-12-08T11:20:00Z",
        "validTimeFrom": 1765195200,
        "validTimeTo": 1765303200,
        "rawTAF": "TAF KJFK 081120Z 0812/0918 31012G20KT P6SM SKC",
        "fcsts": [
            {"fcstChange": None, "wdir": 310, "wspd": 12, "wgst": 20, "visib": "6+", "clouds": [{"cover": "SKC"}]},
            {"fcstChange": "TEMPO", "wdir": 320, "wspd": 15, "visib": "2", "clouds": [{"cover": "BKN", "base": 800}]},
        ],
    }])
    tafs = parse_awc_taf_json(taf_json)
    assert tafs[0]["groups"][0]["flt_cat"] == "VFR"
    assert tafs[0]["groups"][1]["flt_cat"] == "IFR"

    # 3. 100x vertical unit reconciliation across isigmet, airsigmet, & gairmet
    isig = parse_awc_advisories_geojson(json.dumps({
        "type": "FeatureCollection",
        "features": [{
            "type": "Feature",
            "geometry": {"type": "Polygon", "coordinates": [[[112, -8], [114, -8], [114, -6], [112, -6], [112, -8]]]},
            "properties": {"firId": "WAAF", "firName": "UJUNG PANDANG", "hazard": "VA", "base": 0, "top": 15000, "dir": "W", "spd": 15},
        }],
    }), "isigmet")
    gair = parse_awc_advisories_geojson(json.dumps({
        "type": "FeatureCollection",
        "features": [{
            "type": "Feature",
            "geometry": {"type": "Polygon", "coordinates": [[[-106, 38], [-104, 38], [-104, 41], [-106, 41], [-106, 38]]]},
            "properties": {"hazard": "TURB-HI", "severity": "MOD", "base": "300", "top": "400"},
        }],
    }), "gairmet")
    assert isig[0]["base_ft"] == 0 and isig[0]["top_ft"] == 15000
    assert gair[0]["base_ft"] == 30000 and gair[0]["top_ft"] == 40000
    assert len(filter_by_fl_corridor(isig + gair, 280, 360)) == 1  # Only G-AIRMET matches FL280-360

    # 4. Live AWC PIREP (fltlvl=290) vs IEM CSV PIREP (FL=30000)
    awc_p = parse_awc_pirep_geojson(json.dumps({
        "type": "FeatureCollection",
        "features": [{
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [-104.67, 39.86]},
            "properties": {"obsTime": 1765202000, "acType": "B737", "fltlvl": 290, "tbInt1": "NEG", "rawOb": "PUB UA ..."},
        }],
    }))
    iem_p = parse_iem_pirep_csv(
        "VALID,URGENT,AIRCRAFT,REPORT,ICING,TURBULENCE,ATRCC,PRODUCT_ID,FL,LAT,LON\n"
        "202612080000,F,B739,DEN UA /OV ...,NEG,NEG,ZDV,123,30000,40.1186,-103.4270\n"
    )
    assert awc_p[0]["alt_ft"] == 29000 and awc_p[0]["fl"] == 290
    assert iem_p[0]["alt_ft"] == 30000 and iem_p[0]["fl"] == 300
    return {
        "fd_hi_kt": fd_hi["wind_kt"],
        "fd_hi_temp_c": fd_hi["temp_c"],
        "taf_cats": [g["flt_cat"] for g in tafs[0]["groups"]],
        "gair_ft_bounds": (gair[0]["base_ft"], gair[0]["top_ft"]),
        "pirep_fls": (awc_p[0]["fl"], iem_p[0]["fl"]),
    }


if __name__ == "__main__":
    print(run_aviation_self_checks())
```

Verified local execution output (`Python 3.14.0`, synthetic fixtures): `{'fd_hi_kt': 119, 'fd_hi_temp_c': -60, 'taf_cats': ['VFR', 'IFR'], 'gair_ft_bounds': (30000, 40000), 'pirep_fls': (290, 300)}`, confirming `SCN26-47` rejection of `windtemp`, `204` empty `mis` handling, `FXCN06` >100 kt decoding (`731960`), FAA flight category transitions, and `G-AIRMET`/`SIGMET`/`PIREP` altitude normalization.

## Verification status of this file

| Item | Label | Check |
| --- | --- | --- |
| `SCN26-47` `windtemp` guard & `FXCN06` decoder | Documented (synthetic fixture verified) | Local Python 3.14, December 10, 2026 |
| AWC `TAF`, `SIGMET`/`G-AIRMET` altitude normalizer, & `PIREP` parsers | Documented (synthetic fixture verified) | Local Python 3.14, December 10, 2026 |
| Live AWC API & IEM archive CSV responses | Documented (Dec 8–9 checks preserved in sibling ref) | See [aviation hazard sources](aviation-hazard-sources.md) |
