# Dual-pol and hydrometeor Python recipes

Executed and syntax-verified Python workflows for dual-polarization Z-R / ZDR / KDP rainfall rate estimation, Tornado Debris Signature (TDS) screening and fuzzy-logic Hydrometeor Classification (HCA), mixed-sentinel NOAA MRMS masking (`-999.0`/`-99.0` vs `-3.0`/`-1.0`), and CHMI CZRAD ODIM `uint8` `vol_zdr`/`vol_rhohv` + `PhiDP` unfolding.

## 1. Dual-pol rainfall estimators: $R(Z)$, $R(Z, Z_{\mathrm{DR}})$, and $R(K_{\mathrm{DP}})$

Convert logarithmic `DBZ` and `ZDR` (`dB`) to linear units ($Z = 10^{\mathrm{dBZ}/10}$, $Z_{\mathrm{dr}} = 10^{Z_{\mathrm{DR}}/10}$) before evaluating dual-pol estimators. Keep `ZDR` in its physical negative-to-positive range (do not drop `ZDR < 0 dB`), and preserve masked values across every transform.

```python
import numpy as np


def rain_rate_zr(dbz: np.ndarray, a: float = 300.0, b: float = 1.4) -> np.ndarray:
    """Standard Z = a * R**b rainfall rate (mm/h); default WSR-88D convective (300, 1.4)."""
    z_lin = np.power(10.0, np.asarray(dbz, dtype=np.float64) / 10.0)
    return np.power(z_lin / a, 1.0 / b)


def rain_rate_z_zdr(dbz: np.ndarray, zdr_db: np.ndarray) -> np.ndarray:
    """Ryzhkov et al. (2005) R(Z, Zdr) = 0.0142 * Z_lin**0.770 * Zdr_lin**-1.67 (mm/h)."""
    z_lin = np.power(10.0, np.asarray(dbz, dtype=np.float64) / 10.0)
    zdr_lin = np.power(10.0, np.asarray(zdr_db, dtype=np.float64) / 10.0)
    return 0.0142 * np.power(z_lin, 0.770) * np.power(zdr_lin, -1.67)


def rain_rate_kdp(kdp_deg_km: np.ndarray, coeff: float = 44.0, exp: float = 0.822) -> np.ndarray:
    """Specific-differential-phase R(Kdp) = coeff * |Kdp|**exp * sign(Kdp) (mm/h)."""
    kdp = np.asarray(kdp_deg_km, dtype=np.float64)
    return coeff * np.power(np.abs(kdp), exp) * np.sign(kdp)


dbz = np.array([30.0, 45.0, 52.0])
zdr = np.array([0.8, 2.0, 2.8])
kdp = np.array([0.2, 1.5, 3.0])
print("R(Z) convective (300, 1.4):", np.round(rain_rate_zr(dbz, 300.0, 1.4), 2).tolist())
print("R(Z) tropical   (250, 1.2):", np.round(rain_rate_zr(dbz, 250.0, 1.2), 2).tolist())
print("R(Z, ZDR)                  :", np.round(rain_rate_z_zdr(dbz, zdr), 2).tolist())
print("R(KDP)                     :", np.round(rain_rate_kdp(kdp), 2).tolist())
```

## 2. Clutter screening, TDS detection, and fuzzy-logic HCA classification

Filter biological/ground clutter (`RhoHV < 0.80`) before severe diagnostics, screen Tornado Debris Signatures (**`TDS`**: high reflectivity `>= 45 dBZ`, depressed `0.20 <= RhoHV < 0.80`, near-zero/tumbled `ZDR`, and strong cyclonic `AzShear` converting MRMS `×10⁻³ s⁻¹` to `s⁻¹`), and assign categorical HCA codes (`0..5`) using trapezoidal membership scores that should only be resampled via nearest neighbor.

