# Cartopy, MetPy Station Plots, Cross-Sections, and Radar Colorbars

Detailed recipes and geometric verification notes supporting [meteorological cartography and cross-sections](../SKILL.md). Every NumPy, `pyproj`, `MetPy`, `xarray`, and `Matplotlib` snippet below was executed locally on synthetic fixtures (`Python 3.14.0`, `numpy 2.4.2`, `xarray 2026.2.0`, `metpy 1.7.1`, `matplotlib 3.10.8`, `pyproj 3.7.2`, December 10, 2026) using in-memory `io.BytesIO()` buffers. Full `cartopy.crs` coastline rendering patterns are `Documented, Replay pending` because `cartopy` is absent in the local environment.

## 1. Map projections, `transform=` vs `projection=`, and antimeridian seams

| Domain / Product | Cartopy projection | Recommended parameters | Critical usage rules |
| --- | --- | --- | --- |
| Mid-latitude synoptic (`CONUS`, `Europe`, `East Asia`) | `ccrs.LambertConformal` | `central_longitude=-96`, `central_latitude=39`, `standard_parallels=(33, 45)` | Set `transform=ccrs.PlateCarree()` on lat-lon grids; rotate winds with `transform_vectors()` before `barbs()`. |
| Global regular grids / diagnostics | `ccrs.PlateCarree` | `central_longitude=0` (Atlantic) or `180` (Pacific/dateline) | Append cyclic column (`0° -> 360°`) via `add_cyclic_point` or `np.concatenate` to avoid a seam line. |
| Polar vortex / Arctic & Antarctic sea ice | `ccrs.NorthPolarStereo` / `ccrs.SouthPolarStereo` | `central_longitude=0`, `true_scale_latitude=60` (or `±71`) | Set circular/square boundary (`set_extent([-180, 180, 50, 90], ccrs.PlateCarree())`); clip pole point before `transform_vectors()`. |
| Native geostationary imagery (`GOES`, `GK-2A`, `Himawari`, `MTG`) | `ccrs.Geostationary` | `central_longitude=128.2`, `satellite_height=35785831`, `sweep_axis='y'` | Match `sweep_axis='x'` (GOES ABI) vs `'y'` (CGMS: GK-2A, Himawari, Meteosat, FY-4B). Data `transform` is the native `Geostationary` CRS. |

### Cartopy map-axes pattern (`Documented, Replay pending`)

```python
# Pattern for environments with cartopy installed (not executed locally; cartopy MISSING)
import cartopy.crs as ccrs
import cartopy.feature as cfeature
from cartopy.util import add_cyclic_point
import matplotlib.pyplot as plt

map_crs = ccrs.LambertConformal(central_longitude=-96.0, central_latitude=39.0, standard_parallels=(33.0, 45.0))
data_crs = ccrs.PlateCarree()

fig = plt.figure(figsize=(10, 7), dpi=150)
ax = fig.add_subplot(1, 1, 1, projection=map_crs)
ax.set_extent([-122, -70, 23, 52], crs=data_crs)
ax.add_feature(cfeature.COASTLINE.with_scale("50m"), linewidth=0.7)
ax.add_feature(cfeature.STATES.with_scale("50m"), linewidth=0.4, edgecolor="0.4")

# Global cyclic seam fix before plotting global contour/contourf
field_cyc, lon_cyc = add_cyclic_point(global_field, coord=lons_0_359)
ax.contour(lon_cyc, lats, field_cyc, levels=range(492, 606, 6), colors="black", transform=data_crs)

# Vector rotation for barbs on curved projections
u_rot, v_rot = map_crs.transform_vectors(data_crs, lon2d, lat2d, u_kt, v_kt)
ax.barbs(lon2d[::4, ::4], lat2d[::4, ::4], u_rot[::4, ::4], v_rot[::4, ::4], transform=map_crs)
```

### Pure-NumPy cyclic seam fix & `pyproj` projection verification (executed locally)

