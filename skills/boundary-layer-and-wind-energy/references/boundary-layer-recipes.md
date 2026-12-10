# Boundary Layer and Wind-Energy Python Recipes

Standalone (`stdlib` + `numpy`) helper recipes for computing **moist air-density-adjusted Wind Power Density** (`0.5 * ρ * V³` from `p`, `T`, and specific humidity `q` vs. naive `1.225 kg m⁻³`), **Hellmann wind-shear exponents `α`** (`80 m` / `100 m` vs. `10 m`) with calm-wind explosion guards, **mixing height (`HPBL`) & Ventilation Index (`VI = HPBL × V_hub`)**, and **ECMWF IFS Open Data JSON-lines `.index`** byte-range selection with an explicit **omitted-`blh` guard**. See [boundary-layer and wind-energy sources](boundary-layer-sources.md) for preserved December 8, 2026 decodes.

## 1. Air-Density-Adjusted Wind Power Density (`0.5 * ρ * V³` from `p, T, q` vs. `1.225`)

Assuming standard sea-level density (`1.225 kg m⁻³`) systematically overestimates wind power density over elevated terrain, warm daytime regimes, and humid air masses because moist virtual temperature $T_v$ reduces air density:

$$T_v = T \frac{1 + q / \varepsilon}{1 + q}, \qquad \rho = \frac{p}{R_d \, T_v}, \qquad \mathrm{WPD} = \frac{1}{2} \rho V^3$$

where $R_d = 287.05\text{ J kg}^{-1}\text{ K}^{-1}$, $R_v = 461.50\text{ J kg}^{-1}\text{ K}^{-1}$, $\varepsilon = R_d / R_v \approx 0.62199$, and $q$ is specific humidity ($\text{kg kg}^{-1}$).

```python
import numpy as np

R_DRY = 287.05
R_VAPOR = 461.50
EPSILON = R_DRY / R_VAPOR  # ~0.6219935
STD_SEA_LEVEL_RHO = 1.225


def moist_air_density(pressure_pa, temp_k, q_kgkg=0.0):
    """Compute moist air density rho (kg m^-3) from pressure (Pa), T (K), and specific humidity q."""
    p = np.asarray(pressure_pa, dtype=float)
    t = np.asarray(temp_k, dtype=float)
    q = np.asarray(q_kgkg, dtype=float)
    tv = t * (1.0 + q / EPSILON) / (1.0 + q)
    valid = np.isfinite(p) & np.isfinite(tv) & (p > 0.0) & (tv > 0.0) & (q >= 0.0)
    return np.where(valid, p / (R_DRY * tv), np.nan)


def wind_power_density_compare(speed_ms, pressure_pa, temp_k, q_kgkg=0.0):
    """Compute local-density WPD (W m^-2) vs naive 1.225 kg m^-3 sea-level assumption."""
    v = np.asarray(speed_ms, dtype=float)
    rho = moist_air_density(pressure_pa, temp_k, q_kgkg)
    wpd_actual = 0.5 * rho * (v ** 3)
    wpd_naive = 0.5 * STD_SEA_LEVEL_RHO * (v ** 3)
    bias_pct = ((wpd_naive - wpd_actual) / wpd_actual) * 100.0
    return {
        "rho_kgm3": rho,
        "wpd_actual_wm2": wpd_actual,
        "wpd_naive_1p225_wm2": wpd_naive,
        "naive_overestimate_pct": bias_pct,
    }


# 1. Cross-check Dec 8 High Plains GFS (40N, 260E): rho=1.1728 kg/m^3, V_100=7.159 m/s
# Dry-air p=92,200 Pa, T=273.85 K yields rho ~= 1.1728 kg/m^3
hp = wind_power_density_compare(7.159, 92200.0, 273.85, q_kgkg=0.002)
assert abs(float(hp["rho_kgm3"]) - 1.1715) < 0.003
assert 214.0 < float(hp["wpd_actual_wm2"]) < 216.0
assert abs(float(hp["wpd_naive_1p225_wm2"]) - 224.75) < 0.1
assert float(hp["naive_overestimate_pct"]) > 4.0

# 2. Elevated warm humid summer plateau (p=85,000 Pa, T=300 K, q=0.015 kg/kg)
plateau = wind_power_density_compare(9.0, 85000.0, 300.0, q_kgkg=0.015)
assert 0.97 < float(plateau["rho_kgm3"]) < 0.985
assert float(plateau["naive_overestimate_pct"]) > 24.0
print({
    "high_plains_rho": round(float(hp["rho_kgm3"]), 4),
    "high_plains_wpd_actual": round(float(hp["wpd_actual_wm2"]), 1),
    "high_plains_wpd_naive": round(float(hp["wpd_naive_1p225_wm2"]), 1),
    "plateau_naive_overestimate_pct": round(float(plateau["naive_overestimate_pct"]), 2),
})
```

