# Profiler, Disdrometer, and AERI Decoding

Instrument-level math and screening rules for the platforms this skill retrieves: mobile mesonets, StickNets, optical disdrometers, radar wind profilers with RASS, Doppler lidar VAD winds, AERI thermodynamic retrievals, and research UAS profiles.

None of the transformations below are provider-specific conveniences. Each one changes the physical meaning of the number, so record which were applied.

## Mobile mesonet vectors

A mobile mesonet carries an anemometer on a moving vehicle, so the raw observation is air motion **relative to the platform**. The reported heading is not a meteorological direction; it is the vehicle's course.

Given relative wind speed `S_rel` and the direction it blows **from** `θ_rel`, plus vehicle heading `ψ` (degrees clockwise from north, from GPS course over ground) and ground speed `S_veh`:

```
U_rel = -S_rel sin(θ_rel)          V_rel = -S_rel cos(θ_rel)
U_veh =  S_veh sin(ψ)              V_veh =  S_veh cos(ψ)
U_air =  U_rel + U_veh             V_air =  V_rel + V_veh
speed =  hypot(U_air, V_air)       dir_from = (270 - degrees(atan2(V_air, U_air))) mod 360
```

Worked check: `S_rel = 8.0 m s⁻¹` from `250°`, vehicle eastbound at `15 m s⁻¹` on heading `090°` gives `U_rel = +7.52`, `V_rel = +2.74`, `U_air = +22.52`, `V_air = +2.74`, speed `22.7 m s⁻¹`, direction `263°`. The uncorrected reading would have described a light westerly instead of strong low-level westerlies.

Rules that prevent the common errors:

- Use **GPS course over ground**, not a magnetic compass, and apply magnetic declination only if a compass is unavoidable. Course is meaningless below roughly `1 m s⁻¹`; hold the last valid heading through stops rather than dividing by a near-zero speed.
- Subtract the **anemometer mounting offset** (its boom angle relative to the vehicle axis) before applying the heading, and never confuse a heading correction with a meteorological wind direction.
- Align the wind and vehicle terms in the **same timestamp frame**. A `1 s` offset between GPS and the anemometer biases the vector when the vehicle turns.
- For **storm-relative** winds, subtract the storm motion vector: `U' = U_air - U_storm`, `V' = V_air - V_storm`. State the storm motion source and reference time — a hodograph-derived motion is not interchangeable with a warning-polygon motion.
- Thermometers in passive or poorly aspirated housings lag the air temperature. A first-order correction `T_true ≈ T_meas + τ dT/dt` with `τ` of roughly `10`–`40 s` recovers the amplitude of a fast transect, but amplifies noise: apply it only when the transect crosses a gradient faster than `τ`, and report the assumed `τ`.

## StickNets

**StickNet** is a Texas Tech University instrument: a rapidly deployable mast, roughly `10 m` tall, carrying wind at several heights, pressure, temperature, and humidity, designed to be dropped and levelled by a two-person crew so a network can be arrayed across a storm's inflow before it arrives. Deployments appear in VORTEX2 and later Great Plains campaigns, and the records arrive as per-unit time series rather than a gridded product.

The temperature shield is **passive**, so insolation produces a daytime warm bias of the same order as an unscreened PWS. Treat StickNet temperature as a spatial pattern indicator, screen it against a nearby aspirated reference before using it quantitatively, and prefer its wind and pressure records for gust and mesoscale analyses. Two operational traps:

- The mast is levelled by hand, so a unit that is a few degrees off level biases the anemometer and any radiometer; check the recorded tilt where the dataset provides it.
- Time bases come from GPS but individual units drift and offset; verify against a radar or satellite timestamp before compositing a network, and do not assume a shared clock because the deployments were simultaneous.

Texas Tech distributes StickNet records with campaign-specific access; inside the NCAR EOL archive they appear with the parent campaign's dataset PID.


## Optical disdrometers

`Parsivel²` (OTT, laser-optical, 32 diameter × 32 fall-speed classes) and `2DVD` (two orthogonal light sheets, giving shape and fall speed per drop) both report **counts per diameter class per interval**. Moments are your job.

Per class `i` with mean diameter `D_i` (mm), width `ΔD_i` (mm), and raw count `n_i` over interval `Δt` (s) and effective sampling area `A` (m²):

```
N(D_i) = n_i / (A * Δt * ΔD_i)              [m^-3 mm^-1]
```

`Parsivel²` uses an effective area near `54 cm²` that shrinks for large drops because of edge effects, and the manufacturer advises disregarding the first two diameter classes, which collect splash and alignment artifacts. `2DVD` samples roughly a `10 cm × 10 cm` aperture. Neither figure is safe to hard-code: read the bin-edge and sampling-area arrays from the file, and state the area convention used.

### Fall-speed screening

