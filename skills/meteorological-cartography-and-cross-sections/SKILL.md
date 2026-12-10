---
name: meteorological-cartography-and-cross-sections
description: Build publication-grade weather maps, station plots, Skew-T/hodograph composites, vertical atmospheric cross-sections, and radar PPI/RHI/CAPPI graphics. Use when configuring Cartopy projections (LambertConformal, PlateCarree, NorthPolarStereo, Geostationary), fixing antimeridian/cyclic longitude seams, plotting MetPy surface stations and upper-air thickness/isotachs, interpolating great-circle cross-sections (theta_e, Ertel PV, Petterssen frontogenesis, RH, omega), or configuring radar colorbars that preserve nodata, undetect, and valid 0.0 dBZ.
metadata:
  source: self
  source_type: self
  risk: safe
  category: visualization-and-diagnostics
---

# Meteorological Cartography and Cross-Sections

Turn decoded atmospheric grids, point soundings, surface observations, and polar radar sweeps into geometrically faithful weather graphics—preventing antimeridian white seams, `data_crs` vs `plot_crs` projection mismatches, underground cross-section artifacts, and `nodata`/`undetect`/`0.0` radar flag collapses.

## When to Use

- You need to choose and configure a **Cartopy** map projection (`LambertConformal`, `PlateCarree`, `NorthPolarStereo`/`SouthPolarStereo`, `Geostationary`) and keep `transform=` (`data_crs`) separate from `projection=` (`map_crs`), including cyclic `0–360°` longitude wrapping and antimeridian (`±180°`) transect/domain splitting.
- You need a synoptic **MetPy** surface station plot (`StationPlot`, `reduce_point_density` decluttering, WMO 3-digit MSLP code, sky cover, weather symbols, wind barbs) or upper-air constant-pressure chart (`500 hPa` heights in `dam`, `1000–500 hPa` thickness, `250 hPa` jet isotachs).
- You need a composite **Skew-T Log-P + inset Hodograph** layout (`rotation=45`, dry/moist adiabats, parcel trace, `CAPE`/`CIN` shading, height-colored hodograph).
- You need a **vertical atmospheric cross-section** along a great-circle transect (`metpy.interpolate.cross_section` or dependency-light pure-NumPy spherical SLERP) displaying $\theta_e$, Ertel potential vorticity (`PVU`), 2D kinematic Petterssen frontogenesis $F_{2D}$, relative humidity, vertical velocity $\omega$, and a masked terrain boundary (`p > p_sfc`).
- You need a **radar PPI / RHI / CAPPI colorbar** (`ListedColormap` + `BoundaryNorm`) that keeps raw `nodata` (transparent), `undetect` (distinct background tint), and valid `0.0 dBZ` (active precipitation bin) strictly separable.
- Pair upstream data fetching with [surface analysis and isobars](../surface-analysis-and-isobars/SKILL.md), [upper-air charts and jet streams](../upper-air-charts-and-jet-streams/SKILL.md), [upper-air sounding analysis](../upper-air-sounding-analysis/SKILL.md), [BUFKIT forecast soundings](../bufkit-forecast-soundings/SKILL.md), [extratropical cyclones and frontogenesis](../extratropical-cyclones-and-frontogenesis/SKILL.md), [ERA5 and ERA5-Land reanalysis data](../era5-reanalysis-data/SKILL.md), [ODIM radar volumes](../odim-radar-volumes/SKILL.md), [NEXRAD Level II](../nexrad-level-ii/SKILL.md), and [radar mosaics](../radar-mosaics/SKILL.md).

## Required Inputs

