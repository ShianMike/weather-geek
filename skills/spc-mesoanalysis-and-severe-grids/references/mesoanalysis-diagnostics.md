# Mesoanalysis diagnostics

Parameter definitions, thresholds, and pure Python/NumPy implementations for the SPC hourly objective mesosanalysis severe-weather diagnostics. Definitions below are transcribed from the live SPC per-parameter help pages (`/exper/mesoanalysis/help/help_<parm>.html`) and the classic parameter explanation (`help/begin.html`), all retrieved and read on 2026-12-10; route status and evidence are in [SFCOA sources and parameters](sfcoa-sources-and-parameters.md). Local checks were run on Python 3.14.0 with NumPy 2.4.2 (see the end of this reference); hosted re-verification is pending.

## Parcel and layer conventions

- Parcels: `sb` = surface-based; `ml` = mean properties of the lowest 100 mb (MLCAPE/MLCIN, used by STP-effective); `mu` = most unstable parcel in the lowest 300 mb (MUCAPE, used by SCP). CAPE and LI on the SPC page use the virtual temperature correction.
- Effective inflow layer (Thompson et al. 2003): the first layer in the sounding where all contiguous lifted parcels have CAPE `>= 100 J kg-1` and CIN `>= -250 J kg-1`. The layer base is found by working up from the surface until a parcel first meets both constraints; the top is the last contiguous level meeting them. When the effective inflow base is above the ground (no surface parcel qualifies), the effective-layer indices (STP-effective, VTP) are set to `0`, and the point endpoints report them with the `-9999` sentinel where no inflow layer exists at all.
- Effective SRH (`effh`, ESRH): SRH computed from the effective inflow base to the effective inflow top using Bunkers right-mover supercell motion. Of the displayed SRH products, SPC notes effective SRH discriminates best across surface-based and elevated regimes.
- Effective bulk wind difference (`eshr`, EBWD, the SPC "EBS"): vector wind difference from the effective inflow base upward to 50% of the equilibrium-level height for the most unstable parcel in the lowest 300 mb. Supercells become more probable as EBWD increases through 25-40 kt and greater.
- 0-500 m SRH (`srh5`): SRH in the lowest 500 m AGL, found by Coffer et al. (2019, Weather and Forecasting, October) to discriminate significant tornadoes from nontornadic supercells better than effective SRH. The SPC help states this calculation "is limited to within the effective inflow layer, as long as the inflow base is at the ground"; operationally the integration is 0-500 m truncated at the effective top when the top is lower, and undefined when the inflow base is above the ground (a hosted check against NSHARP output is pending).
- Critical angle (`crit`): the angle between the storm-relative wind at the surface and the 0-500 m AGL shear vector, displayed only where the effective inflow base is at the ground (surface parcel CAPE `>= 100 J kg-1` and CIN greater than `-250 J kg-1`). Values near 90 degrees imply streamwise vorticity near the ground; 45-135 degrees marks near-surface vorticity more streamwise than crosswise. Large SRH colocated with a critical angle near 90 degrees is most favorable for tornadic supercells.
- Storm motion for SRH: SPC computes helicity products with the Bunkers et al. (2000) right-mover internal-dynamics method (mean 0-6 km wind plus a 7.5 m/s deviation 90 degrees clockwise from the 0-6 km shear vector, taken between the 0-500 m and 5.5-6 km mean winds).

## Composite parameter definitions (SPC-operational forms)

All formulas below are quoted from the endpoint-checked help pages. Terms are normalized to threshold values; "capped" and "set to" rules are exact.

### STP - Significant Tornado Parameter

Effective layer (`stpc`):

```
STP = (mlCAPE / 1500 J kg-1) * ((2000 - mlLCL) / 1000 m) * (ESRH / 150 m2 s-2)
      * (EBWD / 20 m s-1) * ((200 + mlCIN) / 150 J kg-1)
```

- mlLCL term = 1.0 when mlLCL < 1000 m AGL, 0.0 when mlLCL > 2000 m, otherwise `(2000 - mlLCL)/1000`.
- EBWD term = 0.0 when EBWD < 12.5 m/s, `EBWD/20` in between, capped at 1.5 when EBWD > 30 m/s.
- mlCIN term = 1.0 when mlCIN > -50 J/kg, 0.0 when mlCIN < -200 J/kg, otherwise `(200 + mlCIN)/150`.
- The entire index is 0.0 when the effective inflow base is above the ground.

Fixed layer (`stor`), current five-term form (mimics Thompson et al. 2012 with surface parcels):