Verified output (local Python 3.14 / numpy 2.4.2, December 10, 2026): High Plains (`922 hPa`, `273.85 K`, `q=2 g kg⁻¹`) yields `ρ = 1.1715 kg m⁻³` and `WPD = 214.9 W m⁻²` vs naive `224.7 W m⁻²`, while a warm humid `850 hPa` plateau (`300 K`, `q=15 g kg⁻¹`) drops `ρ` to `0.9781 kg m⁻³`, inflating naive `1.225` WPD by **`+25.22%`**.

## 2. Hellmann Wind-Shear Exponent `α` (`80 m` / `100 m` vs `10 m`) & Low-Wind Guard

Compute the power-law shear exponent $\alpha = \ln(V_{z_2} / V_{z_1}) / \ln(z_2 / z_1)$ only where near-surface wind speed $V_{z_1}$ exceeds a calm threshold (`min_v_low = 3.0 m s⁻¹` by default) so noisy calm ratios (`0.2 -> 4.0 m s⁻¹`) do not blow up regional statistics. Nocturnal decoupled low-level jets routinely produce `α = 0.25–0.45`, far above the neutral `1/7 (0.143)` textbook heuristic:

```python
import numpy as np


def hellmann_shear_alpha(v_low_ms, v_high_ms, z_low_m=10.0, z_high_m=100.0, min_v_low=3.0):
    """Compute Hellmann wind shear alpha = ln(V_high / V_low) / ln(z_high / z_low) safely."""
    v1 = np.asarray(v_low_ms, dtype=float)
    v2 = np.asarray(v_high_ms, dtype=float)
    denom_ln = np.log(float(z_high_m) / float(z_low_m))
    valid = np.isfinite(v1) & np.isfinite(v2) & (v1 >= min_v_low) & (v2 > 0.0)
    ratio = np.where(valid, v2 / np.where(valid, v1, 1.0), np.nan)
    return np.where(valid, np.log(ratio) / denom_ln, np.nan)


def extrapolate_wind_power_law(v_ref_ms, z_ref_m, z_target_m, alpha):
    """Extrapolate wind speed using site/time-specific Hellmann alpha."""
    v_ref = np.asarray(v_ref_ms, dtype=float)
    a = np.asarray(alpha, dtype=float)
    return v_ref * ((float(z_target_m) / float(z_ref_m)) ** a)


# Cross-check Dec 8 High Plains GFS (V_10=3.973, V_80=6.907, V_100=7.159) + ECMWF (V_10=2.842, V_100=7.205)
alpha_gfs_100 = float(hellmann_shear_alpha(3.973, 7.159, 10.0, 100.0, min_v_low=3.0))
alpha_gfs_80 = float(hellmann_shear_alpha(3.973, 6.907, 10.0, 80.0, min_v_low=3.0))
alpha_ecmwf_strict = float(hellmann_shear_alpha(2.842, 7.205, 10.0, 100.0, min_v_low=3.0))
alpha_ecmwf_relaxed = float(hellmann_shear_alpha(2.842, 7.205, 10.0, 100.0, min_v_low=2.0))

assert abs(alpha_gfs_100 - 0.2557) < 0.001
assert abs(alpha_gfs_80 - 0.2659) < 0.001
assert np.isnan(alpha_ecmwf_strict)  # V_10=2.842 < 3.0 m/s guarded out by strict floor
assert abs(alpha_ecmwf_relaxed - 0.4040) < 0.001

# Naive 1/7 extrapolation error on nocturnal decoupled jet:
v100_naive_1_7 = float(extrapolate_wind_power_law(3.973, 10.0, 100.0, 1.0 / 7.0))
assert v100_naive_1_7 < 5.6 and (7.159 - v100_naive_1_7) > 1.6  # underpredicts hub wind by >1.6 m/s
print({
    "alpha_gfs_100": round(alpha_gfs_100, 4),
    "alpha_gfs_80": round(alpha_gfs_80, 4),
    "alpha_ecmwf_relaxed": round(alpha_ecmwf_relaxed, 4),
    "v100_naive_1_7_ms": round(v100_naive_1_7, 3),
})
```

