# Tropical cyclone track, wind conversion, and RSMC normalization recipes

Standalone pure-Python (`stdlib`) recipes for parsing ATCF `b-deck` / `a-deck` (`.atcfunix`) records with multi-radii row consolidation, reading `IBTrACS v04r01` CSV files (skipping the 2-line header), converting sustained wind averaging periods via **Harper et al. (2010)** (`WMO TD-No. 1555`) and **Koba et al. (1990)** (JMA empirical table), and normalizing RSMC basin tracks across the antimeridian. See [agency archives and checks](track-sources.md) for agency endpoints and verified `IBTrACS` examples, and [HAFS-A/B storm grids](hafs-grids.md) for `HAFS-A`/`HAFS-B` GRIB2 and tracker workflows.

## 1. ATCF `b-deck` / `a-deck` parser with wind-radii consolidation

ATCF lines are comma-delimited and repeat `(BASIN, CY, YYYYMMDDHH, TECH, TAU)` rows whenever a storm carries `34`, `50`, and `64` kt wind-radii quadrants (`NE, SE, SW, NW` in `nmi`). Always consolidate repeated radii rows by `(storm_id, cycle_utc, tech, tau)` instead of overwriting earlier radii thresholds, and preserve NHC/JTWC's `1-min` sustained wind averaging convention.

```python
import math
from datetime import datetime, timedelta, timezone

ATCF_RADII_CODES = {"34": 34, "50": 50, "64": 64}


def parse_atcf_coord(token):
    """Convert ATCF 0.1-deg coordinate string ('285N', '842W', '91S', '1555E') to decimal deg."""
    s = (token or "").strip().upper()
    if len(s) < 2 or s[-1] not in ("N", "S", "E", "W"):
        return None
    val = float(s[:-1]) / 10.0
    if s[-1] in ("S", "W"):
        val = -val
    return round(val, 2)


def _atcf_cycle_to_dt(ymdh):
    return datetime.strptime(ymdh.strip(), "%Y%m%d%H").replace(tzinfo=timezone.utc)


def parse_atcf_deck(text):
    """Parse ATCF a-deck/b-deck lines, merging 34/50/64 kt radii rows per fix/lead."""
    merged = {}
    for raw_line in text.splitlines():
        if not raw_line.strip():
            continue
        fields = [f.strip() for f in raw_line.split(",")]
        if len(fields) < 11:
            continue
        basin = fields[0].upper()
        cy = fields[1].zfill(2)
        ymdh = fields[2]
        tech = fields[4].upper()
        tau = int(fields[5]) if fields[5] else 0
        cycle_dt = _atcf_cycle_to_dt(ymdh)
        valid_dt = cycle_dt + timedelta(hours=tau)
        storm_id = f"{basin}{cy}{cycle_dt.year}" if len(ymdh) >= 4 else f"{basin}{cy}"
        key = (basin, cy, ymdh, tech, tau)

        rec = merged.get(key)
        if rec is None:
            vmax = float(fields[8]) if len(fields) > 8 and fields[8] else None
            mslp = float(fields[9]) if len(fields) > 9 and fields[9] else None
            rec = {
                "storm_id": storm_id,
                "basin": basin,
                "cy": cy,
                "cycle_utc": cycle_dt.isoformat().replace("+00:00", "Z"),
                "valid_utc": valid_dt.isoformat().replace("+00:00", "Z"),
                "tau_hr": tau,
                "tech": tech,
                "lat": parse_atcf_coord(fields[6]),
                "lon": parse_atcf_coord(fields[7]),
                "vmax_kt": None if vmax in (None, 0.0, -999.0) and tech != "BEST" else vmax,
                "wind_avg_min": 1,
                "mslp_hpa": None if mslp in (None, 0.0, -999.0) else mslp,
                "stage": fields[10] if len(fields) > 10 else "",
                "wind_radii_nm": {},
                "storm_name": fields[27] if len(fields) > 27 and fields[27] else None,
            }
            merged[key] = rec

        if len(fields) >= 17 and fields[11] in ATCF_RADII_CODES:
            kt_thresh = ATCF_RADII_CODES[fields[11]]
            rec["wind_radii_nm"][kt_thresh] = {
                "windcode": fields[12],
                "NE": int(fields[13] or 0),
                "SE": int(fields[14] or 0),
                "SW": int(fields[15] or 0),
                "NW": int(fields[16] or 0),
            }
    return list(merged.values())
```

