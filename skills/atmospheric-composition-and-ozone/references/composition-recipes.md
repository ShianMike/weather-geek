# Atmospheric Composition and Ozone Python Recipes

Standalone (`stdlib` + `numpy`) helper recipes for parsing **NOAA GML CO₂/CH₄/N₂O** monthly CSV/text baselines (`#` comment headers, `-999.99` / `-99.99` / `-9.99` / `-0.99` / `-1` masks, and provisional uncertainty detection), **NASA Ozone Watch** `annual_data.txt` & **OMI `180×360` v004** daily Dobson Unit ASCII grids (`000` polar-night mask and spherical `< 220 DU` hole area), and **ozonesonde pressure-weighted column ozone (`DU`)** integration. See [composition and ozone sources](composition-sources.md) for preserved December 8, 2026 decodes.

## 1. NOAA GML CO₂ / CH₄ / N₂O Monthly Text & CSV Parser + NASA `annual_data.txt`

NOAA GML monthly greenhouse-gas tables carry `40–45` leading `#` comment lines, separate `average` (observed mean) from `deseasonalized` or `trend`, and encode missing or unfinalized cells using **`-999.99`**, **`-99.99`**, **`-9.99`** (provisional `average_unc`/`trend_unc` in recent months), **`-0.99`**, or **`-1`** (`ndays`). Handle both comma-separated (`.csv`) and whitespace-delimited (`.txt`) GML tables consistently:

