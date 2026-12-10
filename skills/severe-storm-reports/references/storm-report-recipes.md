# Severe storm report parsing and deduplication recipes

Standalone pure-Python (`stdlib`) recipes for splitting multi-section SPC filtered daily CSVs (`YYMMDD_rpts_filtered.csv`), decoding IEM LSR GeoJSON feeds (`lsr.php`), streaming NCEI Storm Events `.csv.gz` archives (`CZ_TIMEZONE` -> UTC), and deduplicating reports across preliminary, filtered, and finalized verification tiers without coercing `UNK` to zero. See [report sources and verification notes](report-sources.md) for live/archive schemas and verified samples.

## 1. SPC filtered multi-section CSV parser (`1200–1200 UTC` convective day)

Combined SPC daily files (`YYMMDD_rpts_filtered.csv`) concatenate three separate CSV headers in one file (`Time,F_Scale,...`, `Time,Speed,...`, `Time,Size,...`), while empty daily files contain only a single header line. Hail `Size` is recorded in hundredths of an inch (`175` = `1.75 in`), and `0000–1159` UTC times belong to the following calendar UTC date.

```python
import csv
import io
from datetime import date, datetime, timedelta, timezone

SPC_HEADER_SECTIONS = {
    "F_Scale": "tornado",
    "Speed": "wind",
    "Size": "hail",
}


def resolve_spc_convective_utc(convective_date, hhmm_str):
    """Convert SPC convective-day HHMM (1200-1159 UTC) to ISO-8601 UTC."""
    hhmm = (hhmm_str or "").strip().zfill(4)
    if len(hhmm) != 4 or not hhmm.isdigit():
        return None
    hh, mm = int(hhmm[:2]), int(hhmm[2:])
    if hh >= 24 or mm >= 60:
        return None
    if isinstance(convective_date, str):
        base_day = date.fromisoformat(convective_date)
    else:
        base_day = convective_date
    event_day = base_day + timedelta(days=1) if hh < 12 else base_day
    dt = datetime(event_day.year, event_day.month, event_day.day, hh, mm, tzinfo=timezone.utc)
    return dt.isoformat().replace("+00:00", "Z")


def parse_spc_magnitude(raw_val, hazard):
    """Parse SPC F_Scale / Speed / Size without coercing UNK or blank to zero."""
    txt = (raw_val or "").strip()
    if txt == "" or txt.upper() == "UNK":
        return {"magnitude": None, "units": None, "qualifier": "unknown"}
    if hazard == "tornado":
        return {"magnitude": txt, "units": "EF/F-scale", "qualifier": "survey_or_est"}
    val = float(txt)
    if hazard == "wind":
        return {"magnitude": val, "units": "kt_or_mph_check_spc", "qualifier": "reported"}
    if hazard == "hail":
        inches = round(val / 100.0, 2)
        return {"magnitude": inches, "units": "in", "qualifier": "reported", "raw_hundredths_in": int(val)}
    return {"magnitude": txt, "units": None, "qualifier": "reported"}


def parse_spc_filtered_csv(csv_text, convective_date):
    """Split multi-section SPC CSV into normalized tornado, wind, and hail records."""
    rows = []
    current_header = None
    current_hazard = None

    reader = csv.reader(io.StringIO(csv_text))
    for raw_row in reader:
        if not raw_row or all(not c.strip() for c in raw_row):
            continue
        if raw_row[0].strip() == "Time" and len(raw_row) >= 2:
            sec_col = raw_row[1].strip()
            if sec_col in SPC_HEADER_SECTIONS:
                current_header = [c.strip() for c in raw_row]
                current_hazard = SPC_HEADER_SECTIONS[sec_col]
                continue
        if current_header is None or current_hazard is None:
            continue
        rec = dict(zip(current_header, raw_row))
        mag_col = current_header[1]
        mag_info = parse_spc_magnitude(rec.get(mag_col), current_hazard)
        rows.append({
            "source_tier": "spc_filtered",
            "source_id": f"spc:{convective_date}:{current_hazard}:{rec.get('Time')}:{rec.get('Lat')},{rec.get('Lon')}",
            "hazard": current_hazard,
            "utc_time": resolve_spc_convective_utc(convective_date, rec.get("Time")),
            "lat": float(rec["Lat"]) if rec.get("Lat") else None,
            "lon": float(rec["Lon"]) if rec.get("Lon") else None,
            "location": rec.get("Location"),
            "county": rec.get("County"),
            "state": rec.get("State"),
            "comments": rec.get("Comments"),
            **mag_info,
        })
    return rows
```

