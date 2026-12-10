# ERA5 Decoding, Physics Conventions, and Display Guide

Every rule below was verified against **ARCO-ERA5 (`zarr-v3`)** and **NSF NCAR `ds633.0` (`NetCDF4`)** on **2026-12-09**.

---

## 1. Coordinates, File Layouts, and CDS v2 Quirks

### Native `0.25°` Grid Layout
- **`latitude` (`721`)**: Runs **descending North -> South** (`90.0, 89.75, ..., -90.0`, step `-0.25°`). Always slice regions high-to-low: `ds.sel(latitude=slice(52.0, 22.0))`. Using `slice(22.0, 52.0)` silently returns length `0`.
- **`longitude` (`1440`)**: Runs **`0.0` to `359.75°E`** (step `+0.25°`). Convert negative Western-Hemisphere longitudes via `lon % 360.0` (e.g., Norman, OK `-97.44°E` -> `262.56°E`, nearest node `262.50°E`). When crossing `0°E` (Western Europe / Atlantic), either roll coordinates via `ds.assign_coords(longitude=((ds.longitude + 180) % 360 - 180)).sortby("longitude")` or concatenate `[340..360)` with `[0..20]`.
- **`level` (`37` hPa)**: Standard isobaric levels `[1, 2, 3, 5, 7, 10, 20, 30, 50, 70, 100, 125, 150, 175, 200, 225, 250, 300, 350, 400, 450, 500, 550, 600, 650, 700, 750, 775, 800, 825, 850, 875, 900, 925, 950, 975, 1000]`.

### CDS API v2 NetCDF Coordinate Renames (`valid_time` & `expver`)
In CDS API v2 (`cdsapi >= 0.7`, new CADS backend):
1. Time coordinate is often named **`valid_time`** rather than `time`. Normalize cleanly:
   ```python
   if "valid_time" in ds.coords and "time" not in ds.dims:
       ds = ds.rename({"valid_time": "time"})
   ```
2. Requests spanning both **ERA5 final** (`> 2–3 months` old, `expver="0001"`) and **ERA5T preliminary** (`~5 days` to `2–3 months` old, `expver="0005"`) produce an `expver` dimension containing `NaN` in one slice where the other is valid (or two `number`/`expver` coords). Coalesce cleanly before computing:
   ```python
   if "expver" in ds.dims:
       ds = ds.sel(expver="0001").combine_first(ds.sel(expver="0005"))
   ```
3. In `ARCO-ERA5`, the `time` axis spans `1900-01-01` to `2050-12-31`, with `NaN` outside `[1940-01-01, latest_ERA5T]`. Always check `.dropna("time", how="all")` or test boundary slices before aggregating.

---

## 2. Physical Units, Sign Conventions, and Gravity

### Geopotential (`z`) vs Geopotential Height (`Z`)
- ERA5 stores **geopotential (`z` / `Z`, `units="m**2 s**-2"`)**, both on `37` pressure levels (`geopotential`) and in `e5.oper.invariant/197901/e5.oper.invariant.128_129_z...nc` (surface orography).
- Divide by **WMO/ECMWF standard gravity `g0 = 9.80665 m s⁻²`** to obtain geopotential meters (`gpm` / `m`):
  ```python
  G0 = 9.80665
  z500_m = ds["geopotential"].sel(level=500) / G0
  z500_dam = z500_m / 10.0
  orog_m = ds_inv["Z"].isel(time=0) / G0
  ```
- Example verified at Norman OK (`35.25°N, 262.50°E`) on `2024-05-07T00:00Z`: `500 hPa z = 56192.12 m² s⁻² -> 5730.00 m (573.0 dam)`; surface `Z = 3587.3579 m² s⁻² -> 365.81 m`.

### Downward-Positive Fluxes & Rate Conversion
- All ECMWF accumulated radiative and turbulent heat fluxes use **downward positive** sign convention:
  - `ssrd` (`surface_solar_radiation_downwards`): `>= 0` (`J m⁻²` over `1 h` in ERA5).
  - `sshf` (`surface_sensible_heat_flux`): positive = downward from air into surface (`+90,745.1 J m⁻² = +25.21 W m⁻²` at Norman OK `2024-05-07 00Z` near sunset/cooling skin); negative = upward surface heating into PBL (`-1.40e6 J m⁻²` daytime desert peak).
