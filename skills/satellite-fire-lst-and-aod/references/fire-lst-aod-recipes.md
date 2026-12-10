# GOES fire, LST, AOD, and AERONET Python recipes

Standalone (`stdlib`, `numpy`, `netCDF4`) helper recipes for decoding GOES-19 `ABI-L2-FDCC`, `ABI-L2-LSTC`, `ABI-L2-AODC`, and NASA AERONET Version 3 Direct Sun CSVs without hitting `uint8` fill overflows, `FDCC` `Area` count mismatches, `DQF=2` bright-surface spikes, or AERONET preamble/sentinel errors. All snippets below ran locally on Python 3.14 (`numpy 2.4.2`, `netCDF4 1.7.4`, December 10, 2026) alongside the preserved December 8–9, 2026 decodes in [fire, LST, and AOD sources](fire-lst-aod-sources.md).

## Safe `uint8` DQF / Mask unpacking and `ABI-L2-FDCC` fire gating

GOES ABI Level 2 `DQF` and `Mask` arrays arrive as `uint8` MaskedArrays with `_FillValue = 255`. Calling `.filled(-1)` directly raises `OverflowError: Cannot convert fill_value -1 to dtype uint8`—always cast `.astype(np.int32)` first.

In `ABI-L2-FDCC`, `Area` can hold finite values outside active fire categories (`30` non-masked `Area` cells vs `13` active-fire `Mask` cells in the preserved Dec 8 GOES-19 check). Gate strictly on `Mask` fire classes (`10–15`, `30–35`) before computing fire counts or `Power`/`Temp`/`Area` statistics:

```python
import netCDF4
import numpy as np

FDCC_ACTIVE_FIRE_CODES = (10, 11, 12, 13, 14, 15, 30, 31, 32, 33, 34, 35)


def safe_mask_int(arr, fill_value=-1):
    """Cast uint8 MaskedArray to int32 before filling so -1 never overflows uint8."""
    return np.ma.filled(np.ma.asarray(arr).astype(np.int32), fill_value)


def extract_fdcc_fires(mask, power, temp, area):
    """Filter FDCC arrays strictly by active-fire Mask classes (10-15, 30-35)."""
    m = safe_mask_int(mask, -1)
    fire = np.isin(m, FDCC_ACTIVE_FIRE_CODES)
    p = np.where(fire & np.isfinite(power), power, np.nan)
    t = np.where(fire & np.isfinite(temp), temp, np.nan)
    a = np.where(fire & np.isfinite(area), area, np.nan)
    return {
        "fire_mask_pixels": int(fire.sum()),
        "raw_area_non_nan": int(np.isfinite(area).sum()),
        "finite_power_count": int(np.isfinite(p).sum()),
        "finite_temp_count": int(np.isfinite(t).sum()),
        "finite_area_count": int(np.isfinite(a).sum()),
        "median_power_mw": float(np.nanmedian(p)) if np.isfinite(p).any() else float("nan"),
    }


# In-memory uint8 fill test + FDCC Mask vs Area mismatch check
ds = netCDF4.Dataset("fdcc_mem.nc", "w", diskless=True, persist=False)
ds.createDimension("x", 7)
vmask = ds.createVariable("Mask", "u1", ("x",), fill_value=255)
vmask[:] = [150, 100, 50, 15, 30, 33, 255]
mask_arr = safe_mask_int(ds.variables["Mask"][:], -1)
ds.close()
assert mask_arr.tolist() == [150, 100, 50, 15, 30, 33, -1]

res = extract_fdcc_fires(
    mask_arr,
    np.array([np.nan, np.nan, np.nan, 40.9, 105.37, 29.72, np.nan]),
    np.array([np.nan, np.nan, np.nan, 650.0, 809.88, np.nan, np.nan]),
    np.array([1000.0, 2000.0, 3000.0, 4000.0, 126997.0, np.nan, np.nan]),
)
assert res["fire_mask_pixels"] == 3 and res["raw_area_non_nan"] == 5
assert res["finite_area_count"] == 2 and res["median_power_mw"] == 40.9
```

Verified outputs (local run, December 10, 2026): safely unpacks `_FillValue=255` to `-1`, separates `3` active-fire `Mask` pixels (`15, 30, 33`) from `5` raw non-NaN `Area` entries, and returns `2` valid fire areas with `median_power_mw = 40.9 MW`.

## `ABI-L2-AODC` `DQF=2` bright-surface trap and `ABI-L2-LSTC` clear-sky decode

