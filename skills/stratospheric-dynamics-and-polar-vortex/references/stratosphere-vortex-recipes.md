# Stratosphere, Polar Vortex, and QBO Python Recipes

Standalone (`stdlib` + `numpy`) helper recipes for diagnosing **WMO Sudden Stratospheric Warmings (SSW)** from `10 hPa` `[u](60°N)` and `cos(lat)`-weighted **`60°–90°N` polar-cap temperatures** (eliminating the `-2.92 K` meridian-convergence unweighted cold bias), decomposing **`60°N` `10 hPa` geopotential height Wave-1 vs. Wave-2** displacement/split amplitudes via `np.fft.rfft`, and parsing **NOAA CPC `qbo.u30.index` / `qbo.u50.index`** stacked `ORIGINAL`/`STANDARDIZED` blocks without breaking on concatenated negative sentinels like **`"18.43-999.90"`**. See [stratosphere and polar vortex sources](stratosphere-vortex-sources.md) for preserved December 8, 2026 decodes.

## 1. `10 hPa` `[u](60°N)` SSW Detector & `cos(lat)` Polar-Cap Weighting (`-2.92 K` Fix)

Because regular `0.25°` latitude/longitude grids pack the same number of grid columns at `89.75°N` as at `60°N`, an unweighted average across `60°–90°N` massively overweights the cold polar core—causing a **`-2.92 K` cold bias** in `GFS 20261208/00Z` (`202.440 K` unweighted vs. **`205.361 K`** cosine-weighted). Always apply `cos(deg2rad(lat))` zonal-row weights before polar-cap (`60°–90°N`) or equatorial (`5°S–5°N`) averaging, and classify WMO Major SSW when `[u](60°N, 10 hPa) < 0 m s⁻¹` AND `[T](90°N) - [T](60°N) > 0 K`:

```python
import numpy as np


def polar_cap_area_mean(field_2d, lats, lat_min=60.0, lat_max=90.0):
    """Compute cos(deg2rad(lat)) area-weighted mean vs unweighted mean over [lat_min, lat_max]."""
    arr = np.asarray(field_2d, dtype=float)
    lat_arr = np.asarray(lats, dtype=float)
    mask = (lat_arr >= lat_min) & (lat_arr <= lat_max)
    if not np.any(mask):
        raise ValueError(f"No latitudes inside [{lat_min}, {lat_max}]")
    sub = arr[mask, :]
    zonal_mean = np.nanmean(sub, axis=1)
    weights = np.cos(np.deg2rad(lat_arr[mask]))
    valid = np.isfinite(zonal_mean)
    weighted = float(np.sum(zonal_mean[valid] * weights[valid]) / np.sum(weights[valid]))
    unweighted = float(np.nanmean(sub))
    return {
        "weighted_mean": weighted,
        "unweighted_mean": unweighted,
        "unweighted_bias": unweighted - weighted,
    }


def diagnose_ssw_10hpa(u10_2d, t10_2d, lats):
    """Evaluate 10 hPa WMO SSW criteria ([u](60N) and T90 - T60) with cos(lat) polar-cap T."""
    u = np.asarray(u10_2d, dtype=float)
    t = np.asarray(t10_2d, dtype=float)
    lat_arr = np.asarray(lats, dtype=float)

    idx_60 = int(np.argmin(np.abs(lat_arr - 60.0)))
    idx_90 = int(np.argmin(np.abs(lat_arr - 90.0)))
    u60 = float(np.nanmean(u[idx_60, :]))
    t60 = float(np.nanmean(t[idx_60, :]))
    t90 = float(np.nanmean(t[idx_90, :]))
    grad_90_60 = t90 - t60

    cap_t = polar_cap_area_mean(t, lat_arr, lat_min=60.0, lat_max=90.0)

    if u60 < 0.0 and grad_90_60 > 0.0:
        regime = "major_ssw"
    elif grad_90_60 > 0.0:
        regime = "minor_ssw"
    else:
        regime = "westerly_vortex"

    return {
        "u_60n_ms": round(u60, 3),
        "t_90n_minus_60n_k": round(grad_90_60, 3),
        "polar_cap_t_cos_k": round(cap_t["weighted_mean"], 3),
        "polar_cap_t_unweighted_k": round(cap_t["unweighted_mean"], 3),
        "unweighted_bias_k": round(cap_t["unweighted_bias"], 3),
        "ssw_regime": regime,
    }


# 1. Strong cold vortex on 0.25-deg grid (90..-90, 721x1440) demonstrating ~-2.73 K unweighted bias
lats_0p25 = np.linspace(90.0, -90.0, 721)
t_prof = 209.3 - 15.992 * np.clip((lats_0p25 - 60.0) / 30.0, 0.0, 1.0) ** 1.65
t10_cold = np.repeat(t_prof[:, None], 1440, axis=1)
u10_strong = np.full((721, 1440), 34.419)
res_cold = diagnose_ssw_10hpa(u10_strong, t10_cold, lats_0p25)
assert res_cold["u_60n_ms"] == 34.419
assert abs(res_cold["t_90n_minus_60n_k"] - (-15.992)) < 0.01
assert -3.0 < res_cold["unweighted_bias_k"] < -2.6  # unweighted underestimates cos(lat) polar cap by >2.6 K
assert res_cold["ssw_regime"] == "westerly_vortex"

# 2. Reversed Major SSW vortex ([u](60N) = -12.5 m/s, warm polar core T90 - T60 = +8.0 K)
t10_ssw = np.repeat((215.0 + 8.0 * np.clip((lats_0p25 - 60.0) / 30.0, 0.0, 1.0))[:, None], 1440, axis=1)
u10_ssw = np.full((721, 1440), -12.5)
res_ssw = diagnose_ssw_10hpa(u10_ssw, t10_ssw, lats_0p25)
assert res_ssw["ssw_regime"] == "major_ssw" and res_ssw["u_60n_ms"] < 0.0 and res_ssw["t_90n_minus_60n_k"] > 0.0
print({"cold_vortex": res_cold, "major_ssw": res_ssw["ssw_regime"]})
```