## 2. `IBTrACS v04r01` CSV parser (2-line header guard)

`IBTrACS v04r01` CSV exports place column names on row 1 and physical units (` `, `degrees_north`, `kts`, `mb`) on row 2. Skipping row 2 prevents unit strings from entering data records, and whitespace/blank/`-999` fields must map to `None` cleanly while keeping each agency's column and averaging period distinct.

```python
import csv
import io

IBTRACS_AGENCY_WIND_AVG = {
    "USA_WIND": ("NHC/JTWC", 1),
    "TOKYO_WIND": ("JMA RSMC Tokyo", 10),
    "BOM_WIND": ("BoM Australia", 10),
    "REUNION_WIND": ("Météo-France La Réunion", 10),
    "NADI_WIND": ("FMS RSMC Nadi", 10),
    "WELLINGTON_WIND": ("MetService Wellington", 10),
    "NEWDELHI_WIND": ("IMD RSMC New Delhi", 3),
}


def _clean_ibtracs_float(raw):
    s = (raw or "").strip()
    if s in ("", "-999", "-9999", "NA"):
        return None
    val = float(s)
    return None if val <= -999.0 else val


def parse_ibtracs_v04r01_csv(csv_text, dataset_version="v04r01"):
    """Parse IBTrACS CSV, skipping the row-2 units header and preserving agency averaging times."""
    reader = csv.reader(io.StringIO(csv_text))
    headers = next(reader, None)
    if not headers:
        return []
    second_row = next(reader, None)
    # Row 2 in official IBTrACS CSVs contains units (e.g., degrees_north, kts); re-queue if data row.
    data_rows = []
    if second_row and second_row[0].strip() not in ("", " "):
        data_rows.append(second_row)
    data_rows.extend(reader)

    records = []
    for row in data_rows:
        if not row or all(not c.strip() for c in row):
            continue
        rec = dict(zip(headers, row))
        agency_winds = {}
        for col, (agency_name, avg_min) in IBTRACS_AGENCY_WIND_AVG.items():
            w = _clean_ibtracs_float(rec.get(col))
            if w is not None:
                agency_winds[col] = {"agency": agency_name, "wind_kt": w, "wind_avg_min": avg_min}

        records.append({
            "sid": (rec.get("SID") or "").strip(),
            "dataset_version": dataset_version,
            "season": int(rec["SEASON"]) if (rec.get("SEASON") or "").strip().isdigit() else None,
            "basin": (rec.get("BASIN") or "").strip(),
            "name": (rec.get("NAME") or "").strip(),
            "iso_time": (rec.get("ISO_TIME") or "").strip(),
            "lat": _clean_ibtracs_float(rec.get("LAT")),
            "lon": _clean_ibtracs_float(rec.get("LON")),
            "usa_atcf_id": (rec.get("USA_ATCF_ID") or "").strip() or None,
            "agency_winds": agency_winds,
        })
    return records
```

## 3. 1-min vs 10-min (and 3-min) wind conversion: Harper et al. (2010) & Koba et al. (1990)

Never compare `1-min` (`NHC`/`JTWC`/`HAFS`), `3-min` (`IMD`), and `10-min` (`JMA`/`BoM`/`La Réunion`/`Nadi`) sustained winds directly without preserving the native values and stating both the conversion method and uncertainty.

- **Harper et al. (2010, WMO/TD-No. 1555):** At-sea exposure conversion factors give $V_{10\text{m}} / V_{1\text{m}} \approx 0.93$ and $V_{3\text{m}} / V_{1\text{m}} \approx 0.97$ (whereas operational JTWC/NHC rule-of-thumb conversion often uses `0.88`).
- **Koba et al. (1990):** Empirical JMA piecewise-linear relationship for Western North Pacific cyclones (`10-min` Dvorak/JMA vs `1-min` Saffir-Simpson/JTWC), where low intensities (`35 kt`) agree nearly `1:1` while major-typhoon `10-min` winds (`105 kt`) map to `140 kt` `1-min` (`ratio = 0.75`).

