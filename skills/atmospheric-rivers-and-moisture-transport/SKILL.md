---
name: atmospheric-rivers-and-moisture-transport
description: Compute Integrated Vapor Transport (IVT = (1/g) ∫ q V dp in kg m⁻¹ s⁻¹) across multi-level GFS pressure slabs (1000–300 hPa), compare column moisture (GFS PWAT vs ECMWF tcwv vs GOES-19 TPWC), and classify atmospheric river intensity using Ralph et al. (2019) CW3E peak IVT thresholds (>=250 to >=1250) plus contiguous duration classes (<24/24–48/>48 h). Includes a standalone NumPy/xarray integration function with absolute dp, GFS .idx and ERA5 Zarr replays. Use when avoiding the 100x hPa-vs-Pa unit bug in IVT integration or distinguishing tropical cyclone / high-PWAT airmasses from mid-latitude atmospheric rivers.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Atmospheric Rivers and Moisture Transport

Compute vertically integrated horizontal water vapor transport (`IVT`), separate column moisture depth (`PWAT` / `tcwv`) from true horizontal flux corridors, and classify atmospheric river intensity consistently.

## Overview

Heavy coastal orographic rainstorms depend on horizontal moisture flux (**`IVT`**, `kg m⁻¹ s⁻¹`), not column precipitable water (`PWAT` / `tcwv`, `mm`) alone: a stagnant tropical air mass can hold `69+ mm` `PWAT` with weak rainfall over terrain, whereas a baroclinic **Atmospheric River (AR)** pairs `25–35 mm` `PWAT` with a `20–30 m s⁻¹` low-level jet (`925–700 hPa`) to sustain `IVT >= 500–750+ kg m⁻¹ s⁻¹`. Because standard deterministic GRIB2 feeds rarely publish pre-computed `IVT`, fetch multi-level `SPFH`, `UGRD`, and `VGRD` across `1000–300 hPa` from [NOAA GFS](https://registry.opendata.aws/noaa-gfs-bdp-pds/) (`0.25°`) and pair with [ECMWF `tcwv`](https://data.ecmwf.int/forecasts/), [CW3E](https://cw3e.ucsd.edu/), [NOAA PSL AR Portal](https://psl.noaa.gov/arportal/), and [WPC QPF](https://www.wpc.ncep.noaa.gov/qpf/qpf2.shtml). Pair precipitation impacts with [river gauges and flood forecasts](../river-gauges-and-flood-forecasts/SKILL.md) and [hydrology/extreme rainfall IDF](../climate-projections-and-cmip6/SKILL.md).

## When to Use

- Compute global or regional `IVT` (`kg m⁻¹ s⁻¹`) from GFS `0.25°` pressure-level GRIB2 byte ranges (`1000, 925, 850, 700, 600, 500, 400, 300 hPa`).
- Compare GFS `PWAT`, ECMWF `tcwv`, and GOES-19 `ABI-L2-TPWC` or NESDIS [Blended TPW (`bTPW`)](https://www.ospo.noaa.gov/Products/bTPW/) over a target ocean-to-coast plume.
- Apply Ralph et al. (2019) peak `IVT` intensity tiers (`>= 250`, `500`, `750`, `1000`, `1250 kg m⁻¹ s⁻¹`) while verifying plume duration (`>= 24–48 h`) and avoiding tropical-cyclone eyewall misclassification.

## Prerequisites

- Python packages: `requests`, `cfgrib`, `eccodes`, `numpy`, and `xarray` for the Zarr and NetCDF replays.
- Review [atmospheric river and IVT sources](references/ar-ivt-sources.md), the [integration and AR-scale recipes](references/ivt-integration-and-ar-scale.md), and the [CW3E Portal](https://cw3e.ucsd.edu/).

## Instructions

1. **Fetch all three multi-level fields per pressure level cleanly (`HTTP 206`).**
   - From `gfs.t<HH>z.pgrb2.0p25.f<FFF>.idx`, pull `:PWAT:entire atmosphere` plus `:SPFH:`, `:UGRD:`, and `:VGRD:` at `[1000, 925, 850, 700, 600, 500, 400, 300] mb` (`24` `.idx` byte-range slices, `~19.3 MB` total at `0.25°`).
2. **Integrate `IVT` in SI Pascals (`Pa`), NOT `hPa`!**
   - Convert pressure levels from `hPa` to **Pascals** (`p_Pa = hPa * 100.0`) before integrating! Integrating directly against `hPa` underestimates `IVT` by **`100×`** (yielding `~6` instead of `~627 kg m⁻¹ s⁻¹`).
   - Sort levels in ascending `p_Pa` (`[30000 .. 100000 Pa]`) so trapezoidal integration gives positive sign (`g0 = 9.80665 m s⁻²`):
     `ivt_u = np.trapezoid(q * u, x=p_Pa, axis=0) / 9.80665`
     `ivt_v = np.trapezoid(q * v, x=p_Pa, axis=0) / 9.80665`
     `ivt = np.hypot(ivt_u, ivt_v)`
   - Drop-in form with an orientation-free `dp`, for files whose levels arrive descending (`np.trapezoid` on NumPy >= 2.0, `np.trapz` before): sum `0.5 * (f[i] + f[i+1]) * np.abs(np.diff(p_Pa))` over levels, then divide by `g0`. The `-1/g0 ∫ f dp` form and this one agree exactly once the levels are ordered; a sign slip reports `-627` for an AR core reading `627 kg m⁻¹ s⁻¹`. [Integration and AR-scale recipes](references/ivt-integration-and-ar-scale.md#2-standalone-numpy-integrator)
3. **Separate baroclinic Atmospheric Rivers from tropical cyclones & stagnant warm pools.**
   - Screen candidate plumes against geometry and dynamics: extreme circular tropical-cyclone eyewalls generate giant localized `IVT` (`2,000–5,000 kg m⁻¹ s⁻¹`), whereas true extra-tropical ARs are elongated filaments (`length > 2000 km`, `width < 1000 km`) exceeding `250 kg m⁻¹ s⁻¹`. Cross-check `ECMWF tcwv` and `NESDIS bTPW` (`mm`) for coherent moisture plumes.
   - To assign a Ralph et al. (2019) **AR1–AR5 scale**, track BOTH maximum `IVT` AND **continuous hours with `IVT >= 250 kg m⁻¹ s⁻¹`** at the target coastal grid point across forecast steps (not a single analysis snapshot). Report the intensity tier and the duration class (`<24 h`, `24–48 h`, `>48 h`) separately: a `900 kg m⁻¹ s⁻¹` excursion lasting 9 h is a sub-24 h exceedance, not a 40 h event. Note that direct `cw3e.ucsd.edu/ARscale/` links returned `404` on December 8, 2026; use [CW3E Home](https://cw3e.ucsd.edu/) or [PSL AR Portal](https://psl.noaa.gov/arportal/). [AR-scale classifier](references/ivt-integration-and-ar-scale.md#5-cw3e-ar-scale-classifier)
4. **Report complete AR/IVT provenance:** List pressure levels integrated (`1000–300 hPa`), run UTC cycle, peak `IVT` (`kg m⁻¹ s⁻¹`), direction `(ivt_u, ivt_v)`, co-located `PWAT`/`tcwv` (`mm`), and duration status (`snapshot` vs. multi-step AR category).

## Integration and replay recipes

[IVT integration and CW3E AR scale](references/ivt-integration-and-ar-scale.md) holds the packaged form of this workflow.

| Need | Recipe |
| --- | --- |
| NumPy integration over any level axis, ascending or descending `p` | `ivt()` with `method="abs-dp"` or `"trapz"`; returns `(ivt, ivt_u, ivt_v)` [here](references/ivt-integration-and-ar-scale.md#2-standalone-numpy-integrator) |
| xarray `Dataset` of `q`/`u`/`v` on a `level` coordinate | `ivt_xarray()` sorts the level ascending, then `.integrate("level") / 9.80665` [here](references/ivt-integration-and-ar-scale.md#3-xarray-variant) |
| Classify a peak `IVT` and a duration | `ar_scale()` plus `classify_series()` [here](references/ivt-integration-and-ar-scale.md#5-cw3e-ar-scale-classifier) |
| GFS `.idx` byte-range replay | `ranges()` and `gridded_field()` over `SPFH`/`UGRD`/`VGRD` [here](references/ivt-integration-and-ar-scale.md#6-gfs-replay-s3noaa-gfs-bdp-pds) |
| ERA5 on pressure levels | keyless ARCO Zarr or `s3://nsf-ncar-era5`; ERA5 `level` is in **`Pa`** [here](references/ivt-integration-and-ar-scale.md#7-era5-replay-cc-by-40) |

The controlled checks in that file (`2026-12-10`, `numpy 2.4.2`, `xarray 2026.2.0`) pin the sign, the
order and the `100×` unit error: a uniform `q = 0.008`, `u = 20 m s⁻¹` column over `1000–300 hPa` reads
`1142.0822 kg m⁻¹ s⁻¹` and `11.4208` when integrated against `hPa`.

## Example

**Request:** Integrate GFS `20261208/00Z f000` `IVT` over `1000–300 hPa`, compare NE Pacific AR cores against ECMWF `tcwv` and tropical `PWAT` maxima, and inspect spatial AR thresholds.

1. **NOAA GFS `20261208/00Z f000` (`24` pressure messages `19,316,393 B` + `PWAT` `1,184,371 B`, SHA-256 `f17fb5aa...`):**
   - Global AR-threshold counts: **`175,221`** cells `>= 250 kg m⁻¹ s⁻¹`, **`26,581`** `>= 500`, **`7,401`** `>= 750`.
   - **NE Pacific AR Core `(41.25°N, 215.0°E)`:** **`IVT = 627.3 kg m⁻¹ s⁻¹`** (`q_925 = 0.00878 kg/kg`, `spd_925 = 19.24 m/s`; `q_850 = 0.00755`, `spd_850 = 22.93 m/s`), paired with `GFS PWAT = 30.47 mm` and `ECMWF tcwv = 22.74 mm` (`0.25°`).
   - **Tropical cyclone vs. equatorial warm-pool contrast:** An intense South Indian Ocean vortex at `(-6.25°S, 82.5°E)` (`850 hPa` `72.23 m/s`, `PWAT = 77.68 mm`) hit `IVT = 4,936.0 kg m⁻¹ s⁻¹` (cyclone core, not a synoptic filament AR), while the equatorial Pacific `PWAT` peak at `(0.0°, 191.75°E)` (`69.41 mm` — over `2×` the NE Pacific core) yielded slightly lower `IVT = 599.0 kg m⁻¹ s⁻¹`.

## Limitations

- Single-time `f000` integration measures instantaneous `IVT` amplitude (`kg m⁻¹ s⁻¹`) only; Ralph et al. (2019) **AR1–AR5** ratings require integrating `IVT >= 250` duration across sequential `3h`/`6h` forecast or reanalysis steps at a fixed coastal point.
- Using only eight standard levels (`1000–300 hPa`) omits sub-`1000 hPa` boundary moisture over deep oceanic troughs (`PS > 1013 hPa`) and minor `300–200 hPa` upper-tropospheric vapor (~`1–3%` difference vs. model-level `IVT`).
- High terrain plateaus (`PS < 850 hPa`) rely on NWP below-ground pressure extrapolations unless masked by surface pressure (`PRES`).
- `IVT` scale is not comparable across reanalyses without checking the level set and the pressure unit: ERA5 publishes `level` in `Pa` (so pass `pressure_units="Pa"`), GFS `.idx` labels levels as `mb`. Applying `× 100` twice, or not at all, moves every AR category.
- A missing level inside the integrated column makes the whole column `NaN` by design (a silent `nansum` biases an AR core low). Fill and record the level, or declare the column unavailable.