1. **Plot type & domain**: Map extent (`lat_min..lat_max`, `lon_min..lon_max`, noting antimeridian crossings), great-circle transect endpoints `(lat0, lon0) -> (lat1, lon1)`, station/sounding coordinates, or radar sweep geometry.
2. **Input fields & native CRS**: Coordinate conventions (`0..359.75°` vs `-180..180°`, ascending vs descending latitude), geostationary sweep axis (`'x'` vs `'y'`) and sub-satellite longitude, vertical pressure levels (`hPa`/`Pa`), and surface pressure `p_sfc` or terrain height.
3. **Quantity units & sentinel codes**: Temperature (`K` vs `°C`), geopotential (`m² s⁻²` vs `gpm`/`dam`), winds (`m s⁻¹` vs `kt` and `u`/`v` components vs speed/direction), and raw radar `nodata` / `undetect` integer codes before `gain`/`offset` scaling.

## Procedure

1. **Select the map projection (`projection=`) separately from data CRS (`transform=`) and close longitude seams.**
   - Match the projection to the domain: **`LambertConformal`** (`standard_parallels=(33, 45)` CONUS, `(30, 60)` East Asia/Europe) for mid-latitude synoptic charts; **`NorthPolarStereo`** / **`SouthPolarStereo`** (`central_longitude`, true-scale `±60°` or `±71°`) for polar/high-latitude sectors; **`Geostationary`** (`central_longitude`, `satellite_height`, `sweep_axis='y'` for Himawari/GK-2A/Meteosat vs `'x'` for GOES ABI) for native satellite disks; **`PlateCarree`** for quick regular lat-lon diagnostics.
   - Always pass the data's own CRS to `transform=` (typically `ccrs.PlateCarree()` for lat-lon grids, or `ccrs.Geostationary(...)` for native satellite imagery) and never confuse it with `ax`'s display `projection=`. When plotting horizontal wind barbs or vectors from lat-lon `u`/`v` onto curved projections (`NorthPolarStereo`, `LambertConformal`), transform components with `ax.projection.transform_vectors(data_crs, lon2d, lat2d, u, v)` or `MetPy`'s CRS helpers so arrows align with true meridians.
   - For global `0..359°` grids (`shape (nlat, nlon)`), append the `360°` cyclic column (`arr[:, :1]`) via `cartopy.util.add_cyclic_point` or pure-NumPy concatenation before contouring so no white gap appears at `0°`/`180°`. When a regional box crosses the antimeridian (`150°E..150°W`), shift longitudes via `(lon % 360.0)` with `central_longitude=180.0` (or split the query box at `±180°`).

2. **Format synoptic surface station plots and upper-air constant-pressure overlays cleanly.**
   - Project station coordinates into map meters (`pyproj` / Cartopy) before calling `metpy.calc.reduce_point_density(xy_m, radius_m)`—running decluttering in raw degrees distorts spacing horizontally by `cos(lat)`.
   - Place standard WMO station model elements around the station center: `T` (`°C` or `°F`) at `NW`, `Td` at `SW`, 3-digit coded MSLP (`int(round(slp_hpa * 10)) % 1000` zero-padded `:03d`, e.g., `1004.2 hPa -> "042"`) at `NE`, `sky_cover` at `C`, `current_weather` at `W`, and `plot_barb(u_kt, v_kt)` (`flip_barb=True` in the Southern Hemisphere).
   - For upper-air charts, draw `500 hPa` height (`gpm / 10.0` in `dam`, `6 dam` contours), `1000–500 hPa` thickness (`(Z500 - Z1000)/10` in `dam` dashed with `540 dam` highlighted), and `250 hPa` jet isotachs (`hypot(u, v) * 1.94384449` masked `< 50 kt`).

3. **Assemble Skew-T / Hodograph composites with matched units and heights.**
   - Keep `p` strictly decreasing (`1000 -> 150 hPa`) and supply `pint` units via `metpy.units.units` (`hPa`, `degC`, `knots`, `meter`).
   - Use `SkewT(fig, rotation=45)`, plot `T` (red), `Td` (green), parcel profile (dashed black), dry/moist adiabats, mixing ratio lines, `shade_cape`, and `shade_cin`. Attach an inset `Hodograph(ax_hod, component_range=80)` colored by `z_agl` (`z - z[0]`) and annotate verified `LCL`, `SBCAPE`/`SBCIN`, and `0–6 km` bulk shear.