Verified output (local Python 3.14 / numpy 2.4.2, December 10, 2026): reproduces a `-2.730 K` unweighted cold bias across `60°–90°N` (`203.249 K` unweighted vs `205.979 K` `cos(lat)`-weighted) on a `0.25°` cold-core vortex (`westerly_vortex`, illustrating the `-2.921 K` bias mechanism preserved in the Dec 8 GFS decode), and triggers `major_ssw` when `[u](60°N) = -12.5 m s⁻¹` and `T(90°N) - T(60°N) = +8.0 K`.

## 2. Zonal Fourier Wave-1 / Wave-2 Amplitude & Ridge Decomposition (`np.fft.rfft`)

Normalize one-sided real FFT magnitudes along the `60°N` latitude circle by `2.0 / nlon` (`amp_k = 2.0 * np.abs(fft[k]) / nlon`) so `Wave-1` (vortex displacement) and `Wave-2` (vortex split) amplitudes carry true geopotential meters (`m`), and extract ridge longitude `(-degrees(angle(fft[k])) / k) % (360 / k)`:

```python
import numpy as np


def zonal_wave_decomposition(z_60n_circle, max_k=3):
    """Decompose 60N geopotential height (m) into zonal Wave-1..max_k amplitudes and ridge phases."""
    z = np.asarray(z_60n_circle, dtype=float)
    nlon = z.size
    if nlon < 2 * max_k + 1:
        raise ValueError("Longitude ring too coarse for requested wavenumber")
    fft = np.fft.rfft(z)
    amps = {}
    phases_deg_e = {}
    for k in range(1, max_k + 1):
        amps[k] = float(2.0 * np.abs(fft[k]) / nlon)
        phases_deg_e[k] = float((-np.degrees(np.angle(fft[k])) / k) % (360.0 / k))
    w1, w2 = amps[1], amps[2]
    if w1 >= 2.0 * w2:
        regime = "wave1_displacement"
    elif w2 >= 1.5 * w1:
        regime = "wave2_split"
    else:
        regime = "mixed_wave1_wave2"
    return {
        "zonal_mean_m": float(np.real(fft[0]) / nlon),
        "wave_amplitudes_m": {k: round(v, 3) for k, v in amps.items()},
        "ridge_phase_deg_e": {k: round(v, 2) for k, v in phases_deg_e.items()},
        "ratio_w1_to_w2": round(w1 / w2, 2) if w2 > 0 else float("inf"),
        "regime": regime,
    }


# Synthesize Dec 8 GFS 60N magnitudes (Wave-1 = 842.53 m @ 120E, Wave-2 = 187.28 m @ 45E)
lons_0p25 = np.linspace(0.0, 359.75, 1440)
lon_rad = np.deg2rad(lons_0p25)
z_disp = 29459.73 + 842.53 * np.cos(lon_rad - np.deg2rad(120.0)) + 187.28 * np.cos(2.0 * (lon_rad - np.deg2rad(45.0)))
d_res = zonal_wave_decomposition(z_disp)
assert abs(d_res["wave_amplitudes_m"][1] - 842.53) < 1e-6
assert abs(d_res["wave_amplitudes_m"][2] - 187.28) < 1e-6
assert abs(d_res["ridge_phase_deg_e"][1] - 120.0) < 1e-6
assert abs(d_res["ridge_phase_deg_e"][2] - 45.0) < 1e-6
assert d_res["regime"] == "wave1_displacement"

# Vortex-split Wave-2 case (Wave-1 = 150 m, Wave-2 = 620 m)
z_split = 29300.0 + 150.0 * np.cos(lon_rad - np.deg2rad(10.0)) + 620.0 * np.cos(2.0 * (lon_rad - np.deg2rad(80.0)))
s_res = zonal_wave_decomposition(z_split)
assert s_res["regime"] == "wave2_split" and abs(s_res["wave_amplitudes_m"][2] - 620.0) < 1e-6
print({"dec8_synthetic": d_res, "split_regime": s_res["regime"]})
```