## 2. IEM LSR GeoJSON parser (`lsr.php`)

Preserves NWS Local Storm Report `id`, `valid` (UTC), `wfo`, `source`, `typetext`, `magf`, `unit`, and `qualifier` (`M` measured vs `E` estimated).

```python
import json


def parse_iem_lsr_geojson(geojson_text, hazards=None):
    """Extract normalized LSR records from IEM lsr.php GeoJSON FeatureCollection."""
    fc = json.loads(geojson_text)
    allowed = {h.upper() for h in hazards} if hazards else None
    out = []
    for feat in fc.get("features", []):
        props = feat.get("properties") or {}
        typetext = (props.get("typetext") or "").upper()
        if allowed and typetext not in allowed:
            continue
        coords = (feat.get("geometry") or {}).get("coordinates") or [None, None]
        qual_raw = (props.get("qualifier") or "").strip().upper()
        qual_map = {"M": "measured", "E": "estimated"}
        mag_val = props.get("magf")
        if mag_val is None:
            mag_val = props.get("magnitude")
        out.append({
            "source_tier": "preliminary_lsr",
            "source_id": props.get("id"),
            "hazard": typetext.lower(),
            "utc_time": props.get("valid") or props.get("utc_valid"),
            "lat": float(coords[1]) if coords[1] is not None else None,
            "lon": float(coords[0]) if coords[0] is not None else None,
            "wfo": props.get("wfo"),
            "source": props.get("source"),
            "magnitude": float(mag_val) if mag_val not in (None, "", "UNK") else None,
            "units": props.get("unit"),
            "qualifier": qual_map.get(qual_raw, "unknown" if qual_raw == "" else qual_raw),
            "remark": props.get("remark"),
        })
    return out
```

## 3. NCEI Storm Events `.csv.gz` streaming parser (`CZ_TIMEZONE` -> UTC) & cross-tier deduplication

NCEI Storm Events CSVs store `BEGIN_DATE_TIME` in local standard time declared by `CZ_TIMEZONE` (e.g., `CST-6`, `EST-5`, `PST-8`, `SST-11`, `GST+10`).