4. **Compute and mask vertical atmospheric cross-sections (`metpy.interpolate.cross_section` or pure-NumPy SLERP).**
   - Generate equal-arc great-circle transect points `(lat_i, lon_i)` and cumulative distance `dist_km` via `metpy.interpolate.cross_section(ds.metpy.parse_cf().squeeze(), start, end, steps=N)` (WGS84 geodesic) or spherical SLERP + bilinear grid interpolation (handling both ascending/descending latitude and `0..360°` / `-180..180°` longitudes).
   - Compute 3D kinematic fields BEFORE transect sampling whenever cross-section-perpendicular gradients are needed:
     - **Ertel Potential Vorticity (`PVU`)**: $\mathrm{PV} = -g\,(\zeta_{\text{rel}} + f)\,\frac{\partial\theta}{\partial p} \times 10^{6}$ using spherical finite differences (`dx = R_e cos(φ) Δλ`, `dy = R_e Δφ`, `p` in `Pa`), contouring the `2.0 PVU` dynamic tropopause.
     - **2D Petterssen Frontogenesis $F_{2D}$**: spherical deformation + convergence terms in `K (100 km)⁻¹ (3 h)⁻¹` (never omit `cos(φ)` in `dx`).
     - **Thermodynamics & vertical motion**: $\theta_e$ (`K`, Bolton 1980 / `mpcalc.equivalent_potential_temperature`), `RH (%)`, and $\omega$ (`Pa s⁻¹`, negative = ascent).
   - **Mask underground levels strictly**: interpolate `p_sfc` along the transect, set any level with `p > p_sfc` to `np.nan` BEFORE contouring, invert a logarithmic pressure y-axis (`1000 -> 200 hPa`), and `fill_between(dist_km, p_sfc, 1020.0)` for solid terrain.

5. **Configure radar PPI / RHI / CAPPI colorbars preserving 3 distinct states (`nodata`, `undetect`, valid `0.0 dBZ`).**
   - Evaluate raw integer flags BEFORE applying `gain * raw + offset` (or `float("nan")` conversion). Keep `nodata` as `NaN` (`cmap.set_bad((0, 0, 0, 0))` transparent), map `undetect` clear-air gates to a sentinel strictly below `bounds[0]` (e.g., `-999.0` with `cmap.set_under("#d9d9d9")` and `colorbar(..., extend="min")`), and pass `np.ma.masked_invalid(...)` to `pcolormesh` / `BoundaryNorm` so `0.0 dBZ` renders inside its active reflectivity bin (`[0, 5)` dBZ) rather than colliding with `undetect`.
   - For RHI and CAPPI vertical-slice geometry, compute beam centerline altitude using standard `4/3`-Earth refraction (`k_e = 4/3`, `R_e = 6371.0 km`) plus `h_ant_km`, and mask CAPPI cells below the lowest tilt or inside the upper cone of silence as `nodata`.

Full executable Python code, projection tables, and colorbar definitions live in [cartopy, MetPy, cross-sections, and radar plotting guide](references/cartopy-station-plots-and-transects.md).

## Output and Verification

Report:
- Exact CRS / projection parameters (`projection`, `central_longitude`, `standard_parallels`, `sweep_axis`), `transform` CRS, and cyclic/antimeridian handling.
- Package versions (`python`, `numpy`, `metpy`, `xarray`, `matplotlib`, `pyproj`, and `cartopy` where available) and verification status (locally executed synthetic fixture vs `Documented, Replay pending`).
- Derived numeric diagnostics and cross-checks: decluttered station count and sample coded MSLP, Skew-T `LCL`/`SBCAPE`/`SBCIN`/`0–6 km` shear, cross-section distance (`km`), agreement between pure-NumPy SLERP and `metpy.interpolate.cross_section`, underground cell count masked, `PV` / `F_2D` extrema, and 3-state radar RGBA checks (`nodata`, `undetect`, `0.0 dBZ`) plus verified PNG magic bytes (`\x89PNG\r\n\x1a\n`) and byte sizes.