`ABI-L2-AODC` (`550 nm` AOD) uses three quality tiers (`0` High, `1` Medium, `2` Low, `3` No retrieval). `DQF == 2` pixels routinely spike up to **`4.999`** over deserts, snow margins, sun glint, and thin cloud fringes—mixing `DQF == 2` into regional smoke averages can inflate means nearly `10×` relative to `DQF == 0` (`p95 = 0.1633` vs `DQF == 2` `p95 = 1.2510` in the Dec 8 GOES-19 decode). Retain valid negative low-AOD noise down to **`-0.05`**. For `ABI-L2-LSTC`, filter `DQF == 0` (`K`) before converting skin temperature to `°C` (`K - 273.15`).

```python
import netCDF4
import numpy as np


def safe_mask_int(arr, fill_value=-1):
    return np.ma.filled(np.ma.asarray(arr).astype(np.int32), fill_value)


def summarize_aodc_by_dqf(aod, dqf):
    """Stratify AODC statistics by DQF == 0, DQF <= 1, and DQF == 2."""
    a = np.asarray(aod, dtype=float)
    q = safe_mask_int(dqf, -1)
    out = {}
    for label, cond in [("dqf_0", q == 0), ("dqf_le1", (q >= 0) & (q <= 1)), ("dqf_2", q == 2)]:
        # Use -0.0501 floor because float32(-0.05) == -0.050000000745 in float64 comparisons
        vals = a[cond & np.isfinite(a) & (a >= -0.0501)]
        out[label] = {
            "count": int(vals.size),
            "mean": round(float(np.mean(vals)), 4) if vals.size else float("nan"),
            "p95": round(float(np.percentile(vals, 95)), 4) if vals.size else float("nan"),
            "max": round(float(np.max(vals)), 4) if vals.size else float("nan"),
        }
    return out


def decode_lstc_celsius(lst_k, dqf):
    """Filter clear-sky LSTC to DQF == 0 and return degrees Celsius."""
    t_k = np.where(safe_mask_int(dqf, -1) == 0, np.asarray(lst_k, dtype=float), np.nan)
    return t_k - 273.15


ds = netCDF4.Dataset("aodc_lstc_mem.nc", "w", diskless=True, persist=False)
ds.createDimension("n", 8)
vdqf = ds.createVariable("DQF", "u1", ("n",), fill_value=255)
vaod = ds.createVariable("AOD", "f4", ("n",), fill_value=-9999.0)
vlst = ds.createVariable("LST", "f4", ("n",), fill_value=-9999.0)
vdqf[:] = [0, 0, 0, 0, 1, 2, 2, 0]
vaod[:] = [0.02, 0.045, 0.08, 0.16, 0.22, 1.251, 4.999, -0.05]
vlst[:] = [259.27, 294.66, 319.42, 290.0, 285.0, 270.0, 268.0, 295.0]
aod_vals = np.ma.filled(ds.variables["AOD"][:].astype(float), np.nan)
dqf_vals = ds.variables["DQF"][:]
lst_vals = np.ma.filled(ds.variables["LST"][:].astype(float), np.nan)
ds.close()

stats = summarize_aodc_by_dqf(aod_vals, dqf_vals)
assert stats["dqf_0"]["mean"] == 0.051 and stats["dqf_0"]["max"] == 0.16
assert stats["dqf_2"]["max"] == 4.999 and stats["dqf_2"]["mean"] > 60 * stats["dqf_0"]["mean"]

lst_c = decode_lstc_celsius(lst_vals, dqf_vals)
assert abs(lst_c[0] - (-13.88)) < 0.01 and abs(lst_c[2] - 46.27) < 0.01
assert np.isnan(lst_c[4]) and np.isnan(lst_c[5])
```

Verified outputs (local run, December 10, 2026; synthetic fixture matching Dec 8 GOES-19 bounds): `DQF == 0` stays clean (`mean = 0.051`, `p95 = 0.144`, `max = 0.16`, preserving `-0.05`), while `DQF == 2` spikes to `4.999` (`mean = 3.125`); `LSTC` `DQF == 0` converts `259.27–319.42 K` to `-13.88` to `+46.27 °C` while masking `DQF != 0`.

## NASA AERONET v3 5-line preamble parser and `550 nm` interpolation

AERONET Version 3 `print_web_data_v3` CSV exports (`if_no_html=1`) start with **5 preamble header lines** before the column line (`AERONET_Site,` or `Date(dd:mm:yyyy)`), use `DD:MM:YYYY` dates, and encode missing entries as `-999.`. To compare ground `AOD_500nm` against `GOES ABI-L2-AODC` (`550 nm`), interpolate via the Ångström exponent $\alpha_{440\text{–}870}$:

