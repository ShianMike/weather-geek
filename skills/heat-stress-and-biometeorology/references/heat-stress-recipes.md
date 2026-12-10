# Heat Stress, Biometeorology, UTCI, and NOAA NBM Apparent Temperature Recipes

Standalone Python recipes (`stdlib` + `numpy`) for computing **NWS Rothfusz Heat Index** (with Steadman low-temperature blend and dry/humid boundary adjustments), **NWS Wind Chill** (enforcing `T <= 50 °F` & `V > 3 mph`), **Stull (2011) Wet-Bulb Temperature (`Tw`)**, **simplified vs. full ISO 7243 outdoor `WBGT`**, **Copernicus `UTCI` (Bröde et al., 2012)** domain guards & `ERA5-HEAT` Kelvin classification, and **NOAA NBM `APTMP` vs. `TMP`** `.idx` byte-range subsetting and thermal regime separation. See [heat stress and biometeorology sources](heat-stress-sources.md) for verified December 2026 checks and checksums.

## 1. NWS Rothfusz Heat Index & NWS Wind Chill (with domain guards)

Standard **NWS Heat Index** assumes shaded light-wind conditions (`>= 80 °F`), while **NWS Wind Chill** is defined strictly for `T <= 50 °F` and wind speed `> 3 mph`. Never extrapolate either regression outside its calibrated envelope without flagging `in_valid_domain=False`.

```python
import math
import numpy as np


def _hi_alert_tier(hi_f):
    if hi_f < 80.0:
        return "Below Caution"
    if hi_f < 90.0:
        return "Caution"
    if hi_f < 103.0:
        return "Extreme Caution"
    if hi_f < 125.0:
        return "Danger"
    return "Extreme Danger"


def compute_nws_heat_index_f(temp_f, rh_pct):
    """Compute NWS Heat Index (degF/degC) using Steadman simple blend and Rothfusz adjustments."""
    t = float(temp_f)
    rh = max(0.0, min(100.0, float(rh_pct)))
    hi_simple = 0.5 * (t + 61.0 + (t - 68.0) * 1.2 + rh * 0.094)
    if 0.5 * (hi_simple + t) < 80.0:
        hi = hi_simple
        regime = "steadman_simple"
    else:
        hi = (
            -42.379
            + 2.04901523 * t
            + 10.14333127 * rh
            - 0.22475541 * t * rh
            - 6.83783e-3 * (t ** 2)
            - 5.481717e-2 * (rh ** 2)
            + 1.22874e-3 * (t ** 2) * rh
            + 8.5282e-4 * t * (rh ** 2)
            - 1.99e-6 * (t ** 2) * (rh ** 2)
        )
        regime = "rothfusz"
        if rh < 13.0 and 80.0 <= t <= 112.0:
            hi -= ((13.0 - rh) / 4.0) * math.sqrt((17.0 - abs(t - 95.0)) / 17.0)
            regime = "rothfusz_dry_adj"
        elif rh > 85.0 and 80.0 <= t <= 87.0:
            hi += ((rh - 85.0) / 10.0) * ((87.0 - t) / 5.0)
            regime = "rothfusz_humid_adj"

    return {
        "heat_index_f": round(hi, 2),
        "heat_index_c": round((hi - 32.0) * 5.0 / 9.0, 2),
        "regime": regime,
        "alert_tier": _hi_alert_tier(hi),
    }


def compute_nws_wind_chill_f(temp_f, wind_mph):
    """Compute NWS Wind Chill (degF/degC), rejecting T > 50 degF or wind <= 3 mph."""
    t = float(temp_f)
    v = max(0.0, float(wind_mph))
    if t > 50.0 or v <= 3.0:
        return {
            "wind_chill_f": round(t, 2),
            "wind_chill_c": round((t - 32.0) * 5.0 / 9.0, 2),
            "in_valid_domain": False,
        }
    wc = 35.74 + 0.6215 * t - 35.75 * (v ** 0.16) + 0.4275 * t * (v ** 0.16)
    return {
        "wind_chill_f": round(wc, 2),
        "wind_chill_c": round((wc - 32.0) * 5.0 / 9.0, 2),
        "in_valid_domain": True,
    }


def compute_nws_wind_chill_c(temp_c, wind_ms):
    """SI wrapper for NWS Wind Chill accepting degC and 10-m wind in m/s."""
    return compute_nws_wind_chill_f(temp_c * 9.0 / 5.0 + 32.0, wind_ms * 2.236936)
```

