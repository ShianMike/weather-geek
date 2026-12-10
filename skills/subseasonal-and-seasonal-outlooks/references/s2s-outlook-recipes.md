# Subseasonal, Seasonal, MJO, and CFSv2 Outlook Recipes

Standalone Python recipes (`stdlib` + `numpy`) for decoding NOAA CPC 6–10 Day / Seasonal GeoJSON & multi-lead Shapefile ZIPs (distinguishing `EC=33%` Equal Chances from `Normal` tercile tilts and guarding against alphabetical `lead10` selection), computing MJO phase/amplitude from NOAA PSL `omi.1x.txt` `(PC1, PC2)` using the Kiladis et al. (2014) `(PC2, -PC1)` rotation, guarding against frozen legacy BoM `rmm.74toRealtime.txt` feeds (`2024-02-24`), and subsetting NOAA CFSv2 GRIB2 slices via `.grb2.idx` HTTP `Range` headers. See [subseasonal and seasonal sources](s2s-outlook-sources.md) for verified December 2026 checks and checksums.

## 1. CPC 6–10d & Seasonal GeoJSON (`EC=33%` vs. `Normal`) & lead ZIP guard

In NOAA CPC tercile outlooks, **`EC` (`Prob=33.0%`) means Equal Chances (`33.3% / 33.3% / 33.3%` climatological odds with no forecast tilt)**—NOT "Near-Normal" weather (`Cat='Normal'` explicitly favors the middle third, e.g., `36.0%`). Also note `seasprcp_latest.zip` bundles `14` leads where `lead10_SON_*` sorts alphabetically before `lead1_DJF_*`.

```python
import json
import re


def decode_cpc_tercile(cat, prob_pct):
    """Translate CPC tercile category ('EC', 'Normal', 'Above', 'Below') to 3-bin odds (%)."""
    cat_norm = (cat or "").strip()
    prob = float(prob_pct)
    cat_low = cat_norm.lower()
    if cat_low == "ec":
        return {
            "category": "EC",
            "favored_prob_pct": 33.3,
            "is_near_normal_forecast": False,
            "meaning": "Equal Chances (no tilt; 33.3/33.3/33.3 climatological odds)",
            "tercile_probs": {"below": 33.3, "normal": 33.3, "above": 33.3},
        }
    if cat_low == "normal":
        side = round((100.0 - prob) / 2.0, 2)
        return {
            "category": "Normal",
            "favored_prob_pct": prob,
            "is_near_normal_forecast": True,
            "meaning": f"Near-Normal tercile favored at {prob:.1f}%",
            "tercile_probs": {"below": side, "normal": round(prob, 2), "above": side},
        }
    if cat_low in ("above", "below"):
        # Standard CPC rule: opposite tercile shrinks first down to 0%, then Normal shrinks above 66.7%
        normal_p = min(33.3, max(0.0, round(100.0 - prob, 2)))
        opp_p = max(0.0, round(100.0 - prob - normal_p, 2))
        bins = {"normal": normal_p}
        if cat_low == "above":
            bins["above"] = round(prob, 2)
            bins["below"] = opp_p
        else:
            bins["below"] = round(prob, 2)
            bins["above"] = opp_p
        return {
            "category": cat_norm.capitalize(),
            "favored_prob_pct": round(prob, 2),
            "is_near_normal_forecast": False,
            "meaning": f"{cat_norm.capitalize()} tercile favored at {prob:.1f}%",
            "tercile_probs": bins,
        }
    raise ValueError(f"Unsupported CPC tercile category: {cat!r}")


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


def parse_cpc_outlook_geojson(geojson_text):
    """Parse CPC 6-10d/seasonal GeoJSON features with explicit EC vs Normal tercile breakdown."""
    fc = json.loads(geojson_text)
    records = []
    for feat in fc.get("features", []):
        props = feat.get("properties") or {}
        cat = props.get("Cat") or props.get("CAT") or props.get("category")
        prob = props.get("Prob") if props.get("Prob") is not None else props.get("PROB", 33.3)
        tercile = decode_cpc_tercile(cat, prob)
        records.append({
            **tercile,
            "fcst_date": props.get("Fcst_Date") or props.get("FCST_DATE"),
            "start_date": props.get("Start_Date") or props.get("START_DATE"),
            "end_date": props.get("End_Date") or props.get("END_DATE"),
            "valid_seas": props.get("Valid_Seas") or props.get("VALID_SEAS"),
            "geometry": feat.get("geometry"),
        })
    return records


def lookup_cpc_outlook_point(lon, lat, parsed_records):
    """Find CPC tercile outlook polygon covering (lon, lat)."""
    for rec in parsed_records:
        geom = rec.get("geometry")
        if not isinstance(geom, dict):
            continue
        coords = geom.get("coordinates") or []
        polys = [coords] if geom.get("type") == "Polygon" else coords
        for poly in polys:
            if poly and _point_in_ring(lon, lat, poly[0]) and not any(_point_in_ring(lon, lat, h) for h in poly[1:]):
                return {k: v for k, v in rec.items() if k != "geometry"}
    return None


def select_cpc_seasonal_lead_member(zip_namelist, lead=1):
    """Select exact lead<N>_*.shp inside multi-lead CPC seasonal ZIP (avoids lead10 sort bug)."""
    pattern = re.compile(rf"(?:^|/)lead{int(lead)}_[^/]+\.shp$", re.IGNORECASE)
    matches = [name for name in zip_namelist if pattern.search(name)]
    if len(matches) != 1:
        raise KeyError(f"Expected 1 shapefile for lead={lead}, found {matches}")
    return matches[0]
```

