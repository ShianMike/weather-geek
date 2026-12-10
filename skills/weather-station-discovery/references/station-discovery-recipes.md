# Weather station discovery Python recipes

Executed and syntax-verified Python workflows for ranking candidate observing stations by spherical surface distance and elevation mismatch, validating WMO/WIGOS/ICAO/GHCN/USAF-WBAN identifiers while preserving leading zeros, and auditing `isd-history.csv` relocations and overlap windows (reproducing the **Denver WSFO Stapleton -> Denver International Airport** discontinuity in [station-identity-fixtures.md](station-identity-fixtures.md)).

## 1. Haversine + elevation-difference candidate ranker

Rank candidate weather stations jointly by surface distance (`R = 6371.0 km`) and vertical elevation separation (`|dz_m|`), while screening out non-reporting stations (for example INMET `Pane` offline sites) or stations missing the requested measurement family. Always report both surface distance and signed elevation difference rather than distance alone — a nearby valley station can misrepresent a ridge site and vice versa.

```python
import math


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float, r_earth_km: float = 6371.0) -> float:
    """Compute spherical great-circle distance in kilometers."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
    return 2.0 * r_earth_km * math.asin(math.sqrt(min(1.0, a)))


def rank_station_candidates(
    target_lat: float,
    target_lon: float,
    target_elev_m: float,
    candidates: list[dict],
    required_var: str | None = None,
    elev_penalty_km_per_100m: float = 15.0,
    allowed_statuses: tuple[str, ...] = ("Operante", "Active", "operational"),
) -> dict:
    """Rank active station candidates by composite distance + elevation mismatch."""
    ranked = []
    excluded = []
    for stn in candidates:
        status = stn.get("status", "Active")
        if allowed_statuses and status not in allowed_statuses:
            excluded.append((stn["id"], f"status={status}"))
            continue
        vars_avail = set(stn.get("variables", ()))
        if required_var and required_var not in vars_avail:
            excluded.append((stn["id"], f"missing_{required_var}"))
            continue

        dist_km = haversine_km(target_lat, target_lon, stn["lat"], stn["lon"])
        dz_m = float(stn["elev_m"]) - float(target_elev_m)
        score_km = dist_km + (abs(dz_m) / 100.0) * elev_penalty_km_per_100m
        ranked.append({
            **stn,
            "dist_km": round(dist_km, 3),
            "elev_diff_m": round(dz_m, 2),
            "composite_score_km": round(score_km, 3),
        })

    ranked.sort(key=lambda row: (row["composite_score_km"], row["dist_km"], row["id"]))
    return {"ranked": ranked, "excluded": excluded}


target = {"lat": 35.18083, "lon": -97.43778, "elev_m": 344.9}  # Norman Max Westheimer (KOUN)
ok_candidates = [
    {"id": "0-20000-0-72357", "name": "Norman Max Westheimer", "lat": 35.18083, "lon": -97.43778, "elev_m": 344.9, "status": "Active", "variables": ["T", "Td", "wind"]},
    {"id": "USC00346386", "name": "Norman COOP", "lat": 35.1800, "lon": -97.4380, "elev_m": 346.0, "status": "Active", "variables": ["PRCP", "TMAX", "TMIN"]},
    {"id": "0-20000-0-72353", "name": "Oklahoma City Will Rogers (KOKC)", "lat": 35.3880, "lon": -97.6000, "elev_m": 389.9, "status": "Active", "variables": ["T", "Td", "wind", "PRCP"]},
    {"id": "SIM_PANE_01", "name": "Offline Valley Sensor", "lat": 35.1900, "lon": -97.4400, "elev_m": 330.0, "status": "Pane", "variables": ["T", "PRCP"]},
]

res_temp = rank_station_candidates(target["lat"], target["lon"], target["elev_m"], ok_candidates, required_var="T")
assert [r["id"] for r in res_temp["ranked"]] == ["0-20000-0-72357", "0-20000-0-72353"]
assert ("USC00346386", "missing_T") in res_temp["excluded"]
assert ("SIM_PANE_01", "status=Pane") in res_temp["excluded"]
for r in res_temp["ranked"]:
    print(f"{r['id']} ({r['name']}): dist={r['dist_km']} km, dz={r['elev_diff_m']:+.2f} m, score={r['composite_score_km']}")
```

## 2. WMO, WIGOS, ICAO, GHCN, and USAF/WBAN ID validator (leading-zero guard)

Station registries span distinct identifier namespaces (`WIGOS`, `WMO` 5-digit block-station, `ICAO`, `GHCN` 11-character ID, `USAF`/`WBAN`) where leading zeros carry semantic meaning (`"03772"` London Heathrow WMO, `"03017"` Denver Intl WBAN, `"00003"` DWD Aachen CDC). Store all station IDs strictly as strings and reject bare integers before joining tables.