## 2. Stull (2011) Wet-Bulb Temperature (`Tw`) & Simplified vs. Full `WBGT`

**Stull (2011)** estimates thermodynamic wet-bulb temperature $T_w$ at sea-level pressure (`1013.25 hPa`, valid `T in [-20, 50] °C`, `RH in [5, 99]%`). Simplified **BoM `sWBGT`** estimates heat stress from `Ta` and vapor pressure alone assuming moderate sun and light wind, whereas true **ISO 7243 `WBGT`** uses black-globe temperature $T_g$ directly (`0.7 Tw + 0.2 Tg + 0.1 Ta` outdoors).

```python
def compute_stull_wet_bulb_c(temp_c, rh_pct):
    """Compute Stull (2011) empirical wet-bulb temperature (degC) at standard sea-level pressure."""
    t = float(temp_c)
    rh = float(rh_pct)
    in_domain = (-20.0 <= t <= 50.0) and (5.0 <= rh <= 99.0)
    tw = (
        t * math.atan(0.151977 * math.sqrt(rh + 8.313659))
        + math.atan(t + rh)
        - math.atan(rh - 1.676331)
        + 0.00391838 * (rh ** 1.5) * math.atan(0.023101 * rh)
        - 4.686035
    )
    return {
        "wet_bulb_c": round(tw, 2),
        "in_stull_domain": in_domain,
        "pressure_assumption_hpa": 1013.25,
    }


def _wbgt_flag(wbgt_c):
    if wbgt_c < 27.8:
        return "White (<82 F)"
    if wbgt_c < 29.4:
        return "Green (82-84.9 F)"
    if wbgt_c < 31.1:
        return "Yellow (85-87.9 F)"
    if wbgt_c < 32.2:
        return "Red (88-89.9 F)"
    return "Black (>=90 F)"


def compute_wbgt(temp_c, rh_pct, globe_temp_c=None):
    """Compute simplified BoM sWBGT (no solar/wind input) and full ISO 7243 outdoor WBGT if Tg given."""
    t = float(temp_c)
    rh = max(0.0, min(100.0, float(rh_pct)))
    e_hpa = (rh / 100.0) * 6.105 * math.exp(17.27 * t / (237.7 + t))
    simplified_wbgt_c = 0.567 * t + 0.393 * e_hpa + 3.94
    tw = compute_stull_wet_bulb_c(t, max(5.0, min(99.0, rh)))["wet_bulb_c"]

    out = {
        "wet_bulb_c": tw,
        "simplified_wbgt_c": round(simplified_wbgt_c, 2),
        "simplified_flag": _wbgt_flag(simplified_wbgt_c),
        "simplified_warning": "Omits direct solar globe load & wind variability; use Tg for sunlit work",
    }
    if globe_temp_c is not None:
        tg = float(globe_temp_c)
        wbgt_out = 0.7 * tw + 0.2 * tg + 0.1 * t
        wbgt_in = 0.7 * tw + 0.3 * tg
        out.update({
            "wbgt_outdoor_c": round(wbgt_out, 2),
            "wbgt_indoor_c": round(wbgt_in, 2),
            "outdoor_flag": _wbgt_flag(wbgt_out),
        })
    return out
```

## 3. UTCI (Bröde et al., 2012) input validator & `ERA5-HEAT` Kelvin decoder

The **Universal Thermal Climate Index (UTCI)** models physiological thermoregulation using air temperature $T_a$, mean radiant temperature $T_{mrt}$, **10-m wind speed $v_a$** (clamped to `[0.5, 17.0] m s⁻¹`), and water vapor pressure $p_a$. Never truncate Bröde et al.'s 210-term 6th-order polynomial manually; validate inputs and either invoke `pythermalcomfort` or decode precomputed Copernicus CDS `ERA5-HEAT` (`derived-utci-historical`) Kelvin grids (`K -> °C`).

