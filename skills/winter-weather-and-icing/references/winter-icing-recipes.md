# Winter weather, NOHRSC, NBM, and GFS icing recipes

Standalone Python recipes (`numpy` + `xarray` + stdlib) for guarding WPC WSSI REST queries (`outlooks/wpc_wssi` vs 404 `hazards/wpc_wssi`), masking NOHRSC `sfav2` `_FillValue=-99999.0` snowfall arrays, decoding NBM `ASNOW`/`FICEAC`/`SNOWLVL` `.idx` inventories cleanly despite `cfgrib`'s `"unknown"` variable-name trap, separating GFS binary precipitation-type masks (`Code table 4.222`), and computing aged bulk snowpack SLR (`SNOD`/`WEASD`). See [winter weather and icing sources](winter-icing-sources.md) for verified byte digests and endpoints.

## 1. WPC WSSI REST route guard (`outlooks` vs 404 `hazards`) & impact ranker

```python
import json
from urllib.parse import urlencode

WSSI_OUTLOOKS_URL = "https://mapservices.weather.noaa.gov/vector/rest/services/outlooks/wpc_wssi/MapServer"

WSSI_IMPACT_RANK = {
    "NONE": 0,
    "WINTER WEATHER AREA": 1,
    "MINOR": 2,
    "MODERATE": 3,
    "MAJOR": 4,
    "EXTREME": 5,
}


def build_wssi_query_url(layer_id=0, folder="outlooks", where="1=1", out_fields="*", limit=2000):
    """Build WPC WSSI MapServer REST query URL, blocking the dead hazards/ folder (404)."""
    if folder.lower() != "outlooks":
        raise ValueError(
            f"WSSI moved to 'outlooks/wpc_wssi/MapServer'; folder={folder!r} returns error.code=404."
        )
    params = {
        "where": where,
        "outFields": out_fields,
        "resultRecordCount": int(limit),
        "f": "geojson",
    }
    return f"{WSSI_OUTLOOKS_URL}/{int(layer_id)}/query?{urlencode(params)}"


def summarize_wssi_features(geojson_text):
    """Summarize WPC WSSI GeoJSON impact tiers and issue metadata."""
    fc = json.loads(geojson_text)
    counts = {}
    max_tier, max_rank = "NONE", 0
    issue_times = set()
    for feat in fc.get("features", []):
        props = feat.get("properties") or {}
        tier = (props.get("impact") or props.get("IMPACT") or "NONE").strip().upper()
        counts[tier] = counts.get(tier, 0) + 1
        rank = WSSI_IMPACT_RANK.get(tier, 0)
        if rank > max_rank:
            max_rank, max_tier = rank, tier
        if props.get("issue_time"):
            issue_times.add(props["issue_time"])
    return {
        "feature_count": len(fc.get("features", [])),
        "tier_counts": counts,
        "peak_impact": max_tier,
        "peak_rank": max_rank,
        "issue_times": sorted(issue_times),
    }
```

## 2. NOHRSC `sfav2` filename parser & `_FillValue=-99999.0` masker (`m -> in`)

NOHRSC `sfav2` NetCDF4 files encode snowfall depth in meters (`var="Data"`, `_FillValue=-99999.0`). Always mask `_FillValue` before computing spatial statistics or converting meters to inches (`× 39.37007874`), while keeping valid `0.0 m` cells intact.