```python
import re

ID_PATTERNS = {
    "WIGOS": re.compile(r"^[0-9]-[0-9]{1,5}-[0-9]{1,5}-[A-Za-z0-9_-]{1,16}$"),
    "WMO_5": re.compile(r"^\d{5}$"),
    "ICAO": re.compile(r"^[A-Z0-9]{4}$"),
    "GHCN": re.compile(r"^[A-Z]{2}[A-Z0-9_]{9}$"),
    "USAF": re.compile(r"^\d{6}$"),
    "WBAN": re.compile(r"^\d{5}$"),
}


def validate_station_id(namespace: str, raw_value: object) -> str:
    """Validate a station ID strictly as a string, catching integer leading-zero truncation."""
    if isinstance(raw_value, int) and not isinstance(raw_value, bool):
        raise TypeError(
            f"{namespace} ID {raw_value!r} passed as int; pass zero-padded str to preserve leading zeros"
        )
    if not isinstance(raw_value, str):
        raise TypeError(f"{namespace} ID must be str, got {type(raw_value).__name__}")
    token = raw_value.strip()
    pattern = ID_PATTERNS.get(namespace)
    if pattern is None:
        raise KeyError(f"Unknown station ID namespace: {namespace}")
    if not pattern.fullmatch(token):
        raise ValueError(f"Invalid {namespace} identifier: {raw_value!r}")
    return token


verified_ids = [
    ("WIGOS", "0-20000-0-98430"),  # PAGASA Science Garden
    ("WIGOS", "0-20000-0-72357"),  # Norman KOUN
    ("WIGOS", "0-417-0-38461"),    # Kyrgyzhydromet WIS2
    ("WIGOS", "0-203-0-czska"),    # CHMI Skalka radar/site
    ("WMO_5", "03772"),            # Leading zero preserved
    ("ICAO", "KDEN"),
    ("GHCN", "USC00346386"),
    ("GHCN", "RPW00041224"),
    ("USAF", "725650"),
    ("WBAN", "03017"),             # Leading zero preserved
]
for ns, val in verified_ids:
    assert validate_station_id(ns, val) == val

# Verify integer leading-zero truncation is caught
try:
    validate_station_id("WBAN", 3017)
    raise AssertionError("Expected TypeError for integer WBAN")
except TypeError as exc:
    print("Caught int truncation trap:", exc)

try:
    validate_station_id("WBAN", "3017")
    raise AssertionError("Expected ValueError for unpadded 4-char WBAN")
except ValueError as exc:
    print("Caught unpadded WBAN:", exc)

print(f"Validated {len(verified_ids)} cross-network identifiers cleanly.")
```

## 3. `isd-history.csv` station-move & validity-date overlap guard (DEN Stapleton -> DIA)

NOAA NCEI's [`isd-history.csv`](https://www.ncei.noaa.gov/pub/data/noaa/isd-history.csv) records `USAF`, `WBAN`, `STATION NAME`, `CTRY`, `STATE`, `ICAO`, `LAT`, `LON`, `ELEV(M)`, `BEGIN` (`YYYYMMDD`), and `END` (`YYYYMMDD`). Merging airport records solely by city name or current ICAO silently stitches pre-relocation records onto a moved site — for example, **Denver Stapleton (`724690 / 23062`, `KDNR`, `39.750°N, -104.867°E, 1612.0 m`, `1940-05-15`–`1995-03-01`)** vs **Denver International Airport (`725650 / 03017`, `KDEN`, `39.847°N, -104.656°E, 1647.2 m`, `1994-07-18`–`2025-08-27+`)** overlap by `227` days while sitting `~20.9 km` apart and `+35.2 m` different in elevation.

