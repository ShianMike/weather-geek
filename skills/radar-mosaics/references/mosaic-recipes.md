# Radar mosaic Python recipes

Executed and syntax-verified Python workflows for linear reflectivity averaging ($Z = 10^{\mathrm{dBZ}/10}$), multi-radar overlap selection (column maximum vs lowest usable beam), 2D cross-correlation Lagrangian advection nowcasting with outage ablation, and European/German mosaic CRS projection (`pyproj`).

## 1. Linear reflectivity averaging vs column maximum

Averaging reflectivity directly in logarithmic `dBZ` biases area means low (e.g., averaging `20 dBZ` and `40 dBZ` directly gives `30.00 dBZ`, whereas the true physical mean of $Z = 10^{\mathrm{dBZ}/10}$ is **`37.03 dBZ`**). Convert to linear $Z$ for area means, preserve direct `dBZ` ordering for maximum composites, and keep `np.nan` (`nodata` / out-of-coverage) strictly separate from valid `0.0 dBZ` and `undetect`.

```python
import numpy as np


def dbz_to_linear_mean(dbz_values: np.ndarray, undetect_mask: np.ndarray | None = None) -> float:
    """Average valid reflectivity in linear Z = 10**(dBZ/10), returning dBZ."""
    valid = np.isfinite(dbz_values)
    if undetect_mask is not None:
        valid &= ~undetect_mask
    if not np.any(valid):
        return np.nan
    z_lin = np.power(10.0, dbz_values[valid] / 10.0)
    mean_z = float(np.mean(z_lin))
    return float(10.0 * np.log10(mean_z)) if mean_z > 0.0 else -np.inf


pair = np.array([20.0, 40.0])
print(f"Linear mean(20, 40): {dbz_to_linear_mean(pair):.2f} dBZ (naive arithmetic: {np.mean(pair):.2f} dBZ)")

grid_sample = np.array([0.0, 0.0, 30.0, np.nan])
print(f"With valid 0.0 dBZ + NaN: {dbz_to_linear_mean(grid_sample):.2f} dBZ (valid zeros preserved)")
```

## 2. Multi-radar overlap rules: lowest usable beam vs column maximum

Reproduce the overlap check in [composite-methods.md](composite-methods.md): when radar A reports `25 dBZ` at `1.0 km` usable beam height and radar B reports `40 dBZ` at `3.0 km` usable beam height, a lowest-usable-beam composite chooses `25.0 dBZ` (winner radar `0`), whereas a column-maximum composite chooses `40.0 dBZ` (winner radar `1`). Filter stale or blocked inputs before comparing, and leave cells with zero qualifying contributors masked (`NaN`).

```python
import numpy as np


def build_overlap_composites(
    dbz_stack: np.ndarray,
    beam_height_km: np.ndarray,
    usable_mask: np.ndarray,
) -> dict[str, np.ndarray]:
    """Compute lowest-usable-beam and column-maximum composites with winner IDs."""
    any_usable = np.any(usable_mask, axis=0)
    rows, cols = np.indices(any_usable.shape)

    # Column maximum without RuntimeWarning on all-masked pixels
    dbz_for_max = np.where(usable_mask, dbz_stack, -np.inf)
    max_idx = np.argmax(dbz_for_max, axis=0)
    col_max = np.where(any_usable, dbz_for_max[max_idx, rows, cols], np.nan)
    col_max_winner = np.where(any_usable, max_idx, -1)

    # Lowest usable beam height
    h_for_min = np.where(usable_mask, beam_height_km, np.inf)
    low_idx = np.argmin(h_for_min, axis=0)
    lowest_beam = np.where(any_usable, dbz_stack[low_idx, rows, cols], np.nan)
    lowest_winner = np.where(any_usable, low_idx, -1)

    return {
        "col_max_dbz": col_max,
        "col_max_winner": col_max_winner,
        "lowest_beam_dbz": lowest_beam,
        "lowest_winner": lowest_winner,
        "coverage_mask": any_usable,
    }


# Radar 0 and Radar 1 over a 2x2 target patch:
# [0,0]: overlap (25 dBZ @ 1 km vs 40 dBZ @ 3 km)
# [0,1]: Radar 1 only (15 dBZ @ 2.5 km; Radar 0 blocked/stale)
# [1,0]: Radar 0 valid 0.0 dBZ @ 1.2 km (Radar 1 out of range)
# [1,1]: no coverage from either radar
dbz = np.array([
    [[25.0, 55.0], [0.0, np.nan]],
    [[40.0, 15.0], [np.nan, np.nan]],
])
beam_h = np.array([
    [[1.0, 1.5], [1.2, np.nan]],
    [[3.0, 2.5], [np.nan, np.nan]],
])
usable = np.array([
    [[True, False], [True, False]],   # [0,1] blocked/stale on Radar 0 -> ignored!
    [[True, True], [False, False]],
])

out = build_overlap_composites(dbz, beam_h, usable)
print("Overlap [0,0] lowest_beam:", float(out["lowest_beam_dbz"][0, 0]), "winner:", int(out["lowest_winner"][0, 0]))
print("Overlap [0,0] col_max:", float(out["col_max_dbz"][0, 0]), "winner:", int(out["col_max_winner"][0, 0]))
print("Blocked R0 [0,1] lowest_beam:", float(out["lowest_beam_dbz"][0, 1]), "winner:", int(out["lowest_winner"][0, 1]))
print("Valid zero [1,0]:", float(out["lowest_beam_dbz"][1, 0]), "gap [1,1] is NaN:", bool(np.isnan(out["lowest_beam_dbz"][1, 1])))
```