```python
import numpy as np


def _trap(x: np.ndarray, a: float, b: float, c: float, d: float) -> np.ndarray:
    """Trapezoidal membership in [0, 1]."""
    up = np.where(b > a, (x - a) / (b - a), 1.0)
    dn = np.where(d > c, (d - x) / (d - c), 1.0)
    return np.clip(np.minimum(up, dn), 0.0, 1.0)


def screen_clutter_and_tds(
    dbz: np.ndarray,
    zdr_db: np.ndarray,
    rhohv: np.ndarray,
    azshear_e3_s: np.ndarray,
) -> dict[str, np.ndarray]:
    """Identify meteorological gates, clutter/non-met gates, and TDS candidates."""
    valid = np.isfinite(dbz) & np.isfinite(zdr_db) & np.isfinite(rhohv)
    clutter_or_nonmet = valid & (rhohv < 0.80)
    azshear_s_inv = azshear_e3_s * 1e-3  # MRMS MergedAzShear stores 10^-3 s^-1
    tds = (
        valid
        & (dbz >= 45.0)
        & (rhohv >= 0.20)
        & (rhohv < 0.80)
        & (np.abs(zdr_db) < 1.5)
        & (azshear_s_inv >= 0.010)
    )
    return {"valid": valid, "nonmet_low_cc": clutter_or_nonmet, "tds_candidate": tds}


def classify_hydrometeor_fuzzy(dbz: np.ndarray, zdr_db: np.ndarray, rhohv: np.ndarray) -> tuple[np.ndarray, dict[int, str]]:
    """Lightweight trapezoidal fuzzy-logic HCA returning categorical integer codes (nearest-neighbor only)."""
    class_names = {0: "ND", 1: "BI_GC", 2: "DRY_SNOW", 3: "LIGHT_RAIN", 4: "HEAVY_RAIN", 5: "HAIL"}
    valid = np.isfinite(dbz) & np.isfinite(zdr_db) & np.isfinite(rhohv)
    scores = np.zeros((5, *dbz.shape), dtype=np.float64)
    # 1: Biological / Ground Clutter
    scores[0] = 0.7 * _trap(rhohv, 0.20, 0.35, 0.75, 0.85) + 0.3 * _trap(dbz, -10.0, 5.0, 35.0, 45.0)
    # 2: Dry Snow / Ice Crystals
    scores[1] = 0.5 * _trap(dbz, -10.0, 5.0, 28.0, 34.0) + 0.3 * _trap(zdr_db, -0.5, 0.0, 0.8, 1.5) + 0.2 * _trap(rhohv, 0.94, 0.97, 1.05, 1.10)
    # 3: Light/Moderate Rain
    scores[2] = 0.4 * _trap(dbz, 15.0, 22.0, 40.0, 45.0) + 0.3 * _trap(zdr_db, 0.2, 0.6, 1.8, 2.5) + 0.3 * _trap(rhohv, 0.95, 0.98, 1.05, 1.10)
    # 4: Heavy Rain (oblate drops, high Z & ZDR)
    scores[3] = 0.4 * _trap(dbz, 40.0, 46.0, 56.0, 62.0) + 0.3 * _trap(zdr_db, 1.5, 2.2, 4.5, 5.5) + 0.3 * _trap(rhohv, 0.93, 0.96, 1.05, 1.10)
    # 5: Hail / Graupel (high Z, tumbled near-zero/negative ZDR)
    scores[4] = 0.45 * _trap(dbz, 48.0, 54.0, 75.0, 80.0) + 0.35 * _trap(zdr_db, -2.5, -0.5, 0.5, 1.2) + 0.2 * _trap(rhohv, 0.82, 0.90, 0.98, 1.05)

    best_cls = np.where(valid, np.argmax(scores, axis=0) + 1, 0)
    return best_cls, class_names


dbz_g = np.array([22.0, 32.0, 48.0, 58.0, 52.0])
zdr_g = np.array([3.5, 0.9, 2.6, -0.2, 0.1])
cc_g = np.array([0.62, 0.99, 0.98, 0.93, 0.58])
azs_g = np.array([2.0, 1.0, 4.0, 6.0, 25.0])  # x10^-3 s^-1
scr = screen_clutter_and_tds(dbz_g, zdr_g, cc_g, azs_g)
hca_codes, names = classify_hydrometeor_fuzzy(dbz_g, zdr_g, cc_g)
print("Clutter/non-met flags:", scr["nonmet_low_cc"].tolist(), "TDS candidates:", scr["tds_candidate"].tolist())
print("HCA classes:", [names[int(c)] for c in hca_codes])
```

## 3. Mixed-sentinel MRMS dual-pol and severe-weather masker