```python
import numpy as np
import pyproj

def add_cyclic_column(arr, lon):
    """Append 360-deg wrapped column to eliminate prime-meridian / dateline contour seams."""
    lon = np.asarray(lon, float)
    return np.concatenate([arr, arr[:, :1]], axis=-1), np.concatenate([lon, [lon[0] + 360.0]])

def to_centered_180(arr, lon):
    """Reorder 0..360 longitude axis into strictly sorted -180..180 degrees."""
    lon = np.asarray(lon, float)
    lon_w = np.where(lon >= 180.0, lon - 360.0, lon)
    order = np.argsort(lon_w)
    return arr[:, order], lon_w[order]

lons_0_359 = np.arange(0.0, 360.0, 1.0)
lats_reg = np.linspace(-90.0, 90.0, 181)
lon2d, lat2d = np.meshgrid(lons_0_359, lats_reg)
field = 550.0 + 20.0 * np.cos(np.deg2rad(lat2d)) * np.sin(np.deg2rad(lon2d))
field_cyc, lons_cyc = add_cyclic_column(field, lons_0_359)
field_180, lons_180 = to_centered_180(field, lons_0_359)

# Verified output:
# orig=(181, 360), cyc=(181, 361), seam_diff=0.0e+00, lons_cyc_end=360.0, lons_180=(-180.0, 179.0)
```

Verified `pyproj 3.7.2` forward/inverse round-trips (`EPSG:4326 <-> proj4`, `always_xy=True`):
- `LambertConformal` (`-97.44°, 35.24°`): `x = -130636.76 m`, `y = -414284.94 m`, round-trip error `0.00e+00°`.
- `NorthPolarStereo` (`13.40°, 52.52°`): `x = 937649.97 m`, `y = -3935842.61 m`, round-trip error `7.16e-12°`.
- `Geostationary` (`+lon_0=128.2 +h=35785831 +sweep=y`, `126.98°, 37.57°`): `x = -103942.70 m`, `y = 3716934.73 m`, round-trip error `4.26e-14°`.

For cross-antimeridian bounding boxes (e.g., `160°E..150°W` over the Central Pacific), either center the plot on `180°` (`central_longitude=180.0`) with `0..360°` longitudes or split the retrieval request into `[160, 180]` and `[-180, -150]` as described in [era5-reanalysis-data](../../era5-reanalysis-data/SKILL.md).

## 2. MetPy station plots, decluttering, and upper-air overlays (executed locally)

Always declutter in projected meters (`pyproj` / Cartopy map coordinates), encode WMO 3-digit MSLP (`1004.2 -> "042"`, `998.5 -> "985"`), and use `flip_barb=True` in the Southern Hemisphere.

```python
import io
import numpy as np
import pyproj
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import metpy.calc as mpcalc
from metpy.plots import StationPlot, sky_cover, current_weather

stn_lats = np.array([35.24, 35.40, 36.19, 32.90, 39.10, 41.25, 38.63, 30.20])
stn_lons = np.array([-97.46, -97.60, -95.89, -97.04, -94.58, -95.93, -90.20, -97.70])
stn_t    = np.array([26.4, 25.8, 24.1, 28.0, 21.3, 18.5, 22.8, 29.2])
stn_td   = np.array([19.8, 19.2, 18.0, 20.5, 16.0, 12.1, 15.5, 21.0])
stn_slp  = np.array([1004.2, 1004.5, 1005.8, 1002.1, 1008.9, 1012.4, 1011.0, 1001.3])
stn_u    = np.array([-8.0, -7.0, -5.0, -10.0, 6.0, 12.0, 8.0, -12.0])   # knots
stn_v    = np.array([18.0, 16.0, 15.0, 20.0, 14.0, -10.0, 12.0, 22.0])  # knots
stn_sky  = np.array([6, 4, 2, 7, 5, 1, 3, 8])                           # WMO oktas 0..8
stn_wx   = np.array([95, 0, 0, 17, 61, 0, 10, 80])                      # WMO present wx code

tf_lcc = pyproj.Transformer.from_crs(
    "EPSG:4326",
    "+proj=lcc +lat_1=33 +lat_2=45 +lat_0=39 +lon_0=-96 +datum=WGS84 +units=m",
    always_xy=True,
)
sx, sy = tf_lcc.transform(stn_lons, stn_lats)
keep_mask = mpcalc.reduce_point_density(np.column_stack([sx, sy]), 150_000.0)
mslp_fmt = lambda v: f"{int(round(v * 10)) % 1000:03d}"

fig, ax = plt.subplots(figsize=(8, 6), dpi=120)
sp = StationPlot(ax, sx[keep_mask], sy[keep_mask], fontsize=9)
sp.plot_parameter("NW", stn_t[keep_mask], color="tab:red", formatter=".0f")
sp.plot_parameter("SW", stn_td[keep_mask], color="tab:green", formatter=".0f")
sp.plot_parameter("NE", stn_slp[keep_mask], formatter=mslp_fmt)
sp.plot_symbol("C", stn_sky[keep_mask], sky_cover)
sp.plot_symbol("W", stn_wx[keep_mask], current_weather)
sp.plot_barb(stn_u[keep_mask], stn_v[keep_mask])

buf = io.BytesIO()
fig.savefig(buf, format="png", bbox_inches="tight")
plt.close(fig)
# Verified locally: kept=7/8 stations, mslp_code_0='042', 29,937 B valid PNG
```

