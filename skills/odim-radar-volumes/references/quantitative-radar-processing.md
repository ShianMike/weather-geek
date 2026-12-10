# Quantitative radar processing, geometry, and missing-scan checks

Worked examples **Decoded** (`2026-12-09`) using real NOAA NEXRAD Level II (`KTLX20240507_021123_V06`) and Poland IMGW ODIM 2.3 CMAX composites (`danepubliczne.imgw.pl`). Preserve native units, valid zero dBZ (`0.0 dBZ` vs below-threshold `undetect` / missing `nodata`), Nyquist intervals, and coverage gaps across every step.

## 1. Radial velocity dealiasing (`KTLX20240507_021123_V06`, sweep 1 — `Decoded`)

- **Source & scan**: `https://unidata-nexrad-level2.s3.amazonaws.com/2024/05/07/KTLX/KTLX20240507_021123_V06`, decoded with MetPy `Level2File`, sweep `1`: mean elevation **`0.49°`**, Nyquist velocity **`v_nyq = 28.00 m/s`**, `VEL` array shape `(720, 1192)`.
- **Fold criterion**: Adjacent valid gates along a ray whose difference exceeds `1.2 * v_nyq` (`33.6 m/s`) indicate aliasing by `±2 * v_nyq` (`±56.00 m/s`).
- **Verified fold (`Decoded`, Dec 9, 2026)**: Ray `0`, gate `84` = **`-21.0 m/s`**, gate `85` raw folded = **`+17.5 m/s`** (unphysical `+38.5 m/s` jump). Subtracting `2 * 28.00 m/s` unwraps gate `85` to **`-38.5 m/s`**.
- **Edge cases**: Range-folded (`RF`) gates stay masked (`NaN`) and must not propagate continuity across gaps; check sweep elevation and Nyquist velocity per sweep because VCPs often change PRF between low-level split cuts and upper tilts.

## 2. Velocity Azimuth Display (VAD) single-ring harmonic wind retrieval (`Decoded`)

- **Method**: Fit a first-harmonic Fourier curve $V_r(\theta) = a_0 + a_1 \sin\theta + a_2 \cos\theta$ across valid azimuths $\theta$ at fixed slant range $r$, recovering horizontal wind components $u = a_1 / \cos\alpha$, $v = a_2 / \cos\alpha$ (for small elevation $\alpha$).
- **Verified check (`Decoded`, `KTLX20240507_021123_V06`, sweep 1, gate `112`)**:
  - Slant range **`30.12 km`** (`n = 716` valid azimuths out of `720`).
  - Recovered components: `u = +0.65 m/s`, `v = +17.60 m/s` -> speed **`17.61 m/s`**, direction **`182.1°`** (southerly low-level jet inflow).
  - Height reference: calculate center beam height above radar using the `4/3`-Earth effective radius equation $h_{\mathrm{MSL}} = h_{\mathrm{ant}} + \sqrt{r^2 + (4/3 R_e)^2 + 2 r (4/3 R_e) \sin\alpha} - 4/3 R_e$ before comparing to radiosonde or NWP pressure levels.

## 3. Polar-to-Cartesian grid mapping preserving valid `0.0 dBZ` (`Decoded`)

- **Verified check (`Decoded`, `KTLX20240507_021123_V06`, sweep 0 `REF` -> `101 × 101` grid at `2 km` spacing)**:
  - Compute each Cartesian cell center's range $r = \sqrt{x^2 + y^2}$ and azimuth $\theta = \mathrm{atan2}(x, y) \bmod 360^\circ$, then map $(r, \theta)$ to native polar gate/ray indices using `first_gate` and `gate_width`.
  - Keep `np.nan` strictly distinct from measured **`0.0 dBZ`**:
    - Valid grid cells: **`8,506`**
    - Outside/masked (`NaN`) cells: **`1,695`**
    - Preserved exact **`0.0 dBZ`** cells: **`97`** (would be erased if zeros were treated as missing or `undetect`!)
    - Maximum reflectivity on grid: **`62.5 dBZ`**
- **Rule**: Never linearly interpolate across `NaN`/`nodata` boundaries or average dBZ without converting to linear reflectivity $Z = 10^{\mathrm{dBZ}/10}$ if spatial smoothing is applied; use categorical/nearest mapping for hydrometeor classes (`HHC`, `QCFLAGS`).

## 4. Radar nowcasting & missing-scan / partial-coverage ablation (`IMGW CMAX` — `Decoded`)

- **Worked optical-advection check (`Decoded`, `2026-12-09`, Poland IMGW `HVD_COMPO_CMAX_250.comp.cmax`)**:
  - Three 15-minute steps at `~1 km` LAEA (`900 × 900`): `2026120913550000dBZ.cmax.h5` ($t_{-15\mathrm{m}}$) -> `2026120914100000dBZ.cmax.h5` ($t_0$) -> `2026120914250000dBZ.cmax.h5` ($t_{+15\mathrm{m}}$).
  - Estimated cross-correlation echo motion vector from ($t_{-15\mathrm{m}} \to t_0$): shift **`(dy = +4, dx = +5)` pixels** (`~5 km / 15 min`, northeastward advection).
  - Advecting $t_0$ by `(+4, +5)` to $t_{+15\mathrm{m}}$ across `154,338` wet evaluation cells yields **`MAE = 4.94 dBZ`** (compare [pysteps](https://pysteps.github.io/) Lagrangian extrapolation for operational probabilistic ensembles).
- **Missing-radar / partial-coverage check**: Simulating a single radar outage or western/central sector dropout in the mosaic removed **`47,696` wet cells** (`~30.9%` of wet domain) from advected coverage and converts those cells into unadvected `nodata` voids downstream. Always mask `nodata` separately from `undetect` (`0` rain) so downstream masks do not turn radar outages into false dry forecasts.

See also [ODIM and quantitative radar processing Python recipes](odim-recipes.md).