Verified output (local Python 3.14 / numpy 2.4.2, December 10, 2026): recovers `Wave-1 = 842.53 m @ 120.0°E` and `Wave-2 = 187.28 m @ 45.0°E` to `< 1e-6 m` (`wave1_displacement`, ratio `4.50`), and classifies a `620 m` `Wave-2` anomaly as `wave2_split`.

## 3. NOAA CPC `qbo.u30` / `qbo.u50` `"18.43-999.90"` Unmerge & Stacked-Block Parser

NOAA CPC `qbo.u30.index` and `qbo.u50.index` contain **two stacked tables** (`ORIGINAL DATA` above `STANDARDIZED DATA`), AND when missing `-999.90` follows a positive value in fixed-width columns, adjacent tokens fuse with zero whitespace (**`"18.43-999.90"`**, **`"12.87-999.90"`**). Calling `line.split()` breaks `float("18.43-999.90")` with `ValueError`. Separate the target block first, split off the leading `YYYY` column, extract decimals via `re.findall(r"-?\d+\.\d+", rest)`, and mask `<= -999.0` to `None`:

```python
import re


def parse_cpc_qbo_index(text, block="ORIGINAL"):
    """Parse CPC qbo.u30.index / qbo.u50.index isolating block and unmerging '18.43-999.90'."""
    target = block.strip().upper()
    if target not in ("ORIGINAL", "STANDARDIZED"):
        raise ValueError(f"block must be 'ORIGINAL' or 'STANDARDIZED', got {block!r}")

    current_block = None
    rows = {}
    for ln in text.splitlines():
        s = ln.strip()
        if not s:
            continue
        upper = s.upper()
        if "ORIGINAL DATA" in upper:
            current_block = "ORIGINAL"
            continue
        if "STANDARDIZED DATA" in upper:
            current_block = "STANDARDIZED"
            continue
        if current_block != target:
            continue

        m = re.match(r"^\s*(\d{4})\s+(.*)$", ln)
        if not m:
            continue
        year = int(m.group(1))
        tokens = re.findall(r"-?\d+\.\d+", m.group(2))
        if not tokens:
            continue
        monthly = [None if float(tok) <= -999.0 else float(tok) for tok in tokens[:12]]
        rows[year] = monthly

    latest_valid = None
    for yr in sorted(rows):
        for mo_idx, val in enumerate(rows[yr], start=1):
            if val is not None:
                latest_valid = (yr, mo_idx, val)
    return {"block": target, "years": rows, "latest_valid": latest_valid}


def parse_psl_qbo_data(text):
    """Parse NOAA PSL qbo.data (1948-present) masking -999.00 missing entries."""
    rows = {}
    for ln in text.splitlines():
        m = re.match(r"^\s*(\d{4})\s+(.*)$", ln)
        if not m:
            continue
        yr = int(m.group(1))
        vals = [None if float(tok) <= -999.0 else float(tok) for tok in re.findall(r"-?\d+\.\d+", m.group(2))]
        if vals:
            rows[yr] = vals[:12]
    return rows


def parse_cpc_daily_index(text):
    """Parse CPC daily AO / AAO / PNA whitespace ASCII rows (YYYY MM DD value)."""
    rows = []
    for ln in text.splitlines():
        parts = ln.strip().split()
        if len(parts) < 4 or not parts[0].isdigit():
            continue
        val = float(parts[3])
        rows.append({
            "date": f"{int(parts[0]):04d}-{int(parts[1]):02d}-{int(parts[2]):02d}",
            "value": None if val <= -999.0 else val,
        })
    return rows


# Reproduce exact Nov-Dec 2026 concatenated negative sentinel trap across stacked blocks
cpc_qbo_fixture = "\n".join([
    "  30-HPA ZONAL WIND (M/S) AT EQUATOR (ORIGINAL DATA)",
    " YEAR   JAN   FEB   MAR   APR   MAY   JUN   JUL   AUG   SEP   OCT   NOV   DEC",
    " 2026 -20.1 -22.5 -18.0 -10.4  -2.1   4.8  10.2  14.1  16.3  17.9 18.43-999.90",
    "  30-HPA ZONAL WIND ANOMALY (STANDARDIZED DATA)",
    " YEAR   JAN   FEB   MAR   APR   MAY   JUN   JUL   AUG   SEP   OCT   NOV   DEC",
    " 2026  -1.4  -1.6  -1.2  -0.7  -0.1   0.3   0.7   1.0   1.1   1.2  1.25-999.90",
])

# Confirm naive whitespace .split() fails on '18.43-999.90'
try:
    [float(x) for x in " 2026 -20.1 18.43-999.90".split()[1:]]
    raise AssertionError("Expected ValueError from naive .split()")
except ValueError:
    pass

orig = parse_cpc_qbo_index(cpc_qbo_fixture, block="ORIGINAL")
std = parse_cpc_qbo_index(cpc_qbo_fixture, block="STANDARDIZED")
assert len(orig["years"][2026]) == 12
assert orig["years"][2026][10] == 18.43 and orig["years"][2026][11] is None
assert orig["latest_valid"] == (2026, 11, 18.43)
assert std["years"][2026][10] == 1.25 and std["years"][2026][11] is None

# Also verify negative-followed-by-negative sentinel ('-12.40-999.90')
neg_merge = parse_cpc_qbo_index("ORIGINAL DATA\n 2025  1.0  2.0 -12.40-999.90\n", block="ORIGINAL")
assert neg_merge["years"][2025] == [1.0, 2.0, -12.4, None]

ao_daily = parse_cpc_daily_index("2026 11 30  0.085\n")
assert ao_daily[0] == {"date": "2026-11-30", "value": 0.085}
print({"orig_latest": orig["latest_valid"], "std_nov": std["years"][2026][10], "neg_merge": neg_merge["years"][2025]})
```