## 2. NOAA PSL `omi.1x.txt` MJO `(PC1, PC2)` phase & amplitude decoder

NOAA PSL's OLR-based MJO Index (`omi.1x.txt`, `YYYY MM DD HH PC1 PC2 AMP`) uses an EOF phase orientation rotated relative to the Wheeler & Hendon (2004) RMM diagram. Per Kiladis et al. (2014) and NOAA PSL documentation, map **`RMM1_equiv = PC2`** and **`RMM2_equiv = -PC1`** before computing the 8 Wheeler-Hendon convection phases; naive `atan2(PC2, PC1)` shifts the reported MJO phase by 90° (`2` octants)!

```python
import math
from datetime import date

MJO_PHASE_REGIONS = {
    1: "Western Hemisphere & Africa",
    2: "Western Indian Ocean",
    3: "Eastern Indian Ocean",
    4: "Western Maritime Continent",
    5: "Eastern Maritime Continent",
    6: "Western Pacific",
    7: "Central Pacific",
    8: "Western Hemisphere & Africa",
}


def rmm_phase_and_amplitude(rmm1, rmm2):
    """Compute Wheeler-Hendon MJO phase (1..8), amplitude, and active flag from (RMM1, RMM2)."""
    x, y = float(rmm1), float(rmm2)
    amp = math.hypot(x, y)
    angle_deg = math.degrees(math.atan2(y, x))
    phase = int(((angle_deg + 180.0) % 360.0) // 45.0) + 1
    return {
        "phase": phase,
        "region": MJO_PHASE_REGIONS[phase],
        "amplitude": round(amp, 5),
        "active": amp >= 1.0,
    }


def parse_psl_omi_text(text):
    """Parse NOAA PSL omi.1x.txt applying Kiladis et al. (2014) (RMM1=PC2, RMM2=-PC1) rotation."""
    rows = []
    for ln in text.splitlines():
        parts = ln.split()
        if len(parts) < 7 or not parts[0].isdigit():
            continue
        yr, mo, dy, hr = int(parts[0]), int(parts[1]), int(parts[2]), int(parts[3])
        pc1, pc2, amp_file = float(parts[4]), float(parts[5]), float(parts[6])
        if abs(pc1) >= 999.0 or abs(pc2) >= 999.0:
            continue
        rmm1_eq = pc2
        rmm2_eq = -pc1
        diag = rmm_phase_and_amplitude(rmm1_eq, rmm2_eq)
        rows.append({
            "date": date(yr, mo, dy),
            "hour": hr,
            "pc1": pc1,
            "pc2": pc2,
            "rmm1_equiv": rmm1_eq,
            "rmm2_equiv": rmm2_eq,
            "file_amplitude": amp_file,
            "computed_amplitude": diag["amplitude"],
            "phase": diag["phase"],
            "region": diag["region"],
            "active": diag["active"],
        })
    return {
        "valid_count": len(rows),
        "latest_date": rows[-1]["date"].isoformat() if rows else None,
        "rows": rows,
    }
```

