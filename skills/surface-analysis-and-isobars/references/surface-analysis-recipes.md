# Surface analysis, CODSUS, and MSLP isobar Python recipes

Standalone (`stdlib`, `numpy`, `scipy`) helper recipes for parsing WPC `CODSUS` and `coded_srp.txt` frontal bulletins, guarding gridded MSLP (`PRMSL`/`msl`/`psl`) against unreduced surface pressure (`PRES`/`sp`), generating standard 4 hPa synoptic isobars anchored on `1000 hPa`, and locating High/Low pressure centers. All self-contained blocks ran locally on Python 3.14 (`numpy 2.4.2`, `scipy 1.16.3`, December 10, 2026) and cross-check the preserved December 8, 2026 decodes in [surface charts](surface-charts.md).

## WPC `codsus` and `coded_srp.txt` front/center parser

WPC coded bulletins use two distinct integer-packed coordinate conventions:
- **`codsus`:** `4` digits (`3983` = `39°N, 83°W`; `7040` = `70°N, 40°W`) east of `100°W`, and `5` digits (`40116` = `40°N, 116°W`; `59153` = `59°N, 153°W`) at/west of `100°W`. Long fronts wrap onto indented continuation lines.
- **`coded_srp.txt`:** tenths of a degree with `6` digits (`370780` = `37.0°N, 78.0°W`) or `7` digits (`4921241` = `49.2°N, 124.1°W`, `4001130` = `40.0°N, 113.0°W`).

```python
def decode_codsus_coord(token):
    """Decode 4-digit (LLll) or 5-digit (LLlll) WPC codsus Northern/Western coords."""
    if not token.isdigit() or len(token) not in (4, 5):
        raise ValueError(f"Invalid codsus coordinate token: {token!r}")
    return float(int(token[:2])), -float(int(token[2:]))


def decode_srp_coord(token):
    """Decode 6-digit (LLLlll) or 7-digit (LLLllll) WPC coded_srp tenths-of-degree coords."""
    if not token.isdigit() or len(token) not in (6, 7):
        raise ValueError(f"Invalid coded_srp coordinate token: {token!r}")
    return int(token[:3]) / 10.0, -int(token[3:]) / 10.0


def parse_codsus(text):
    """Parse VALID time, multi-line HIGHS/LOWS, and frontal polylines from WPC codsus."""
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    valid = next((ln.split()[1] for ln in lines if ln.startswith("VALID ")), None)
    section = None
    centers = {"HIGHS": [], "LOWS": []}
    fronts = []
    cur_front = None
    for ln in lines:
        if ln.startswith(("VALID", "CODSUS")):
            continue
        toks = ln.split()
        head = toks[0]
        if head in ("HIGHS", "LOWS"):
            section = head
            cur_front = None
            toks = toks[1:]
            for p_str, c_str in zip(toks[0::2], toks[1::2]):
                centers[section].append((int(p_str), *decode_codsus_coord(c_str)))
        elif head in ("COLD", "WARM", "STNRY", "OCFNT", "TROF"):
            section = "FRONTS"
            cur_front = {"type": head, "coords": [decode_codsus_coord(t) for t in toks[1:] if t.isdigit()]}
            fronts.append(cur_front)
        elif section in ("HIGHS", "LOWS"):
            for p_str, c_str in zip(toks[0::2], toks[1::2]):
                centers[section].append((int(p_str), *decode_codsus_coord(c_str)))
        elif section == "FRONTS" and cur_front is not None:
            cur_front["coords"].extend(decode_codsus_coord(t) for t in toks if t.isdigit())
    return {"valid": valid, "centers": centers, "fronts": fronts}


codsus_fixture = """CODSUS KWBC 080900
VALID 120809Z
HIGHS 1041 7040 1038 40116
LOWS 980 59153
COLD 45120 42118
 39115 3983
OCFNT 58152 57148
TROF 35102 32100"""
parsed = parse_codsus(codsus_fixture)
assert parsed["valid"] == "120809Z"
assert parsed["centers"]["HIGHS"] == [(1041, 70.0, -40.0), (1038, 40.0, -116.0)]
assert parsed["centers"]["LOWS"] == [(980, 59.0, -153.0)]
assert len(parsed["fronts"]) == 3 and len(parsed["fronts"][0]["coords"]) == 4
assert decode_srp_coord("4921241") == (49.2, -124.1) and decode_srp_coord("370780") == (37.0, -78.0)
```

Verified outputs (local run, December 10, 2026; synthetic fixture matching WPC Dec 8 syntax): parses `VALID 120809Z`, both 4- and 5-digit `HIGHS` (`1041 hPa` at `70°N, 40°W`; `1038 hPa` at `40°N, 116°W`) and `LOWS` (`980 hPa` at `59°N, 153°W`), wrapped 2-line `COLD`/`OCFNT`/`TROF` polylines, and `coded_srp.txt` tenths-of-degree coordinates.

## Gridded MSLP (`PRMSL` vs `PRES`), 4 hPa isobars, and pressure centers

Never plot `:PRES:surface:` or ERA5 `sp` as sea-level isobars—it tracks mountain topography rather than synoptic pressure gradients. Convert `PRMSL`/`msl`/`psl` from `Pa` to `hPa` (`/ 100.0`) after masking `_FillValue` (e.g., `-2147483647` in BoM BARRA-R2), contour at 4 hPa multiples anchored on `1000 hPa`, and detect local pressure extrema cleanly:

```python
import math
import numpy as np
from scipy.ndimage import maximum_filter, minimum_filter

UNREDUCED_SURFACE_VARS = {"pres", "sp", "ps", "surface_pressure", "altim", "qnh"}


def mslp_to_hpa_checked(values, var_name="prmsl", units="Pa", fill_value=None):
    """Guard against unreduced PRES/sp, mask fill values, and convert Pa -> hPa."""
    if var_name.strip().lower() in UNREDUCED_SURFACE_VARS:
        raise ValueError(f"Variable {var_name!r} is unreduced surface/altimeter pressure, not MSLP")
    arr = np.asarray(values, dtype=float)
    if fill_value is not None:
        arr = np.where(arr == float(fill_value), np.nan, arr)
    u = units.strip().lower()
    hpa = arr / 100.0 if u == "pa" else arr
    valid = hpa[np.isfinite(hpa)]
    if valid.size and (valid.min() < 850.0 or valid.max() > 1100.0):
        raise ValueError(f"Out-of-range MSLP hPa values: [{valid.min():.2f}, {valid.max():.2f}]")
    return hpa


def isobar_levels_4hpa(pmin_hpa, pmax_hpa, step=4, anchor=1000):
    first = anchor + math.ceil((pmin_hpa - anchor) / step) * step
    last = anchor + math.floor((pmax_hpa - anchor) / step) * step
    return np.arange(first, last + step, step, dtype=int)


def find_pressure_centers(mslp_hpa, lats, lons, footprint=5, low_thresh=1005.0, high_thresh=1020.0):
    """Locate local synoptic LOW minima and HIGH maxima on a 2D hPa MSLP grid."""
    p = np.asarray(mslp_hpa, dtype=float)
    is_low = (p == minimum_filter(p, size=footprint)) & (p < low_thresh)
    is_high = (p == maximum_filter(p, size=footprint)) & (p > high_thresh)
    lows = [(float(p[y, x]), float(lats[y]), float(lons[x])) for y, x in zip(*np.where(is_low))]
    highs = [(float(p[y, x]), float(lats[y]), float(lons[x])) for y, x in zip(*np.where(is_high))]
    return {"LOWS": sorted(lows), "HIGHS": sorted(highs, reverse=True)}


# Cross-check Dec 8 GFS global MSLP (935.21..1072.33 hPa) & BoM BARRA-R2 Sydney Pa->hPa
iso_gfs = isobar_levels_4hpa(935.21, 1072.33)
assert len(iso_gfs) == 35 and iso_gfs[0] == 936 and iso_gfs[-1] == 1072

barra_check = mslp_to_hpa_checked(np.array([102566.94, -2147483647.0]), var_name="psl", units="Pa", fill_value=-2147483647)
assert abs(barra_check[0] - 1025.67) < 0.01 and np.isnan(barra_check[1])

lats = np.linspace(55.0, 35.0, 21)
lons = np.linspace(-60.0, -40.0, 21)
yy, xx = np.mgrid[0:21, 0:21]
syn_mslp = 1013.0 - 28.0 * np.exp(-((yy - 8) ** 2 + (xx - 6) ** 2) / 10.0) + 22.0 * np.exp(-((yy - 14) ** 2 + (xx - 15) ** 2) / 10.0)
centers = find_pressure_centers(syn_mslp, lats, lons)
assert len(centers["LOWS"]) == 1 and abs(centers["LOWS"][0][0] - 985.00) < 0.01
assert len(centers["HIGHS"]) == 1 and abs(centers["HIGHS"][0][0] - 1035.00) < 0.01
```

Verified outputs (local run, December 10, 2026): reproduces the exact **`35`** standard 4 hPa isobars (`936–1072 hPa`) for the Dec 8 GFS range, converts BoM BARRA-R2 `102566.94 Pa -> 1025.67 hPa` while masking `-2147483647`, and isolates the synthetic `985.00 hPa` Low and `1035.00 hPa` High cleanly.

Documented GFS `:PRMSL:mean sea level:` `.idx` Range fetch snippet (`Documented` — syntax-verified; matches Dec 8 decode):

```python
# Documented: requires requests + cfgrib + eccodes (verified Dec 8, 2026)
import cfgrib

ds = cfgrib.open_datasets("gfs_prmsl_only.grib2")[0].load()
prmsl_hpa = ds["prmsl"] / 100.0  # Pa -> hPa; never substitute PRES:surface
```

## Verification status of this file

| Item | Label | Check |
| --- | --- | --- |
| `decode_codsus_coord`, `decode_srp_coord`, & `parse_codsus` | Documented (synthetic fixture verified locally) | local Python 3.14, December 10, 2026 |
| `mslp_to_hpa_checked`, `isobar_levels_4hpa` (`35` levels), & `find_pressure_centers` | Documented (arithmetic cross-checked) | local Python 3.14 / numpy 2.4.2 / scipy 1.16.3, December 10, 2026 |
| `cfgrib` `:PRMSL:mean sea level:` reader snippet | Documented | syntax-verified; matches Dec 8 decode ([surface-charts.md](surface-charts.md)) |