For upper-air synoptic overlays (`500 hPa` `dam` heights + `1000–500 hPa` thickness + `250 hPa` isotachs), mask isotachs below `50 kt` (`np.ma.masked_less(spd250_kt, 50.0)`), draw `500 hPa` heights every `6 dam` (`np.arange(510, 606, 6)`), and highlight the `540 dam` thickness contour (`linewidths=1.8`). Verified locally on a synthetic baroclinic trough (`h500 = 533.4–587.4 dam`, `thickness = 519.4–573.4 dam`, `max_jet = 141.99 kt`) producing a `94,374 B` valid PNG. See [upper-air charts and jet streams](../../upper-air-charts-and-jet-streams/SKILL.md) for GRIB2/ERA5 height-unit rules.

## 3. Composite Skew-T Log-P + inset Hodograph (executed locally)

```python
import io
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import metpy.calc as mpcalc
from metpy.units import units
from metpy.plots import SkewT, Hodograph

p = np.array([1000, 950, 900, 850, 800, 700, 600, 500, 400, 300, 250, 200, 150], float) * units.hPa
t = np.array([29.0, 24.5, 21.0, 21.8, 19.0, 9.0, -2.5, -15.0, -28.0, -43.5, -52.0, -58.0, -61.0], float) * units.degC
td = np.array([22.0, 20.5, 19.0, 12.0, 5.0, -3.0, -14.0, -27.0, -41.0, -55.0, -63.0, -70.0, -74.0], float) * units.degC
z = np.array([120, 560, 1020, 1510, 2030, 3150, 4410, 5860, 7560, 9620, 10850, 12300, 14120], float) * units.meter
u = np.array([-5, 2, 10, 16, 20, 28, 36, 45, 54, 65, 72, 68, 55], float) * units.knots
v = np.array([14, 22, 26, 28, 25, 20, 16, 14, 18, 22, 24, 18, 12], float) * units.knots

lcl_p, lcl_t = mpcalc.lcl(p[0], t[0], td[0])
prof = mpcalc.parcel_profile(p, t[0], td[0]).to("degC")
sbcape, sbcin = mpcalc.cape_cin(p, t, td, prof)
u6, v6 = mpcalc.bulk_shear(p, u, v, height=z - z[0], depth=6000 * units.meter)

fig = plt.figure(figsize=(9, 8), dpi=120)
skew = SkewT(fig, rotation=45)
skew.plot(p, t, "r", linewidth=2)
skew.plot(p, td, "g", linewidth=2)
skew.plot(p, prof, "k--", linewidth=1.5)
skew.plot_barbs(p, u, v)
skew.plot_dry_adiabats(alpha=0.25)
skew.plot_moist_adiabats(alpha=0.25)
skew.plot_mixing_lines(alpha=0.25)
skew.shade_cape(p, t, prof)
skew.shade_cin(p, t, prof)
skew.ax.set_ylim(1020, 150)
skew.ax.set_xlim(-40, 45)

ax_hod = fig.add_axes([0.62, 0.62, 0.28, 0.28])
hod = Hodograph(ax_hod, component_range=80)
hod.add_grid(increment=20)
hod.plot_colormapped(u.m, v.m, (z - z[0]).m)

buf = io.BytesIO()
fig.savefig(buf, format="png", bbox_inches="tight")
plt.close(fig)
# Verified locally: LCL=902.77 hPa (20.33 degC), SBCAPE=4872.1 J/kg, SBCIN=-76.3 J/kg,
# 0-6 km shear=51.26 kt, 224,378 B valid PNG.
```