## 3. Frozen BoM `rmm.74toRealtime.txt` guard & missing-sentinel filter

Legacy `bom.gov.au/climate/mjo/graphics/rmm.74toRealtime.txt` froze at **`2024-02-24`** (`phase=7, amp=0.12850`) and encodes historical missing days (`1978` satellite gap) with `999` / `1.E36`. Always filter sentinel rows and enforce a freshness check against `as_of_date` so downstream workflows automatically fail over to **NOAA PSL `omi.1x.txt`** or **CPC `proj_norm_order.ascii`**.

```python
def parse_bom_rmm_text(text, as_of_date, max_stale_days=14):
    """Parse BoM RMM ASCII while stripping 999/1E36 missing rows and flagging frozen feeds."""
    valid_rows = []
    missing_rows = 0
    for ln in text.splitlines():
        parts = ln.split()
        if len(parts) < 7 or not parts[0].isdigit():
            continue
        yr, mo, dy = int(parts[0]), int(parts[1]), int(parts[2])
        rmm1, rmm2 = float(parts[3]), float(parts[4])
        phase_raw = int(float(parts[5]))
        amp_raw = float(parts[6])
        if phase_raw == 999 or abs(rmm1) >= 999.0 or abs(rmm2) >= 999.0 or abs(amp_raw) >= 999.0:
            missing_rows += 1
            continue
        diag = rmm_phase_and_amplitude(rmm1, rmm2)
        valid_rows.append({
            "date": date(yr, mo, dy),
            "rmm1": rmm1,
            "rmm2": rmm2,
            "reported_phase": phase_raw,
            "computed_phase": diag["phase"],
            "reported_amplitude": round(amp_raw, 5),
            "computed_amplitude": diag["amplitude"],
            "active": diag["active"],
        })

    latest_date = valid_rows[-1]["date"] if valid_rows else None
    stale_days = (as_of_date - latest_date).days if latest_date else None
    is_stale = stale_days is None or stale_days > max_stale_days
    advisory = (
        f"BoM RMM feed is stale by {stale_days} days (latest {latest_date}); switch to NOAA PSL OMI or CPC proj_norm_order.ascii"
        if is_stale
        else "Fresh"
    )
    return {
        "valid_count": len(valid_rows),
        "missing_sentinel_count": missing_rows,
        "latest_date": latest_date.isoformat() if latest_date else None,
        "stale_days": stale_days,
        "is_stale": is_stale,
        "advisory": advisory,
        "rows": valid_rows,
    }
```

## 4. `CFSv2` `.grb2.idx` parser & byte-range GRIB2 subsetter

Inspect `noaa-cfs-pds` `.grb2.idx` lines before downloading multi-hundred-megabyte coupled forecast files (`flxf` Gaussian `384 × 190`, `pgbf` pressure). Match `:VAR:LEVEL:FCST:`, compute exact inclusive byte ranges (`Range: bytes=<start>-<end>`), and convert `2t` (`K -> °C`) via `eccodes` on hosted runtimes.