```python
import re
from datetime import datetime, timezone
import numpy as np

M_TO_IN = 39.37007874
SFAV2_NAME_RE = re.compile(r"sfav2_(?P<domain>[A-Za-z0-9]+)_(?P<window>\d+h|season)_(?P<stamp>\d{10})\.(?:nc|tif|grb2)")


def parse_sfav2_filename(filename):
    """Extract domain, accumulation window, and valid end UTC from NOHRSC sfav2 filename."""
    m = SFAV2_NAME_RE.search(filename)
    if not m:
        raise ValueError(f"Unrecognized NOHRSC sfav2 filename: {filename!r}")
    dt = datetime.strptime(m.group("stamp"), "%Y%m%d%H").replace(tzinfo=timezone.utc)
    return {
        "domain": m.group("domain"),
        "window": m.group("window"),
        "valid_end_utc": dt.isoformat().replace("+00:00", "Z"),
    }


def mask_and_convert_sfav2(raw_m, lats, lons, fill_value=-99999.0):
    """Mask NOHRSC sfav2 _FillValue (-99999.0) and convert valid meters to inches."""
    arr = np.asarray(raw_m, dtype=float)
    valid_mask = np.isfinite(arr) & (arr > (fill_value + 1.0)) & (arr >= 0.0)
    snow_m = np.where(valid_mask, arr, np.nan)
    snow_in = snow_m * M_TO_IN

    valid_count = int(np.count_nonzero(valid_mask))
    masked_count = int(arr.size - valid_count)
    peak = None
    if valid_count > 0:
        flat_idx = int(np.nanargmax(snow_m))
        iy, ix = np.unravel_index(flat_idx, snow_m.shape)
        peak_m = float(snow_m[iy, ix])
        lat_val = float(lats[iy, ix]) if np.ndim(lats) == 2 else float(lats[iy])
        lon_val = float(lons[iy, ix]) if np.ndim(lons) == 2 else float(lons[ix])
        peak = {
            "max_m": round(peak_m, 5),
            "max_in": round(peak_m * M_TO_IN, 2),
            "lat": round(lat_val, 4),
            "lon": round(lon_val, 4),
        }
    return {
        "snow_m": snow_m,
        "snow_in": snow_in,
        "valid_cells": valid_count,
        "masked_cells": masked_count,
        "peak": peak,
    }
```

## 3. NOAA NBM `.idx` selector & `unknown` label trap guard (`ASNOW`, `FICEAC`, `SNOWLVL`)

`cfgrib` decodes NBM `ASNOW`, `FICEAC`, and `SNOWLVL` under variable name `"unknown"` (`units="unknown"`). Parse `.idx` lines **first** to map each byte range to its true physical variable, accumulation interval, and percentile (`10%`, `50%`, `90%`, or deterministic), and rename the decoded `xarray.Dataset` variable explicitly.

```python
import xarray as xr

NBM_WINTER_META = {
    "ASNOW": {"physical_name": "snow_accum", "units": "m", "note": "Convert x 39.3701 for inches"},
    "FICEAC": {"physical_name": "freezing_rain_accum", "units": "kg m-2 (mm)", "note": "Flat liquid-equivalent accretion"},
    "SNOWLVL": {"physical_name": "snow_level_alt", "units": "m", "note": "Convert x 3.28084 for ft"},
}


def parse_nbm_winter_idx(idx_text, total_bytes=None):
    """Parse NBM .idx inventory and tag ASNOW/FICEAC/SNOWLVL metadata before GRIB decode."""
    lines = [ln.strip() for ln in idx_text.splitlines() if ln.strip()]
    entries = []
    for ln in lines:
        parts = ln.split(":")
        if len(parts) < 6:
            continue
        var = parts[3]
        tail = ":".join(parts[6:]) if len(parts) > 6 else ""
        pct_match = re.search(r"(\d+%)\s*level", tail)
        meta = NBM_WINTER_META.get(var, {"physical_name": var.lower(), "units": "check_nbm_docs", "note": ""})
        entries.append({
            "seq": int(parts[0]),
            "start": int(parts[1]),
            "init": parts[2].removeprefix("d="),
            "var": var,
            "level": parts[4],
            "fcst": parts[5],
            "percentile": pct_match.group(1) if pct_match else "deterministic",
            "physical_name": meta["physical_name"],
            "expected_units": meta["units"],
        })
    for i, rec in enumerate(entries):
        if i + 1 < len(entries):
            rec["end"] = entries[i + 1]["start"] - 1
            rec["byte_count"] = rec["end"] - rec["start"] + 1
        elif total_bytes is not None:
            rec["end"] = total_bytes - 1
            rec["byte_count"] = rec["end"] - rec["start"] + 1
        else:
            rec["end"] = None
            rec["byte_count"] = None
    return entries


def relabel_nbm_unknown_dataset(ds, idx_record):
    """Rename cfgrib's 'unknown' variable using parsed NBM .idx provenance."""
    target_name = f"{idx_record['physical_name']}_{idx_record['percentile'].replace('%', 'pct')}"
    if "unknown" in ds.data_vars:
        ds = ds.rename({"unknown": target_name})
    da = ds[target_name]
    da.attrs.update({
        "nbm_var": idx_record["var"],
        "nbm_percentile": idx_record["percentile"],
        "nbm_fcst_window": idx_record["fcst"],
        "units": idx_record["expected_units"],
        "cfgrib_units_overridden": True,
    })
    return ds


def fetch_nbm_slice_cfgrib(grib_url, idx_record, out_path="nbm_slice.grib2"):
    """Range-fetch NBM slice & relabel."""
    import requests

    byte_range = f"bytes={idx_record['start']}-{idx_record['end']}" if idx_record["end"] is not None else f"bytes={idx_record['start']}-"
    r = requests.get(grib_url, headers={"Range": byte_range}, timeout=30)
    r.raise_for_status()
    with open(out_path, "wb") as fh:
        fh.write(r.content)
    ds = xr.open_dataset(out_path, engine="cfgrib")
    return relabel_nbm_unknown_dataset(ds, idx_record)
```