```python
# Harper et al. (2010) WMO/TD-No. 1555 ratios relative to 1-min sustained wind
HARPER_FACTORS_TO_1M = {
    "at_sea": {1: 1.00, 3: 0.97, 10: 0.93},
    "operational_088": {1: 1.00, 3: 0.96, 10: 0.88},
}

# Koba et al. (1990) empirical JMA 10-min <-> 1-min knot knots (knots)
KOBA_1M_KTS = [35.0, 45.0, 55.0, 65.0, 77.0, 90.0, 102.0, 115.0, 127.0, 140.0, 155.0, 170.0]
KOBA_10M_KTS = [35.0, 45.0, 50.0, 55.0, 65.0, 75.0, 85.0, 90.0, 100.0, 105.0, 115.0, 125.0]


def _interp_piecewise(x, xs, ys):
    if x <= xs[0]:
        return ys[0] * (x / xs[0])
    if x >= xs[-1]:
        slope = (ys[-1] - ys[-2]) / (xs[-1] - xs[-2])
        return ys[-1] + slope * (x - xs[-1])
    for i in range(len(xs) - 1):
        if xs[i] <= x <= xs[i + 1]:
            t = (x - xs[i]) / (xs[i + 1] - xs[i])
            return ys[i] + t * (ys[i + 1] - ys[i])
    return ys[-1]


def convert_wind_harper(wind_kt, from_avg_min, to_avg_min, exposure="at_sea"):
    """Convert sustained wind (kt) between 1-min, 3-min, and 10-min via Harper et al. (2010)."""
    table = HARPER_FACTORS_TO_1M[exposure]
    v_1m = float(wind_kt) / table[from_avg_min]
    converted = round(v_1m * table[to_avg_min], 2)
    return {
        "wind_kt": converted,
        "from_avg_min": from_avg_min,
        "to_avg_min": to_avg_min,
        "method": f"Harper2010_{exposure}",
        "uncertainty_note": "Empirical boundary-layer gust conversion (~+/-5-10% exposure spread)",
    }


def convert_wind_koba_1990(wind_kt, direction="10m_to_1m"):
    """Convert sustained wind (kt) via Koba et al. (1990) JMA piecewise-linear table."""
    w = float(wind_kt)
    if direction == "10m_to_1m":
        out = _interp_piecewise(w, KOBA_10M_KTS, KOBA_1M_KTS)
    elif direction == "1m_to_10m":
        out = _interp_piecewise(w, KOBA_1M_KTS, KOBA_10M_KTS)
    else:
        raise ValueError(f"Unsupported direction {direction!r}")
    return {
        "wind_kt": round(out, 2),
        "direction": direction,
        "method": "Koba1990",
        "uncertainty_note": "WNP Dvorak/best-track empirical table (non-constant ratio above 45 kt)",
    }
```

## 4. RSMC basin track normalization & antimeridian longitude unwrapping