```
STP = (sbCAPE / 1500) * ((2000 - sbLCL) / 1000) * (SRH1 / 150) * (6BWD / 20)
      * ((200 + sbCIN) / 150)
```

with the same cap pattern (sbLCL 1.0 below 1000 m / 0.0 above 2000 m; 6BWD 0 below 12.5 m/s, `6BWD/20`, capped at 1.5 above 30 m/s; sbCIN 1.0 above -50, 0.0 below -200). Note: the classic `help/begin.html` page documents an older four-term fixed-layer STP without the sbCIN term; the per-parameter help page is the current operational form. A majority of significant (F2+) tornadoes are associated with STP > 1 within an hour of occurrence, while most nontornadic supercells occur with STP < 1 in RAP proximity soundings.

### SCP - Supercell Composite Parameter (`scp`)

Current form including the muCIN term of Gropp and Davenport (2018):

```
SCP = (muCAPE / 1000 J kg-1) * (ESRH / 50 m2 s-2) * (EBWD / 20 m s-1) * (-40 J kg-1 / muCIN)
```

- EBWD term: `EBWD/20` in the range 10-20 m/s; 0 below 10 m/s; 1 above 20 m/s.
- muCIN term: 1.0 when muCIN > -40 J/kg, otherwise `-40/muCIN`.
- Only positive values are displayed (right-moving, cyclonic supercell environments); the left-mover analogue is `lscp`. Larger SCP denotes greater overlap of the supercell ingredients.

### SHIP - Significant Hail Parameter (`sigh`)

```
SHIP = [MUCAPE (J/kg) * MU-parcel mixing ratio (g/kg) * 700-500 mb lapse rate (C/km)
        * (-500 mb temperature, C) * 0-6 km shear (m/s)] / 42,000,000
```

- 0-6 km shear confined to 7-27 m/s; mixing ratio confined to 11-13.6 g/kg; 500 mb temperature set to -5.5 C for any warmer value.
- After the initial value, multiply by `MUCAPE/1300` when MUCAPE < 1300 J/kg; by `lr75/5.8` when the 700-500 mb lapse rate < 5.8 C/km; by `fzl/2400` when the freezing level < 2400 m AGL.
- SHIP > 1.00 marks a favorable environment for significant (>= 2 inch) hail; values > 4 are very high; in practice maximum contoured values of 1.5-2.0 or higher are typically present when significant hail is reported. SHIP is not a forecast hail size, and RAP MUCAPE bullseyes (e.g. from bad surface observations) propagate into SHIP.

### VTP - Violent Tornado Parameter (`vtp`)

```
VTP = (mlCAPE / 1500) * ((2000 - mlLCL) / 1000) * (ESRH / 150) * (EBWD / 20)
      * ((200 + mlCIN) / 150) * (0-3 km MLCAPE / 50 J kg-1) * (0-3 km lapse rate / 6.5 C km-1)
```

The 0-3 km lapse-rate term is set to 2.0 when 0-3 km MLCAPE > 100 J/kg; the remaining caps match STP-effective, and the index is 0.0 when the effective inflow base is above the ground. The 0-3 km CAPE and lapse-rate terms were added to the effective-layer STP because they discriminate violent tornado environments from weak/significant ones.

### SHERBE and MOSHE - high-shear low-CAPE composites

```
SHERBE = (LR 0-3 / 5.2) * (LR 75 / 5.6) * (EBWD / 27)
```

Lapse rates in C/km (0-3 km AGL and 700-500 mb layers), EBWD in m/s. Using the EBWD (which requires an effective inflow layer) reduces false alarms relative to the original SHERB with fixed-layer 0-3 km shear; steep 0-3 km lapse rates overlapping the 700-500 mb layer can still inflate the threat estimate.

```
MOSHE = ((LR 0-3 - 4) / 4)^2 * ((0-1.5 km bulk shear - 8) / 10) * ((EBWD - 8) / 10)
         * ((MAXTEVV + 10) / 9)
```

`MAXTEVV` is the maximum product of theta-e decrease with height and upward motion at the top of each 2-km-deep layer from the surface to 6 km, incremented every 0.5 km (units K Pa km-1 s-1). MOSHE indirectly includes buoyancy through the EBWD term and improves on the original SHERB (Sherburn et al. 2014) mainly by reducing false-alarm area, but it is very sensitive to the magnitude of vertical velocity and may not translate between modeling systems (RAP versus convection-allowing models).