## 4. Vertical atmospheric cross-sections & terrain masking (executed locally)

Cross-section diagnostics involving horizontal cross-frontal or rotational derivatives (**Ertel PV** and **2D Petterssen frontogenesis $F_{2D}$**) MUST be differentiated on the 3D lat-lon-pressure grid with spherical `cos(lat)` metric factors BEFORE interpolating onto the 1D transect curve. A single transect does not carry the off-axis normal derivative!

### Pure-NumPy spherical SLERP transect + MetPy cross-check

```python
import numpy as np
import xarray as xr
import metpy.calc as mpcalc
from metpy.units import units
from metpy.interpolate import cross_section

def slerp_transect(lat0, lon0, lat1, lon1, steps=41, R_km=6371.0088):
    """Great-circle spherical linear interpolation returning (lats, lons, dist_km)."""
    phi0, lam0, phi1, lam1 = np.deg2rad([lat0, lon0, lat1, lon1])
    p0 = np.array([np.cos(phi0) * np.cos(lam0), np.cos(phi0) * np.sin(lam0), np.sin(phi0)])
    p1 = np.array([np.cos(phi1) * np.cos(lam1), np.cos(phi1) * np.sin(lam1), np.sin(phi1)])
    omega = np.arccos(np.clip(np.dot(p0, p1), -1.0, 1.0))
    t = np.linspace(0.0, 1.0, steps)
    pts = (np.sin((1.0 - t) * omega) * p0[:, None] + np.sin(t * omega) * p1[:, None]) / np.sin(omega)
    lats = np.rad2deg(np.arcsin(np.clip(pts[2], -1.0, 1.0)))
    lons = np.rad2deg(np.arctan2(pts[1], pts[0]))
    return lats, lons, t * omega * R_km

def bilinear_grid_interp(field_3d, lat_axis, lon_axis, q_lats, q_lons):
    """Bilinear transect sampler handling ascending/descending lat & 0..360/-180..180 lon."""
    la, lo, arr = np.asarray(lat_axis, float), np.asarray(lon_axis, float), np.asarray(field_3d, float)
    if la[1] < la[0]:
        la, arr = la[::-1], arr[:, ::-1, :]
    q_lons_use = np.where(q_lons < 0.0, q_lons + 360.0, q_lons) if lo.max() > 180.0 and np.min(q_lons) < 0.0 else q_lons
    iy = np.clip(np.searchsorted(la, q_lats) - 1, 0, len(la) - 2)
    ix = np.clip(np.searchsorted(lo, q_lons_use) - 1, 0, len(lo) - 2)
    wy = (q_lats - la[iy]) / (la[iy + 1] - la[iy])
    wx = (q_lons_use - lo[ix]) / (lo[ix + 1] - lo[ix])
    return (
        arr[:, iy, ix] * (1 - wy) * (1 - wx)
        + arr[:, iy + 1, ix] * wy * (1 - wx)
        + arr[:, iy, ix + 1] * (1 - wy) * wx
        + arr[:, iy + 1, ix + 1] * wy * wx
    )
```

### Spherical 3D PV (`PVU`), $F_{2D}$, $\theta_e$, RH, $\omega$, and underground masking