## Realistic Example

Verify the full visualization math and rendering pipeline locally on synthetic meteorological fields (`Python 3.14.0`, `numpy 2.4.2`, `metpy 1.7.1`, `xarray 2026.2.0`, `matplotlib 3.10.8`, `pyproj 3.7.2`, December 10, 2026, in-memory PNG buffers):
- **Cyclic & projection checks**: wrapping a `(181, 360)` `0..359°` grid yields `(181, 361)` with `0.0` seam discrepancy (`lons[-1] = 360.0°`); `pyproj` forward/inverse round-trips return max error `0.00e+00°` (`LambertConformal`), `7.16e-12°` (`NorthPolarStereo`), and `4.26e-14°` (`Geostationary` at `128.2°E`).
- **Station plot & upper-air charts**: `reduce_point_density(..., 150_000 m)` retains `7/8` stations, encodes `1004.2 hPa -> "042"`, and outputs a valid `29,937 B` PNG; a `500 hPa` (`533.4–587.4 dam`) / `1000–500 hPa` thickness (`519.4–573.4 dam`) / `250 hPa` jet (`max 141.99 kt`) chart renders to a valid `94,374 B` PNG.
- **Skew-T / Hodograph**: 13-level capped severe sounding computes `LCL = 902.77 hPa (20.33 °C)`, `SBCAPE = 4872.1 J/kg`, `SBCIN = -76.3 J/kg`, and `0–6 km shear = 51.26 kt`, rendering to a valid `224,378 B` PNG.
- **Baroclinic cross-section (`(34°N, 90°W) -> (46°N, 100°W)`, `1,580.19 km`)**: pure-NumPy spherical SLERP matches `metpy.interpolate.cross_section` temperature within **`0.0307 K`** max absolute difference across `41` points, masks `14` underground cells (`p > p_sfc`), resolves a `0.28–7.63 PVU` tropopause fold (`2.0 PVU` contoured) and peak `850 hPa` `F_2D = 5.07 K (100 km)⁻¹ (3 h)⁻¹`, rendering to a valid `110,882 B` PNG.
- **Radar 3-state PPI**: raw `uint8` (`nodata=255`, `undetect=0`, `0.0 dBZ=64`) maps `nodata` -> `(0.0, 0.0, 0.0, 0.0)`, `undetect` -> `(0.851, 0.851, 0.851, 1.0)`, and `0.0 dBZ` -> `(0.506, 0.78, 0.518, 1.0)` (`all_distinct=True`), with `4/3`-Earth `100 km` beam heights `1.711 km` (`0.5°`) and `3.456 km` (`1.5°`), rendering to a valid `59,370 B` PNG.

## Material Limitations

- **Cartopy runtime availability**: `cartopy` was not installed in the local Python `3.14.0` environment (`cartopy MISSING`), so `ccrs` map-axes projection/coastline code blocks in the reference guide are `Documented, Replay pending`, whereas all projection math (`pyproj`), cyclic array handling, `MetPy` `StationPlot`/`SkewT`/`Hodograph`/`cross_section`, pure-NumPy SLERP transects, and Matplotlib radar/cross-section rendering executed and passed locally.
- **Scalar `BoundaryNorm(np.nan)` trap**: calling `cmap(norm(np.nan))` directly on an unmasked Python scalar `NaN` bypasses `set_bad()` in `matplotlib 3.10.8` `BoundaryNorm`; wrap data in `np.ma.masked_invalid(...)` (which `pcolormesh` uses internally) before colormapping.
- **WGS84 vs spherical transect paths**: `metpy.interpolate.cross_section` walks a WGS84 ellipsoid geodesic (`pyproj.Geod`) while pure-NumPy SLERP walks a sphere (`~3.5e-3°` midpoint latitude difference over `1,580 km`), producing minor interpolation differences across steep gradients.
