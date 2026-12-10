# Space Weather and Aurora Python Recipes

Standalone (`stdlib` + `numpy`) helper recipes for resolving active **NOAA SWPC `/json/rtsw/`** telemetry feeds (guarding against retired `products/solar-wind/*-1-day.json` `HTTP 404` URLs and filtering `active: true`), parsing **SWPC `Kp`** JSON and **WDC Kyoto `Dst`** (`120`-byte fixed-width + IAGA-2002) tables, indexing **`OVATION Prime` `65,160`-point (`360 × 181`)** aurora grids, and classifying **NOAA `R` / `S` / `G` space-weather scales** and **GOES `0.1–0.8 nm` solar X-ray flares**. See [space weather sources](space-weather-sources.md) for preserved December 8, 2026 decodes.

## 1. NOAA SWPC `Kp` / `RTSW` JSON & WDC Kyoto `Dst` Parsers

Legacy SWPC solar-wind paths (`/products/solar-wind/mag-1-day.json` and `plasma-1-day.json`) returned **`HTTP 404`** during December 8, 2026 checks—always route to `/json/rtsw/rtsw_mag_1m.json` and `/json/rtsw/rtsw_wind_1m.json`, filter rows strictly by **`active: true`** and quality flags (`overall_quality == 0` / `max_data_flag == 0`) so backup L1 monitors do not contaminate primary `SOLAR1` values, and keep Kyoto `Dst` release tier (`Quicklook` / `Provisional` / `Final`) and `9999` fixed-width missing sentinels intact:

```python
import json

SWPC_ACTIVE_ENDPOINTS = {
    "kp": "https://services.swpc.noaa.gov/products/noaa-planetary-k-index.json",
    "scales": "https://services.swpc.noaa.gov/products/noaa-scales.json",
    "rtsw_mag": "https://services.swpc.noaa.gov/json/rtsw/rtsw_mag_1m.json",
    "rtsw_wind": "https://services.swpc.noaa.gov/json/rtsw/rtsw_wind_1m.json",
    "goes_xray": "https://services.swpc.noaa.gov/json/goes/primary/xrays-1-day.json",
    "ovation": "https://services.swpc.noaa.gov/json/ovation_aurora_latest.json",
}

RETIRED_SWPC_PATHS = ("products/solar-wind/mag-1-day.json", "products/solar-wind/plasma-1-day.json")


def resolve_swpc_endpoint(key_or_url):
    """Resolve active SWPC JSON URL while blocking retired 404 solar-wind endpoints."""
    s = key_or_url.strip()
    if any(dead in s for dead in RETIRED_SWPC_PATHS):
        raise ValueError(
            f"Retired SWPC 404 path {s!r}; use '/json/rtsw/rtsw_mag_1m.json' or '/json/rtsw/rtsw_wind_1m.json'."
        )
    return SWPC_ACTIVE_ENDPOINTS.get(s, s)


def parse_swpc_kp_json(payload):
    """Parse SWPC planetary Kp JSON (handles both list-of-dicts and legacy headered list-of-lists)."""
    data = json.loads(payload) if isinstance(payload, str) else payload
    if not data:
        return []
    if isinstance(data[0], list):
        hdr = data[0]
        rows_raw = [dict(zip(hdr, r)) for r in data[1:]]
    else:
        rows_raw = data

    out = []
    for r in rows_raw:
        kp_val = r.get("Kp") if r.get("Kp") is not None else r.get("kp_index")
        out.append({
            "time_tag": r.get("time_tag"),
            "kp": float(kp_val) if kp_val is not None else None,
            "a_running": int(r["a_running"]) if r.get("a_running") is not None else None,
            "station_count": int(r["station_count"]) if r.get("station_count") is not None else None,
        })
    return out


def parse_swpc_rtsw_json(mag_payload, wind_payload, require_quality_zero=True):
    """Filter active L1 solar-wind telemetry (active=True) and join mag + plasma by time_tag."""
    mag_rows = json.loads(mag_payload) if isinstance(mag_payload, str) else mag_payload
    wind_rows = json.loads(wind_payload) if isinstance(wind_payload, str) else wind_payload

    def _keep(r):
        if r.get("active") is not True:
            return False
        if require_quality_zero and ("overall_quality" in r) and r["overall_quality"] not in (0, None):
            return False
        if require_quality_zero and ("max_data_flag" in r) and r["max_data_flag"] not in (0, None):
            return False
        return True

    mag_by_t = {r["time_tag"]: r for r in mag_rows if _keep(r) and r.get("time_tag")}
    wind_by_t = {r["time_tag"]: r for r in wind_rows if _keep(r) and r.get("time_tag")}
    joined = []
    for t in sorted(set(mag_by_t) & set(wind_by_t)):
        m, w = mag_by_t[t], wind_by_t[t]
        joined.append({
            "time_tag": t,
            "mag_source": m.get("source"),
            "wind_source": w.get("source"),
            "bt_nt": m.get("bt"),
            "bz_gsm_nt": m.get("bz_gsm"),
            "proton_speed_kms": w.get("proton_speed"),
            "proton_density_pcm3": w.get("proton_density"),
            "overall_quality": m.get("overall_quality"),
        })
    return joined


def classify_dst_storm(dst_nt):
    """Classify equatorial ring-current Dst intensity (nT)."""
    if dst_nt is None:
        return "Missing"
    if dst_nt <= -250.0:
        return "Superstorm"
    if dst_nt <= -100.0:
        return "Intense"
    if dst_nt <= -50.0:
        return "Moderate"
    if dst_nt <= -30.0:
        return "Weak"
    return "Quiet"


def parse_kyoto_dst_table(text):
    """Parse WDC Kyoto 120-byte fixed-width Dst lines or IAGA-2002 Dst rows (9999 mask)."""
    version_map = {"0": "Quicklook", "1": "Provisional", "2": "Final"}
    hourly_records = []
    for ln in text.splitlines():
        if ln.startswith("DST") and len(ln) >= 116:
            yr2 = int(ln[3:5])
            mo = int(ln[5:7])
            day = int(ln[8:10])
            status = version_map.get(ln[13], "Unknown")
            century = ln[14:16].strip()
            year = int(f"{century}{yr2:02d}") if century.isdigit() else (1900 + yr2 if yr2 >= 57 else 2000 + yr2)
            base_nt = int(ln[16:20]) * 100
            for hr_idx in range(24):
                cell = ln[20 + 4 * hr_idx : 24 + 4 * hr_idx].strip()
                raw_i = int(cell)
                val_nt = None if raw_i == 9999 else base_nt + raw_i
                hourly_records.append({
                    "utc": f"{year:04d}-{mo:02d}-{day:02d}T{hr_idx:02d}:00:00Z",
                    "dst_nt": val_nt,
                    "status": status,
                    "storm_tier": classify_dst_storm(val_nt),
                })
        elif ln and not ln.startswith((" ", "DATE")) and "|" not in ln:
            parts = ln.split()
            if len(parts) >= 4 and len(parts[0]) == 10 and parts[0][4] == "-":
                val_f = float(parts[3])
                val_nt = None if val_f >= 9999.0 else val_f
                hourly_records.append({
                    "utc": f"{parts[0]}T{parts[1][:8]}Z",
                    "dst_nt": val_nt,
                    "status": "IAGA-2002",
                    "storm_tier": classify_dst_storm(val_nt),
                })
    return hourly_records


# 1. Retired SWPC URL guard
assert resolve_swpc_endpoint("rtsw_mag").endswith("/json/rtsw/rtsw_mag_1m.json")
try:
    resolve_swpc_endpoint("https://services.swpc.noaa.gov/products/solar-wind/mag-1-day.json")
    raise AssertionError("Expected ValueError for retired 404 endpoint")
except ValueError:
    pass

# 2. SWPC Kp + RTSW active=True join (rejecting inactive/noisy backup sensors)
kp_rows = parse_swpc_kp_json([{"time_tag": "2026-12-08T09:00:00", "Kp": 1.67, "a_running": 6, "station_count": 8}])
assert kp_rows == [{"time_tag": "2026-12-08T09:00:00", "kp": 1.67, "a_running": 6, "station_count": 8}]

mag_sample = [
    {"time_tag": "2026-12-08T14:08:00", "source": "SOLAR1", "active": True, "bt": 3.9, "bz_gsm": 0.79, "overall_quality": 0},
    {"time_tag": "2026-12-08T14:08:00", "source": "ACE", "active": False, "bt": 9.9, "bz_gsm": -5.0, "overall_quality": 2},
]
wind_sample = [
    {"time_tag": "2026-12-08T14:08:00", "source": "SOLAR1", "active": True, "proton_speed": 489.3, "proton_density": 1.59, "max_data_flag": 0},
]
rtsw = parse_swpc_rtsw_json(mag_sample, wind_sample)
assert len(rtsw) == 1 and rtsw[0]["mag_source"] == "SOLAR1" and rtsw[0]["bt_nt"] == 3.9 and rtsw[0]["proton_speed_kms"] == 489.3

# 3. Kyoto WDC 120-byte fixed-width Dst (including adjacent negative cols '-125-140' + 9999 mask)
hours_cells = [" -15", " -42", " -85", "-125", "-140"] + [" -20"] * 18 + ["9999"]
dst_line = "DST2612*08RRX020   0" + "".join(f"{c:>4}" for c in hours_cells) + "9999"
assert len(dst_line) == 120
dst_out = parse_kyoto_dst_table(dst_line)
assert len(dst_out) == 24
assert dst_out[0]["dst_nt"] == -15 and dst_out[0]["status"] == "Quicklook"
assert dst_out[3]["dst_nt"] == -125 and dst_out[4]["dst_nt"] == -140 and dst_out[4]["storm_tier"] == "Intense"
assert dst_out[23]["dst_nt"] is None and dst_out[23]["storm_tier"] == "Missing"
print({"kp": kp_rows[0]["kp"], "rtsw_bz": rtsw[0]["bz_gsm_nt"], "dst_min": -140})
```