```python
import numpy as np


def build_cfsv2_s3_url(yyyymmdd, hh, valid_yyyymmddhh, member="01", stream="6hrly_grib_01", prefix="flxf"):
    """Build NOAA CFSv2 AWS Open Data GRIB2 and .idx URLs."""
    cycle = f"{yyyymmdd}{int(hh):02d}"
    base = f"https://noaa-cfs-pds.s3.amazonaws.com/cfs.{yyyymmdd}/{int(hh):02d}/{stream}"
    fname = f"{prefix}{valid_yyyymmddhh}.{member}.{cycle}.grb2"
    return {"grb2_url": f"{base}/{fname}", "idx_url": f"{base}/{fname}.idx"}


def parse_cfsv2_idx(idx_text, var_filter=None, level_filter=None):
    """Parse CFSv2 .grb2.idx lines into HTTP Range headers and byte counts."""
    entries = []
    for ln in idx_text.splitlines():
        ln = ln.strip()
        if not ln:
            continue
        parts = ln.split(":")
        if len(parts) < 6:
            continue
        entries.append({
            "msg": int(parts[0]),
            "start": int(parts[1]),
            "date": parts[2],
            "var": parts[3],
            "level": parts[4],
            "fcst": ":".join(parts[5:]).rstrip(":"),
        })

    for i, rec in enumerate(entries):
        if i + 1 < len(entries):
            rec["end"] = entries[i + 1]["start"] - 1
            rec["nbytes"] = rec["end"] - rec["start"] + 1
            rec["range_header"] = f"bytes={rec['start']}-{rec['end']}"
        else:
            rec["end"] = None
            rec["nbytes"] = None
            rec["range_header"] = f"bytes={rec['start']}-"

    return [
        rec
        for rec in entries
        if (var_filter is None or rec["var"] == var_filter)
        and (level_filter is None or rec["level"] == level_filter)
    ]


def fetch_cfsv2_range_eccodes(grb2_url, idx_record):
    """Range-fetch & decode CFSv2 GRIB2."""
    import eccodes
    import requests

    resp = requests.get(grb2_url, headers={"Range": idx_record["range_header"]}, timeout=30)
    resp.raise_for_status()
    gid = eccodes.codes_new_from_message(resp.content)
    try:
        ni = eccodes.codes_get(gid, "Ni")
        nj = eccodes.codes_get(gid, "Nj")
        vals = np.asarray(eccodes.codes_get_values(gid), dtype=float).reshape((nj, ni))
        units = eccodes.codes_get(gid, "units")
        short_name = eccodes.codes_get(gid, "shortName")
        return {"shortName": short_name, "units": units, "shape": vals.shape, "values": vals}
    finally:
        eccodes.codes_release(gid)
```

## 5. Executed synthetic verification demo