```python
RSMC_CONVENTIONS = {
    "NHC": {"basins": ("AL", "EP"), "wind_avg_min": 1},
    "CPHC": {"basins": ("CP",), "wind_avg_min": 1},
    "JTWC": {"basins": ("WP", "IO", "SH"), "wind_avg_min": 1},
    "JMA": {"basins": ("WP",), "wind_avg_min": 10},
    "IMD": {"basins": ("NI",), "wind_avg_min": 3},
    "MFR_REUNION": {"basins": ("SI",), "wind_avg_min": 10},
    "FMS_NADI": {"basins": ("SP",), "wind_avg_min": 10},
    "BOM": {"basins": ("AU",), "wind_avg_min": 10},
}


def unwrap_longitudes_deg(lons):
    """Unwrap -180..180 track longitudes continuously across the 180E/-180W antimeridian."""
    if not lons:
        return []
    unwrapped = [float(lons[0])]
    for lon in lons[1:]:
        prev = unwrapped[-1]
        cur = float(lon)
        while cur - prev > 180.0:
            cur -= 360.0
        while cur - prev < -180.0:
            cur += 360.0
        unwrapped.append(round(cur, 4))
    return unwrapped


def _haversine_nm(lat1, lon1, lat2, lon2):
    r_nm = 3440.065
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
    return 2.0 * r_nm * math.asin(math.sqrt(a))


def normalize_rsmc_track(fixes, agency, basin, target_wind_method="harper_at_sea"):
    """Normalize heterogeneous RSMC fixes, preserving native wind avg and antimeridian continuity."""
    conv = RSMC_CONVENTIONS[agency.upper()]
    avg_min = conv["wind_avg_min"]
    ordered = sorted(fixes, key=lambda f: f["iso_time"])
    unwrapped_lons = unwrap_longitudes_deg([f["lon"] for f in ordered])

    normalized = []
    for idx, (fix, lon_cont) in enumerate(zip(ordered, unwrapped_lons)):
        w_native = fix.get("wind_kt")
        if w_native is None:
            w_1m, method = None, None
        elif avg_min == 1:
            w_1m, method = float(w_native), "native_1m"
        elif target_wind_method == "koba_1990" and avg_min == 10:
            res = convert_wind_koba_1990(w_native, direction="10m_to_1m")
            w_1m, method = res["wind_kt"], res["method"]
        else:
            exposure = "operational_088" if target_wind_method == "harper_088" else "at_sea"
            res = convert_wind_harper(w_native, avg_min, 1, exposure=exposure)
            w_1m, method = res["wind_kt"], res["method"]

        lon_180 = ((float(fix["lon"]) + 180.0) % 360.0) - 180.0
        lon_360 = float(fix["lon"]) % 360.0

        speed_kt = None
        if idx > 0:
            prev = ordered[idx - 1]
            dt_hr = (
                datetime.fromisoformat(fix["iso_time"].replace("Z", "+00:00"))
                - datetime.fromisoformat(prev["iso_time"].replace("Z", "+00:00"))
            ).total_seconds() / 3600.0
            if dt_hr > 0:
                dist_nm = _haversine_nm(prev["lat"], prev["lon"], fix["lat"], fix["lon"])
                speed_kt = round(dist_nm / dt_hr, 2)

        normalized.append({
            "agency": agency.upper(),
            "basin": basin.upper(),
            "iso_time": fix["iso_time"],
            "lat": float(fix["lat"]),
            "lon_180": round(lon_180, 4),
            "lon_360": round(lon_360, 4),
            "lon_continuous": lon_cont,
            "wind_kt_native": w_native,
            "wind_avg_min": avg_min,
            "wind_kt_1m_est": w_1m,
            "wind_conv_method": method,
            "mslp_hpa": fix.get("mslp_hpa"),
            "translation_kt": speed_kt,
        })
    return normalized
```

## 5. Executed synthetic verification demo

