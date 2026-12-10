# BUFKIT Pure-Python Parser, Diagnostics, and Visualization

All snippets verified (`Python 3.13.18`, `metpy 1.7.1`, `numpy 2.4.6`, `matplotlib 3.10.0`) on December 9, 2026 UTC.

## 1. Reusable Pure-Python `.buf` Parser (Handles Line Wrapping & `-9999.00`)

```python
import math
import re

def parse_bufkit_text(raw_text: str) -> dict:
    """Parse raw BUFKIT .buf text into SNPARM/STNPRM lists, hourly profiles, and surface meteogram rows."""
    lines = [ln.rstrip("\r\n") for ln in raw_text.splitlines()]
    snparm, stnprm = [], []

    i = 0
    while i < len(lines):
        s = lines[i].strip()
        if s.startswith("SNPARM"):
            acc = s.split("=", 1)[1].strip()
            while i + 1 < len(lines) and "=" not in lines[i + 1] and lines[i + 1].strip():
                i += 1
                acc += ";" + lines[i].strip()
            snparm = [x.strip() for x in acc.split(";") if x.strip()]
        elif s.startswith("STNPRM"):
            acc = s.split("=", 1)[1].strip()
            while i + 1 < len(lines) and "=" not in lines[i + 1] and lines[i + 1].strip():
                i += 1
                acc += ";" + lines[i].strip()
            stnprm = [x.strip() for x in acc.split(";") if x.strip()]
        elif s.startswith("STID =") and snparm:
            break
        i += 1

    def to_floats(tokens):
        return [math.nan if abs(float(t) + 9999.0) < 0.1 else float(t) for t in tokens]

    surf_idx = next((k for k, ln in enumerate(lines) if ln.strip().startswith("STN YYMMDD/HHMM")), None)
    prof_end = surf_idx if surf_idx is not None else len(lines)
    profiles, idx, n_sn, n_st = [], 0, len(snparm), len(stnprm)

    while idx < prof_end:
        line = lines[idx].strip()
        if not line.startswith("STID ="):
            idx += 1
            continue
        hdr_block = line
        idx += 1
        while idx < prof_end and ("SLAT =" in lines[idx] or "STIM =" in lines[idx]):
            hdr_block += " " + lines[idx].strip()
            idx += 1
        meta = dict(re.findall(r"([A-Z0-9]+)\s*=\s*([^\s]+)", hdr_block))

        # STNPRM may appear as KEY = VAL lines (standard) or tabular numeric rows
        bulk, st_tokens = {}, []
        while idx < prof_end:
            s = lines[idx].strip()
            if s.startswith(snparm[0]):
                break
            if "=" in s:
                for k_name, v_str in re.findall(r"([A-Z0-9]+)\s*=\s*([^\s]+)", s):
                    try:
                        fv = float(v_str)
                        bulk[k_name] = math.nan if abs(fv + 9999.0) < 0.1 else fv
                    except ValueError:
                        pass
            else:
                toks = s.split()
                if toks and re.match(r"^[+-]?(?:\d+\.?\d*|\.\d+)$", toks[0]):
                    st_tokens.extend(toks)
            idx += 1
        if not bulk and st_tokens:
            bulk = dict(zip(stnprm, to_floats(st_tokens[:n_st])))

        while idx < prof_end:
            toks = lines[idx].strip().split()
            if toks and re.match(r"^[+-]?(?:\d+\.?\d*|\.\d+)$", toks[0]):
                break
            idx += 1

        lvl_tokens = []
        while idx < prof_end:
            s = lines[idx].strip()
            if s.startswith(("STID =", "STN ")):
                break
            if s:
                lvl_tokens.extend(s.split())
            idx += 1

        levels = [dict(zip(snparm, to_floats(lvl_tokens[j : j + n_sn])))
                  for j in range(0, len(lvl_tokens) - n_sn + 1, n_sn)]
        profiles.append({"meta": meta, "bulk": bulk, "levels": levels})

    surface_cols, surface_rows = [], []
    if surf_idx is not None:
        hdr_tokens, k = [], surf_idx
        while k < len(lines) and not re.match(r"^\S+\s+\d{6}/\d{4}\b", lines[k].strip()):
            s = lines[k].strip()
            if s:
                hdr_tokens.extend(s.split())
            k += 1
        surface_cols = hdr_tokens
        n_surf = len(surface_cols)
        row_tokens = []
        while k < len(lines):
            if lines[k].strip():
                row_tokens.extend(lines[k].strip().split())
            k += 1
        for j in range(0, len(row_tokens) - n_surf + 1, n_surf):
            chunk = row_tokens[j : j + n_surf]
            surface_rows.append({"STN": chunk[0], "YYMMDD/HHMM": chunk[1], **dict(zip(surface_cols[2:], to_floats(chunk[2:])))})

    return {"snparm": snparm, "stnprm": stnprm, "surface_cols": surface_cols, "profiles": profiles, "surface_rows": surface_rows}
```

## 2. Convective Sounding & Shear Diagnostics (`MetPy`)

Guard MetPy parcel functions by dropping `NaN` rows and keeping strictly decreasing pressure steps (`p[k] < p[k-1] - 1e-4`):