Verified output (local Python 3.14 / numpy 2.4.2, December 10, 2026): computes `α = 0.2557` (`10->100 m`) and `0.2659` (`10->80 m`) for Dec 8 GFS, `0.4040` for ECMWF (masked under strict `V_10 >= 3.0 m s⁻¹`), and shows `1/7 = 0.143` underpredicts `7.159 m s⁻¹` hub wind by `> 1.6 m s⁻¹`.

## 3. Mixing Height (`HPBL`) & Ventilation Index (`VI = HPBL × V_hub`)

Ventilation Index (`VI = HPBL * V_hub`, `m² s⁻¹`) measures boundary-layer dispersion capacity by pairing mixing depth with transport wind speed (note `Poor / Fair / Good / Excellent` tiers below follow common NWS smoke-dispersion guidance converted to SI from `ft² s⁻¹`, and regional fire agencies customize cutoffs):

```python
import numpy as np


def compute_ventilation_index(hpbl_m, v_hub_ms):
    """Compute Ventilation Index (m^2 s^-1) and NWS-style dispersion tier."""
    h = np.asarray(hpbl_m, dtype=float)
    v = np.asarray(v_hub_ms, dtype=float)
    valid = np.isfinite(h) & np.isfinite(v) & (h >= 0.0) & (v >= 0.0)
    vi = np.where(valid, h * v, np.nan)
    tier = np.full(vi.shape, "Invalid", dtype=object)
    tier = np.where(valid & (vi < 2350.0), "Poor", tier)
    tier = np.where(valid & (vi >= 2350.0) & (vi < 4700.0), "Fair", tier)
    tier = np.where(valid & (vi >= 4700.0) & (vi < 7050.0), "Good", tier)
    tier = np.where(valid & (vi >= 7050.0), "Excellent", tier)
    return {"vi_m2s": vi, "dispersion_tier": tier}


# Nocturnal High Plains GFS (HPBL=65.4 m, V_100=7.159 m/s) vs afternoon convective PBL
vi_res = compute_ventilation_index(np.array([65.4, 450.0, 1800.0, -5.0]), np.array([7.159, 7.5, 9.0, 5.0]))
assert abs(float(vi_res["vi_m2s"][0]) - 468.2) < 0.3
assert vi_res["dispersion_tier"].tolist() == ["Poor", "Fair", "Excellent", "Invalid"]
print({"vi_m2s": np.round(vi_res["vi_m2s"][:3], 1).tolist(), "tiers": vi_res["dispersion_tier"].tolist()})
```

Verified output (local Python 3.14 / numpy 2.4.2, December 10, 2026): nocturnal `HPBL = 65.4 m × 7.159 m s⁻¹ = 468.2 m² s⁻¹` (`Poor`), transitional `3375.0 m² s⁻¹` (`Fair`), convective `16200.0 m² s⁻¹` (`Excellent`), and masks negative `HPBL`.

## 4. ECMWF Open Data JSON-Lines `.index` Selector & Omitted-`blh` Guard

ECMWF IFS `0.25°` Open Data (`oper`) uses JSON-lines `.index` records (`_offset`, `_length`, `param`, `levtype`) rather than NCEP colon-delimited `.idx` files, AND standard Open Data `0p25/oper` omits **`blh`** (boundary-layer height). Parse `.index` lines safely, compute `Range: bytes=_offset-(_offset + _length - 1)`, and emit an explicit fallback warning when `blh` is absent:

```python
import json


def parse_ecmwf_open_index(index_text):
    """Parse ECMWF IFS Open Data JSON-lines .index text into Range-ready entries."""
    entries = []
    for ln in index_text.splitlines():
        s = ln.strip()
        if not s:
            continue
        rec = json.loads(s)
        offset = int(rec["_offset"])
        length = int(rec["_length"])
        entries.append({
            "param": rec.get("param"),
            "levtype": rec.get("levtype"),
            "step": rec.get("step"),
            "start": offset,
            "end": offset + length - 1,
            "length": length,
            "range_header": f"bytes={offset}-{offset + length - 1}",
        })
    return entries


def select_ecmwf_pbl_ranges(entries, required_params=("100u", "100v", "10u", "10v", "blh"), levtype="sfc"):
    """Select surface wind ranges and explicitly flag missing 'blh' in ECMWF Open Data."""
    found = {}
    for e in entries:
        if e["levtype"] == levtype and e["param"] in required_params:
            found[e["param"]] = e
    missing = [p for p in required_params if p not in found]
    fallback = None
    if "blh" in missing:
        fallback = (
            "ECMWF IFS 0p25/oper Open Data omits 'blh'; fetch boundary-layer height from "
            "NOAA GFS (:HPBL:surface:), NOAA HRRR (:HPBL:surface:), or Copernicus ERA5 (blh)."
        )
    return {"found": found, "missing_params": missing, "blh_fallback_guidance": fallback}


sample_ecmwf_idx = "\n".join([
    '{"domain":"g","date":"20261208","time":"0000","step":"0","levtype":"sfc","param":"100u","_offset":1000000,"_length":633086}',
    '{"domain":"g","date":"20261208","time":"0000","step":"0","levtype":"sfc","param":"100v","_offset":1633086,"_length":761222}',
    '{"domain":"g","date":"20261208","time":"0000","step":"0","levtype":"sfc","param":"10u","_offset":2394308,"_length":730685}',
    '{"domain":"g","date":"20261208","time":"0000","step":"0","levtype":"sfc","param":"10v","_offset":3124993,"_length":727049}',
    '{"domain":"g","date":"20261208","time":"0000","step":"0","levtype":"pl","levelist":"500","param":"gh","_offset":24845833,"_length":399542}',
])
entries = parse_ecmwf_open_index(sample_ecmwf_idx)
sel = select_ecmwf_pbl_ranges(entries)
assert set(sel["found"].keys()) == {"100u", "100v", "10u", "10v"}
assert sel["found"]["100u"]["range_header"] == "bytes=1000000-1633085"
assert sel["missing_params"] == ["blh"]
assert "GFS" in sel["blh_fallback_guidance"] and "ERA5" in sel["blh_fallback_guidance"]
print({"found_params": sorted(sel["found"].keys()), "missing": sel["missing_params"]})
```

Verified output (local Python 3.14, December 10, 2026): builds exact `Range: bytes=1000000-1633085` for `100u`/`100v`/`10u`/`10v` while guarding missing `blh` with GFS/HRRR/ERA5 fallback routing.

## Verification status of this file

| Item | Label | Check |
| --- | --- | --- |
| `moist_air_density` & `wind_power_density_compare` (`p, T, q` vs `1.225`) | Documented (arithmetic cross-checked) | local Python 3.14 / numpy 2.4.2, December 10, 2026 |
| `hellmann_shear_alpha` (`80`/`100 m` vs `10 m`) & `min_v_low` guard | Documented (arithmetic cross-checked) | local Python 3.14 / numpy 2.4.2, December 10, 2026 |
| `compute_ventilation_index` (`HPBL × V_hub`) | Documented (arithmetic + fixture verified) | local Python 3.14 / numpy 2.4.2, December 10, 2026 |
| `parse_ecmwf_open_index` & omitted-`blh` guard | Documented (synthetic fixture verified) | local Python 3.14, December 10, 2026 |
| Preserved Dec 8 GFS, HRRR, & ECMWF PBL/hub-wind decodes | Preserved evidence | Dec 8, 2026 ([boundary-layer-sources.md](boundary-layer-sources.md)) |