```python
UTCI_STRESS_BINS = (
    (-math.inf, -40.0, "Extreme cold stress"),
    (-40.0, -27.0, "Very strong cold stress"),
    (-27.0, -13.0, "Strong cold stress"),
    (-13.0, 0.0, "Moderate cold stress"),
    (0.0, 9.0, "Slight cold stress"),
    (9.0, 26.0, "No thermal stress"),
    (26.0, 32.0, "Moderate heat stress"),
    (32.0, 38.0, "Strong heat stress"),
    (38.0, 46.0, "Very strong heat stress"),
    (46.0, math.inf, "Extreme heat stress"),
)


def prepare_utci_inputs(ta_c, tmrt_c, wind_ms, rh_pct, wind_height_m=10.0):
    """Validate UTCI meteorological inputs and scale surface wind to 10 m height."""
    ta = float(ta_c)
    tmrt = float(tmrt_c)
    d_tmrt = tmrt - ta
    u_raw = max(0.0, float(wind_ms))
    z = float(wind_height_m)
    u10 = u_raw if abs(z - 10.0) < 1e-9 else u_raw * math.log(10.0 / 0.01) / math.log(z / 0.01)
    va_clamped = min(17.0, max(0.5, u10))
    rh = max(0.0, min(100.0, float(rh_pct)))
    pa_kpa = (rh / 100.0) * 0.61078 * math.exp((17.27 * ta) / (ta + 237.3))

    in_brode_domain = (
        (-50.0 <= ta <= 50.0)
        and (-30.0 <= d_tmrt <= 70.0)
        and (0.5 <= u10 <= 17.0)
    )
    return {
        "ta_c": ta,
        "tmrt_c": tmrt,
        "delta_tmrt_k": round(d_tmrt, 2),
        "va_10m_raw_ms": round(u10, 3),
        "va_10m_clamped_ms": round(va_clamped, 3),
        "pa_kpa": round(pa_kpa, 4),
        "in_brode_domain": in_brode_domain,
    }


def classify_utci_stress(utci_c):
    """Classify scalar UTCI (degC) into official Bröde et al. (2012) stress categories."""
    val = float(utci_c)
    if not math.isfinite(val):
        return "missing"
    for lo, hi, label in UTCI_STRESS_BINS:
        if lo < val <= hi:
            return label
    return "Extreme heat stress"


def decode_era5_heat_utci_kelvin(utci_k):
    """Convert Copernicus CDS ERA5-HEAT UTCI Kelvin array to degC and stress category counts."""
    arr_k = np.asarray(utci_k, dtype=float)
    valid = np.isfinite(arr_k)
    arr_c = np.where(valid, arr_k - 273.15, np.nan)
    vals = arr_c[valid]
    counts = {}
    for v in vals:
        lbl = classify_utci_stress(float(v))
        counts[lbl] = counts.get(lbl, 0) + 1
    return {
        "utci_c": arr_c,
        "valid_cells": int(vals.size),
        "min_c": round(float(np.min(vals)), 2) if vals.size else None,
        "max_c": round(float(np.max(vals)), 2) if vals.size else None,
        "stress_counts": counts,
    }


def compute_utci_brode_pythermalcomfort(ta_c, tmrt_c, wind_ms, rh_pct, wind_height_m=10.0):
    """exact 210-term Brode UTCI."""
    from pythermalcomfort.models import utci

    prep = prepare_utci_inputs(ta_c, tmrt_c, wind_ms, rh_pct, wind_height_m=wind_height_m)
    res = utci(tdb=prep["ta_c"], tr=prep["tmrt_c"], v=prep["va_10m_clamped_ms"], rh=rh_pct)
    val_c = float(res.utci)
    return {**prep, "utci_c": round(val_c, 2), "stress_category": classify_utci_stress(val_c)}


def fetch_era5_heat_cds(year, month, day, out_nc="era5_heat_utci.nc"):
    """fetch ERA5-HEAT from CDS."""
    import cdsapi

    client = cdsapi.Client()
    client.retrieve(
        "derived-utci-historical",
        {
            "variable": "universal_thermal_climate_index",
            "version": "1_1",
            "product_type": "consolidated_dataset",
            "year": f"{int(year):04d}",
            "month": f"{int(month):02d}",
            "day": [f"{int(day):02d}"],
            "format": "netcdf",
        },
        out_nc,
    )
    return out_nc
```

