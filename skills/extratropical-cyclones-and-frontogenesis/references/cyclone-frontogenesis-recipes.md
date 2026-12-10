# Extratropical cyclone and frontogenesis Python recipes

Standalone (`stdlib` + `numpy`) recipes for computing Sanders–Gyakum Bergeron deepening rates, true spherical `cos(φ)` 2D Petterssen kinematic frontogenesis and `850 hPa` thermal advection on descending N→S grids, GFS/ECMWF longitude alignment, and NOAA OPC High Seas stub validation. All self-contained blocks ran locally on Python 3.14 (`numpy 2.4.2`, December 10, 2026) and cross-check the preserved December 8, 2026 decodes in [cyclone and frontogenesis sources](cyclone-frontogenesis-sources.md).

## Sanders–Gyakum Bergeron deepening rate `B`

Track the **same moving cyclone center** at $t_0$ and $t_0 + 24\text{ h}$ rather than subtracting basin-wide `min(PRMSL)` values, then normalize deepening $-\Delta p_{24}$ ($\text{hPa}$) to $60^\circ$ latitude:

$$B = \left(\frac{-\Delta p_{\Delta t}}{\Delta t}\right)\frac{\sin 60^\circ}{\sin |\phi_{\mathrm{mid}}|}, \qquad \phi_{\mathrm{mid}} = \frac{|\phi_0| + |\phi_1|}{2}$$

Explosive cyclogenesis ("bomb") requires $B \ge 1.0$. Omitting latitude scaling understates mid-latitude deepening: the Dec 8 Kuroshio wave (`994.83 hPa` at `37.25°N -> 982.08 hPa` at `41.00°N`) reads `0.531` unscaled vs **`+0.729 Bergeron`** scaled.

```python
import math


def bergeron_rate(p0_hpa, lat0_deg, p24_hpa, lat24_deg, dt_hours=24.0):
    """Return (B_scaled_60deg, B_unscaled) for a tracked cyclone center."""
    lat_mid = 0.5 * (abs(lat0_deg) + abs(lat24_deg))
    if lat_mid < 15.0:
        raise ValueError("Bergeron scaling diverges near the equator (|lat_mid| < 15 deg)")
    dp_hpa = p24_hpa - p0_hpa
    unscaled = (-dp_hpa) / dt_hours
    scaled = unscaled * (math.sin(math.radians(60.0)) / math.sin(math.radians(lat_mid)))
    return scaled, unscaled


b_kuroshio, b_kur_raw = bergeron_rate(994.83, 37.25, 982.08, 41.00)
b_syn_fill, _ = bergeron_rate(980.0, 50.0, 995.0, 52.0)    # synthetic filling occluded low
b_syn_bomb, _ = bergeron_rate(1002.0, 42.0, 974.0, 45.0)   # synthetic explosive cyclone

assert abs(b_kuroshio - 0.729) < 0.001 and abs(b_kur_raw - 0.531) < 0.001
assert abs(b_syn_fill - (-0.696)) < 0.002
assert abs(b_syn_bomb - 1.468) < 0.002 and b_syn_bomb >= 1.0
```

Verified outputs (local run, December 10, 2026; `Documented (arithmetic cross-checked)`): Kuroshio `B = +0.729` (unscaled `0.531`), synthetic filling low (`980 -> 995 hPa`, `50°->52°N`) `B = -0.696`, and synthetic `-28 hPa / 24 h` mid-latitude bomb (`42°->45°N`) `B = +1.468` (`>= 1.0`).

## Spherical `cos(φ)` 2D Petterssen frontogenesis and `850 hPa` advection

On regular lat/lon NWP grids (`0.25°` GFS/ECMWF), zonal spacing shrinks with latitude as $\Delta x = a \cos\phi\,\Delta\lambda$ while $\Delta y = a\,\Delta\phi$ (with **descending** N→S latitude arrays giving $\Delta\phi < 0$, handled automatically when passing the `phi` vector to `np.gradient`). Omitting $\cos\phi$ underestimates pure zonal confluence $F_{2D}$ by $1/\cos^2\phi$ — **`4.00×`** at `60.0°N` and **`5.11×`** at `63.75°N`, matching why the Dec 8 GFS `850 hPa` peak jumped from `23.83` naive to **`123.11 K (100 km)⁻¹ (3 h)⁻¹`** with true spherical metrics:

```python
import math
import numpy as np

EARTH_RADIUS_M = 6_371_000.0


def petterssen_frontogenesis_2d(
    t_k, u_ms, v_ms, lat_deg, lon_deg, p_hpa=850.0, use_cos_lat=True, radius_m=EARTH_RADIUS_M
):
    """Compute 2D Petterssen F_2D [K (100 km)^-1 (3 h)^-1], |grad theta|, and -V.grad(T) [K/day]."""
    theta = np.asarray(t_k, dtype=float) * ((1000.0 / p_hpa) ** 0.286)
    phi = np.deg2rad(np.asarray(lat_deg, dtype=float))
    lam = np.deg2rad(np.asarray(lon_deg, dtype=float))
    cos_factor = np.clip(np.cos(phi), 1e-6, 1.0)[:, None] if use_cos_lat else 1.0

    def grad_xy(arr):
        d_dphi, d_dlam = np.gradient(arr, phi, lam, edge_order=2)
        return d_dlam / (radius_m * cos_factor), d_dphi / radius_m

    th_x, th_y = grad_xy(theta)
    u_x, u_y = grad_xy(np.asarray(u_ms, dtype=float))
    v_x, v_y = grad_xy(np.asarray(v_ms, dtype=float))
    mag = np.hypot(th_x, th_y)
    num = -(th_x * (u_x * th_x + v_x * th_y) + th_y * (u_y * th_x + v_y * th_y))
    f2d = np.where(mag > 1e-12, (num / mag) * 1e5 * 10800.0, 0.0)
    t_x, t_y = grad_xy(np.asarray(t_k, dtype=float))
    adv_k_day = -(np.asarray(u_ms, float) * t_x + np.asarray(v_ms, float) * t_y) * 86400.0
    return f2d, mag * 1e5, adv_k_day


# Descending N->S grid (like GFS 0.25 deg) with pure zonal confluence across 63.75 N
lats = np.linspace(70.0, 55.0, 61)
lons = np.linspace(330.0, 350.0, 81)
LAT, LON = np.meshgrid(lats, lons, indexing="ij")
T_syn = 270.0 + 1e-4 * EARTH_RADIUS_M * np.deg2rad(LON - 340.0)
u_syn = -2e-5 * EARTH_RADIUS_M * np.deg2rad(LON - 340.0)
v_syn = 2e-5 * EARTH_RADIUS_M * np.deg2rad(LAT - 63.75)

f_true, mag_true, adv = petterssen_frontogenesis_2d(T_syn, u_syn, v_syn, lats, lons, use_cos_lat=True)
f_naive, _, _ = petterssen_frontogenesis_2d(T_syn, u_syn, v_syn, lats, lons, use_cos_lat=False)
f_asc, _, _ = petterssen_frontogenesis_2d(T_syn[::-1], u_syn[::-1], v_syn[::-1], lats[::-1], lons, use_cos_lat=True)

assert np.max(np.abs(f_true - f_asc[::-1])) < 1e-11  # sign-safe on ascending OR descending latitudes
iy = int(np.argmin(np.abs(lats - 63.75)))
ratio = float(f_true[iy, 40] / f_naive[iy, 40])
assert abs(ratio - 1.0 / (math.cos(math.radians(63.75)) ** 2)) < 1e-5
assert abs(ratio - 5.1120) < 0.001
```

Verified outputs (local run, December 10, 2026): matches ascending vs descending N→S latitude ordering within `1e-11`, and confirms exact `5.1120×` (`1 / cos²(63.75°)`) underestimation when `cos(φ)` is omitted.

## Longitude alignment (`0–360°` vs `-180–180°`) and OPC High Seas stub guard

Reconcile GFS `0..359.75°` and ECMWF `-180..179.75°` center coordinates before computing great-circle track separation, and reject short stub text files (`< 200 B`, such as the `48 B` `north_pacific.txt` stub) when parsing OPC High Seas bulletins:

```python
import re


def align_lon_180(lon_deg):
    return ((lon_deg + 180.0) % 360.0) - 180.0


def parse_opc_high_seas(text, min_bytes=200):
    """Count STORM/GALE warnings and extract central pressures; reject header-only stubs."""
    if len(text.encode("utf-8")) < min_bytes:
        raise ValueError(f"OPC bulletin too short ({len(text)} B) — likely a header stub")
    storms = len(re.findall(r"\bSTORM WARNING\b", text))
    gales = len(re.findall(r"\bGALE WARNING\b", text))
    pressures_mb = [int(m) for m in re.findall(r"\b(\d{3,4})\s*MB\b", text)]
    return {"storm_warnings": storms, "gale_warnings": gales, "pressures_mb": pressures_mb}


assert align_lon_180(317.25) == -42.75 and align_lon_180(208.25) == -151.75

opc_sample = (
    "HSFAT1 KWBC 081200\nNORTH ATLANTIC OCEAN\n"
    "STORM WARNING...LOW 979 MB NEAR 46N 43W MOV NE 20 KT.\n"
    "GALE WARNING...LOW 995 MB NEAR 58N 30W WITH WINDS TO 40 KT.\n"
    "GALE WARNING...FRONTAL WAVE 999 MB NEAR 40N 55W.\n" * 2
)
opc = parse_opc_high_seas(opc_sample)
assert opc["storm_warnings"] == 2 and opc["gale_warnings"] == 4 and 979 in opc["pressures_mb"]

try:
    parse_opc_high_seas("HEADER STUB ONLY 48B\n")
    raise AssertionError("Should reject 48 B stub")
except ValueError:
    pass
```

Verified outputs (local run, December 10, 2026): aligns `317.25°E -> -42.75°E` and `208.25°E -> -151.75°E`, extracts `STORM`/`GALE` counts and `979/995/999 MB` centers, and rejects `< 200 B` stub payloads.

## Verification status of this file

| Item | Label | Check |
| --- | --- | --- |
| `bergeron_rate` (Kuroshio `+0.729`, N Atlantic `-0.695`, bomb threshold) | Documented (arithmetic cross-checked) | local Python 3.14, December 10, 2026 |
| `petterssen_frontogenesis_2d` (`cos(φ)` `5.1120×` ratio + `N->S` invariance) | Documented (arithmetic cross-checked) | local Python 3.14 / numpy 2.4.2, December 10, 2026 |
| `align_lon_180` & `parse_opc_high_seas` stub guard | Documented (synthetic fixture verified locally) | local Python 3.14, December 10, 2026 |
| Preserved GFS/ECMWF `f000`/`f024` & `F_2D = 123.11` decodes | Preserved evidence | Dec 8, 2026 ([cyclone-frontogenesis-sources.md](cyclone-frontogenesis-sources.md)) |
