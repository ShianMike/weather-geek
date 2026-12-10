# Tornado survey and track archive recipes

Standalone pure-Python (`stdlib`) recipes for building NWS DAT FeatureServer Layer 1 queries and decoding surveyed `LineString`/`MultiLineString` geometries (with `stormdate -> starttime` null fallback), parsing SPC `1950-2025_actual_tornadoes.csv` across the `F`-to-`EF` transition with `mag == -9` and `sg` segment guards, and decoding JMA `ichiran.csv` (`cp932` / Shift_JIS) with `-9999`/`-8888` sentinels. See [tornado track archives and verified samples](tornado-sources.md) for live query provenance and byte digests.

## 1. NWS DAT FeatureServer Layer 1 (`Damage Lines SDE`) query & parser

Legacy 2011–2012 DAT features can carry `stormdate: null` while preserving `starttime` (epoch milliseconds UTC). `maxwind` (`mph`) represents a damage-survey estimate, not a direct anemometer measurement.

```python
import json
import math
from datetime import datetime, timezone
from urllib.parse import urlencode

DAT_FEATURE_SERVER = (
    "https://services.dat.noaa.gov/arcgis/rest/services/"
    "nws_damageassessmenttoolkit/DamageViewer/FeatureServer"
)


def build_dat_query_url(layer=1, min_ef=3, where=None, limit=25, out_format="geojson"):
    """Build an ArcGIS REST query URL for NWS DAT DamageViewer layers (0=pts, 1=lines, 2=polys)."""
    clause = where if where is not None else f"efnum >= {int(min_ef)}"
    params = {
        "where": clause,
        "outFields": "*",
        "orderByFields": "starttime DESC",
        "resultRecordCount": int(limit),
        "f": out_format,
    }
    return f"{DAT_FEATURE_SERVER}/{int(layer)}/query?{urlencode(params)}"


def _epoch_ms_to_utc(ms):
    if ms is None:
        return None
    dt = datetime.fromtimestamp(float(ms) / 1000.0, tz=timezone.utc)
    return dt.isoformat().replace("+00:00", "Z")


def _line_distance_km(coords):
    total_km = 0.0
    r_km = 6371.0
    for (lon1, lat1), (lon2, lat2) in zip(coords, coords[1:]):
        p1, p2 = math.radians(lat1), math.radians(lat2)
        dp = math.radians(lat2 - lat1)
        dl = math.radians(lon2 - lon1)
        a = math.sin(dp / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
        total_km += 2.0 * r_km * math.asin(math.sqrt(a))
    return total_km


def parse_dat_lines_geojson(geojson_text):
    """Parse NWS DAT Layer 1 GeoJSON features with stormdate -> starttime fallback."""
    fc = json.loads(geojson_text)
    tracks = []
    for feat in fc.get("features", []):
        props = feat.get("properties") or {}
        geom = feat.get("geometry") or {}
        gtype = geom.get("type")
        raw_coords = geom.get("coordinates") or []
        parts = [raw_coords] if gtype == "LineString" else (raw_coords if gtype == "MultiLineString" else [])
        vertex_count = sum(len(part) for part in parts)
        centerline_km = sum(_line_distance_km(part) for part in parts)

        storm_ms = props.get("stormdate")
        start_ms = props.get("starttime")
        event_ms = storm_ms if storm_ms is not None else start_ms
        tracks.append({
            "event_id": props.get("event_id"),
            "wfo": props.get("wfo"),
            "storm_name": props.get("storm_name") or props.get("comments"),
            "scale_system": "EF-scale",
            "efscale": props.get("efscale"),
            "efnum": props.get("efnum"),
            "qc": props.get("qc"),
            "event_utc": _epoch_ms_to_utc(event_ms),
            "used_starttime_fallback": storm_ms is None and start_ms is not None,
            "published_length_mi": props.get("length"),
            "computed_centerline_mi": round(centerline_km * 0.621371, 3),
            "width_yd": props.get("width"),
            "maxwind_mph": props.get("maxwind"),
            "wind_basis": "damage_estimated",
            "geometry_type": gtype,
            "vertex_count": vertex_count,
        })
    return tracks
```

## 2. SPC `1950-2025_actual_tornadoes.csv` parser (`F` vs `EF`, `-9`, and `sg` segments)

SPC's tornado table switches from the Fujita (`F`) scale to the Enhanced Fujita (`EF`) scale on **`2007-02-01`**, uses `mag = -9` for unknown ratings, and marks whole/master tracks vs per-state segments with `sg` (`sg == 1` for full-track rows or single-state tracks; `sg == 2` / `-9` for split segments — keep `whole_tracks_only=True` to avoid double-counting multi-state tracks).