Implements the exact sentinel rules verified in [dual-pol-sources.md](dual-pol-sources.md):
- `MESH` / `EchoTop_18` / `VIL_Density`: `-3.0` out-of-coverage AND `-1.0` zero/clear interior background.
- `MergedAzShear`: `-3.0` border mask + units in `×10⁻³ s⁻¹`.
- `MergedRhoHV` / `MergedZdr`: **BOTH `-999.0` and `-99.0`** (plus minor `-3.0` border cells), preserving valid negative `ZDR < 0 dB` and noisy `RhoHV > 1.0`.
- `PrecipFlag`: integer categories kept exact (`nearest-neighbor` only).

```python
import numpy as np


def decode_mrms_dualpol_family(arr: np.ndarray, product: str) -> dict:
    """Decode MRMS severe/dual-pol arrays using exact product-family sentinels and units."""
    raw = np.asarray(arr, dtype=np.float64)
    if product in ("MESH", "MESH_Max", "EchoTop_18", "VIL_Density"):
        nocov = raw == -3.0
        clear_bg = raw == -1.0
        valid = np.isfinite(raw) & (~nocov) & (~clear_bg)
        return {"phys": np.where(valid, raw, np.nan), "valid_mask": valid, "no_coverage": nocov, "clear_background": clear_bg}
    if product in ("MergedAzShear_0-2km", "MergedAzShear_3-6km"):
        nocov = raw == -3.0
        valid = np.isfinite(raw) & (~nocov)
        return {"phys_e3_s": np.where(valid, raw, np.nan), "phys_s_inv": np.where(valid, raw * 1e-3, np.nan), "valid_mask": valid}
    if product in ("MergedRhoHV", "MergedZdr"):
        nocov = (raw == -999.0) | (raw == -3.0)
        unfilled_gap = raw == -99.0
        valid = np.isfinite(raw) & (~nocov) & (~unfilled_gap)
        return {"phys": np.where(valid, raw, np.nan), "valid_mask": valid, "no_coverage": nocov, "unfilled_gap": unfilled_gap}
    if product == "PrecipFlag":
        codes = np.rint(raw).astype(np.int32)
        return {"codes": codes, "valid_mask": codes != -3}
    raise ValueError(f"Unknown MRMS dual-pol product: {product!r}")


zdr_m = decode_mrms_dualpol_family(np.array([-999.0, -99.0, -3.0, -5.5, 0.0, 6.1]), "MergedZdr")
cc_m = decode_mrms_dualpol_family(np.array([-999.0, -99.0, 0.65, 0.98, 1.05]), "MergedRhoHV")
az_m = decode_mrms_dualpol_family(np.array([-3.0, -25.0, 57.0]), "MergedAzShear_0-2km")
print("MRMS ZDR valid (keeps -5.5 dB):", zdr_m["phys"][zdr_m["valid_mask"]].tolist())
print("MRMS RhoHV valid (keeps 1.05):", cc_m["phys"][cc_m["valid_mask"]].tolist())
print("MRMS AzShear s^-1:", az_m["phys_s_inv"][az_m["valid_mask"]].tolist())
```

## 4. Decode CHMI CZRAD `vol_zdr` / `vol_rhohv` HDF5 and unfold `PhiDP`

Reproduces the verified Dec 8, 2026 CHMI `brd` `uint8` `vol_zdr` encoding (`gain = 0.0625, offset = -8.0, nodata = 255, undetect = 0`) preserving valid negative `ZDR` (`raw=1 -> -7.9375 dB`, `raw=128 -> 0.0 dB`, `raw=254 -> +7.875 dB`), and demonstrates monotonic `PhiDP` unfolding across `360°` wraps while breaking slope calculations at masked gaps before computing `KDP`.