```python
import csv
import datetime as dt
import io


def _parse_isd_date(token: str) -> dt.date | None:
    s = token.strip()
    if not s or len(s) != 8 or not s.isdigit():
        return None
    return dt.date(int(s[:4]), int(s[4:6]), int(s[6:8]))


def parse_isd_history(csv_text: str) -> list[dict]:
    """Parse NCEI isd-history.csv text preserving zero-padded USAF/WBAN IDs."""
    records = []
    reader = csv.DictReader(io.StringIO(csv_text))
    for row in reader:
        usaf = row["USAF"].strip().zfill(6) if row["USAF"].strip().isdigit() else row["USAF"].strip()
        wban = row["WBAN"].strip().zfill(5) if row["WBAN"].strip().isdigit() else row["WBAN"].strip()
        lat = float(row["LAT"]) if row["LAT"].strip() else None
        lon = float(row["LON"]) if row["LON"].strip() else None
        elev = float(row["ELEV(M)"]) if row["ELEV(M)"].strip() else None
        begin = _parse_isd_date(row["BEGIN"])
        end = _parse_isd_date(row["END"])
        records.append({
            "usaf": usaf,
            "wban": wban,
            "name": row["STATION NAME"].strip(),
            "ctry": row["CTRY"].strip(),
            "state": row["STATE"].strip(),
            "icao": row["ICAO"].strip(),
            "lat": lat,
            "lon": lon,
            "elev_m": elev,
            "begin": begin,
            "end": end,
        })
    return records


def audit_station_relocation(
    old_rec: dict,
    new_rec: dict,
    query_start: dt.date | None = None,
    query_end: dt.date | None = None,
    max_move_km: float = 1.0,
    max_elev_jump_m: float = 10.0,
) -> dict:
    """Detect spatial relocation discontinuities, elevation jumps, and active-date overlaps."""
    dist_km = haversine_km(old_rec["lat"], old_rec["lon"], new_rec["lat"], new_rec["lon"])
    elev_jump_m = new_rec["elev_m"] - old_rec["elev_m"]
    overlap_start = max(old_rec["begin"], new_rec["begin"])
    overlap_end = min(old_rec["end"], new_rec["end"])
    overlap_days = (overlap_end - overlap_start).days + 1 if overlap_end >= overlap_start else 0

    flags = []
    if dist_km > max_move_km:
        flags.append(f"RELOCATION_BREAK ({dist_km:.2f} km)")
    if abs(elev_jump_m) > max_elev_jump_m:
        flags.append(f"ELEVATION_SHIFT ({elev_jump_m:+.1f} m)")
    if overlap_days > 0:
        flags.append(f"OVERLAP_WINDOW ({overlap_start.isoformat()}..{overlap_end.isoformat()}, {overlap_days}d)")
    if query_start and query_end and query_start <= old_rec["end"] and query_end >= new_rec["begin"]:
        flags.append("QUERY_SPANS_RELOCATION")

    return {
        "old_key": f"{old_rec['usaf']}-{old_rec['wban']}",
        "new_key": f"{new_rec['usaf']}-{new_rec['wban']}",
        "move_km": round(dist_km, 2),
        "elev_shift_m": round(elev_jump_m, 1),
        "overlap_start": overlap_start.isoformat() if overlap_days > 0 else None,
        "overlap_end": overlap_end.isoformat() if overlap_days > 0 else None,
        "overlap_days": overlap_days,
        "flags": flags,
        "safe_to_merge_unadjusted": len(flags) == 0,
    }


SAMPLE_ISD_CSV = """"USAF","WBAN","STATION NAME","CTRY","STATE","ICAO","LAT","LON","ELEV(M)","BEGIN","END"
"724690","23062","DENVER WSFO","US","CO","KDNR","+39.750","-104.867","1612.0","19400515","19950301"
"725650","03017","DENVER INTERNATIONAL AIRPORT","US","CO","KDEN","+39.847","-104.656","1647.2","19940718","20250827"
"""

isd_rows = parse_isd_history(SAMPLE_ISD_CSV)
audit = audit_station_relocation(
    isd_rows[0], isd_rows[1], query_start=dt.date(1990, 1, 1), query_end=dt.date(2000, 12, 31)
)
assert audit["new_key"] == "725650-03017"
assert 20.5 <= audit["move_km"] <= 21.3
assert abs(audit["elev_shift_m"] - 35.2) < 0.05
assert audit["overlap_days"] == 227
assert not audit["safe_to_merge_unadjusted"]
print("DEN Stapleton -> DIA audit:", audit)
```

Live `isd-history.csv` retrieval wrapper (`Documented, Replay pending` — requires outbound network access to NCEI):

```python
import requests


def fetch_isd_history_csv(timeout_s: int = 30) -> str:
    """Download NOAA NCEI isd-history.csv station catalog."""
    url = "https://www.ncei.noaa.gov/pub/data/noaa/isd-history.csv"
    resp = requests.get(url, timeout=timeout_s, headers={"User-Agent": "WeatherGeekSkill/1.0"})
    resp.raise_for_status()
    return resp.text
```

## Verification status

| Recipe / Check | Evidence tier | Verification notes |
| --- | --- | --- |
| `rank_station_candidates` (Haversine + elevation penalty + status/var filter) | `Documented` (executed locally) | Python 3.14.0, Dec 10, 2026 (Norman/OKC candidate ranking & `Pane` exclusion). |
| `validate_station_id` (`WIGOS`/`WMO_5`/`ICAO`/`GHCN`/`USAF`/`WBAN`) | `Documented` (executed locally) | Python 3.14.0, Dec 10, 2026 (asserted integer leading-zero truncation guard on `03017`). |
| `parse_isd_history` & `audit_station_relocation` (DEN Stapleton -> DIA) | `Documented` (executed locally) | Python 3.14.0, Dec 10, 2026 (`20.99 km` move, `+35.2 m` elevation jump, `227`-day overlap `1994-07-18..1995-03-01`). |
| `fetch_isd_history_csv` (live NCEI HTTP download) | `Documented, Replay pending` | Syntax-checked locally via `ast.parse`; full live `isd-history.csv` Denver rows already verified Dec 9, 2026 ([station-identity-fixtures.md](station-identity-fixtures.md)). |