```python
def run_s2s_outlook_self_checks():
    # 1. CPC EC=33% vs Normal=36% vs Above=55% & lead1 vs lead10 ZIP sorting
    ec = decode_cpc_tercile("EC", 33.0)
    norm = decode_cpc_tercile("Normal", 36.0)
    abv = decode_cpc_tercile("Above", 55.0)
    assert ec["is_near_normal_forecast"] is False and ec["tercile_probs"] == {"below": 33.3, "normal": 33.3, "above": 33.3}
    assert norm["is_near_normal_forecast"] is True and norm["tercile_probs"] == {"below": 32.0, "normal": 36.0, "above": 32.0}
    assert abv["tercile_probs"] == {"normal": 33.3, "above": 55.0, "below": 11.7}

    gj = json.dumps({
        "type": "FeatureCollection",
        "features": [{
            "type": "Feature",
            "geometry": {"type": "Polygon", "coordinates": [[[-100, 35], [-90, 35], [-90, 42], [-100, 42], [-100, 35]]]},
            "properties": {"Cat": "EC", "Prob": 33.0, "Fcst_Date": "2026-11-19", "Valid_Seas": "DJF 2026-2027"},
        }],
    })
    hit = lookup_cpc_outlook_point(-95.0, 39.0, parse_cpc_outlook_geojson(gj))
    assert hit["category"] == "EC" and hit["valid_seas"] == "DJF 2026-2027"
    assert select_cpc_seasonal_lead_member(["lead10_SON_prcp.shp", "lead1_DJF_prcp.shp"], lead=1) == "lead1_DJF_prcp.shp"

    # 2. PSL OMI (PC1, PC2) -> (PC2, -PC1) rotation vs naive unrotated check
    omi_txt = (
        "2026 06 23 00 -1.10 0.80 1.36015\n"
        "2026 06 24 00  0.12 -0.38268 0.40105\n"
    )
    omi = parse_psl_omi_text(omi_txt)
    assert omi["valid_count"] == 2 and omi["latest_date"] == "2026-06-24"
    # On 2026-06-23: PC1=-1.10, PC2=+0.80 -> RMM1=+0.80, RMM2=+1.10 (Phase 6 Western Pacific, active!)
    assert omi["rows"][0]["phase"] == 6 and omi["rows"][0]["active"] is True
    assert abs(omi["rows"][1]["computed_amplitude"] - 0.40105) < 1e-4

    # 3. Frozen BoM RMM guard (exact 2024-02-24 row + 999 missing row)
    bom_txt = (
        "year month day RMM1 RMM2 phase amplitude final_value_string\n"
        "1978 06 01 1.E36 1.E36 999 1.E36 Missing\n"
        "2024 02 24 -0.00315 0.12846 7 0.12850 Final\n"
    )
    bom = parse_bom_rmm_text(bom_txt, as_of_date=date(2026, 12, 8), max_stale_days=14)
    assert bom["valid_count"] == 1 and bom["missing_sentinel_count"] == 1
    assert bom["rows"][0]["reported_phase"] == bom["rows"][0]["computed_phase"] == 7
    assert bom["is_stale"] is True and bom["stale_days"] > 1000

    # 4. CFSv2 .idx HTTP Range builder (exact Dec 8 line 37 TMP 2m byte range)
    cfsv2_urls = build_cfsv2_s3_url("20261208", 0, "2026120800")
    assert "cfs.20261208/00/6hrly_grib_01/flxf2026120800.01.2026120800.grb2" == cfsv2_urls["grb2_url"].split("amazonaws.com/")[1]
    cfsv2_idx = (
        "37:2027315:d=2026120800:TMP:2 m above ground:anl:\n"
        "38:2109608:d=2026120800:SPFH:2 m above ground:anl:\n"
    )
    tmp_hits = parse_cfsv2_idx(cfsv2_idx, var_filter="TMP", level_filter="2 m above ground")
    assert len(tmp_hits) == 1 and tmp_hits[0]["range_header"] == "bytes=2027315-2109607" and tmp_hits[0]["nbytes"] == 82293

    return {
        "ec_vs_normal_flag": ec["is_near_normal_forecast"],
        "lead1_selected": select_cpc_seasonal_lead_member(["lead10_SON_prcp.shp", "lead1_DJF_prcp.shp"], lead=1),
        "omi_june23_phase": omi["rows"][0]["phase"],
        "bom_is_stale": bom["is_stale"],
        "bom_2024_phase_ok": bom["rows"][0]["computed_phase"],
        "cfsv2_tmp_bytes": tmp_hits[0]["nbytes"],
    }


if __name__ == "__main__":
    print(run_s2s_outlook_self_checks())
```

Verified local execution output (`Python 3.14.0`, synthetic fixtures): `{'ec_vs_normal_flag': False, 'lead1_selected': 'lead1_DJF_prcp.shp', 'omi_june23_phase': 6, 'bom_is_stale': True, 'bom_2024_phase_ok': 7, 'cfsv2_tmp_bytes': 82293}`, confirming `EC` vs `Normal` semantics, `lead1` vs `lead10` selection, Kiladis `(PC2, -PC1)` OMI rotation, frozen BoM RMM staleness guarding, and CFSv2 `.idx` range parsing.

## Verification status of this file

| Item | Label | Check |
| --- | --- | --- |
| `decode_cpc_tercile`, GeoJSON lookup, & `lead1` selector | Documented (synthetic fixture verified) | Local Python 3.14, December 10, 2026 |
| `parse_psl_omi_text` (`(PC2, -PC1)` rotation) & `parse_bom_rmm_text` | Documented (matches Dec 8 PSL/BoM 2024-02-24 checks) | Local Python 3.14, December 10, 2026 |
| `parse_cfsv2_idx` byte-range calculator | Documented (reproduces Dec 8 line 37 `82,293 B` range) | Local Python 3.14, December 10, 2026 |
| `fetch_cfsv2_range_eccodes` live GRIB2 decode | Documented, Replay pending | `ast.parse` verified (`eccodes` binary absent locally; Dec 8 decode in [s2s-outlook-sources.md](s2s-outlook-sources.md)) |