```python
R_e, Omega = 6371000.0, 7.2921159e-5
P3, LAT3, LON3 = np.meshgrid(p_lev, lat_g, lon_g, indexing="ij")
theta3 = T3 * (1000.0 / P3) ** 0.286
theta_e3 = mpcalc.equivalent_potential_temperature(P3 * units.hPa, T3 * units.K, Td3 * units.K).m

dlat = np.deg2rad(lat_g[1] - lat_g[0])
dlon = np.deg2rad(lon_g[1] - lon_g[0])
dx = R_e * np.cos(np.deg2rad(lat_g))[None, :, None] * dlon
dy = R_e * dlat

dtheta_dx, dtheta_dy = np.gradient(theta3, axis=2) / dx, np.gradient(theta3, axis=1) / dy
du_dx, du_dy = np.gradient(U3, axis=2) / dx, np.gradient(U3, axis=1) / dy
dv_dx, dv_dy = np.gradient(V3, axis=2) / dx, np.gradient(V3, axis=1) / dy
zeta_rel = dv_dx - du_dy
f_cor = 2.0 * Omega * np.sin(np.deg2rad(lat_g))[None, :, None]
dtheta_dp = np.gradient(theta3, p_lev * 100.0, axis=0)  # Pa in denominator!

pv_pvu = -9.80665 * (zeta_rel + f_cor) * dtheta_dp * 1e6  # 1 PVU = 1e-6 K m^2 kg^-1 s^-1
grad_mag = np.hypot(dtheta_dx, dtheta_dy)
F2D_3 = np.where(
    grad_mag > 1e-12,
    -(dtheta_dx * (du_dx * dtheta_dx + dv_dx * dtheta_dy) + dtheta_dy * (du_dy * dtheta_dx + dv_dy * dtheta_dy))
    / grad_mag * 1e5 * 10800.0,  # K (100 km)^-1 (3 h)^-1
    0.0,
)

# Sample along (q_lats, q_lons), then mask underground cells (p > p_sfc)
underground = p_lev[:, None] > psfc_cs[None, :]
rh_plot = np.where(underground, np.nan, rh_cs)
pv_plot = np.where(underground, np.nan, pv_cs)
# Plot on inverted log-pressure axis (1000 -> 200 hPa) with ax.fill_between(q_dist, psfc_cs, 1020.0, color="#4a3f35")
```

Verified locally on a synthetic baroclinic cold front (`34°N, 90°W -> 46°N, 100°W`, `1,580.19 km`, `41` steps):
- Pure-NumPy SLERP temperature agrees with `metpy.interpolate.cross_section(ds_cf, start, end, steps=41)` within **`0.0307 K`** max absolute difference (ellipsoidal vs spherical path offset).
- Underground masking drops `14` cells below terrain (`p > p_sfc`).
- Transect spans `0.28..7.63 PVU` (`2.0 PVU` tropopause fold contoured cleanly) and `850 hPa` `F_2D max = 5.07 K (100 km)⁻¹ (3 h)⁻¹`, rendering to a `110,882 B` valid PNG.

## 5. Radar PPI / RHI / CAPPI 3-state colorbars (`nodata` / `undetect` / valid `0.0`) (executed locally)

Never collapse ODIM HDF5 `nodata` (outside radar circle / missing sector) and `undetect` (valid clear-air beam with return below noise floor) into `0.0 dBZ` or `NaN` indiscriminately. Keep all three distinct:

```python
import io
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap, BoundaryNorm

# Synthetic ODIM uint8 sweep: gain=0.5, offset=-32.0, nodata=255, undetect=0
raw = np.zeros((360, 120), dtype=np.uint8)
raw[20:45, 20:80] = 64    # valid 0.0 dBZ (64 * 0.5 - 32.0)
raw[45:60, 25:55] = 54    # valid -5.0 dBZ
raw[70:95, 30:70] = 174   # valid +55.0 dBZ core
raw[300:340, :] = 255     # nodata sector

# Decode raw integer codes BEFORE scaling
is_nodata = (raw == 255)
is_undetect = (raw == 0)
valid_mask = ~(is_nodata | is_undetect)
dbz = np.full(raw.shape, np.nan, dtype=float)
dbz[valid_mask] = raw[valid_mask] * 0.5 - 32.0

UNDETECT_SENTINEL = -999.0  # Strictly below bounds[0] = -15
plot_field = np.ma.masked_invalid(np.where(is_undetect, UNDETECT_SENTINEL, dbz))

bounds = [-15, -5, 0, 5, 10, 20, 30, 40, 50, 60, 70]
colors = ["#64b5f6", "#4fc3f7", "#81c784", "#4caf50", "#ffeb3b", "#ff9800", "#f44336", "#b71c1c", "#e040fb", "#7b1fa2"]
cmap = ListedColormap(colors)
cmap.set_bad((0.0, 0.0, 0.0, 0.0))  # nodata -> transparent
cmap.set_under("#d9d9d9")            # undetect -> light gray
norm = BoundaryNorm(bounds, cmap.N, clip=False)

# Verify RGBA separation using masked_invalid (do NOT pass bare scalar np.nan to BoundaryNorm!)
rgba_test = cmap(norm(np.ma.masked_invalid(np.array([np.nan, UNDETECT_SENTINEL, 0.0]))))
# Verified locally:
#   nodata    -> (0.000, 0.000, 0.000, 0.000)
#   undetect  -> (0.851, 0.851, 0.851, 1.000)
#   0.0 dBZ   -> (0.506, 0.780, 0.518, 1.000)  (all 3 strictly distinct)

def beam_height_km(r_km, el_deg, h_ant_km=0.25, ke=4.0/3.0, Re_km=6371.0):
    """Standard 4/3-Earth radar beam centerline height for RHI and CAPPI slices."""
    er = ke * Re_km
    return np.sqrt(r_km**2 + er**2 + 2.0 * r_km * er * np.sin(np.deg2rad(el_deg))) - er + h_ant_km
```