```python
import pathlib
import tempfile
import netCDF4 as nc
import numpy as np


def unfold_phidp_and_kdp(phidp_deg: np.ndarray, valid_mask: np.ndarray, gate_km: float = 0.25) -> tuple[np.ndarray, np.ndarray]:
    """Unfold contiguous valid PhiDP segments across 360-deg wraps and estimate KDP (deg/km)."""
    unfolded = np.full_like(phidp_deg, np.nan, dtype=np.float64)
    kdp = np.full_like(phidp_deg, np.nan, dtype=np.float64)

    # Split at invalid gaps so noise does not contaminate unwrapped phase
    idx = 0
    n = phidp_deg.size
    while idx < n:
        if not valid_mask[idx]:
            idx += 1
            continue
        end = idx
        while end < n and valid_mask[end]:
            end += 1
        seg = np.rad2deg(np.unwrap(np.deg2rad(phidp_deg[idx:end])))
        unfolded[idx:end] = seg
        if seg.size >= 2:
            kdp[idx:end] = np.gradient(seg, gate_km) / 2.0
        idx = end
    return unfolded, kdp


with tempfile.TemporaryDirectory() as td:
    zdr_p = pathlib.Path(td) / "chmi_brd_vol_zdr.h5"
    with nc.Dataset(zdr_p, "w", format="NETCDF4") as ds:
        ds.Conventions = "ODIM_H5/V2_4"
        d1 = ds.createGroup("dataset1")
        da = d1.createGroup("data1")
        w = da.createGroup("what")
        w.quantity, w.gain, w.offset, w.nodata, w.undetect = "ZDR", 0.0625, -8.0, 255.0, 0.0
        da.createDimension("ray", 1)
        da.createDimension("bin", 5)
        v = da.createVariable("data", "u1", ("ray", "bin"))
        v.set_auto_maskandscale(False)
        v[:] = np.array([[255, 0, 1, 128, 254]], dtype="u1")

    with nc.Dataset(zdr_p, "r") as ds:
        w = ds["dataset1/data1/what"]
        v = ds["dataset1/data1/data"]
        v.set_auto_maskandscale(False)
        raw = np.asarray(v[:], dtype=np.uint8)
        valid = (raw != int(w.nodata)) & (raw != int(w.undetect))
        zdr_db = np.where(valid, raw.astype(np.float64) * float(w.gain) + float(w.offset), np.nan)
        print("CHMI ZDR decoded:", [None if np.isnan(x) else float(x) for x in zdr_db[0]])

phidp = np.array([340.0, 355.0, 15.0, -999.0, 60.0, 75.0])
mask = phidp > -100.0
unf, kdp_vals = unfold_phidp_and_kdp(phidp, mask, gate_km=0.25)
print("PhiDP unfolded across gap:", [None if np.isnan(x) else round(float(x), 1) for x in unf])
print("KDP (deg/km):", [None if np.isnan(x) else round(float(x), 1) for x in kdp_vals])
```

Hosted `h5py` reader for real CHMI CZRAD sweeps (`Documented, Replay pending`):

```python
import h5py
import numpy as np


def read_chmi_dualpol_h5py(path: str) -> dict:
    """Decode CHMI CZRAD vol_zdr / vol_rhohv HDF5 sweeps."""
    with h5py.File(path, "r") as f:
        w = dict(f["dataset1/data1/what"].attrs)
        raw = f["dataset1/data1/data"][:]
    valid = (raw != int(w["nodata"])) & (raw != int(w["undetect"]))
    phys = np.where(valid, raw.astype(np.float64) * float(w["gain"]) + float(w["offset"]), np.nan)
    return {"quantity": w.get("quantity"), "phys": phys, "valid_mask": valid, "raw": raw}
```

## Verification status

| Recipe / Check | Evidence tier | Verification notes |
| --- | --- | --- |
| Dual-pol $R(Z)$, $R(Z, Z_{\mathrm{DR}})$, $R(K_{\mathrm{DP}})$ estimators | `Documented` (executed locally) | Python 3.14.0 / `numpy 2.4.2`, Dec 10, 2026. |
| Clutter filter, TDS screen & trapezoidal fuzzy HCA | `Documented` (executed locally) | Python 3.14.0 / `numpy 2.4.2`, Dec 10, 2026. |
| MRMS mixed-sentinel masker (`MESH`, `AzShear`, `RhoHV`, `ZDR`, `PrecipFlag`) | `Documented` (executed locally) | Python 3.14.0 / `numpy 2.4.2`, Dec 10, 2026. |
| CHMI `vol_zdr` synthetic HDF5 (`netCDF4`) & piecewise `PhiDP` unfolding | `Documented` (executed locally) | Python 3.14.0 / `netCDF4 1.7.4`, Dec 10, 2026 (`raw=1 -> -7.9375 dB`, `raw=254 -> 7.875 dB`). |
| Live MRMS GRIB2 & CHMI `h5py` downloads | `Documented, Replay pending` | Live CONUS MRMS & CHMI `brd` decodes verified Dec 8 (`dual-pol-sources.md`). |