### MLCAPE / MLCIN, LR75, and DCAPE

- MLCAPE/MLCIN (`mlcp`): mean potential energy available to parcels in the lowest 100 mb lifted to the LFC, no entrainment, virtual temperature correction. MLCIN is the negative area that must be overcome for storm initiation. SPC's CAPE bands: weak < 1000, moderate 1000-2500, strong 2500-4000, extreme > 4000 J/kg.
- LR75 (`laps`, `tdlr`): 700-500 mb lapse rate in C/km. Below 5.5-6.0 C/km is "stable" (moist adiabatic), near 9.8 C/km "absolutely unstable" (dry adiabatic), in between conditionally unstable. Steeper mid-level lapse rates favor deep convection, larger CAPE, and stronger updrafts (and feed SHIP and SHERBE).
- DCAPE (`dcape`): downdraft CAPE, estimating the potential strength of rain-cooled downdrafts (Gilmore and Wicker 1998); larger values mean stronger downdrafts. DCIN is the downdraft inhibition analogue (hatched at 25 and 100 J/kg). DCAPE is computed with a descending-parcel iteration in NSHARP; no simplified implementation is shipped here (compute it with a sounding toolkit and record the tool).

### Threshold heuristics (from the endpoint-checked help pages)

| Parameter | Heuristic |
| --- | --- |
| STP (either form) | > 1 associated with most significant (F2+) tornadoes; < 1 with most nontornadic supercells |
| SCP | Larger = greater ingredient overlap; no single published threshold (positive values only are shown) |
| SHIP | > 1 favorable for significant hail; > 4 very high; max contours 1.5-2.0+ typical when significant hail is reported |
| SHERBE / MOSHE | Low-CAPE significant-severe environments (southeast U.S. cool season); sensitive to lapse-rate overlap and omega magnitude |
| ESRH / SRH | 0-3 km SRH > 250 m2 s-2 and 0-1 km SRH > 100 m2 s-2 suggest an increased tornado threat; effective SRH is the most broadly applicable |
| EBWD | Supercells increasingly probable from 25-40 kt and greater |
| Critical angle | 45-135 degrees streamwise-dominant; near 90 with large SRH most favorable for tornadic supercells |
| 0-500 m SRH | Better significant-tornado discriminator than effective SRH (Coffer et al. 2019) |

## Pure Python/NumPy implementations

The functions below implement the formulas and caps above exactly; they take scalar or array inputs (NumPy conventions, `m s-1`, `J kg-1`, `m`, `C`, `C km-1`). Heights are AGL and ascending. `storm_relative_helicity` keeps native levels inside the requested layer without interpolation, so bounds should coincide with profile levels in tests.