## 4. NOAA NBM `APTMP` vs. `TMP` `.idx` parser & thermal-regime diagnostic

Query **`noaa-nbm-grib2-pds`** (NOT generic `noaa-nbm-pds` which lacks core GRIB2 slices) or NOMADS `blend/prod/`. Extract `:APTMP:2 m above ground:` and `:TMP:2 m above ground:` byte ranges via `.idx`, convert `K -> °C`, and separate cold-sector wind-chill cooling (`APTMP - TMP < -0.5 °C`) from warm-sector heat-index amplification (`> +0.5 °C`).

```python
def build_nbm_grib_url(yyyymmdd, hh, fhr, domain="co", bucket="noaa-nbm-grib2-pds"):
    """Build NOAA NBM GRIB2 & .idx URL while blocking generic noaa-nbm-pds bucket mistakes."""
    if bucket != "noaa-nbm-grib2-pds":
        raise ValueError(f"Use bucket='noaa-nbm-grib2-pds' for NBM GRIB2/.idx objects, got {bucket!r}")
    base = f"https://{bucket}.s3.amazonaws.com/blend.{yyyymmdd}/{int(hh):02d}/core"
    fname = f"blend.t{int(hh):02d}z.core.f{int(fhr):03d}.{domain}.grib2"
    return {"grib2_url": f"{base}/{fname}", "idx_url": f"{base}/{fname}.idx"}


def parse_nbm_thermal_idx(idx_text, total_bytes=None):
    """Extract inclusive HTTP Range headers for NBM APTMP and TMP (2 m above ground)."""
    lines = [ln.strip() for ln in idx_text.splitlines() if ln.strip()]
    entries = []
    for ln in lines:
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
        elif total_bytes is not None:
            rec["end"] = int(total_bytes) - 1
            rec["nbytes"] = rec["end"] - rec["start"] + 1
            rec["range_header"] = f"bytes={rec['start']}-{rec['end']}"
        else:
            rec["end"] = None
            rec["nbytes"] = None
            rec["range_header"] = f"bytes={rec['start']}-"

    return {
        rec["var"]: rec
        for rec in entries
        if rec["var"] in ("APTMP", "TMP") and rec["level"] == "2 m above ground"
    }


def diagnose_nbm_aptmp_vs_tmp(aptmp_k, tmp_k, threshold_c=0.5):
    """Compare NBM 2m Apparent Temperature vs Air Temperature (K) across wind-chill & heat regimes."""
    apt_c = np.asarray(aptmp_k, dtype=float) - 273.15
    tmp_c = np.asarray(tmp_k, dtype=float) - 273.15
    valid = np.isfinite(apt_c) & np.isfinite(tmp_c)
    diff = np.where(valid, apt_c - tmp_c, np.nan)
    vals = diff[valid]
    return {
        "tmp_range_c": (round(float(np.min(tmp_c[valid])), 2), round(float(np.max(tmp_c[valid])), 2)),
        "aptmp_range_c": (round(float(np.min(apt_c[valid])), 2), round(float(np.max(apt_c[valid])), 2)),
        "max_wind_chill_cooling_c": round(float(np.min(vals)), 2),
        "max_heat_index_warming_c": round(float(np.max(vals)), 2),
        "wind_chill_cells": int(np.count_nonzero(vals < -threshold_c)),
        "neutral_cells": int(np.count_nonzero(np.abs(vals) <= threshold_c)),
        "heat_index_cells": int(np.count_nonzero(vals > threshold_c)),
    }


def fetch_nbm_thermal_eccodes(grib2_url, idx_record):
    """Range-fetch NBM APTMP/TMP slice."""
    import eccodes
    import requests

    resp = requests.get(grib2_url, headers={"Range": idx_record["range_header"]}, timeout=30)
    resp.raise_for_status()
    gid = eccodes.codes_new_from_message(resp.content)
    try:
        ni, nj = eccodes.codes_get(gid, "Ni"), eccodes.codes_get(gid, "Nj")
        vals = np.asarray(eccodes.codes_get_values(gid), dtype=float).reshape((nj, ni))
        return {"shortName": eccodes.codes_get(gid, "shortName"), "units": eccodes.codes_get(gid, "units"), "values": vals}
    finally:
        eccodes.codes_release(gid)
```