```python
import csv
import io

EF_ADOPTION_DATE = "2007-02-01"


def parse_spc_tornado_csv(csv_text, whole_tracks_only=True):
    """Parse SPC 1950-2025_actual_tornadoes.csv with era, -9, and sg segment guards."""
    reader = csv.DictReader(io.StringIO(csv_text))
    rows = []
    for rec in reader:
        sg = int(rec["sg"]) if rec.get("sg") else None
        if whole_tracks_only and sg is not None and sg != 1:
            continue
        iso_date = (rec.get("date") or "").strip()
        scale_system = "EF-scale" if iso_date >= EF_ADOPTION_DATE else "F-scale"
        prefix = "EF" if scale_system == "EF-scale" else "F"
        mag_raw = (rec.get("mag") or "").strip()
        if mag_raw == "-9" or mag_raw == "":
            rating_known = False
            rating_label = "UNK"
            mag_num = None
        else:
            rating_known = True
            mag_num = int(mag_raw)
            rating_label = f"{prefix}{mag_num}"

        rows.append({
            "om": rec.get("om"),
            "date": iso_date,
            "time_cst": rec.get("time"),
            "state": rec.get("st"),
            "scale_system": scale_system,
            "rating": rating_label,
            "mag_num": mag_num,
            "rating_known": rating_known,
            "sg": sg,
            "ns": int(rec["ns"]) if rec.get("ns") else None,
            "sn": int(rec["sn"]) if rec.get("sn") else None,
            "slat": float(rec["slat"]) if rec.get("slat") else None,
            "slon": float(rec["slon"]) if rec.get("slon") else None,
            "elat": float(rec["elat"]) if rec.get("elat") else None,
            "elon": float(rec["elon"]) if rec.get("elon") else None,
            "len_mi": float(rec["len"]) if rec.get("len") else None,
            "wid_yd": float(rec["wid"]) if rec.get("wid") else None,
            "geometry_basis": "straight_line_endpoints",
        })
    return rows
```

## 3. JMA `ichiran.csv` (`cp932` / Shift_JIS) decoder & sentinel guard

JMA's tornado catalog (`ichiran.csv`) is encoded in Windows-31J (`cp932`), not UTF-8, and uses `-9999` (missing/unknown) and `-8888` (not applicable) sentinel codes across numeric fields and `F`/`JEF` ratings (JMA adopted the **JEF-scale** in **April 2016**).

```python
JEF_ADOPTION_DATE = "2016-04-01"
JMA_SENTINELS = {
    "-9999": "missing",
    "-8888": "not_applicable",
}


def parse_jma_sentinel(raw_cell):
    """Map JMA -9999 / -8888 / blank cells to (value, status_flag)."""
    txt = (raw_cell or "").strip()
    if txt == "":
        return (None, "blank")
    if txt in JMA_SENTINELS:
        return (None, JMA_SENTINELS[txt])
    try:
        return (float(txt) if "." in txt else int(txt), "value")
    except ValueError:
        return (txt, "text")


def decode_jma_ichiran_bytes(raw_bytes):
    """Decode JMA ichiran.csv bytes strictly with cp932 and normalize sentinel fields."""
    text = raw_bytes.decode("cp932")
    reader = csv.reader(io.StringIO(text))
    header = next(reader, [])
    records = []
    for row in reader:
        if not row:
            continue
        event_id = row[0].strip()
        ymd = f"{event_id[:4]}-{event_id[4:6]}-{event_id[6:8]}" if len(event_id) >= 8 and event_id[:8].isdigit() else ""
        scale_era = "JEF-scale" if ymd >= JEF_ADOPTION_DATE else "F-scale"
        parsed_cells = [parse_jma_sentinel(c) for c in row]
        records.append({
            "id": event_id,
            "date": ymd,
            "scale_era": scale_era,
            "raw_fields": dict(zip(header, row)) if len(header) == len(row) else row,
            "sentinels": {
                (header[i] if i < len(header) else f"col_{i}"): flag
                for i, (_, flag) in enumerate(parsed_cells)
                if flag in ("missing", "not_applicable")
            },
            "values": [val for val, _ in parsed_cells],
        })
    return records
```

## 4. Executed synthetic verification demo

