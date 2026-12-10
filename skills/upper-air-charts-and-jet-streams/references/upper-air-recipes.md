# Upper-air constant-pressure Python diagnostic recipes

Standalone (`stdlib` + `numpy`) helper recipes for constant-pressure synoptic fields (`500 hPa` geopotential height, `1000–500 hPa` thickness, `250 hPa` jet stream winds and isotachs, and relative-to-absolute vorticity conversion) across NOAA GFS, ECMWF IFS Open Data, and ERA5. All self-contained snippets ran locally on Python 3.14 (`numpy 2.4.2`, December 10, 2026) and cross-check the preserved December 8, 2026 decodes in [upper-air sources](upper-air-sources.md).

## Geopotential (`m² s⁻²` vs `gpm` / `dam`) and `1000–500 hPa` thickness

GFS `HGT` and ECMWF Open Data `gh` deliver geopotential height directly in **`gpm`**, whereas ERA5 pressure levels deliver raw geopotential `z` in **`m² s⁻²`**. Passing ERA5 `z` into a `gpm` / `dam` diagnostic without dividing by standard gravity ($g_0 = 9.80665\text{ m s}^{-2}$) inflates heights by **`~9.81×`**. When computing `1000–500 hPa` thickness (`(Z500 - Z1000) / 10.0`), also flag high-terrain grid points (`surface_pressure < 1000 hPa`) where `1000 hPa` lies underground and reflects model extrapolation:

```python
import math
import numpy as np

G0 = 9.80665


def to_geopotential_height_gpm(values, units, level_hpa=None):
    """Normalize geopotential (m2 s-2), gpm, or dam to geopotential meters (gpm)."""
    arr = np.asarray(values, dtype=float)
    u = units.strip().lower()
    if u in ("m2 s-2", "m**2 s**-2", "m^2/s^2", "m2/s2"):
        return arr / G0
    if u == "dam":
        return arr * 10.0
    if u in ("gpm", "m", "geopotential meter"):
        if level_hpa == 500 and np.nanmedian(arr) > 15000.0:
            raise ValueError("500 hPa values > 15000 look like m2 s-2 geopotential, not gpm")
        return arr
    raise ValueError(f"Unsupported units: {units}")


def thickness_1000_500_dam(hgt500_gpm, hgt1000_gpm, surface_pressure_hpa=None):
    """Compute 1000-500 hPa thickness (dam) and mask underground 1000 hPa cells."""
    thick_dam = (np.asarray(hgt500_gpm, float) - np.asarray(hgt1000_gpm, float)) / 10.0
    underground = (
        np.asarray(surface_pressure_hpa, float) < 1000.0
        if surface_pressure_hpa is not None
        else np.zeros_like(thick_dam, dtype=bool)
    )
    return thick_dam, underground


def synoptic_contours_dam(vmin_dam, vmax_dam, step_dam=6, anchor_dam=540):
    first = anchor_dam + math.ceil((vmin_dam - anchor_dam) / step_dam) * step_dam
    last = anchor_dam + math.floor((vmax_dam - anchor_dam) / step_dam) * step_dam
    return np.arange(first, last + step_dam, step_dam, dtype=int)


# Cross-check Dec 8 (40.0 N, 100.0 W) GFS vs ECMWF 500/1000 hPa heights & ERA5 conversion
z500_gfs = to_geopotential_height_gpm(5614.46, "gpm", level_hpa=500)
z500_era5 = to_geopotential_height_gpm(5614.46 * G0, "m**2 s**-2", level_hpa=500)
z500_ecmwf = to_geopotential_height_gpm(5621.71, "gpm", level_hpa=500)
thick_dam, is_ug = thickness_1000_500_dam(
    np.array([z500_gfs, 5600.0]),
    np.array([171.53, 85.0]),
    surface_pressure_hpa=np.array([1012.0, 840.0]),  # second point sits over high terrain
)

assert abs(z500_gfs - z500_era5) < 1e-9
assert abs(z500_ecmwf - z500_gfs - 7.25) < 1e-6
assert abs(thick_dam[0] - 544.293) < 1e-4
assert is_ug.tolist() == [False, True]
assert 540 in synoptic_contours_dam(480.57, 589.53, step_dam=6, anchor_dam=540)
```

Verified outputs (local run, December 10, 2026; `Documented (arithmetic cross-checked)`): ERA5 `m² s⁻² -> gpm` matches `5614.46 gpm`, GFS vs ECMWF at `(40°N, 100°W)` differs by `+7.25 gpm` (`0.725 dam`), `1000–500 hPa` thickness computes `544.29 dam`, and an `840 hPa` plateau site is flagged `underground = True`.

## `250 hPa` jet stream isotachs, wind direction, and longitude reconciliation

GFS uses `0..359.75°` longitudes (`260.0°E` = `100.0°W`) while ECMWF Open Data uses `-180..179.75°` (`-100.0°E`). Reconcile longitude conventions before comparing grids, then compute `250 hPa` jet speed (`m s⁻¹ * 1.94384 -> kt`), meteorological `FROM` wind direction, jet-core maximum, and standard isotach thresholds (`70, 90, 110, 130, 150, 170 kt`):