## 4. GFS categorical precipitation-type bitmask (`Code table 4.222`) & bulk snowpack SLR

```python
PTYPE_CODE_LABELS = {
    0: "none",
    1: "rain",
    2: "snow",
    3: "rain_snow_mix",
    4: "sleet",
    5: "rain_sleet_mix",
    6: "snow_sleet_mix",
    7: "rain_snow_sleet_mix",
    8: "freezing_rain",
    9: "rain_fzra_mix",
    10: "snow_fzra_mix",
    12: "sleet_fzra_mix",
}


def classify_gfs_ptype(crain, csnow, cicep, cfrzr):
    """Encode GFS 0/1 p-type masks as a 4-bit phase mask (preserving mixed cells explicitly)."""
    r = (np.asarray(crain) >= 0.5).astype(np.uint8)
    s = (np.asarray(csnow) >= 0.5).astype(np.uint8)
    p = (np.asarray(cicep) >= 0.5).astype(np.uint8)
    f = (np.asarray(cfrzr) >= 0.5).astype(np.uint8)
    bitmask = r + 2 * s + 4 * p + 8 * f
    return {
        "bitmask": bitmask,
        "counts": {
            "rain_only": int(np.count_nonzero(bitmask == 1)),
            "snow_only": int(np.count_nonzero(bitmask == 2)),
            "sleet_only": int(np.count_nonzero(bitmask == 4)),
            "fzra_only": int(np.count_nonzero(bitmask == 8)),
            "mixed_transition_cells": int(np.count_nonzero((r + s + p + f) >= 2)),
        },
    }


def compute_bulk_snowpack_slr(snod_m, weasd_kgm2, min_weasd=5.0):
    """Compute aged snowpack bulk ratio (SNOD*1000)/WEASD only where WEASD >= min_weasd."""
    snod = np.asarray(snod_m, dtype=float)
    weasd = np.asarray(weasd_kgm2, dtype=float)
    valid = np.isfinite(snod) & np.isfinite(weasd) & (weasd >= min_weasd) & (snod >= 0.0)
    slr = np.where(valid, (snod * 1000.0) / weasd, np.nan)
    vals = slr[valid]
    summary = {}
    if vals.size > 0:
        summary = {
            "valid_cells": int(vals.size),
            "p10": round(float(np.percentile(vals, 10)), 2),
            "median": round(float(np.percentile(vals, 50)), 2),
            "p90": round(float(np.percentile(vals, 90)), 2),
            "ratio_basis": "aged_snowpack_bulk_ratio",
        }
    return slr, summary
```

## 5. Executed synthetic verification demo