```python
def run_tc_track_self_checks():
    # 1. ATCF b-deck multi-radii consolidation
    atcf_sample = (
        "AL, 09, 2024092612, , BEST, 0, 285N, 842W, 110, 945, HU, 34, NEQ, 180, 160, 110, 140, 1005, 190, 15, 0, 0, , 0, , 0, , HELENE,\n"
        "AL, 09, 2024092612, , BEST, 0, 285N, 842W, 110, 945, HU, 50, NEQ, 100, 90, 60, 80, 1005, 190, 15, 0, 0, , 0, , 0, , HELENE,\n"
        "AL, 09, 2024092612, , BEST, 0, 285N, 842W, 110, 945, HU, 64, NEQ, 55, 45, 30, 40, 1005, 190, 15, 0, 0, , 0, , 0, , HELENE,\n"
    )
    atcf_recs = parse_atcf_deck(atcf_sample)
    assert len(atcf_recs) == 1
    assert atcf_recs[0]["lat"] == 28.5 and atcf_recs[0]["lon"] == -84.2
    assert set(atcf_recs[0]["wind_radii_nm"].keys()) == {34, 50, 64}
    assert atcf_recs[0]["storm_name"] == "HELENE"

    # 2. IBTrACS v04r01 2-header guard (mirroring PENHA & MAILA columns)
    ibtracs_csv = (
        "SID,SEASON,BASIN,NAME,ISO_TIME,LAT,LON,USA_ATCF_ID,USA_WIND,TOKYO_WIND,BOM_WIND,NEWDELHI_WIND\n"
        " ,Year, , , ,degrees_north,degrees_east, ,kts,kts,kts,kts\n"
        "2026034N10137,2026,WP,PENHA,2026-02-05 18:00:00,9.5,126.0,WP022026,35,35, , \n"
        "2026091S11160,2026,SP,MAILA,2026-04-11 18:00:00,-9.1,155.5,SH302026,29, ,30, \n"
    )
    ib_recs = parse_ibtracs_v04r01_csv(ibtracs_csv)
    assert len(ib_recs) == 2
    assert ib_recs[0]["agency_winds"]["USA_WIND"]["wind_avg_min"] == 1
    assert ib_recs[0]["agency_winds"]["TOKYO_WIND"]["wind_avg_min"] == 10
    assert ib_recs[1]["agency_winds"]["BOM_WIND"]["wind_kt"] == 30.0

    # 3. Harper vs Koba conversion checks
    h_at_sea = convert_wind_harper(105.0, 10, 1, exposure="at_sea")
    h_088 = convert_wind_harper(105.0, 10, 1, exposure="operational_088")
    koba_105 = convert_wind_koba_1990(105.0, direction="10m_to_1m")
    koba_35 = convert_wind_koba_1990(35.0, direction="10m_to_1m")
    assert h_at_sea["wind_kt"] == 112.9
    assert h_088["wind_kt"] == 119.32
    assert koba_105["wind_kt"] == 140.0
    assert koba_35["wind_kt"] == 35.0

    # 4. RSMC antimeridian track normalization (178.5E -> -179.2W = 180.8E)
    sp_fixes = [
        {"iso_time": "2026-03-01T00:00:00Z", "lat": -16.0, "lon": 178.5, "wind_kt": 65, "mslp_hpa": 975},
        {"iso_time": "2026-03-01T06:00:00Z", "lat": -17.2, "lon": -179.2, "wind_kt": 75, "mslp_hpa": 965},
    ]
    norm = normalize_rsmc_track(sp_fixes, agency="FMS_NADI", basin="SP")
    assert norm[0]["lon_continuous"] == 178.5 and norm[1]["lon_continuous"] == 180.8
    assert norm[1]["wind_avg_min"] == 10 and norm[1]["wind_kt_1m_est"] == 80.65
    return {
        "atcf_radii": sorted(atcf_recs[0]["wind_radii_nm"].keys()),
        "harper_at_sea_105_10m": h_at_sea["wind_kt"],
        "harper_088_105_10m": h_088["wind_kt"],
        "koba_105_10m": koba_105["wind_kt"],
        "unwrapped_lons": [r["lon_continuous"] for r in norm],
        "translation_kt": norm[1]["translation_kt"],
    }


if __name__ == "__main__":
    print(run_tc_track_self_checks())
```

Verified local execution output (`Python 3.14.0`, synthetic fixtures): `{'atcf_radii': [34, 50, 64], 'harper_at_sea_105_10m': 112.9, 'harper_088_105_10m': 119.32, 'koba_105_10m': 140.0, 'unwrapped_lons': [178.5, 180.8], 'translation_kt': 25.11}`, showing how `105 kt` `10-min` diverges materially across **Harper at-sea (`112.9 kt`)**, **Harper operational `0.88` (`119.32 kt`)**, and **Koba (`140.0 kt`)**, and confirming antimeridian continuity without a `360°` jump.

## Verification status of this file

| Item | Label | Check |
| --- | --- | --- |
| ATCF multi-radii consolidation & IBTrACS 2-row header parser | Documented (synthetic fixture verified) | Local Python 3.14, December 10, 2026 |
| Harper et al. (2010) & Koba et al. (1990) wind conversions | Documented (arithmetic cross-checked) | Local Python 3.14, December 10, 2026 |
| RSMC antimeridian unwrapping & translation speed | Documented (arithmetic cross-checked) | Local Python 3.14, December 10, 2026 |
| Live `IBTrACS v04r01`, RSMC, & `HAFS-A/B` S3 checks | Documented (Dec 9–10 checks preserved in sibling refs) | See [track sources](track-sources.md) and [HAFS grids](hafs-grids.md) |