## 5. Executed synthetic verification demo

```python
def run_heat_stress_self_checks():
    # 1. NWS Rothfusz Heat Index (normal, dry adj, humid adj, Steadman) & Wind Chill
    hi_mod = compute_nws_heat_index_f(90.0, 60.0)
    hi_ext = compute_nws_heat_index_f(100.0, 50.0)
    hi_xdng = compute_nws_heat_index_f(100.0, 55.0)
    hi_dry = compute_nws_heat_index_f(95.0, 10.0)
    hi_hum = compute_nws_heat_index_f(84.0, 90.0)
    hi_low = compute_nws_heat_index_f(72.0, 50.0)
    assert abs(hi_mod["heat_index_f"] - 99.68) < 0.1 and hi_mod["alert_tier"] == "Extreme Caution"
    assert abs(hi_ext["heat_index_f"] - 118.32) < 0.1 and hi_ext["alert_tier"] == "Danger"
    assert hi_xdng["heat_index_f"] > 123.5
    assert hi_dry["regime"] == "rothfusz_dry_adj"
    assert hi_hum["regime"] == "rothfusz_humid_adj"
    assert hi_low["regime"] == "steadman_simple"

    wc_cold = compute_nws_wind_chill_f(0.0, 15.0)
    wc_calm = compute_nws_wind_chill_f(30.0, 2.0)
    wc_warm = compute_nws_wind_chill_f(60.0, 10.0)
    assert wc_cold["in_valid_domain"] is True and abs(wc_cold["wind_chill_f"] - (-19.4)) < 0.1
    assert wc_calm["in_valid_domain"] is False and wc_warm["in_valid_domain"] is False

    # 2. Stull (2011) Wet-Bulb benchmark (20 C, 50% RH -> 13.70 C) & simplified vs outdoor WBGT
    tw_ref = compute_stull_wet_bulb_c(20.0, 50.0)
    assert tw_ref["in_stull_domain"] is True and abs(tw_ref["wet_bulb_c"] - 13.70) <= 0.05
    wbgt_humid = compute_wbgt(33.0, 55.0, globe_temp_c=45.0)
    wbgt_sunny_dry = compute_wbgt(35.0, 15.0, globe_temp_c=58.0)
    assert abs(wbgt_humid["wbgt_outdoor_c"] - wbgt_humid["simplified_wbgt_c"]) > 2.0
    assert wbgt_sunny_dry["wbgt_outdoor_c"] > wbgt_sunny_dry["simplified_wbgt_c"]

    # 3. UTCI 2m->10m input validation + ERA5-HEAT Kelvin decoder
    prep = prepare_utci_inputs(ta_c=34.0, tmrt_c=58.0, wind_ms=2.0, rh_pct=45.0, wind_height_m=2.0)
    assert prep["in_brode_domain"] is True and prep["va_10m_raw_ms"] > 2.0
    era5_utci = decode_era5_heat_utci_kelvin([250.15, 290.15, 312.15, 321.15])
    assert era5_utci["stress_counts"] == {
        "Strong cold stress": 1,
        "No thermal stress": 1,
        "Very strong heat stress": 1,
        "Extreme heat stress": 1,
    }

    # 4. NBM bucket guard, .idx byte ranges (Dec 8 12Z f001), & APTMP vs TMP regimes
    try:
        build_nbm_grib_url("20261208", 12, 1, bucket="noaa-nbm-pds")
        raise AssertionError("noaa-nbm-pds should be rejected")
    except ValueError:
        pass
    nbm_idx = "\n".join([
        "1:0:d=2026120812:APTMP:2 m above ground:1 hour fcst:",
        "2:2273301:d=2026120812:DPT:2 m above ground:1 hour fcst:",
        "133:127826091:d=2026120812:TMP:2 m above ground:1 hour fcst:",
        "134:129880036:d=2026120812:RH:2 m above ground:1 hour fcst:",
    ])
    slices = parse_nbm_thermal_idx(nbm_idx)
    assert slices["APTMP"]["range_header"] == "bytes=0-2273300" and slices["APTMP"]["nbytes"] == 2273301
    assert slices["TMP"]["range_header"] == "bytes=127826091-129880035" and slices["TMP"]["nbytes"] == 2053945

    nbm_diag = diagnose_nbm_aptmp_vs_tmp(
        aptmp_k=[239.20, 280.00, 304.40],
        tmp_k=[250.20, 280.10, 301.10],
    )
    assert nbm_diag["max_wind_chill_cooling_c"] == -11.0
    assert nbm_diag["max_heat_index_warming_c"] == 3.3
    assert nbm_diag["wind_chill_cells"] == 1 and nbm_diag["neutral_cells"] == 1 and nbm_diag["heat_index_cells"] == 1

    return {
        "hi_90f_60rh": hi_mod["heat_index_f"],
        "wc_0f_15mph": wc_cold["wind_chill_f"],
        "stull_tw_20c_50rh": tw_ref["wet_bulb_c"],
        "wbgt_outdoor_c": wbgt_sunny_dry["wbgt_outdoor_c"],
        "utci_va_10m_from_2m": prep["va_10m_raw_ms"],
        "nbm_max_chill_delta_c": nbm_diag["max_wind_chill_cooling_c"],
        "nbm_max_heat_delta_c": nbm_diag["max_heat_index_warming_c"],
    }


if __name__ == "__main__":
    print(run_heat_stress_self_checks())
```