```python
import numpy as np


def bunkers_storm_motion(u, v, z):
    """Bunkers et al. (2000) right/left supercell motions (m s-1).

    u, v are wind components (m s-1) at heights z (m AGL, ascending).
    Returns ((rm_u, rm_v), (lm_u, lm_v)).
    """
    u = np.asarray(u, dtype=float)
    v = np.asarray(v, dtype=float)
    z = np.asarray(z, dtype=float)

    def band_mean(zb, zt):
        m = (z >= zb) & (z <= zt)
        return u[m].mean(), v[m].mean()

    u6, v6 = band_mean(0.0, 6000.0)          # 0-6 km mean wind
    u05, v05 = band_mean(0.0, 500.0)         # 0-500 m mean wind
    u55, v55 = band_mean(5500.0, 6000.0)     # 5.5-6 km mean wind
    sh_u, sh_v = u55 - u05, v55 - v05        # 0-6 km shear vector
    spd = np.hypot(sh_u, sh_v)
    if spd == 0.0:
        return (u6, v6), (u6, v6)
    dev_u = 7.5 * sh_v / spd                 # 7.5 m/s, 90 degrees clockwise
    dev_v = -7.5 * sh_u / spd                # from the shear vector
    return (u6 + dev_u, v6 + dev_v), (u6 - dev_u, v6 - dev_v)


def storm_relative_helicity(u, v, z, storm, z_bottom=0.0, z_top=1000.0):
    """SRH (m2 s-2) over [z_bottom, z_top] AGL for storm motion (u, v).

    Discrete form: sum over layers of
    (u[k+1]-cu)*(v[k]-cv) - (u[k]-cu)*(v[k+1]-cv).
    Levels inside the layer are used as-is (no interpolation); keep the
    surface level when z_bottom == 0.
    """
    u = np.asarray(u, dtype=float)
    v = np.asarray(v, dtype=float)
    z = np.asarray(z, dtype=float)
    m = (z >= z_bottom) & (z <= z_top)
    uu, vv = u[m], v[m]
    if uu.size < 2:
        return 0.0
    sru, srv = uu - storm[0], vv - storm[1]
    return float(np.sum(sru[1:] * srv[:-1] - sru[:-1] * srv[1:]))


def effective_inflow_layer(z, parcel_cape, parcel_cin,
                           cape_min=100.0, cin_min=-250.0):
    """Effective inflow layer (m AGL) from per-level lifted-parcel
    CAPE (J kg-1) and CIN (J kg-1). Bottom = first level from the
    surface meeting both constraints; top = last contiguous qualifying
    level. Returns (z_bottom, z_top) or None."""
    z = np.asarray(z, dtype=float)
    cape = np.asarray(parcel_cape, dtype=float)
    cin = np.asarray(parcel_cin, dtype=float)
    ok = (cape >= cape_min) & (cin >= cin_min)
    base = None
    for i in range(ok.size):
        if ok[i]:
            base = i
            break
    if base is None:
        return None
    top = base
    for j in range(base, ok.size):
        if ok[j]:
            top = j
        else:
            break
    return float(z[base]), float(z[top])


def _lcl_term(lcl):
    lcl = np.asarray(lcl, dtype=float)
    return np.where(lcl < 1000.0, 1.0,
                    np.where(lcl > 2000.0, 0.0, (2000.0 - lcl) / 1000.0))


def _ebwd_term(bwd):
    bwd = np.asarray(bwd, dtype=float)
    return np.where(bwd < 12.5, 0.0, np.minimum(bwd / 20.0, 1.5))


def _cin_term(cin):
    cin = np.asarray(cin, dtype=float)
    return np.where(cin > -50.0, 1.0,
                    np.where(cin < -200.0, 0.0, (200.0 + cin) / 150.0))


def stp_effective(mlcape, mllcl, esrh, ebwd, mlcin, inflow_base_agl=0.0):
    """Significant Tornado Parameter, effective layer (`stpc`)."""
    stp = (np.asarray(mlcape, dtype=float) / 1500.0) * _lcl_term(mllcl) \
        * (np.asarray(esrh, dtype=float) / 150.0) * _ebwd_term(ebwd) \
        * _cin_term(mlcin)
    return np.where(np.asarray(inflow_base_agl, dtype=float) > 0.0, 0.0, stp)


def stp_fixed(sbcape, sblcl, srh1, bwd6, sbcin):
    """Significant Tornado Parameter, fixed layer (`stor`), current
    five-term form with the sbCIN term."""
    return (np.asarray(sbcape, dtype=float) / 1500.0) * _lcl_term(sblcl) \
        * (np.asarray(srh1, dtype=float) / 150.0) * _ebwd_term(bwd6) \
        * _cin_term(sbcin)


def supercell_composite(mucape, esrh, ebwd, mucin):
    """Supercell Composite Parameter (`scp`) with the Gropp and
    Davenport (2018) muCIN term."""
    ebwd = np.asarray(ebwd, dtype=float)
    ebwd_term = np.where(ebwd < 10.0, 0.0,
                        np.where(ebwd > 20.0, 1.0, ebwd / 20.0))
    mucin = np.asarray(mucin, dtype=float)
    cin_term = np.ones_like(mucin)              # muCIN term: 1 when muCIN > -40
    np.divide(-40.0, mucin, out=cin_term, where=(mucin <= -40.0))
    return (np.asarray(mucape, dtype=float) / 1000.0) \
        * (np.asarray(esrh, dtype=float) / 50.0) * ebwd_term * cin_term


def significant_hail_parameter(mucape, mu_mixr, lr75, t500, shear6, fzl):
    """Significant Hail Parameter (`sigh`) with confinements and
    low-value modifiers."""
    mucape = np.asarray(mucape, dtype=float)
    lr75 = np.asarray(lr75, dtype=float)
    fzl = np.asarray(fzl, dtype=float)
    shear = np.clip(np.asarray(shear6, dtype=float), 7.0, 27.0)
    mixr = np.clip(np.asarray(mu_mixr, dtype=float), 11.0, 13.6)
    t5 = np.minimum(np.asarray(t500, dtype=float), -5.5)
    val = (mucape * mixr * lr75 * (-t5) * shear) / 42.0e6
    val = np.where(mucape < 1300.0, val * mucape / 1300.0, val)
    val = np.where(lr75 < 5.8, val * lr75 / 5.8, val)
    val = np.where(fzl < 2400.0, val * fzl / 2400.0, val)
    return val


def violent_tornado_parameter(mlcape, mllcl, esrh, ebwd, mlcin, cape03,
                              lr03, inflow_base_agl=0.0):
    """Violent Tornado Parameter (`vtp`)."""
    base = stp_effective(mlcape, mllcl, esrh, ebwd, mlcin, inflow_base_agl)
    lr_term = np.where(np.asarray(cape03, dtype=float) > 100.0, 2.0,
                       np.asarray(lr03, dtype=float) / 6.5)
    return base * (np.asarray(cape03, dtype=float) / 50.0) * lr_term


def sherbe(lr03, lr75, ebwd):
    """SHERBE (`sherbe`): lapse rates in C/km, EBWD in m/s."""
    return (np.asarray(lr03, dtype=float) / 5.2) \
        * (np.asarray(lr75, dtype=float) / 5.6) \
        * (np.asarray(ebwd, dtype=float) / 27.0)


def maxtevv(theta_e, w, z, dz=500.0, layer=2000.0, ztop=6000.0):
    """MAXTEVV (K Pa km-1 s-1) for MOSHE: maximum product of the
    theta-e decrease with height and the upward motion at the top of
    each 2-km-deep layer from the surface to 6 km, incremented every
    dz meters. theta_e in K, w in Pa s-1 (negative = ascent), z in m."""
    z = np.asarray(z, dtype=float)
    te = np.asarray(theta_e, dtype=float)
    w = np.asarray(w, dtype=float)
    best = None
    zb = 0.0
    while zb + layer <= min(ztop, z.max()) + 1e-9:
        zt = zb + layer
        decrease_per_km = (np.interp(zb, z, te) - np.interp(zt, z, te)) \
            / (layer / 1000.0)
        upward = -np.interp(zt, z, w)       # Pa s-1, positive = ascent
        prod = decrease_per_km * upward
        best = prod if best is None else max(best, prod)
        zb += dz
    return 0.0 if best is None else float(best)


def moshe(lr03, shear015, ebwd, maxtevv_value):
    """Modified SHERBE (`moshe`); shear015 = 0-1.5 km bulk shear (m/s)."""
    return (((np.asarray(lr03, dtype=float) - 4.0) / 4.0) ** 2) \
        * ((np.asarray(shear015, dtype=float) - 8.0) / 10.0) \
        * ((np.asarray(ebwd, dtype=float) - 8.0) / 10.0) \
        * ((np.asarray(maxtevv_value, dtype=float) + 10.0) / 9.0)


def critical_angle(u_sfc, v_sfc, u_500m, v_500m, storm_u, storm_v):
    """Critical angle (`crit`) in degrees (0-180): storm-relative
    surface wind versus the 0-500 m shear vector."""
    sru, srv = u_sfc - storm_u, v_sfc - storm_v
    shu, shv = u_500m - u_sfc, v_500m - v_sfc
    dot = sru * shu + srv * shv
    cross = sru * shv - srv * shu
    return float(np.degrees(np.arctan2(abs(cross), dot)))


def lapse_rate(t_bottom, t_top, z_bottom, z_top):
    """Layer lapse rate (C/km); for LR75 use 700 and 500 hPa values."""
    return (np.asarray(t_bottom, dtype=float)
            - np.asarray(t_top, dtype=float)) \
        / ((np.asarray(z_top, dtype=float)
            - np.asarray(z_bottom, dtype=float)) / 1000.0)
```