```python
def run_tornado_self_checks():
    # 1. NWS DAT Layer 1 query URL & stormdate=None -> starttime fallback
    url = build_dat_query_url(layer=1, min_ef=3, limit=3)
    assert "DamageViewer/FeatureServer/1/query?" in url and "efnum+%3E%3D+3" in url

    dat_geojson = json.dumps({
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "LineString", "coordinates": [[-86.10, 33.70], [-85.90, 33.85]]},
                "properties": {
                    "event_id": "20110427_BMX_OHATCHEE",
                    "wfo": "BMX",
                    "storm_name": "Ohatchee Tornado",
                    "efscale": "EF4",
                    "efnum": 4,
                    "qc": "Y",
                    "stormdate": None,
                    "starttime": 1303946880000,
                    "length": 71.3,
                    "width": 1760,
                    "maxwind": 180,
                },
            }
        ],
    })
    dat_tracks = parse_dat_lines_geojson(dat_geojson)
    assert dat_tracks[0]["used_starttime_fallback"] is True
    assert dat_tracks[0]["event_utc"] == "2011-04-27T23:28:00Z"
    assert dat_tracks[0]["vertex_count"] == 2 and dat_tracks[0]["wind_basis"] == "damage_estimated"

    # 2. SPC CSV F vs EF boundary, mag=-9 unknown, and sg=2 segment filter
    spc_csv = (
        "om,yr,mo,dy,date,time,tz,st,stf,stn,mag,inj,fat,loss,closs,slat,slon,elat,elon,len,wid,ns,sn,sg,f1,f2,f3,f4,fc\n"
        "101,2007,1,31,2007-01-31,18:00:00,3,FL,12,1,2,0,0,0,0,29.10,-82.10,29.15,-82.00,6.5,100,1,1,1,0,0,0,0,0\n"
        "102,2007,2,1,2007-02-01,15:30:00,3,FL,12,2,3,2,0,0,0,28.80,-81.90,28.95,-81.70,15.0,400,2,0,1,0,0,0,0,0\n"
        "102,2007,2,1,2007-02-01,15:30:00,3,GA,13,1,3,0,0,0,0,28.95,-81.70,29.00,-81.65,5.0,200,2,1,2,0,0,0,0,0\n"
        "999,2025,9,9,2025-09-09,16:15:00,3,CO,8,1,-9,0,0,0,0,39.50,-104.70,39.51,-104.69,0.5,25,1,1,1,0,0,0,0,0\n"
    )
    spc_tracks = parse_spc_tornado_csv(spc_csv, whole_tracks_only=True)
    assert len(spc_tracks) == 3  # sg=2 segment excluded
    assert spc_tracks[0]["rating"] == "F2" and spc_tracks[0]["scale_system"] == "F-scale"
    assert spc_tracks[1]["rating"] == "EF3" and spc_tracks[1]["scale_system"] == "EF-scale"
    assert spc_tracks[2]["rating"] == "UNK" and spc_tracks[2]["rating_known"] is False

    # 3. JMA cp932 decode & -9999/-8888 sentinels
    jma_text = (
        "番号,年,月,日,都道府県,市町村,スケール,最大風速\n"
        "1961012401,1961,1,24,鹿児島県,指宿市,-9999,-8888\n"
        "2026120301,2026,12,3,秋田県,潟上市,JEF1,35\n"
    )
    cp932_bytes = jma_text.encode("cp932")
    try:
        cp932_bytes.decode("utf-8")
        raise AssertionError("cp932 Japanese bytes should fail strict UTF-8 decode")
    except UnicodeDecodeError:
        pass
    jma_rows = decode_jma_ichiran_bytes(cp932_bytes)
    assert jma_rows[0]["scale_era"] == "F-scale"
    assert jma_rows[0]["sentinels"] == {"スケール": "missing", "最大風速": "not_applicable"}
    assert jma_rows[1]["scale_era"] == "JEF-scale"
    assert jma_rows[1]["raw_fields"]["市町村"] == "潟上市"
    return {
        "dat_fallback_utc": dat_tracks[0]["event_utc"],
        "spc_whole_tracks": len(spc_tracks),
        "spc_ratings": [r["rating"] for r in spc_tracks],
        "jma_count": len(jma_rows),
        "jma_city_last": jma_rows[1]["raw_fields"]["市町村"],
    }


if __name__ == "__main__":
    print(run_tornado_self_checks())
```

Verified local execution output (`Python 3.14.0`, synthetic fixtures): `{'dat_fallback_utc': '2011-04-27T23:28:00Z', 'spc_whole_tracks': 3, 'spc_ratings': ['F2', 'EF3', 'UNK'], 'jma_count': 2, 'jma_city_last': '潟上市'}`, confirming `stormdate=None -> starttime` UTC fallback, `sg != 1` segment exclusion, `F`-to-`EF` `2007-02-01` split, `-9 -> UNK`, and strict `cp932` Japanese decoding with `-9999`/`-8888` sentinel tagging.

## Verification status of this file

| Item | Label | Check |
| --- | --- | --- |
| NWS DAT query builder & `stormdate` fallback parser | Documented (synthetic fixture verified) | Local Python 3.14, December 10, 2026 |
| SPC tornado CSV era/sentinel/segment parser | Documented (synthetic fixture verified) | Local Python 3.14, December 10, 2026 |
| JMA `ichiran.csv` `cp932` & `-9999`/`-8888` decoder | Documented (synthetic fixture verified) | Local Python 3.14, December 10, 2026 |
| Live NWS DAT / SPC / JMA downloads | Documented (Dec 8 checks preserved in sibling ref) | See [tornado sources](tornado-sources.md) |