Verified output (local Python 3.14, December 10, 2026): rejects retired `products/solar-wind/*-1-day.json` URLs, isolates `active: true` `SOLAR1` L1 telemetry (`bt=3.9 nT`, `proton_speed=489.3 km/s`), parses `Kp=1.67`, and unpacks 120-byte Kyoto `Dst` rows including fused negative columns (`-125-140`) and `9999` masks.

## 2. `OVATION Prime` `65,160`-Point JSON Grid Lookup (`[lon, lat, prob]`)

`ovation_aurora_latest.json` stores `65,160` tuples ordered **`[longitude_deg_E, latitude_deg, aurora_prob]`** (`360` longitudes `0..359` × `181` latitudes `-90..+90`). Always index explicitly by coordinate rather than assuming list order, convert negative western longitudes via `lon % 360`, and keep **`Observation Time`** separate from **`Forecast Time`**:

```python
import json
import numpy as np

OVATION_EXPECTED_POINTS = 360 * 181  # 65,160


def build_ovation_grid(payload):
    """Build (181, 360) OVATION aurora probability array indexed by [lat+90, lon%360]."""
    doc = json.loads(payload) if isinstance(payload, str) else payload
    coords = doc.get("coordinates") or []
    if len(coords) != OVATION_EXPECTED_POINTS:
        raise ValueError(f"Expected {OVATION_EXPECTED_POINTS} OVATION points, got {len(coords)}")

    grid = np.full((181, 360), np.nan, dtype=float)
    for lon_e, lat, prob in coords:
        ix = int(round(lon_e)) % 360
        iy = int(round(lat)) + 90
        grid[iy, ix] = float(prob)

    iy_max, ix_max = np.unravel_index(np.nanargmax(grid), grid.shape)
    return {
        "observation_time": doc.get("Observation Time"),
        "forecast_time": doc.get("Forecast Time"),
        "point_count": len(coords),
        "grid_prob": grid,
        "peak": {"lon_deg_e": int(ix_max), "lat_deg": int(iy_max - 90), "prob_pct": float(grid[iy_max, ix_max])},
    }


def lookup_ovation_point(ovation_obj, lon_deg, lat_deg):
    """Lookup nearest 1-deg OVATION probability converting negative W longitudes to 0..359 E."""
    ix = int(round(float(lon_deg))) % 360
    iy = max(0, min(180, int(round(float(lat_deg))) + 90))
    return {
        "query_lon": lon_deg,
        "grid_lon_deg_e": ix,
        "grid_lat_deg": iy - 90,
        "aurora_prob_pct": float(ovation_obj["grid_prob"][iy, ix]),
    }


# Build full 65,160-point synthetic OVATION payload matching Dec 8 peak [117, 72, 20] + Fairbanks (-148E -> 212E, 65N)
pts = [[lon, lat, 0] for lon in range(360) for lat in range(-90, 91)]
for item in pts:
    if item[0] == 117 and item[1] == 72:
        item[2] = 20
    elif item[0] == 212 and item[1] == 65:
        item[2] = 14

ov_doc = {
    "Observation Time": "2026-12-08T14:03:00Z",
    "Forecast Time": "2026-12-08T14:56:00Z",
    "coordinates": pts,
}
ov = build_ovation_grid(ov_doc)
fairbanks = lookup_ovation_point(ov, -147.72, 64.84)
assert ov["point_count"] == 65160 and ov["grid_prob"].shape == (181, 360)
assert ov["peak"] == {"lon_deg_e": 117, "lat_deg": 72, "prob_pct": 20.0}
assert fairbanks["grid_lon_deg_e"] == 212 and fairbanks["grid_lat_deg"] == 65 and fairbanks["aurora_prob_pct"] == 14.0
print({"peak": ov["peak"], "fairbanks": fairbanks})
```