## Local fixed-sample checks

Run locally on 2026-12-10 with Python 3.14.0 and NumPy 2.4.2 (not hosted; re-verify in the hosted runbook). The checks use synthetic profiles with hand-computed expectations:

1. Bunkers motion on a straight westerly hodograph (`z = 0...6000 m` every 1000 m, `u = 0, 10, ..., 60 m/s`, `v = 0`): mean 0-6 km wind `(30, 0)`, shear vector `(60, 0)`, so the right mover is `(30, -7.5)` and the left mover `(30, 7.5)`; the deviation is 7.5 m/s to the right (south) of the mean wind for a right-moving storm.
2. SRH on a two-level veering hodograph (`u = 0, 5; v = 5, 5` at `z = 0, 1000 m`, storm `(0, 0)`): `0-1 km SRH = 25 m2 s-2`, equal to twice the signed area of the triangle swept by the storm-relative wind, positive for veering (clockwise) turning. On the straight hodograph of check 1 with the right mover, `0-3 km SRH = 225 m2 s-2`; with the mean wind `(30, 0)` as the motion it is exactly `0` (straight hodograph, storm on the shear line).
3. Effective inflow layer with `parcel_cape = [50, 150, 200, 120, 40]` and `parcel_cin = [-300, -100, -50, -200, -50]` at `z = [0, 200, 500, 800, 1000]`: qualifying levels are indices 1-3, so the layer is `(200, 800)`. A profile with no qualifying level returns `None` (STP-effective must then be reported as missing/zero, matching the `-9999` point sentinel).
4. STP-effective `= 4.0` for `mlCAPE 3000, mlLCL 1200, ESRH 300, EBWD 25 m/s, mlCIN -25` (LCL term 0.8, EBWD term 1.25, CIN term 1.0), and `0.0` when the inflow base is above the ground. Cap probes: mlLCL 900 -> term 1.0; mlLCL 2100 -> 0.0; EBWD 40 -> 1.5; EBWD 10 -> 0.0; mlCIN -300 -> 0.0.
5. STP-fixed `= 0.8333` for `sbCAPE 1500, sbLCL 800, SRH1 150, 6BWD 25, sbCIN -100` (CIN term `(200-100)/150`).
6. SCP `= 1.5` for `muCAPE 2000, ESRH 100, EBWD 15, muCIN -80` (EBWD term 0.75, CIN term 0.5); the muCIN term is `1.0` when `muCIN > -40` (including zero CIN) and the EBWD term is `0` below `10 m/s` and `1` above `20 m/s`.
7. SHIP `= 1.1803` for `MUCAPE 2000, mixr 14, lr75 7.5, T500 -9, shear 30 m/s, fzl 3000` (mixr confined to 13.6, shear to 27, no modifiers applied), and `= 0.0279` for the low-end profile `MUCAPE 1000, mixr 10, lr75 5.0, T500 -5, shear 5, fzl 2000` (all three modifiers apply).
8. VTP `= 24.0` on the check-4 environment with `0-3 km MLCAPE 150` (lapse-rate term forced to 2.0) and `= 4.3077` with `0-3 km MLCAPE 50, lr03 7.0` (lapse-rate term `7/6.5`).
9. SHERBE `= 1.8601` for `lr03 7.5, lr75 6.5, EBWD 30`.
10. MOSHE `= 2.4667` for `lr03 8.0, 0-1.5 km shear 18, EBWD 20, MAXTEVV 8.5` (first term 1.0, shear term 1.0, EBWD term 1.2, TEVV term `18.5/9`); MAXTEVV `= 20.0` for a profile with theta-e decreasing linearly 340 -> 320 K over 0-6000 m and constant ascent `-6 Pa s-1` (every 2-km layer gives `3.3333 K/km x 6`), and `= 50.0` when only the lowest 2-km layer is dry (theta-e 340 -> 320 K by 2 km then flat) with ascent `-5 Pa s-1` at the tops.
11. Critical angle: 90 degrees for surface wind `(10, 0)`, 500 m wind `(10, 10)`, storm `(5, 0)`; 180 degrees for storm `(10, 5)` (SR surface wind opposite the shear vector); 0 degrees when the SR surface wind parallels the shear vector.
12. LR75 `= 7.6923 C/km` for `T700 12 C` at 3000 m and `T500 -8 C` at 5600 m.

All twelve checks pass locally with the shipped functions (tolerance `1e-9` relative for exact-formula checks, `1e-4` for the rounded SHIP/VTP/MOSHE/SHERBE values). Record any future re-run with its environment and results next to this list.

## Replay pending

1. Run the fixed-sample checks in the hosted runbook and archive the outputs with the project's test report format.
2. Compare one live `getPointValues.php` response during an active severe-weather day against the shipped implementations driven by a `getPointSkewT.php` profile for the same point and hour (STP-fixed, SCP, and Bunkers motion are directly comparable).
3. Verify the operational 0-500 m SRH layer truncation reading (integration to min(500 m, effective top) with surface inflow base) against NSHARP/SHARPpy output or SPC guidance.
4. Confirm the MAXTEVV sign convention (theta-e decrease positive in K/km times upward motion in Pa/s) against the NSHARP implementation, since the help page specifies units but not the sign convention.
5. Resolve the older four-term fixed-layer STP in `help/begin.html` versus the current five-term form in `help_stor.html` against the operational NSHARP source, and record which vintage applies to archived sector images by date.