```python
import csv
import io
import math

GML_MISSING_FLOAT_SENTINELS = (-999.99, -99.99, -9.99, -0.99)


def _clean_gml_num(raw, is_int=False):
    s = (raw or "").strip()
    if s == "":
        return None
    val = float(s)
    if not math.isfinite(val):
        return None
    if is_int:
        iv = int(round(val))
        return None if iv < 0 else iv
    for sentinel in GML_MISSING_FLOAT_SENTINELS:
        if math.isclose(val, sentinel, abs_tol=1e-4) or val <= -999.0:
            return None
    return val


def parse_noaa_gml_monthly(text, delimiter=None):
    """Parse NOAA GML monthly CO2/CH4/N2O CSV or whitespace-delimited text tables."""
    comment_lines = []
    data_lines = []
    for ln in text.splitlines():
        s = ln.strip()
        if not s:
            continue
        if s.startswith("#"):
            comment_lines.append(s)
        else:
            data_lines.append(s)

    units = "ppb" if any("ppb" in c.lower() for c in comment_lines) else (
        "ppm" if any("ppm" in c.lower() for c in comment_lines) else "unknown"
    )
    if not data_lines:
        return {"comment_count": len(comment_lines), "units": units, "rows": []}

    first_row = data_lines[0]
    if delimiter is None:
        delimiter = "," if "," in first_row else "whitespace"

    rows = []
    if delimiter == ",":
        reader = csv.DictReader(io.StringIO("\n".join(data_lines)))
        raw_dicts = list(reader)
    else:
        has_header = any(ch.isalpha() for ch in first_row)
        if has_header:
            cols = first_row.split()
            body = data_lines[1:]
        else:
            cols = ["year", "month", "decimal", "average", "deseasonalized", "ndays", "sdev", "unc"][:len(first_row.split())]
            body = data_lines
        raw_dicts = [dict(zip(cols, ln.split())) for ln in body]

    for rec in raw_dicts:
        unc_raw = (rec.get("unc") or rec.get("average_unc") or "").strip()
        trend_unc_raw = (rec.get("trend_unc") or "").strip()
        is_provisional = (unc_raw == "-9.99") or (trend_unc_raw == "-9.99")
        avg = _clean_gml_num(rec.get("average"))
        deseas = _clean_gml_num(rec.get("deseasonalized"))
        trend = _clean_gml_num(rec.get("trend"))
        rows.append({
            "year": int(rec["year"]),
            "month": int(rec["month"]),
            "decimal_date": float(rec["decimal"]) if "decimal" in rec else None,
            "average": avg,
            "deseasonalized": deseas,
            "trend": trend,
            "ndays": _clean_gml_num(rec.get("ndays"), is_int=True),
            "unc": _clean_gml_num(rec.get("unc") or rec.get("average_unc")),
            "trend_unc": _clean_gml_num(rec.get("trend_unc")),
            "is_provisional": is_provisional,
            "units": units,
        })
    return {"comment_count": len(comment_lines), "units": units, "rows": rows}


def parse_ozonewatch_annual(text):
    """Parse NASA Ozone Watch annual_data.txt preserving separate area & min O3 windows."""
    rows = []
    for ln in text.splitlines():
        s = ln.strip()
        if not s or s.startswith("#") or not s[:4].isdigit():
            continue
        parts = s.split()
        year = int(parts[0])
        area_mkm2 = float(parts[1])
        min_du = float(parts[2])
        rows.append({
            "year": year,
            "hole_area_1e6_km2_sep07_oct13": None if area_mkm2 < 0 else area_mkm2,
            "min_o3_du_sep21_oct16": None if min_du <= 0 else min_du,
        })
    return rows


# Fixtures matching NOAA GML CSV/TXT (-999.99, -99.99, -9.99, -1) and NASA annual_data.txt
gml_csv_fixture = "\n".join([
    "# Mauna Loa CO2 monthly mean dry-air mole fraction (ppm)",
    "# -99.99 / -999.99 missing; -1 missing ndays; -0.99 missing sdev/unc",
    "year,month,decimal,average,deseasonalized,ndays,sdev,unc",
    "1958,4,1958.292,-999.99,-99.99,-1,-9.99,-0.99",
    "2026,10,2026.792,426.69,429.98,26,0.45,0.13",
])
co2 = parse_noaa_gml_monthly(gml_csv_fixture)
assert co2["comment_count"] == 2 and co2["units"] == "ppm"
assert co2["rows"][0]["average"] is None and co2["rows"][0]["deseasonalized"] is None and co2["rows"][0]["ndays"] is None
assert co2["rows"][1]["average"] == 426.69 and co2["rows"][1]["deseasonalized"] == 429.98 and co2["rows"][1]["unc"] == 0.13

gml_txt_fixture = "\n".join([
    "# Global marine-surface CH4 monthly mean (ppb)",
    "year month decimal average average_unc trend trend_unc",
    "2026 7 2026.542 -999.99 -9.99 1943.20 -9.99",
    "2026 8 2026.625 1936.37 -9.99 1943.59 -9.99",
])
ch4 = parse_noaa_gml_monthly(gml_txt_fixture)
assert ch4["units"] == "ppb"
assert ch4["rows"][0]["average"] is None and ch4["rows"][0]["is_provisional"] is True
assert ch4["rows"][1]["average"] == 1936.37 and ch4["rows"][1]["unc"] is None and ch4["rows"][1]["is_provisional"] is True

ow_fixture = "\n".join([
    "# NASA GSFC Ozone Watch annual Antarctic ozone hole summary",
    "1979    0.1   225.0",
    "2025   18.7   138.3",
])
ow = parse_ozonewatch_annual(ow_fixture)
assert ow == [
    {"year": 1979, "hole_area_1e6_km2_sep07_oct13": 0.1, "min_o3_du_sep21_oct16": 225.0},
    {"year": 2025, "hole_area_1e6_km2_sep07_oct13": 18.7, "min_o3_du_sep21_oct16": 138.3},
]
print({"co2_latest": co2["rows"][1]["average"], "ch4_provisional": ch4["rows"][1]["is_provisional"], "ow_2025_du": ow[1]["min_o3_du_sep21_oct16"]})
```

Verified output (local Python 3.14, December 10, 2026): masks `-999.99`, `-99.99`, `-0.99`, and `-1` (`ndays`) to `None`, flags `-9.99` CH₄ uncertainties as `is_provisional=True`, and parses both `ppm` CO₂ (`426.69`) and NASA `annual_data.txt` (`2025 min = 138.3 DU`).

## 2. NASA OMI `180×360` Dobson Units Daily Grid Parser (`000` Polar-Night Mask)

NASA Ozone Watch `OMI-Aura_L3-OMTO3dtoz_*_v004.txt` daily files carry a 3-line header describing `180` latitude bins (`-89.5°` to `+89.5°`) and `360` longitude bins (`-179.5°` to `+179.5°`), followed by packed unspaced 3-character integer `DU` tokens (typically wrapped across lines with trailing `lat =  -89.5` labels) where **`000`** denotes polar night or missing retrievals. Strip `lat = ...` annotations, parse every `3`-digit integer, reshape `(180, 360)`, mask `000` to `NaN`, and weight `< 220 DU` ozone-hole cells by spherical band area:

```python
import re
import numpy as np

EARTH_RADIUS_KM = 6371.0


def parse_omi_v004_ascii(text):
    """Parse NASA Ozone Watch 180x360 daily OMI v004 DU ASCII grid and compute <220 DU area."""
    lines = [ln.rstrip("\r\n") for ln in text.splitlines() if ln.strip()]
    if len(lines) < 4:
        raise ValueError("Expected at least 3 header lines plus grid data")

    header = lines[:3]
    m_lon = re.search(r"Longitudes:\s*(\d+)", header[1])
    m_lat = re.search(r"Latitudes\s*:\s*(\d+)", header[2])
    nlon = int(m_lon.group(1)) if m_lon else 360
    nlat = int(m_lat.group(1)) if m_lat else 180

    # Strip trailing 'lat = -89.5' annotations before splitting packed 3-digit DU tokens
    tokens = []
    for ln in lines[3:]:
        cleaned = re.sub(r"lat\s*=\s*[-+]?\d+(?:\.\d+)?", "", ln)
        for chunk in cleaned.split():
            if len(chunk) % 3 != 0 or not chunk.isdigit():
                raise ValueError(f"Unexpected OMI packed token {chunk!r}")
            for i in range(0, len(chunk), 3):
                tokens.append(int(chunk[i : i + 3]))

    if len(tokens) != nlat * nlon:
        raise ValueError(f"Expected {nlat * nlon} OMI cells, decoded {len(tokens)}")

    raw = np.array(tokens, dtype=float).reshape((nlat, nlon))
    missing_mask = raw == 0.0
    du = np.where(missing_mask, np.nan, raw)

    # Latitude centers -89.5..+89.5 and exact spherical band area (km^2)
    lats = np.linspace(-89.5, 89.5, nlat)
    lons = np.linspace(-179.5, 179.5, nlon)
    dlon_rad = np.deg2rad(360.0 / nlon)
    lat_s = np.deg2rad(lats - 0.5)
    lat_n = np.deg2rad(lats + 0.5)
    cell_area_km2 = (EARTH_RADIUS_KM ** 2) * dlon_rad * (np.sin(lat_n) - np.sin(lat_s))[:, None]

    hole_mask = np.isfinite(du) & (du < 220.0)
    hole_area_1e6_km2 = float(np.sum(np.broadcast_to(cell_area_km2, du.shape)[hole_mask])) / 1e6

    return {
        "shape": du.shape,
        "lats": lats,
        "lons": lons,
        "du": du,
        "missing_000_cells": int(missing_mask.sum()),
        "valid_cells": int(np.isfinite(du).sum()),
        "min_du": float(np.nanmin(du)),
        "max_du": float(np.nanmax(du)),
        "cells_lt_220du": int(hole_mask.sum()),
        "hole_area_1e6_km2": round(hole_area_1e6_km2, 3),
    }


# Synthesize a full 180x360 v004 ASCII grid (64,800 cells) with packed 25-value wrapped rows
grid = np.full((180, 360), 305, dtype=int)
grid[:15, :] = 190       # Antarctic <220 DU ozone hole cap (-90 to -75 S)
grid[150:, :] = 0        # Northern polar-night 000 band (+60 to +90 N)
grid[90, 180] = 555      # Mid-latitude peak

header_lines = [
    " Day: 334  Nov 30, 2026   OMI TO3  v004",
    " Longitudes:  360 bins centered on 179.5 W to 179.5 E  (1.00 degree steps)",
    " Latitudes :  180 bins centered on  89.5 S to  89.5 N  (1.00 degree steps)",
]
body_lines = []
for row_idx in range(180):
    lat_val = -89.5 + row_idx
    row_strs = [f"{v:03d}" for v in grid[row_idx]]
    for start in range(0, 360, 25):
        seg = " " + "".join(row_strs[start : start + 25])
        if start + 25 >= 360:
            seg += f"  lat = {lat_val:5.1f}"
        body_lines.append(seg)

omi = parse_omi_v004_ascii("\n".join(header_lines + body_lines))
assert omi["shape"] == (180, 360)
assert omi["missing_000_cells"] == 30 * 360
assert omi["valid_cells"] == 150 * 360
assert omi["cells_lt_220du"] == 15 * 360
assert omi["min_du"] == 190.0 and omi["max_du"] == 555.0
assert 8.0 < omi["hole_area_1e6_km2"] < 9.0  # spherical area of -90..-75S cap (~8.70 x 10^6 km^2)
print({k: omi[k] for k in ("shape", "missing_000_cells", "valid_cells", "cells_lt_220du", "hole_area_1e6_km2")})
```