```python
import numpy as np


def reconcile_lon_360(lon_deg):
    return np.asarray(lon_deg, dtype=float) % 360.0


def reconcile_lon_180(lon_deg):
    return ((np.asarray(lon_deg, dtype=float) + 180.0) % 360.0) - 180.0


def jet_stream_isotachs(u_ms, v_ms, lats, lons, isotach_kt=(70, 90, 110, 130, 150, 170)):
    """Compute 250/300 hPa jet speed (kt), FROM direction, peak core, and isotach counts."""
    u = np.asarray(u_ms, dtype=float)
    v = np.asarray(v_ms, dtype=float)
    spd_kt = np.hypot(u, v) * 1.94384
    dir_from_deg = (np.degrees(np.arctan2(-u, -v)) + 360.0) % 360.0
    iy, ix = np.unravel_index(np.nanargmax(spd_kt), spd_kt.shape)
    counts = {lvl: int((spd_kt >= lvl).sum()) for lvl in isotach_kt}
    return {
        "speed_kt": spd_kt,
        "dir_from_deg": dir_from_deg,
        "core_speed_kt": float(spd_kt[iy, ix]),
        "core_lat": float(lats[iy]),
        "core_lon": float(lons[ix]),
        "isotach_counts": counts,
    }


assert abs(float(reconcile_lon_180(260.0)) - (-100.0)) < 1e-12
assert abs(float(reconcile_lon_360(-100.0)) - 260.0) < 1e-12

lats = np.array([-62.0, -61.5, -61.0])
lons = np.array([108.5, 109.0, 109.5])
u250 = np.array([[40.0, 62.0, 50.0], [72.0, 94.494, 78.0], [45.0, 65.0, 52.0]])
v250 = np.array([[5.0, 8.0, 4.0], [10.0, 0.0, -5.0], [-4.0, -6.0, -3.0]])
jet = jet_stream_isotachs(u250, v250, lats, lons)
assert abs(jet["core_speed_kt"] - 183.68) < 0.01
assert jet["core_lat"] == -61.5 and jet["core_lon"] == 109.0
assert jet["isotach_counts"][150] == 2 and jet["isotach_counts"][170] == 1

# Cross-check Dec 8 (40.0 N, 100.0 W) 60.06 kt point wind
pt = jet_stream_isotachs(np.array([[30.8976]]), np.array([[0.0]]), np.array([40.0]), np.array([260.0]))
assert abs(pt["core_speed_kt"] - 60.06) < 0.01 and abs(float(pt["dir_from_deg"][0, 0]) - 270.0) < 1e-9
```

Verified outputs (local run, December 10, 2026): locates the synthetic `183.68 kt` jet core at `(-61.5°, 109.0°E)` with `2` grid points `>= 150 kt` and `1` `>= 170 kt`, reconciles `260.0°E <-> -100.0°E`, and converts `30.8976 m s⁻¹` westerly flow (`270°`) to `60.06 kt`.

## Relative vorticity (`vo`) to absolute vorticity (`ABSV`)

ECMWF Open Data and ERA5 publish relative vorticity `vo` ($\zeta$, $\text{s}^{-1}$), whereas NOAA GFS publishes absolute vorticity `ABSV` ($\eta = \zeta + f$, $\text{s}^{-1}$). Add Earth planetary vorticity $f = 2\Omega\sin\phi$ ($\Omega = 7.292115 \times 10^{-5}\text{ rad s}^{-1}$) before comparing fields—omitting $f$ undercounts mid-latitude vorticity by `~9.4 × 10⁻⁵ s⁻¹` at `40°N`:

```python
import numpy as np

OMEGA = 7.292115e-5  # rad s^-1


def vo_to_absv_e5(vo_s1, lat_deg):
    """Convert relative vorticity vo (s^-1) to absolute vorticity in 10^-5 s^-1."""
    f = 2.0 * OMEGA * np.sin(np.deg2rad(np.asarray(lat_deg, dtype=float)))
    return (np.asarray(vo_s1, dtype=float) + f) * 1e5, f * 1e5


absv_e5, f_e5 = vo_to_absv_e5(0.861e-5, 40.0)
assert abs(float(f_e5) - 9.375) < 0.01
assert abs(float(absv_e5) - 10.236) < 0.01
```

Verified outputs (local run, December 10, 2026): at `40.0°N`, `f = 9.375 × 10⁻⁵ s⁻¹`, converting `vo = 0.861 × 10⁻⁵ s⁻¹` to `ABSV = 10.236 × 10⁻⁵ s⁻¹`.

Documented GFS `.idx` / `cfgrib` reader (`Documented` — syntax-verified; requires `cfgrib` / `eccodes`, verified Dec 8, 2026):

```python
# Documented: requires cfgrib + eccodes + requests (verified Dec 8, 2026)
import cfgrib

ds_hgt = cfgrib.open_datasets("gfs_hgt500_subset.grib2")[0].load()
hgt500_dam = ds_hgt["gh"] / 10.0  # gpm -> dam
```

## Verification status of this file

| Item | Label | Check |
| --- | --- | --- |
| `to_geopotential_height_gpm`, `thickness_1000_500_dam`, & `6 dam` contours | Documented (arithmetic cross-checked) | local Python 3.14 / numpy 2.4.2 matches Dec 8 `(40°N, 100°W)` numbers, December 10, 2026 |
| `jet_stream_isotachs` & `reconcile_lon_360`/`180` | Documented (arithmetic cross-checked) | local Python 3.14 / numpy 2.4.2, December 10, 2026 |
| `vo_to_absv_e5` planetary vorticity conversion | Documented (arithmetic cross-checked) | local Python 3.14 / numpy 2.4.2, December 10, 2026 |
| `cfgrib` GFS subset reader snippet | Documented | syntax-verified; matches Dec 8 decode ([upper-air-sources.md](upper-air-sources.md)) |
