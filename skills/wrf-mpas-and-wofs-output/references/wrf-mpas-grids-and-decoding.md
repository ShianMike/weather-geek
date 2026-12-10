# WRF ARW and MPAS-A Grids and Decoding

Recipes for decoding native **WRF ARW** `wrfout_d0*` NetCDF4 and **MPAS-A** unstructured-mesh NetCDF output. All formulas below follow the WRF and MPAS user documentation ([WRF users guide](https://www2.mmm.ucar.edu/wrf/users/), [MPAS-Atmosphere](https://mpas-dev.github.io/)) — evidence level **Documented**. No sample has been decoded to a checked value in this repo yet: fixed-input decodes are **Replay pending**.

## 1. WRF ARW `wrfout_d0*` (NetCDF4)

### 1.1 File families and naming

| File | Role |
| --- | --- |
| `wrfout_d0<domain>_<YYYY-MM-DD_HH:MM:SS>` | Primary history output, one file per output interval; domains `d01`, `d02`, ... |
| `wrfinput_d0<domain>` | Initial conditions (same grid/variable conventions) |
| `wrfbdy_d01` | Lateral boundary conditions (only `d01`) |
| `geo_em.d<domain>.nc` | Static geography (land use, terrain at nest resolution) |
| `wrfxtrm_d0*`, `wrfout_sfc` (if enabled) | Extra diagnostic/surface streams |

The character variable `Times(Time, Date_StrLen)` holds `2026-05-07_00:00:00` stamps; `XTIME(Time)` is minutes since simulation start and is the accumulation clock for precipitation.

### 1.2 Dimensions and Arakawa-C staggering

| Dimension | Size | Staggered variables |
| --- | --- | --- |
| `west_east`, `south_north`, `bottom_top` | `nx`, `ny`, `nz` | Mass variables (`T`, `P`, `PB`, `PH` input, `QVAPOR`, `T2`, `U10`, `V10`, `HGT`, `RAINC`, ...) |
| `west_east_stag` | `nx + 1` | `U` (grid-relative x-wind, Pa-free staggered edges) |
| `south_north_stag` | `ny + 1` | `V` (grid-relative y-wind) |
| `bottom_top_stag` | `nz + 1` | `W` (vertical velocity), `PH`, `PHB` (geopotential, m² s⁻²) |

Linear unstaggering to mass points:

```python
def unstagger(axis, a):
    # axis is the array axis that carries the +1 staggered dimension
    return 0.5 * (a[slice(0, -1)] + a[slice(1, a.shape[axis])])
# e.g. with xarray (W, PH, PHB):  da = 0.5 * (v.isel(bottom_top_stag=slice(None, -1))
#                                         + v.isel(bottom_top_stag=slice(1, None)))
#      then drop the _stag coordinate so dims align with T/P.
```

### 1.3 Base-state reconstruction (never plot the perturbation fields)

| Output | Reconstruction | Units |
| --- | --- | --- |
| Potential temperature | `theta = T + 300.0` | `K` |
| Full pressure | `pres = P + PB` | `Pa` |
| Temperature | `temp = theta * (pres / 1.0e5) ** (287.0 / 1004.0)` (Rd/cp ≈ 0.2857) | `K` |
| Geopotential height (half levels) | `z = (PH + PHB) / 9.81` | `m` (ASL); AGL: `z - HGT` |
| 2-m temperature | `T2` is 2-m **potential** temperature; `°C = T2 - 273.15` | `K` |
| Terrain | `HGT` | `m` |

`P`/`PB` and `T` are perturbation quantities by design: contouring raw `T` (≈ `0..5 K`) or `P` is the classic decoding error.

### 1.4 Earth-relative 10-m winds from `U10`/`V10`

`U10`/`V10` (and unstaggered `U`/`V`) are **grid-relative**. Rotate with the map-rotation fields to earth-relative components:

```python
u10_earth = U10 * COSALPHA - V10 * SINALPHA
v10_earth = U10 * SINALPHA + V10 * COSALPHA
```

`SINALPHA`/`COSALPHA` are zero for Mercator and (non-rotated) Lat-Lon projections; they matter for Lambert and Polar Stereographic domains, growing toward the domain edges. Verify the sign convention against an independent reader (`wrf-python` `getvar(..., "uvmet")`) on the hosted decode before publishing rotated winds — this rotation recipe is `Documented`, sign check `Replay pending`.

### 1.5 Cumulative precipitation decomposition

WRF precipitation is **cumulative from simulation start** (mm, ≈ kg m⁻²):

```text
total(t) = RAINC(t) + RAINNC(t) (+ RAINSH(t) when present)
amount over (t1, t2] = total(t2) - total(t1)     # same run, same grid, no reset crossing
```

- `RAINC`: cumulus parameterization; `RAINNC`: implicit (microphysics); `RAINSH`: shallow-cumulus scheme output (present only when that scheme diagnoses precipitation).
- Microphysics-dependent companions: `SNOWNC` (snow), `GRAUPELNC` (graupel) — same cumulative rule.
- Difference **only within one run** across `XTIME`; a restart or new initialization resets the accumulation to zero. For post-processed public WRF products (e.g., SMN Argentina `WRFDETAR_01H_*.nc` on `s3://smn-ar-wrf`), per-lead fields are already intervalized — apply that archive's own conventions, not this rule (contents `Documented`, `Replay pending`).

### 1.6 Map projections and native coordinates

`MAP_PROJ` attribute: `1` = Lambert Conformal, `2` = Polar Stereographic, `3` = Mercator, `6` = Lat-Lon (global/rotated). Relevant global attributes: `CEN_LAT`, `CEN_LON` (domain center), `TRUE_LAT1`/`TRUE_LAT2` (standard parallels), `STAND_LON` (central meridian), `POLE_LAT`/`POLE_LON` (Lat-Lon), `DX`/`DY` (m; **degrees** for `MAP_PROJ = 6`). WRF map factors (`MAPFAC_M`) encode grid distortion.

```python
from pyproj import Crs, Transformer
import numpy as np

# Lambert example (MAP_PROJ = 1). WRF assumes a spherical earth (R = 6370 km) by default.
lcc = Crs.from_proj4(
    "+proj=lcc +R=6370000 "
    f"+lat_1={TRUE_LAT1} +lat_2={TRUE_LAT2} +lat_0={CEN_LAT if TRUE_LAT2 > 90 else TRUE_LAT1} "
    f"+lon_0={STAND_LON} +x_0=0 +y_0=0 +units=m"
)
# reference point: (CEN_LAT, CEN_LON) sits at grid center ((nx-1)/2, (ny-1)/2)
x0, y0 = Transformer.from_crs(4326, lcc, always_xy=True).transform(CEN_LON, CEN_LAT)
i = (np.arange(nx) - (nx - 1) / 2.0) * DX + x0
j = (np.arange(ny) - (ny - 1) / 2.0) * DY + y0
# broadcast to 2-D and inverse-transform for lat/lon; cross-check a known cell
```

Cross-check built coordinates against `wrf-python` (`getvar(ncfile, "lat"/"lon")`) or `xwrf`; polar stereographic uses `TRUE_LAT1` as the projection latitude, Mercator uses `TRUE_LAT1` as the standard parallel (`lat_0 = 0`, `lon_0 = STAND_LON`). For `MAP_PROJ = 6` non-rotated grids, lat/lon are directly linear in the index space.

### 1.7 Reading recipe

```python
import xarray as xr

ds = xr.open_dataset("wrfout_d01_2026-05-07_00:00:00", engine="netcdf4")
# 1. parse Times (char) -> datetime64
times = xr.conventions.string2char  # or: b"".join(ds.Times.values[i]).decode()
# 2. unstagger U/V/W/PH/PHB to mass dims (recipe above)
# 3. reconstruct theta/pres/z/temp (table above)
# 4. rotate U10/V10 with SINALPHA/COSALPHA
# 5. precipitation: total = RAINC + RAINNC (+ RAINSH); diff across XTIME only
```

Sanity checks before quoting values: `pres` strictly decreasing with `bottom_top`; `z` increasing and `z[0] ≈ HGT` at the surface face; `theta` within `180..340 K`; cumulative precipitation non-decreasing across `XTIME` and `>= 0`.

## 2. MPAS-A unstructured Voronoi meshes

### 2.1 File families

| File | Role |
| --- | --- |
| `x1.<cells>.static.nc` / mesh file | Static mesh (quasi-uniform families `x1.40962`, `x1.163842`, `x1.655362`, `x1.2621442`; variable-resolution e.g. `x4.102402`) — approximate global-equivalent spacings `120/60/30/15 km` for the `x1` series |
| `history.*.nc` | Primary history streams |
| `diag.*.nc` | Derived diagnostics (e.g., temperature, relative humidity) |
| `restart.*.nc` | Restart state |

Always pair a history/diagnostic file with its mesh: the state files carry `nCells`-indexed fields but not the connectivity arrays.

### 2.2 Dimensions and connectivity

| Dimension/array | Meaning |
| --- | --- |
| `nCells`, `nEdges`, `nVertices` | Primal cells (Voronoi), edges, dual vertices |
| `nVertLevels` | Layer centers; `nVertLevelsP1` adds the top/bottom faces (`zgrid`, `W` live here) |
| `maxEdges`, `vertexDegree` (= `3`) | Connectivity row widths |
| `latCell`, `lonCell` | Cell centers in **radians** (`latCell ∈ [-π/2, π/2]`, `lonCell ∈ [0, 2π)`) |
| `areaCell` | Cell area (`m²`) — mandatory weighting for statistics |
| `nEdgesOnCell(nCells)` | Active neighbors per cell |
| `cellsOnCell(nCells, maxEdges)` | Neighbor cells (`0` = missing) |
| `cellsOnVertex(nVertices, vertexDegree)` | The 3 primal cells around each dual vertex |
| `verticesOnCell`, `edgesOnCell`, `cellsOnEdge(nEdges, 2)` | Cell polygons, faces, edge endpoints |
| `dcEdge`, `dvEdge`, `kiteAreasOnVertex` | Edge lengths and dual areas |

### 2.3 State fields and reconstruction

| Output | Reconstruction | Notes |
| --- | --- | --- |
| Full pressure | `pres = pressure_base + pressure_p` | both in `Pa` (perturbation + base) |
| Potential temperature | `theta` is **already full** (K) — unlike WRF's `T` | MPAS does not use a `+300` offset |
| Temperature | `temp = theta * (pres / 1.0e5) ** (287.0 / 1004.0)` | or read `diag.*` streams where published |
| Height | `zgrid(nVertLevelsP1, nCells)` in `m` ASL; `zgrid[0, :]` is terrain height | layer *faces*; interpolate to centers by midpoint |
| Horizontal wind | `u(nVertLevels, nEdges)` — normal to each edge | cell-centered vectors require reconstruction |
| Vertical wind | `W(nVertLevelsP1, nCells)` on the same faces as `zgrid` | staggered |

MPAS NetCDF uses Fortran ordering; `xarray` presents dimensions reversed relative to the file listing — check `ds[var].dims` before slicing.

### 2.4 Radians, nearest cells, and regional extraction

```python
import numpy as np
from scipy.spatial import cKDTree

lat_deg = np.rad2deg(latCell)
lon_deg = (np.rad2deg(lonCell) % 360.0) - 180.0   # [0, 2π) -> [-180, 180)

xyz = np.stack([np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat)], axis=1)
tree = cKDTree(xyz)                     # unit sphere: chordal ~= great-circle ranking
dist, cell = tree.query(x_target)        # nearest cell index (great-circle check below)
great_circle_deg = np.degrees(2.0 * np.arcsin(dist / 2.0))
```

For area means, always weight: `mean = Σ(field·areaCell)/Σ(areaCell)` over the selected cell mask (region masks via polygon membership or precomputed mask files). Unweighted averages of unstructured cells over-sample refined regions.

### 2.5 Triangulation and display

- **Delaunay from centers**: `scipy.spatial.Delaunay(xyz)` over cell centers yields the primal triangulation for `matplotlib.tri.Triangulation`/`tripcolor`.
- **Dual triangles via `cellsOnVertex`**: each row is a triangle of the 3 surrounding cells — the usual route for cell-centered `pcolormesh`-style fills.
- **UXarray**: opens the MPAS mesh directly with `ux.open_dataset(grid_file, data_file)` and exposes primal (`nFaces = nCells`) / dual grids, face polygons, and weighted reductions ([UXarray docs](https://uxarray.readthedocs.io/)).
- Cell values are cell **means**, not point samples: never bilinearly resample them onto a lat-lon grid without recording the remap rule.

## 3. Verification checklist (fixed-input)

1. `pres = pressure_base + pressure_p` decreases monotonically with level at a test cell; `zgrid` increases and `zgrid[0]` matches published terrain for that cell.
2. WRF: reconstructed `theta`/`pres`/`z` at one column match `wrf-python` `getvar("th"/"pressure"/"z")` within float tolerance; rotated `U10/V10` match `uvmet`.
3. MPAS: nearest-cell lookup returns the same cell as a brute-force great-circle scan; area-weighted global mean of a conserved field is stable.
4. Precipitation: differencing across a known interval reproduces the producer's (or an independent reader's) interval amount; no negative interval totals.