Compare each class's measured fall speed with the terminal speed expected for its diameter. A compact sea-level fit (Foote and du Toit form) is:

```
v_gk(D) = 9.65 - 10.3 * exp(-0.6 * D)          [m s^-1, D in mm]
v(D)    = v_gk(D) * (rho_0 / rho_air)^0.4      [density correction, rho_0 = 1.225 kg m^-3]
```

Accept classes whose measured speed lies within roughly `±40 %` (or `±1.5 m s⁻¹`, whichever is larger) of `v(D)`; reject the rest as splashes, multiple drops in one class, or wind-induced errors. Report the accepted diameter range and the rejected fraction per class. A `Z` dominated by the smallest accepted class, or a rain rate that collapses when the screen is enabled, means the screen is discarding real large drops.

### Moments

With accepted classes only, `D` in mm, `v` in `m s⁻¹`, `N` in `m⁻³ mm⁻¹`:

```
Z    = Σ N(D_i) D_i^6 ΔD_i                     [mm^6 m^-3]      dBZ = 10 log10 Z
R    = 6π×10^-4 Σ N(D_i) D_i^3 v_i ΔD_i        [mm h^-1]
W    = (π/6)×10^-3 Σ N(D_i) D_i^3 ΔD_i         [g m^-3]
D_m  = Σ N D^4 ΔD / Σ N D^3 ΔD                 [mm]  mass-weighted mean diameter
D_0  = diameter where cumulative Σ N D^3 ΔD reaches half its total   [mm]  median volume diameter
N_w  = 4^4 W / (π ρ_w D_m^4),  ρ_w = 1 g cm^-3 → 8.149e4 * W / D_m^4   [m^-3 mm^-1]
```

`N_w` is defined on `D_m`, not on `D_0`. Mixing the two is the most common disdrometer error: for an exponential spectrum `D_m = 4/Λ` while `D_0 = 3.67/Λ`, so `N_w` computed with `D_0` is high by about `(4/3.67)^4 ≈ 1.41`.

Numerical check against a Marshall–Palmer spectrum with `N_0 = 8000 m⁻³ mm⁻¹` at `R = 10 mm h⁻¹`: `Λ ≈ 2.53 mm⁻¹`, `D_m ≈ 1.58 mm`, `D_0 ≈ 1.45 mm`, `W ≈ 0.61 g m⁻³`, `N_w ≈ 8.0×10³ m⁻³ mm⁻¹` (`log10 N_w ≈ 3.9`). If your code returns `N_w ≈ 1.1×10⁴` for this case, it used `D_0`.

```python
import math

def dsd_moments(d, dd, n, v, area=0.0054, dt=60.0):
    """d, dd: bin mean diameters and widths [mm]; n: raw counts;
    v: measured fall speeds [m s^-1]. Returns moments in SI-derived units."""
    n_d = [ni / (area * dt * ddi) if ddi > 0 else 0.0 for ni, ddi in zip(n, dd)]
    z = sum(nd * di**6 * ddi for nd, di, ddi in zip(n_d, d, dd))
    r = 6 * math.pi * 1e-4 * sum(nd * di**3 * vi * ddi
                                 for nd, di, vi, ddi in zip(n_d, d, v, dd))
    w = (math.pi / 6) * 1e-3 * sum(nd * di**3 * ddi for nd, di, ddi in zip(n_d, d, dd))
    m3 = [nd * di**3 * ddi for nd, di, ddi in zip(n_d, d, dd)]
    m4 = [nd * di**4 * ddi for nd, di, ddi in zip(n_d, d, dd)]
    dm = sum(m4) / sum(m3) if sum(m3) > 0 else float("nan")
    nw = 8.149e4 * w / dm**4 if dm and dm > 0 else float("nan")
    return {"Z": z, "dBZ": 10 * math.log10(z) if z > 0 else float("-inf"),
            "R": r, "W": w, "Dm": dm, "Nw": nw}
```

Screen before calling it: the moments are only as good as the accepted class set.

## Radar wind profilers (915 MHz, 449 MHz) and RASS

- `915 MHz` boundary-layer profilers resolve roughly `100 m` to a few kilometres with `60`–`100 m` gates; `449 MHz` profilers reach the mid-troposphere with coarser gates. Profile height coverage is a function of humidity and precipitation, not a fixed specification.
- Winds come from Doppler beam swinging. Acceptance requires a **consensus** count (typically a majority of sequential dwells) plus an SNR threshold; a gate that passes on one beam and fails on the other yields a biased vector or an alternating sign pattern down the column. Alternating gate-to-gate velocities almost always mean a mis-indexed range gate, not real shear.
- The lowest gates are contaminated by ground clutter and the highest by poor SNR; bird and insect targets inflate boundary-layer velocities in fair weather. Record the vertical window you actually trust.
- **RASS** adds an acoustic source and derives **virtual** temperature from the speed of sound: `T_v = c² / (γR_d)` with `γ = 1.4`, `R_d = 287.05 J kg⁻¹ K⁻¹`. Convert to actual temperature with `T = T_v / (1 + 0.608 q)` using a humidity profile, or compare `T_v` with `T_v` from a model or sounding — never `T_v` against `T`. RASS range is shorter than the wind profile and degrades in wind and precipitation.