Verified output (local Python 3.14 / numpy 2.4.2, December 10, 2026): ingests all `65,160` `[lon, lat, prob]` tuples into `(181, 360)`, recovers peak `20%` at `[117°E, 72°N]`, and maps Fairbanks `(-147.72°, 64.84°N)` to `(212°E, 65°N)` (`14%`).

## 3. NOAA `R` / `S` / `G` Scales & GOES `0.1–0.8 nm` Flare Classifiers

NOAA `R` (Radio Blackout), `S` (Solar Radiation Storm), and `G` (Geomagnetic Storm) scales follow exact physical thresholds. Always require GOES X-ray **`energy == "0.1-0.8nm"`** (never the `0.05–0.4 nm` short channel) before assigning flare class (`A`/`B`/`C`/`M`/`X`) and `R` scale, and convert SWPC decimal `Kp` thirds (`5- = 4.67`, `9- = 8.67`) cleanly to `G1–G5`:

```python
import json


def classify_goes_flare_and_r_scale(flux_wm2, energy="0.1-0.8nm"):
    """Classify GOES 0.1-0.8 nm soft X-ray flux into A/B/C/M/X class and NOAA R0-R5 scale."""
    if energy != "0.1-0.8nm":
        raise ValueError(f"Flare/R-scale requires primary '0.1-0.8nm' channel, got {energy!r}")
    f = float(flux_wm2)
    if f < 0.0:
        raise ValueError("Flux must be non-negative")

    bands = [(1e-4, "X"), (1e-5, "M"), (1e-6, "C"), (1e-7, "B"), (1e-8, "A")]
    flare_class = f"A{f / 1e-8:.1f}"
    for base, letter in bands:
        if f >= base:
            flare_class = f"{letter}{f / base:.1f}"
            break

    if f >= 2e-3:
        r_scale = "R5"
    elif f >= 1e-3:
        r_scale = "R4"
    elif f >= 1e-4:
        r_scale = "R3"
    elif f >= 5e-5:
        r_scale = "R2"
    elif f >= 1e-5:
        r_scale = "R1"
    else:
        r_scale = "R0"
    return {"flux_wm2": f, "flare_class": flare_class, "r_scale": r_scale}


def classify_s_scale(proton_gt10mev_pfu):
    """Classify >10 MeV integral proton flux (pfu) into NOAA S0-S5 scale."""
    p = float(proton_gt10mev_pfu)
    if p >= 100000.0:
        return "S5"
    if p >= 10000.0:
        return "S4"
    if p >= 1000.0:
        return "S3"
    if p >= 100.0:
        return "S2"
    if p >= 10.0:
        return "S1"
    return "S0"


def classify_g_scale(kp):
    """Classify planetary Kp (including 0.33/0.67 decimal thirds: 4.67=5-, 8.67=9-) into G0-G5."""
    k = float(kp)
    if k >= 8.83:
        return "G5"   # Kp = 9 (9o)
    if k >= 7.67:
        return "G4"   # Kp = 8-, 8o, 8+, 9- (7.67..8.67)
    if k >= 6.67:
        return "G3"   # Kp = 7-, 7o, 7+
    if k >= 5.67:
        return "G2"   # Kp = 6-, 6o, 6+
    if k >= 4.67:
        return "G1"   # Kp = 5-, 5o, 5+
    return "G0"


def parse_swpc_noaa_scales(payload):
    """Extract current ('0') and past-24h peak ('-1') R/S/G dictionaries from noaa-scales.json."""
    doc = json.loads(payload) if isinstance(payload, str) else payload
    out = {}
    for key, label in [("0", "current"), ("-1", "past_24h_peak")]:
        blk = doc.get(key) or {}
        out[label] = {
            "date_stamp": blk.get("DateStamp"),
            "time_stamp": blk.get("TimeStamp"),
            "R": int((blk.get("R") or {}).get("Scale", 0)),
            "S": int((blk.get("S") or {}).get("Scale", 0)),
            "G": int((blk.get("G") or {}).get("Scale", 0)),
        }
    return out


# Cross-check Dec 8 verified values + storm boundaries + channel guard
b53 = classify_goes_flare_and_r_scale(5.315e-07, energy="0.1-0.8nm")
assert b53["flare_class"] == "B5.3" and b53["r_scale"] == "R0"
assert classify_goes_flare_and_r_scale(1.2e-04)["flare_class"] == "X1.2"
assert classify_goes_flare_and_r_scale(1.2e-04)["r_scale"] == "R3"
assert classify_goes_flare_and_r_scale(2.1e-03)["r_scale"] == "R5"

try:
    classify_goes_flare_and_r_scale(5.315e-07, energy="0.05-0.4nm")
    raise AssertionError("Expected ValueError for short-wave 0.05-0.4nm channel")
except ValueError:
    pass

assert classify_s_scale(1.5) == "S0" and classify_s_scale(10.0) == "S1" and classify_s_scale(1500.0) == "S3"
assert classify_g_scale(1.67) == "G0" and classify_g_scale(4.67) == "G1"
assert classify_g_scale(8.67) == "G4" and classify_g_scale(9.0) == "G5"

scales_parsed = parse_swpc_noaa_scales({
    "0": {"DateStamp": "2026-12-08", "TimeStamp": "14:09:00", "R": {"Scale": "0"}, "S": {"Scale": "0"}, "G": {"Scale": "0"}},
    "-1": {"DateStamp": "2026-12-08", "TimeStamp": "14:09:00", "R": {"Scale": "1"}, "S": {"Scale": "0"}, "G": {"Scale": "2"}},
})
assert scales_parsed["current"]["G"] == 0 and scales_parsed["past_24h_peak"]["G"] == 2
print({"b53": b53, "kp_9minus": classify_g_scale(8.67), "scales": scales_parsed["past_24h_peak"]})
```

Verified output (local Python 3.14, December 10, 2026): classifies `5.315e-07 W m⁻²` as `B5.3` / `R0`, rejects `0.05-0.4nm`, maps `Kp=1.67 -> G0`, `4.67 (5-) -> G1`, `8.67 (9-) -> G4`, `9.0 -> G5`, and extracts current vs 24h peak `R/S/G` states.

## Verification status of this file

| Item | Label | Check |
| --- | --- | --- |
| `resolve_swpc_endpoint`, `parse_swpc_kp_json`, `parse_swpc_rtsw_json`, & `parse_kyoto_dst_table` | Documented (synthetic fixture verified) | local Python 3.14, December 10, 2026 |
| `build_ovation_grid` (`65,160` pts) & `lookup_ovation_point` | Documented (synthetic `65,160`-pt fixture verified) | local Python 3.14 / numpy 2.4.2, December 10, 2026 |
| GOES `0.1–0.8 nm` flare & NOAA `R` / `S` / `G` scale classifiers | Documented (arithmetic + boundary verified) | local Python 3.14, December 10, 2026 |
| Preserved Dec 8 SWPC & GFZ Potsdam decodes | Preserved evidence | Dec 8, 2026 ([space-weather-sources.md](space-weather-sources.md)) |