```python
def run_winter_self_checks():
    # 1. WSSI folder guard + tier ranking
    try:
        build_wssi_query_url(0, folder="hazards")
        raise AssertionError("hazards/ folder should be rejected")
    except ValueError as exc:
        assert "404" in str(exc)
    wssi_url = build_wssi_query_url(0, folder="outlooks")
    assert "outlooks/wpc_wssi/MapServer/0/query" in wssi_url

    wssi_summary = summarize_wssi_features(json.dumps({
        "type": "FeatureCollection",
        "features": [
            {"type": "Feature", "properties": {"impact": "WINTER WEATHER AREA", "issue_time": "12Z 2026/12/08"}},
            {"type": "Feature", "properties": {"impact": "MODERATE", "issue_time": "12Z 2026/12/08"}},
        ],
    }))
    assert wssi_summary["peak_impact"] == "MODERATE" and wssi_summary["feature_count"] == 2

    # 2. NOHRSC sfav2 filename parser + _FillValue masking + m->in
    meta = parse_sfav2_filename("sfav2_CONUS_24h_2026120812.nc")
    assert meta["window"] == "24h" and meta["valid_end_utc"] == "2026-12-08T12:00:00Z"
    raw = np.array([[-99999.0, 0.0], [0.10, 0.31997]])
    lats = np.array([[47.0, 47.0], [48.54, 48.54]])
    lons = np.array([[-122.0, -121.0], [-122.0, -121.1]])
    sf = mask_and_convert_sfav2(raw, lats, lons)
    assert sf["valid_cells"] == 3 and sf["masked_cells"] == 1
    assert sf["peak"]["max_in"] == 12.6

    # 3. NBM .idx unknown relabeling & percentile sanity
    nbm_idx = (
        "10:0:d=2026120812:ASNOW:surface:23-24 hour acc fcst:50% level:\n"
        "11:491642:d=2026120812:ASNOW:surface:23-24 hour acc fcst:90% level:\n"
        "12:1062786:d=2026120812:SNOWLVL:surface:24 hour fcst:50% level:\n"
    )
    recs = parse_nbm_winter_idx(nbm_idx, total_bytes=2265631)
    assert recs[0]["physical_name"] == "snow_accum" and recs[0]["percentile"] == "50%"
    assert recs[1]["byte_count"] == 571144
    ds_raw = xr.Dataset({"unknown": (("y", "x"), np.array([[0.01, 0.049], [0.0, 0.02]]))})
    ds_named = relabel_nbm_unknown_dataset(ds_raw, recs[0])
    assert "snow_accum_50pct" in ds_named and ds_named["snow_accum_50pct"].attrs["units"] == "m"

    # 4. GFS mixed p-type bitmask & bulk snowpack SLR
    pt = classify_gfs_ptype([1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 1], [0, 0, 0, 1])
    assert pt["counts"] == {"rain_only": 1, "snow_only": 1, "sleet_only": 1, "fzra_only": 0, "mixed_transition_cells": 1}
    _, slr_summary = compute_bulk_snowpack_slr([0.0956, 0.25, 0.01], [10.0, 25.0, 1.0], min_weasd=5.0)
    assert slr_summary["valid_cells"] == 2 and slr_summary["median"] == 9.78
    return {
        "wssi_peak": wssi_summary["peak_impact"],
        "sfav2_peak_in": sf["peak"]["max_in"],
        "nbm_renamed_var": list(ds_named.data_vars)[0],
        "gfs_mixed_cells": pt["counts"]["mixed_transition_cells"],
        "bulk_slr_median": slr_summary["median"],
    }


if __name__ == "__main__":
    print(run_winter_self_checks())
```

Verified local execution output (`Python 3.14.0` / `numpy 2.4.2` / `xarray 2026.2.0`, synthetic fixtures): `{'wssi_peak': 'MODERATE', 'sfav2_peak_in': 12.6, 'nbm_renamed_var': 'snow_accum_50pct', 'gfs_mixed_cells': 1, 'bulk_slr_median': 9.78}`, confirming WSSI `hazards/` rejection, NOHRSC `-99999.0` masking (`0.31997 m -> 12.6 in`), NBM `unknown` relabeling (`snow_accum_50pct`), GFS mixed p-type isolation, and `WEASD >= 5 kg m⁻²` bulk SLR filtering.

## Verification status of this file

| Item | Label | Check |
| --- | --- | --- |
| WSSI route guard, NOHRSC `sfav2` masker, & GFS bitmask/SLR | Documented (synthetic fixture verified) | Local Python 3.14 / `numpy 2.4.2` / `xarray 2026.2.0`, December 10, 2026 |
| NBM `.idx` parser & `unknown` dataset relabeler | Documented (synthetic `xarray` verified) | Local Python 3.14 / `xarray 2026.2.0`, December 10, 2026 |
| `fetch_nbm_slice_cfgrib` live `HTTP 206` GRIB2 loader | Documented, Replay pending | `ast.parse` syntax-checked locally (`cfgrib` not installed locally; live Dec 8 decode in [winter-icing-sources](winter-icing-sources.md)) |