$$\mathrm{AOD}_{550} = \mathrm{AOD}_{500} \left(\frac{550}{500}\right)^{-\alpha_{440\text{–}870}}$$

```python
import math
from datetime import datetime, timezone


def parse_aeronet_v3(text):
    """Locate CSV header dynamically after AERONET v3 preamble, mask -999, compute AOD_550nm."""
    lines = text.splitlines()
    hdr_idx = next(
        i for i, ln in enumerate(lines)
        if ln.startswith("AERONET_Site,") or ln.startswith("Date(dd:mm:yyyy)")
    )
    cols = [c.strip() for c in lines[hdr_idx].split(",")]
    idx = {c: i for i, c in enumerate(cols)}
    rows = []
    for ln in lines[hdr_idx + 1:]:
        if not ln.strip():
            continue
        parts = ln.split(",")

        def get_num(col):
            v = float(parts[idx[col]])
            return float("nan") if v <= -999.0 else v

        aod500 = get_num("AOD_500nm")
        aod440 = get_num("AOD_440nm")
        ae = get_num("440-870_Angstrom_Exponent")
        aod550 = (
            aod500 * ((550.0 / 500.0) ** (-ae))
            if (math.isfinite(aod500) and math.isfinite(ae))
            else float("nan")
        )
        regime = (
            "unknown" if not math.isfinite(ae)
            else ("smoke/fine" if ae > 1.2 else ("dust/coarse" if ae < 0.8 else "mixed"))
        )
        dt_utc = datetime.strptime(
            f"{parts[idx['Date(dd:mm:yyyy)']]} {parts[idx['Time(hh:mm:ss)']]}",
            "%d:%m:%Y %H:%M:%S",
        ).replace(tzinfo=timezone.utc)
        rows.append({
            "header_line_index": hdr_idx,
            "utc": dt_utc.isoformat(),
            "aod500": aod500,
            "aod440": aod440,
            "ae_440_870": ae,
            "aod550": aod550,
            "regime": regime,
        })
    return rows


sample_csv = "\n".join([
    "AERONET Version 3 Direct Sun",
    "Site: GSFC",
    "Latitude=38.992,Longitude=-76.840,Elevation=87.0",
    "Level 1.5 Data",
    "Units: AOD dimensionless",
    "AERONET_Site,Date(dd:mm:yyyy),Time(hh:mm:ss),AOD_500nm,AOD_440nm,440-870_Angstrom_Exponent",
    "GSFC,07:12:2026,18:00:00,0.0800,0.0950,1.5000",
    "GSFC,07:12:2026,18:10:00,-999.,-999.,-999.",
])
parsed = parse_aeronet_v3(sample_csv)
assert len(parsed) == 2 and parsed[0]["header_line_index"] == 5
assert abs(parsed[0]["aod550"] - 0.06934) < 1e-4 and parsed[0]["regime"] == "smoke/fine"
assert math.isnan(parsed[1]["aod550"]) and parsed[1]["regime"] == "unknown"
```

Verified outputs (local run, December 10, 2026; synthetic 5-line-preamble fixture): skips `5` preamble lines (`header_line_index = 5`), converts `07:12:2026 18:00:00` to `2026-12-07T18:00:00+00:00`, interpolates `AOD_500 = 0.08` (`AE = 1.5`) to `AOD_550 = 0.06934` (`smoke/fine`), and maps `-999.` to `NaN`.

## Verification status of this file

| Item | Label | Check |
| --- | --- | --- |
| `safe_mask_int` (`uint8` `_FillValue=255`) & `extract_fdcc_fires` | Documented (synthetic fixture verified locally) | local Python 3.14 / netCDF4 1.7.4, December 10, 2026 |
| `summarize_aodc_by_dqf` (`DQF=2` trap) & `decode_lstc_celsius` | Documented (synthetic fixture verified locally) | local Python 3.14 / numpy 2.4.2 / netCDF4 1.7.4, December 10, 2026 |
| `parse_aeronet_v3` (5-line preamble + `550 nm` Ångström interpolation) | Documented (arithmetic cross-checked) | local Python 3.14, December 10, 2026 |
| Preserved GOES-19 `FDCC` / `LSTC` / `AODC` & AERONET `GSFC` values | Preserved evidence | Dec 8, 2026 ([fire-lst-aod-sources.md](fire-lst-aod-sources.md)) |