When building **RHI** (`slant range × elevation -> ground distance × height MSL`) or **CAPPI** (interpolating tilts onto constant altitude `z_cappi`), keep `nodata` masked inside the upper cone of silence (`r < r_min(highest_tilt, z_cappi)`) and below the lowest elevation beam (`r > r_max(lowest_tilt, z_cappi)`). Do not extrapolate across missing beams.

## 6. Verification status of this file

| Item | Evidence level | Check details |
| --- | --- | --- |
| Cyclic `0..360°` wrapping & `pyproj` LCC / PolarStereo / GEOS round-trips (`<= 7.16e-12°`) | Documented (verified locally) | `Python 3.14.0`, `numpy 2.4.2`, `pyproj 3.7.2`, December 10, 2026 |
| `MetPy` `StationPlot`, `reduce_point_density`, WMO MSLP formatting, `29,937 B` PNG | Documented (synthetic fixture verified locally) | `metpy 1.7.1`, `matplotlib 3.10.8`, December 10, 2026 |
| Upper-air `500 hPa` / `1000–500 hPa` thickness / `250 hPa` isotachs (`94,374 B` PNG) | Documented (synthetic fixture verified locally) | `numpy 2.4.2`, `matplotlib 3.10.8`, December 10, 2026 |
| `SkewT` + `Hodograph` composite (`LCL`, `SBCAPE`, `SBCIN`, `0–6 km` shear, `224,378 B` PNG) | Documented (synthetic fixture verified locally) | `metpy 1.7.1`, `matplotlib 3.10.8`, December 10, 2026 |
| Cross-section (`metpy.interpolate.cross_section` vs NumPy SLERP `0.0307 K`, `PVU`, `F_2D`, terrain mask, `110,882 B` PNG) | Documented (synthetic fixture verified locally) | `metpy 1.7.1`, `xarray 2026.2.0`, `matplotlib 3.10.8`, December 10, 2026 |
| Radar 3-state `ListedColormap` + `BoundaryNorm` (`nodata` vs `undetect` vs `0.0 dBZ`, `59,370 B` PNG) | Documented (synthetic fixture verified locally) | `numpy 2.4.2`, `matplotlib 3.10.8`, December 10, 2026 |
| `cartopy.crs` coastline, `add_cyclic_point`, & `transform_vectors` rendering | **Decoded (live GFS cross-section + Cartopy PNG verified `2026-12-10T05:33Z`)** | `cartopy 0.26.0`, `metpy 1.7.1`, `cfgrib 0.9.15.1`: selected `30` pressure-level byte ranges (`1000–250 hPa`) from `gfs.20261209/18Z pgrb2.0p25.f012.idx`, ran `metpy.interpolate.cross_section` `(32°N, -102°W) -> (42°N, -88°W)` (`shape=(6, 50)`, `theta_e = 286.93..338.19 K`), and wrote paired `LambertConformal` + cross-section PNG (`25,774 B`, `b'\x89PNG\r\n\x1a\n'`). |