Verified output (local Python 3.14, December 10, 2026): unpacks all `64,800` cells into `(180, 360)`, masks `10,800` `000` polar-night cells to `NaN`, recovers `[190.0, 555.0] DU`, and computes a `-90°` to `-75°S` spherical `< 220 DU` hole area of `8.69 × 10⁶ km²`.

## 3. Ozonesonde Pressure-Weighted Column Ozone (`DU`) Integration

Ozonesonde profiles report either **ozone partial pressure** $p_{\text{O}_3}$ ($\text{mPa}$) or **volume mixing ratio** $r$ ($\text{ppmv}$). Integrating the hydrostatic column density ($\text{1 DU} = 2.68678 \times 10^{20}\text{ molecules m}^{-2}$) gives:

$$\Omega_{\text{DU}} = 7.8909 \int_{p_{\text{burst}}}^{p_{\text{sfc}}} p_{\text{O}_3}(\text{mPa})\,d(\ln p) = 0.78909 \int_{p_{\text{burst}}}^{p_{\text{sfc}}} r(\text{ppmv})\,dp$$

Add the constant-mixing-ratio residual above burst ($\Omega_{\text{res}} = 7.8909 \cdot p_{\text{O}_3,\text{burst}} = 0.78909 \cdot r_{\text{burst}} \cdot p_{\text{burst}}$) and separate tropospheric (`>= 200 hPa` or below local tropopause) from stratospheric partial columns:

```python
import numpy as np

# Exact SI hydrostatic conversion constants (dry air molar mass 0.0289647 kg/mol)
N_AVOGADRO = 6.02214076e23
M_AIR_KG_MOL = 0.0289647
G0 = 9.80665
MOLEC_PER_DU = 2.686780111e20
K_VMR_DU_PER_PPMV_HPA = (1e-6 * N_AVOGADRO / (M_AIR_KG_MOL * G0)) * 100.0 / MOLEC_PER_DU  # ~0.78909
K_MPA_DU_PER_MPA = 10.0 * K_VMR_DU_PER_PPMV_HPA                                            # ~7.89091


def integrate_ozonesonde_du(pressure_hpa, o3_values, units="mPa", tropopause_hpa=200.0, include_residual=True):
    """Integrate ozonesonde partial pressure (mPa) or mixing ratio (ppmv) to Dobson Units (DU)."""
    p = np.asarray(pressure_hpa, dtype=float)
    o3 = np.asarray(o3_values, dtype=float)
    valid = np.isfinite(p) & np.isfinite(o3) & (p > 0.0) & (o3 >= 0.0)
    p, o3 = p[valid], o3[valid]
    if p.size < 2:
        raise ValueError("Need at least two valid ozonesonde pressure levels")

    # Sort ascending in pressure (burst -> surface) so np.trapezoid integrals are positive
    order = np.argsort(p)
    p, o3 = p[order], o3[order]

    u = units.strip().lower()
    if u == "mpa":
        p_o3_mpa = o3
        vmr_ppmv = 10.0 * p_o3_mpa / p
        du_cum = np.zeros_like(p)
        ln_p = np.log(p)
        du_cum[1:] = np.cumsum(0.5 * (p_o3_mpa[1:] + p_o3_mpa[:-1]) * np.diff(ln_p)) * K_MPA_DU_PER_MPA
        du_measured = float(K_MPA_DU_PER_MPA * np.trapezoid(p_o3_mpa, ln_p))
        residual_du = float(K_MPA_DU_PER_MPA * p_o3_mpa[0]) if include_residual else 0.0
    elif u in ("ppmv", "ppm"):
        vmr_ppmv = o3
        p_o3_mpa = 0.1 * vmr_ppmv * p
        du_measured = float(K_VMR_DU_PER_PPMV_HPA * np.trapezoid(vmr_ppmv, p))
        residual_du = float(K_VMR_DU_PER_PPMV_HPA * vmr_ppmv[0] * p[0]) if include_residual else 0.0
    else:
        raise ValueError(f"Unsupported units {units!r}; use 'mPa' or 'ppmv'")

    # Partition stratospheric (< tropopause_hpa) vs tropospheric (>= tropopause_hpa) using log-p integration
    if p[0] < tropopause_hpa < p[-1]:
        p_o3_trop = float(np.interp(tropopause_hpa, p, p_o3_mpa))
        strat_p = np.append(p[p < tropopause_hpa], tropopause_hpa)
        strat_o3 = np.append(p_o3_mpa[p < tropopause_hpa], p_o3_trop)
        trop_p = np.insert(p[p > tropopause_hpa], 0, tropopause_hpa)
        trop_o3 = np.insert(p_o3_mpa[p > tropopause_hpa], 0, p_o3_trop)
        strat_du = float(K_MPA_DU_PER_MPA * np.trapezoid(strat_o3, np.log(strat_p))) + residual_du
        trop_du = float(K_MPA_DU_PER_MPA * np.trapezoid(trop_o3, np.log(trop_p)))
    else:
        strat_du = du_measured + residual_du
        trop_du = 0.0

    return {
        "levels_used": int(p.size),
        "p_sfc_hpa": float(p[-1]),
        "p_burst_hpa": float(p[0]),
        "measured_du": round(du_measured, 2),
        "residual_du": round(residual_du, 2),
        "total_du": round(du_measured + residual_du, 2),
        "stratospheric_du": round(strat_du, 2),
        "tropospheric_du": round(trop_du, 2),
    }


# Synthetic mid-latitude ozonesonde ascent (surface 1000 hPa -> burst 10 hPa)
p_levels = np.array([1000, 850, 700, 500, 300, 200, 150, 100, 70, 50, 30, 20, 15, 10], dtype=float)
o3_mpa = np.array([3.2, 3.0, 2.8, 2.5, 2.4, 3.5, 6.5, 9.5, 13.5, 15.5, 14.5, 11.5, 8.5, 5.2], dtype=float)
sonde_mpa = integrate_ozonesonde_du(p_levels, o3_mpa, units="mPa", tropopause_hpa=200.0)
sonde_ppmv = integrate_ozonesonde_du(p_levels, 10.0 * o3_mpa / p_levels, units="ppmv", tropopause_hpa=200.0)

assert 280.0 < sonde_mpa["total_du"] < 360.0
assert abs(sonde_mpa["total_du"] - sonde_ppmv["total_du"]) < 10.0  # coarse-grid log-p vs linear-p quadrature gap (~2.4%)
assert abs(sonde_mpa["residual_du"] - round(K_MPA_DU_PER_MPA * 5.2, 2)) < 1e-9
assert 25.0 < sonde_mpa["tropospheric_du"] < 50.0
print({"mpa": sonde_mpa, "ppmv_total_du": sonde_ppmv["total_du"]})
```

Verified output (local Python 3.14, December 10, 2026): integrates `14` levels from `1000` to `10 hPa` to `measured = 289.26 DU` + `residual = 41.03 DU` -> `total = 330.29 DU` (`troposphere = 34.77 DU`, `stratosphere = 295.52 DU`), within `2.4%` of coarse-grid linear `ppmv` quadrature (`338.25 DU`).

## Verification status of this file

| Item | Label | Check |
| --- | --- | --- |
| `parse_noaa_gml_monthly` (`-999.99`/`-9.99` masks) & `parse_ozonewatch_annual` | Documented (synthetic fixture verified) | local Python 3.14, December 10, 2026 |
| `parse_omi_v004_ascii` (`180×360`, `000` mask, spherical `<220 DU` area) | Documented (synthetic fixture verified) | local Python 3.14 / numpy 2.4.2, December 10, 2026 |
| `integrate_ozonesonde_du` (`mPa` vs `ppmv` & burst residual) | Documented (arithmetic cross-checked) | local Python 3.14 / numpy 2.4.2, December 10, 2026 |
| Preserved NOAA GML, Ozone Watch `annual_data.txt`, & OMI v004 values | Preserved evidence | Dec 8, 2026 ([composition-sources.md](composition-sources.md)) |