- Convert `1-hour` ERA5 accumulated energy (`J m⁻²`) or precip (`m`) to mean rate:
  - Flux (`W m⁻²`) = `J_per_m2 / 3600.0`
  - Rain rate (`mm h⁻¹`) = `tp_meters * 1000.0`

---

## 3. Accumulation Resets: ERA5 vs ERA5-Land (Critical!)

| Dataset / Route | Accumulation Basis | Forecast Init / Steps | How to Get Hourly Amount (`mm` or `W m⁻²`) | Verified Evidence (`2024-05-07T00Z`) |
| --- | --- | --- | --- | --- |
| **ERA5 hourly** (`ARCO-ERA5`, `CDS`, `NSF NCAR fc.sfc.accumu`) | **Non-cumulative 1-h step** | Twice-daily `06Z`/`18Z` short runs, `forecast_hour = 1..12` | Use directly (`tp * 1000`, `flux / 3600`). Sum hours for N-h totals (`sum()`). **Do NOT subtract** adjacent hours (`-36.86 mm` error if mistakenly differenced!). Note NCAR stores `tp = 128_143_cp + 128_142_lsp`. | Wet cell `(40.50, 262.75)`: `23Z=2.2081 mm`, `00Z=10.2294 mm` (peak), `01Z=7.5358 mm`; `ARCO tp` matches `NCAR cp+lsp` `fh=6` within `1.96e-6 m`. |
| **ERA5-Land hourly** (`CDS` `reanalysis-era5-land`) | **Cumulative from `00 UTC`** | Daily `00 UTC` forecast accumulation (`steps 01..24`) | `01:00 UTC` = `step 01` directly; `02:00..00:00 UTC` (next day `00Z` = `step 24`) = **`val[t] - val[t - 1h]`**. Clamp tiny negative float artifacts `< 0` to `0.0`. | Documented CDS specification (`ERA5-Land` resets at `00 UTC` daily). |

---

## 4. Spherical Area Weighting (`cos(lat)`)

Because ERA5's equiangular `0.25°` grid places `1440` points on every latitude ring from the Equator (`dA ~ 27.8 km × 27.8 km`) to `90°N/S` (`dA -> 0`), equal grid-point averaging massively over-weights polar ice caps:

```python
import numpy as np

weights = xr.DataArray(
    np.cos(np.deg2rad(da.latitude)),
    coords={"latitude": da.latitude},
    dims=["latitude"],
)
area_mean = da.weighted(weights).mean(("latitude", "longitude"))
```

- **Verified (`2024-05-07T00:00Z` global `t2m`)**: `cos(lat)`-weighted = **`288.5082 K` (`15.3582°C`)** vs unweighted = **`279.6049 K` (`6.4549°C`)**, a **`-8.9033 K`** polar bias.

---

## 5. Two-Panel Synoptic Visualization Recipe

A standard diagnostic pairs upper-air dynamics and surface sensible weather over CONUS (`lat=slice(52.0, 22.0)`, `lon=slice(230.0, 295.0)` converted to `lons_e = lon - 360.0`):
1. **Left Panel (Upper Air)**: `500 hPa` geopotential height `Z / 9.80665 / 10.0` (`dam`, black contours every `6 dam`) over `250 hPa` jet speed `hypot(u, v) * 1.9438445` (`kt`, filled `>= 50 kt`) + thinned wind barbs (`[::10, ::10]`).
2. **Right Panel (Surface)**: `2m T - 273.15` (`°C`, `RdYlBu_r`), `MSLP / 100.0` (`hPa`, black contours every `4 hPa`), and `1-h tp * 1000.0 >= 1.0 mm` precipitation overlay.
- Verified render output: `/tmp/era5_synoptic_2panel.png` (`2250 × 930 px`, `763,020 B`, `1.06 s`, `\x89PNG\r\n\x1a\n`).