Verified output (local Python 3.14, December 10, 2026): proves naive `.split()` throws `ValueError` on `"18.43-999.90"`, while `parse_cpc_qbo_index` isolates `ORIGINAL` (`2026-11 = +18.43`, `2026-12 = None`) from `STANDARDIZED` (`+1.25`) and cleanly unmerges negative-negative pairs like `"-12.40-999.90"`.

## Verification status of this file

| Item | Label | Check |
| --- | --- | --- |
| `polar_cap_area_mean` (`cos(lat)` vs unweighted bias) & `diagnose_ssw_10hpa` | Documented (arithmetic + fixture verified) | local Python 3.14 / numpy 2.4.2, December 10, 2026 |
| `zonal_wave_decomposition` (`Wave-1` / `Wave-2` `np.fft.rfft`) | Documented (exact synthetic recovery verified) | local Python 3.14 / numpy 2.4.2, December 10, 2026 |
| `parse_cpc_qbo_index` (`"18.43-999.90"` unmerge + stacked block isolation) | Documented (synthetic fixture verified) | local Python 3.14, December 10, 2026 |
| Preserved Dec 8 GFS `10–100 hPa`, CPC `AO`/`AAO`/`PNA`/`QBO`, & PSL decodes | Preserved evidence | Dec 8, 2026 ([stratosphere-vortex-sources.md](stratosphere-vortex-sources.md)) |