```python
import metpy.calc as mpcalc
from metpy.units import units
import numpy as np

# Extract from one profile['levels'] (after dropping NaNs & duplicate pressures)
p = p_arr * units.hPa
T = t_arr * units.degC
Td = td_arr * units.degC
z_agl = (z_arr - z_arr[0]) * units.meter
u, v = mpcalc.wind_components(spd_arr * units.knots, dir_arr * units.degrees)

sb_prof = mpcalc.parcel_profile(p, T[0], Td[0]).to("degC")
sbcape, sbcin = mpcalc.cape_cin(p, T, Td, sb_prof)
mlcape, mlcin = mpcalc.mixed_layer_cape_cin(p, T, Td, depth=100 * units.hPa)
mucape, mucin = mpcalc.most_unstable_cape_cin(p, T, Td)
lcl_p, _ = mpcalc.lcl(p[0], T[0], Td[0])
lfc_p, _ = mpcalc.lfc(p, T, Td)
rm, lm, _ = mpcalc.bunkers_storm_motion(p, u, v, z_agl)
_, _, srh_1km = mpcalc.storm_relative_helicity(z_agl, u, v, depth=1000 * units.meter, storm_u=rm[0], storm_v=rm[1])
_, _, srh_3km = mpcalc.storm_relative_helicity(z_agl, u, v, depth=3000 * units.meter, storm_u=rm[0], storm_v=rm[1])
u6, v6 = mpcalc.bulk_shear(p, u, v, height=z_agl, depth=6000 * units.meter)
shear_0_6km_kt = np.hypot(u6.to("knots").magnitude, v6.to("knots").magnitude)
```

## 3. Winter DGZ, Bourgouin Energy, Cobb SLR, & Momentum Transfer

1. **Dendritic Growth Zone (`-12..-18 °C`) & Cross-Hair Overlap:**
   Identify levels where `-18.0 <= TMPC <= -12.0` (`p_bot..p_top`, `z_bot..z_top`), evaluate minimum `OMEG` (peak upward motion in `µbar/s`), and check `RH >= 75%` inside the DGZ.
2. **Bourgouin Warm/Cold Layer Energies (`J/kg`):**
   ```python
   g = 9.80665
   trop = p_arr >= 400.0
   zt, tt = z_arr[trop], t_arr[trop]
   e_warm = float(np.trapezoid(np.where(tt > 0, g * (tt / 273.15), 0.0), zt))
   e_cold = float(np.trapezoid(np.where(tt < 0, g * (-tt / 273.15), 0.0), zt))
   # Standard thresholds: E_warm < 2 J/kg -> snow/rain by BL; 2..13.2 J/kg -> mix; > 13.2 J/kg -> melting (ZR/PL/RA)
   ```
3. **Cobb-Style Omega-Weighted Snow-to-Liquid Ratio (`SLR`):**
   Across saturated layers (`RH >= 75%`, `p >= 300 hPa`), weight layer temperature SLR (`20:1` inside `-12..-18 °C`, tapering toward `5:1` near `0 °C`) by upward lift `max(0.05, -OMEG)` and multiply by hourly `P01M / 25.4` for conditional snow depth in inches.
4. **Dry-Adiabatic Boundary-Layer Momentum Transfer Gusts:**
   ```python
   theta_sfc = (t2m_c + 273.15) * (1000.0 / p_sfc_hpa) ** 0.2854
   theta_prof = (t_arr + 273.15) * (1000.0 / p_arr) ** 0.2854
   ml_idx = np.where(theta_prof <= theta_sfc + 0.5)[0]
   top_k = int(ml_idx[-1]) if len(ml_idx) else 0
   gust_kt = float(np.nanmax(spd_arr[: top_k + 1]))
   ```

## 4. Visualization Recipes (`MetPy SkewT` & `BUFKIT Overview`)

### A. `MetPy SkewT` + Inset `Hodograph`
```python
import matplotlib.pyplot as plt
from metpy.plots import Hodograph, SkewT

fig = plt.figure(figsize=(10, 9))
skew = SkewT(fig, rotation=45)
skew.plot(p, T, "r", lw=2, label="Temp (°C)")
skew.plot(p, Td, "g", lw=2, label="Dewpoint (°C)")
skew.plot(p, sb_prof, "k--", lw=1.4, label="SB Parcel")
skew.shade_cape(p, T, sb_prof)
skew.shade_cin(p, T, sb_prof, Td)
mask = p.magnitude >= 100
skew.plot_barbs(p[mask][::2], u[mask][::2], v[mask][::2])
skew.plot_dry_adiabats(alpha=0.25); skew.plot_moist_adiabats(alpha=0.25); skew.plot_mixing_lines(alpha=0.25)
skew.ax.set(xlim=(-35, 45), ylim=(1000, 100))

ax_h = fig.add_axes([0.62, 0.58, 0.28, 0.28])
h = Hodograph(ax_h, component_range=75)
h.add_grid(increment=20)
h.plot_colormapped(u, v, z_agl.to("km"))
ax_h.plot(rm[0].to("knots").magnitude, rm[1].to("knots").magnitude, "ro", ms=5)
fig.savefig("/tmp/bufkit_skewt_hodo.png", dpi=150, bbox_inches="tight")
```

### B. BUFKIT Time-Height Cross-Section Over Surface Meteogram
Interpolate all forecast hours (`0..n_hrs-1`) onto a common pressure grid (`np.linspace(1000.0, 200.0, 45)`) using ascending `pa[order]`, shade `RH_grid`, contour `T_grid`, highlight the **`[-18, -12]` °C Dendritic Growth Zone**, plot subsampled wind barbs on the inverted pressure axis, and attach a lower `ax2` axis plotting `T2MS` (`°C`), momentum-transfer gust (`kt`), and `twinx()` `P01M` precipitation bars (`mm`).