```python
import gzip
import math
import re

CZ_TZ_RE = re.compile(r"^[A-Z]{2,5}([+-]?\d{1,2})$")

TIER_PRIORITY = {
    "ncei_finalized": 3,
    "spc_filtered": 2,
    "preliminary_lsr": 1,
}

HAZARD_ALIASES = {
    "tornado": "tornado",
    "hail": "hail",
    "tstm wnd gst": "wind",
    "tstm wnd dmg": "wind",
    "thunderstorm wind": "wind",
    "wind": "wind",
}


def parse_ncei_local_to_utc(dt_str, cz_timezone):
    """Convert NCEI 'DD-MON-YY HH:MM:SS' + CZ_TIMEZONE (e.g. 'CST-6') to UTC ISO-8601."""
    if not (dt_str and cz_timezone):
        return None
    m = CZ_TZ_RE.match(cz_timezone.strip().upper())
    if not m:
        raise ValueError(f"Unrecognized CZ_TIMEZONE: {cz_timezone!r}")
    offset_hours = int(m.group(1))
    local_naive = datetime.strptime(dt_str.strip(), "%d-%b-%y %H:%M:%S")
    tz = timezone(timedelta(hours=offset_hours))
    dt_utc = local_naive.replace(tzinfo=tz).astimezone(timezone.utc)
    return dt_utc.isoformat().replace("+00:00", "Z")


def iter_ncei_storm_events_gz(gz_bytes, event_types=None):
    """Stream NCEI StormEvents_details .csv.gz bytes and convert CZ_TIMEZONE to UTC."""
    wanted = {e.lower() for e in event_types} if event_types else None
    with gzip.GzipFile(fileobj=io.BytesIO(gz_bytes), mode="rb") as gz:
        text_stream = io.TextIOWrapper(gz, encoding="utf-8", errors="replace", newline="")
        reader = csv.DictReader(text_stream)
        for row in reader:
            etype = (row.get("EVENT_TYPE") or "").strip()
            if wanted and etype.lower() not in wanted:
                continue
            lat = row.get("BEGIN_LAT")
            lon = row.get("BEGIN_LON")
            mag_raw = (row.get("MAGNITUDE") or "").strip()
            yield {
                "source_tier": "ncei_finalized",
                "source_id": f"ncei:{row.get('EVENT_ID')}",
                "event_id": row.get("EVENT_ID"),
                "hazard": HAZARD_ALIASES.get(etype.lower(), etype.lower()),
                "event_type": etype,
                "utc_time": parse_ncei_local_to_utc(row.get("BEGIN_DATE_TIME"), row.get("CZ_TIMEZONE")),
                "cz_timezone": row.get("CZ_TIMEZONE"),
                "state": row.get("STATE"),
                "lat": float(lat) if lat else None,
                "lon": float(lon) if lon else None,
                "magnitude": float(mag_raw) if mag_raw else None,
                "tor_f_scale": row.get("TOR_F_SCALE") or None,
                "tor_length_mi": float(row["TOR_LENGTH"]) if row.get("TOR_LENGTH") else None,
                "tor_width_yd": float(row["TOR_WIDTH"]) if row.get("TOR_WIDTH") else None,
            }


def _haversine_km(lat1, lon1, lat2, lon2):
    r_km = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
    return 2.0 * r_km * math.asin(math.sqrt(a))


def dedup_storm_reports(reports, radius_km=15.0, window_minutes=20):
    """Deduplicate reports matching hazard, space, and time, keeping highest tier."""
    ordered = sorted(
        reports,
        key=lambda r: (-TIER_PRIORITY.get(r.get("source_tier", ""), 0), r.get("utc_time") or ""),
    )
    kept = []
    for cand in ordered:
        c_lat, c_lon, c_time = cand.get("lat"), cand.get("lon"), cand.get("utc_time")
        c_haz = HAZARD_ALIASES.get((cand.get("hazard") or "").lower(), (cand.get("hazard") or "").lower())
        if c_lat is None or c_lon is None or not c_time:
            kept.append({**cand, "merged_from": [cand.get("source_id")], "magnitude_conflict": False})
            continue
        c_dt = datetime.fromisoformat(c_time.replace("Z", "+00:00"))
        matched = None
        for existing in kept:
            e_haz = HAZARD_ALIASES.get((existing.get("hazard") or "").lower(), (existing.get("hazard") or "").lower())
            if e_haz != c_haz or existing.get("lat") is None or not existing.get("utc_time"):
                continue
            e_dt = datetime.fromisoformat(existing["utc_time"].replace("Z", "+00:00"))
            if abs((c_dt - e_dt).total_seconds()) <= window_minutes * 60:
                if _haversine_km(c_lat, c_lon, existing["lat"], existing["lon"]) <= radius_km:
                    matched = existing
                    break
        if matched is None:
            kept.append({**cand, "merged_from": [cand.get("source_id")], "magnitude_conflict": False})
        else:
            matched["merged_from"].append(cand.get("source_id"))
            m_mag, c_mag = matched.get("magnitude"), cand.get("magnitude")
            if isinstance(m_mag, (int, float)) and isinstance(c_mag, (int, float)) and abs(m_mag - c_mag) > 1e-6:
                matched["magnitude_conflict"] = True
    return kept
```

## 4. Executed synthetic verification demo