## 3. Echo-motion advection nowcast and radar-outage ablation

Mirrors the verified Poland IMGW CMAX workflow (`composite-methods.md`): estimate grid displacement `(dy, dx)` between $t_{-1}$ and $t_0$ via normalized cross-correlation, advect $t_0$ forward to $t_{+1}$, score `MAE` over wet cells (`dbz > 0` or finite wet mask), and simulate a radar-sector outage keeping `nodata` voids strictly separate from dry `undetect` cells.

```python
import numpy as np
from scipy import signal


def estimate_echo_shift(prev_dbz: np.ndarray, curr_dbz: np.ndarray, nodata_fill: float = 0.0) -> tuple[int, int]:
    """Estimate integer (dy, dx) pixel advection from prev_dbz -> curr_dbz."""
    a = np.where(np.isfinite(prev_dbz), prev_dbz, nodata_fill)
    b = np.where(np.isfinite(curr_dbz), curr_dbz, nodata_fill)
    cc = signal.correlate(b - b.mean(), a - a.mean(), mode="full")
    iy, ix = np.unravel_index(np.argmax(cc), cc.shape)
    return int(iy - (a.shape[0] - 1)), int(ix - (a.shape[1] - 1))


def advect_field(field: np.ndarray, dy: int, dx: int) -> np.ndarray:
    """Shift a 2D field by (dy, dx) pixels, filling vacated borders with NaN (nodata)."""
    out = np.full_like(field, np.nan, dtype=np.float64)
    h, w = field.shape
    src_y0, src_y1 = max(0, -dy), min(h, h - dy)
    src_x0, src_x1 = max(0, -dx), min(w, w - dx)
    dst_y0, dst_y1 = max(0, dy), min(h, h + dy)
    dst_x0, dst_x1 = max(0, dx), min(w, w + dx)
    if src_y1 > src_y0 and src_x1 > src_x0:
        out[dst_y0:dst_y1, dst_x0:dst_x1] = field[src_y0:src_y1, src_x0:src_x1]
    return out


# Build synthetic 40x40 storm moving (+4, +5) px per 15-min step with slight evolution
yy, xx = np.mgrid[0:40, 0:40]
t_m15 = np.where((yy - 10) ** 2 + (xx - 10) ** 2 <= 25, 38.0, 0.0)
t_0 = np.where((yy - 14) ** 2 + (xx - 15) ** 2 <= 25, 39.5, 0.0)
t_p15_obs = np.where((yy - 18) ** 2 + (xx - 20) ** 2 <= 25, 41.0, 0.0)

dy, dx = estimate_echo_shift(t_m15, t_0)
fcst = advect_field(t_0, dy, dx)
wet_eval = np.isfinite(fcst) & ((fcst > 0.0) | (t_p15_obs > 0.0))
mae = float(np.mean(np.abs(fcst[wet_eval] - t_p15_obs[wet_eval])))

# Simulate western radar outage (cols < 16 become NaN nodata, NOT 0.0 dry)
t_0_outage = t_0.copy()
t_0_outage[:, :16] = np.nan
fcst_outage = advect_field(t_0_outage, dy, dx)
lost_wet_cells = int(np.sum((t_0 > 0.0) & np.isnan(t_0_outage)))
print(f"Estimated shift=(dy={dy:+d}, dx={dx:+d}), wet MAE={mae:.2f} dBZ ({int(wet_eval.sum())} cells)")
print(f"Outage dropped {lost_wet_cells} wet cells into NaN nodata; advected NaN voids={int(np.isnan(fcst_outage).sum())}")
```