Verified local execution output (`Python 3.14.0` / `numpy 2.4.2`, synthetic fixtures + official NWS/Stull benchmarks): `{'hi_90f_60rh': 99.68, 'wc_0f_15mph': -19.4, 'stull_tw_20c_50rh': 13.7, 'wbgt_outdoor_c': 27.42, 'utci_va_10m_from_2m': 2.608, 'nbm_max_chill_delta_c': -11.0, 'nbm_max_heat_delta_c': 3.3}`, confirming NWS Heat Index / Wind Chill domain guards, Stull (2011) `20 °C / 50% -> 13.70 °C`, simplified vs. sunlit outdoor WBGT divergence, UTCI 10 m scaling, and NBM `.idx` `APTMP`/`TMP` differentials.

## Verification status of this file

| Item | Label | Check |
| --- | --- | --- |
| `compute_nws_heat_index_f` & `compute_nws_wind_chill_f` | Documented (official NWS chart points cross-checked) | Local Python 3.14, December 10, 2026 |
| `compute_stull_wet_bulb_c` & `compute_wbgt` | Documented (Stull 2011 `20 °C / 50% -> 13.70 °C` verified) | Local Python 3.14, December 10, 2026 |
| `prepare_utci_inputs`, `classify_utci_stress`, & `decode_era5_heat_utci_kelvin` | Documented (synthetic fixture verified) | Local Python 3.14 / `numpy 2.4.2`, December 10, 2026 |
| `parse_nbm_thermal_idx` & `diagnose_nbm_aptmp_vs_tmp` | Documented (reproduces Dec 8 NBM byte ranges & `-11/+3.3 °C` deltas) | Local Python 3.14, December 10, 2026 |
| `compute_utci_brode_pythermalcomfort`, `fetch_era5_heat_cds`, & `fetch_nbm_thermal_eccodes` | Documented, Replay pending | `ast.parse` verified (`pythermalcomfort`/`cdsapi`/`eccodes` absent locally; Dec 8 checks in [heat-stress-sources.md](heat-stress-sources.md)) |