## Doppler lidar VAD winds

A conical scan at fixed elevation `φ` samples radial velocity as a function of azimuth `θ`:

```
v_r(θ) = w sin φ + u cos φ sin θ + v cos φ cos θ
```

Fit `v_r(θ) = a_0 + a_1 cos θ + b_1 sin θ` and recover `u = b_1 / cos φ`, `v = a_1 / cos φ`, `w = a_0 / sin φ`. Requirements and limits:

- The fit assumes horizontal homogeneity across the scan circle, so it fails at fronts, outflow boundaries, and in the first tens of metres above a heterogeneous surface.
- Keep only high-SNR gates; aerosol backscatter collapses in precipitation and above elevated inversions, which is where the wind profile silently ends.
- A `DBS` or `stare` product is not a VAD product; do not run this fit on vertical stares.
- Clockwise and counter-clockwise scans are not interchangeable for sign conventions; verify the sign of `u` against a known wind direction before trusting the output.

## AERI thermodynamic retrievals

An `AERI` measures downwelling infrared radiance at high spectral resolution; temperature and humidity profiles are **retrievals**, not measurements.

- The operational product family (`aeri`, `aerioe`, and related value-added products) applies optimal estimation with an assumed background covariance. Record the retrieval product name and version, because the prior changes the answer, especially in the lowest levels and in strong inversions.
- Preserve and report the **degrees of freedom for signal**, `DFS = trace(A)` where `A` is the averaging kernel. A `DFS` near `1`–`3` means the retrieval is barely more than the prior; a value of `8` means real vertical structure was recovered.
- The averaging kernel defines the true vertical resolution, which is coarser than the retrieval grid. Do not quote the grid spacing as resolution.
- Report the per-level uncertainty and the `DFS` with the profile, and compare `AERI` against a coincident radiosonde or profiler inside the retrieval's valid height range rather than at the surface alone.
- Cloud liquid water, precipitation on the window, and aerosol layers all violate the clear-sky assumption. Flag those intervals.
- A mobile `CLAMPS`-style trailer combines `AERI` with a Doppler lidar, microwave radiometer, and surface station; the same rules apply and the co-located surface observation becomes a useful sanity check.

## Research UAS profiles

- Wind is derived from the difference between ground velocity (GNSS) and air motion (airspeed plus heading), corrected for pitch, roll, and platform yaw offset. A magnetometer heading in a strong gradient is a common error source; prefer GNSS-derived course, as with a mobile mesonet.
- Thermodynamic sensors respond with a time constant and are radiatively biased in sun; apply the lag and radiation corrections the operator documents, and state the ascent rate so the effective vertical resolution is interpretable.
- Altitude must be referenced explicitly: GNSS ellipsoid height, pressure altitude, or above-ground-level from the launch site. A profile quoted in pressure altitude cannot be compared with an `AGL` sounding without a conversion.
- Recoveries and multi-ascent flights produce non-monotonic time series; split into individual profiles before averaging, and keep the launch site and time with each.

## Units and constants

| Quantity | Unit used here | Note |
| --- | --- | --- |
| Diameter | mm | Moment formulas assume mm; converting to m changes every constant |
| Drop concentration | m⁻³ mm⁻¹ | Per millimetre of diameter, not per bin |
| Reflectivity | mm⁶ m⁻³ → dBZ | `10 log10` of the linear value |
| Rain rate | mm h⁻¹ | Instantaneous rate, not accumulation |
| Liquid water content | g m⁻³ | `W` in the `N_w` formula |
| Wind | m s⁻¹, meteorological direction | Direction is where the wind blows from |
| Virtual temperature | K | RASS reports `T_v` |
| Air density reference | `ρ_0 = 1.225 kg m⁻³` | Sea-level standard for the fall-speed correction |

## Verification checklist

- Recompute one interval by hand from the raw counts and compare to the code path within `1 %`.
- Check `R` against the instrument's own accumulator and `Z` against a nearby radar gate at the same range, stating the tolerance.
- Confirm that a stationary mobile mesonet returns its measured wind unchanged, and that a `180°` heading offset flips the derived direction.
- Confirm a profiler's accepted gates form a contiguous layer; isolated accepted gates between rejected ones indicate the consensus test, not the atmosphere.
- Confirm an `AERI` profile and its `DFS` come from the same retrieval and version, and that the reported height range matches the retrieval grid.
- Record which moments were computed with `D_m` and which with `D_0`.