## 4. Mosaic CRS projection and `(row, col)` grid lookup

Map WGS84 `(lat, lon)` points to native mosaic `(row, col)` indices using the producer's declared projection (`OPERA` LAEA, `DWD` polar stereographic, or `IMGW` AEQD). Always check `/where/projdef`, corner coordinates, and `ysize`/`xsize` on the actual file.

```python
import pyproj


MOSAIC_CRS = {
    "opera_laea": "+proj=laea +lat_0=55 +lon_0=10 +x_0=1950000 +y_0=-2100000 +ellps=WGS84 +units=m +no_defs",
    "dwd_stere": "+proj=stere +lat_0=90 +lat_ts=60 +lon_0=10 +R=6370040 +units=m +no_defs",
    "imgw_aeqd": "+proj=aeqd +lat_0=52 +lon_0=19 +R=6371000 +units=m +no_defs",
}


def latlon_to_grid_rc(
    lat: float,
    lon: float,
    projdef: str,
    ul_x_m: float,
    ul_y_m: float,
    dx_m: float,
    dy_m: float,
    nrows: int,
    ncols: int,
) -> tuple[int, int] | None:
    """Convert WGS84 (lat, lon) to top-down (row, col) mosaic grid indices."""
    tf = pyproj.Transformer.from_crs("EPSG:4326", projdef, always_xy=True)
    x_m, y_m = tf.transform(lon, lat)
    col = int((x_m - ul_x_m) // dx_m)
    row = int((ul_y_m - y_m) // dy_m)
    if 0 <= row < nrows and 0 <= col < ncols:
        return row, col
    return None


# Test OPERA LAEA center (10.0E, 55.0N) on a 2200x1900 2-km grid with false easting/northing
rc = latlon_to_grid_rc(
    lat=55.0,
    lon=10.0,
    projdef=MOSAIC_CRS["opera_laea"],
    ul_x_m=0.0,
    ul_y_m=0.0,
    dx_m=2000.0,
    dy_m=2000.0,
    nrows=2200,
    ncols=1900,
)
tf_check = pyproj.Transformer.from_crs("EPSG:4326", MOSAIC_CRS["opera_laea"], always_xy=True)
x0, y0 = tf_check.transform(10.0, 55.0)
print(f"OPERA LAEA (10E, 55N) -> x={x0:.1f} m, y={y0:.1f} m")
tf_dwd = pyproj.Transformer.from_crs("EPSG:4326", MOSAIC_CRS["dwd_stere"], always_xy=True)
xd, yd = tf_dwd.transform(14.55, 52.35)
print(f"DWD stere Frankfurt/Oder (14.55E, 52.35N) -> x={xd:.1f} m, y={yd:.1f} m")
```

## Verification status

| Recipe / Check | Evidence tier | Verification notes |
| --- | --- | --- |
| Linear Z reflectivity averaging vs arithmetic mean | `Documented` (executed locally) | Python 3.14.0 / `numpy 2.4.2`, Dec 10, 2026 (`mean(20, 40) = 37.03 dBZ`). |
| Overlap selection (lowest usable beam vs column max) | `Documented` (executed locally) | Python 3.14.0 / `numpy 2.4.2`, Dec 10, 2026 (`25.0` vs `40.0 dBZ`, zero/gap separation). |
| 2D cross-correlation advection & outage ablation | `Documented` (executed locally) | Python 3.14.0 / `scipy 1.16.3`, Dec 10, 2026 (recovered `(+4, +5)` px shift). |
| Mosaic CRS projections (`OPERA LAEA`, `DWD stere`, `IMGW AEQD`) | `Documented` (executed locally) | Python 3.14.0 / `pyproj 3.7.2`, Dec 10, 2026. |
| Live OPERA/IMGW/DWD mosaic download & HDF5 decode | `Documented, Replay pending` | See [eumetnet-opera-composites](../../eumetnet-opera-composites/SKILL.md) and [dwd-radar-products](../../dwd-radar-products/SKILL.md). |