```python
def run_storm_report_self_checks():
    # 1. Multi-section SPC CSV with convective-day midnight rollover & UNK tornado
    spc_sample = (
        "Time,F_Scale,Location,County,State,Lat,Lon,Comments\n"
        "1744,UNK,2 E Ithaca,Saunders,NE,41.16,-96.51,Tornado observed (OAX)\n"
        "0130,EF2,3 N Greenfield,Adair,IA,41.35,-94.46,Post-00Z rollover\n"
        "Time,Speed,Location,County,State,Lat,Lon,Comments\n"
        "1810,65,5 W Omaha,Douglas,NE,41.25,-96.10,Measured gust\n"
        "Time,Size,Location,County,State,Lat,Lon,Comments\n"
        "1820,175,1 S Lincoln,Lancaster,NE,40.80,-96.68,Golfball hail\n"
    )
    spc_rows = parse_spc_filtered_csv(spc_sample, "2024-05-21")
    assert len(spc_rows) == 4
    assert spc_rows[0]["utc_time"] == "2024-05-21T17:44:00Z"
    assert spc_rows[0]["magnitude"] is None and spc_rows[0]["qualifier"] == "unknown"
    assert spc_rows[1]["utc_time"] == "2024-05-22T01:30:00Z"  # Next UTC calendar day
    assert spc_rows[3]["magnitude"] == 1.75 and spc_rows[3]["units"] == "in"

    # Header-only empty SPC CSV (e.g. yesterday_filtered_torn.csv)
    empty_spc = parse_spc_filtered_csv("Time,F_Scale,Location,County,State,Lat,Lon,Comments\n", "2026-12-07")
    assert empty_spc == []

    # 2. IEM LSR GeoJSON (measured vs estimated)
    lsr_json = json.dumps({
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [-96.12, 41.26]},
                "properties": {
                    "id": "202405211812-KOAX-NWUS53-LSROAX",
                    "valid": "2024-05-21T18:12:00Z",
                    "wfo": "OAX",
                    "typetext": "TSTM WND GST",
                    "magf": 62.0,
                    "unit": "MPH",
                    "qualifier": "E",
                    "source": "Trained Spotter",
                    "remark": "Estimated 62 mph wind gust",
                },
            }
        ],
    })
    lsr_rows = parse_iem_lsr_geojson(lsr_json)
    assert lsr_rows[0]["qualifier"] == "estimated" and lsr_rows[0]["magnitude"] == 62.0

    # 3. NCEI .csv.gz CST-6 -> UTC & cross-tier dedup
    ncei_csv = (
        "EVENT_ID,STATE,EVENT_TYPE,BEGIN_DATE_TIME,CZ_TIMEZONE,MAGNITUDE,TOR_F_SCALE,TOR_LENGTH,TOR_WIDTH,BEGIN_LAT,BEGIN_LON\n"
        "1216653,IOWA,Tornado,05-NOV-24 11:01:00,CST-6,,EF0,0.32,50,40.803,-92.3482\n"
    )
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb") as gz:
        gz.write(ncei_csv.encode("utf-8"))
    ncei_rows = list(iter_ncei_storm_events_gz(buf.getvalue(), event_types=["Tornado"]))
    assert ncei_rows[0]["utc_time"] == "2024-11-05T17:01:00Z"
    assert ncei_rows[0]["tor_f_scale"] == "EF0"

    # Cross-tier dedup: SPC wind (65 at 41.25, -96.10, 18:10Z) vs IEM LSR wind (62 at 41.26, -96.12, 18:12Z)
    deduped = dedup_storm_reports([spc_rows[2], lsr_rows[0], ncei_rows[0]], radius_km=15.0, window_minutes=20)
    assert len(deduped) == 2
    wind_rec = [r for r in deduped if r["hazard"] == "wind"][0]
    assert wind_rec["source_tier"] == "spc_filtered"
    assert len(wind_rec["merged_from"]) == 2 and wind_rec["magnitude_conflict"] is True
    return {
        "spc_rows": len(spc_rows),
        "spc_rollover_utc": spc_rows[1]["utc_time"],
        "ncei_utc": ncei_rows[0]["utc_time"],
        "dedup_count": len(deduped),
    }


if __name__ == "__main__":
    print(run_storm_report_self_checks())
```

Verified local execution output (`Python 3.14.0`, synthetic fixtures): `{'spc_rows': 4, 'spc_rollover_utc': '2024-05-22T01:30:00Z', 'ncei_utc': '2024-11-05T17:01:00Z', 'dedup_count': 2}`, confirming `UNK` preservation, `175 -> 1.75 in` hail conversion, empty header-only SPC guard, `CST-6 -> +00:00` conversion, and `spc_filtered > preliminary_lsr` deduplication with magnitude-conflict flagging.

## Verification status of this file

| Item | Label | Check |
| --- | --- | --- |
| SPC multi-section parser & convective-day rollover | Documented (synthetic fixture verified) | Local Python 3.14, December 10, 2026 |
| IEM LSR GeoJSON (`M`/`E`) & NCEI `.csv.gz` `CZ_TIMEZONE` decoder | Documented (synthetic fixture verified) | Local Python 3.14, December 10, 2026 |
| Cross-tier spatial-temporal deduplicator | Documented (arithmetic cross-checked) | Local Python 3.14, December 10, 2026 |
| Live SPC / IEM / NCEI HTTP fetches | Documented (Dec 8 checks preserved in sibling ref) | See [report sources](report-sources.md) |
