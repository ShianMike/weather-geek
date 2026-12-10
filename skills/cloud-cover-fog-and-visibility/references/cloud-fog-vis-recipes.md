# Cloud Cover, Fog, and Visibility Python Recipes

Standalone (`stdlib` + `numpy`) helper recipes for computing **FAA LIFR / IFR / MVFR / VFR flight categories** using the most-restrictive criterion, masking **HRRR `NaN`** vs. **NBM `CEIL` `88,886` / `88,888`** clear-sky sentinels (and parsing NBM probabilistic `.idx` records), combining **`LCDC` / `MCDC` / `HCDC` cloud decks with random-maximum overlap** instead of naive summation, and filtering **GOES-19 `ACHAC`/`ACTPC`/`ACMC` `DQF == 0`** arrays safely. See [cloud cover, fog, and visibility sources](cloud-fog-vis-sources.md) for preserved December 8, 2026 decodes.

## 1. FAA `LIFR` / `IFR` / `MVFR` / `VFR` Flight-Category Classifier

FAA flight categories take the **more restrictive** of cloud ceiling (`BKN`/`OVC` `>= 5/8` sky, `m AGL`) and surface visibility (`m`):

- **LIFR:** `ceiling < 152.4 m (500 ft)` OR `vis < 1609.344 m (1 SM)`
- **IFR:** `ceiling < 304.8 m (1000 ft)` OR `vis < 4828.032 m (3 SM)`
- **MVFR:** `ceiling < 914.4 m (3000 ft)` OR `vis < 8046.72 m (5 SM)`
- **VFR:** `ceiling >= 914.4 m` (or clear/unlimited `NaN`) AND `vis >= 8046.72 m`

A clear-sky `NaN` ceiling means **no ceiling restriction** (`VFR` unless surface fog/smoke lowers visibility), NOT missing/invalid flight category—only invalid/missing visibility yields `Invalid`:

```python
import numpy as np

FT_TO_M = 0.3048
SM_TO_M = 1609.344


def classify_faa_flight_category(ceiling_m, vis_m):
    """Classify FAA flight categories (LIFR/IFR/MVFR/VFR) treating NaN ceiling as unlimited."""
    ceil = np.asarray(ceiling_m, dtype=float)
    vis = np.asarray(vis_m, dtype=float)
    vis_valid = np.isfinite(vis) & (vis >= 0.0)
    has_ceil = np.isfinite(ceil) & (ceil >= 0.0)

    is_lifr = vis_valid & ((has_ceil & (ceil < 152.4)) | (vis < 1609.344))
    is_ifr = vis_valid & ~is_lifr & ((has_ceil & (ceil < 304.8)) | (vis < 4828.032))
    is_mvfr = vis_valid & ~is_lifr & ~is_ifr & ((has_ceil & (ceil < 914.4)) | (vis < 8046.72))
    is_vfr = vis_valid & ~is_lifr & ~is_ifr & ~is_mvfr

    cats = np.full(vis.shape, "Invalid", dtype=object)
    cats = np.where(is_lifr, "LIFR", cats)
    cats = np.where(is_ifr, "IFR", cats)
    cats = np.where(is_mvfr, "MVFR", cats)
    cats = np.where(is_vfr, "VFR", cats)

    return {
        "categories": cats,
        "counts": {
            "LIFR": int(is_lifr.sum()),
            "IFR": int(is_ifr.sum()),
            "MVFR": int(is_mvfr.sum()),
            "VFR": int(is_vfr.sum()),
            "Invalid": int((~vis_valid).sum()),
        },
    }


# Test all boundary conditions + clear-sky NaN ceiling with radiation fog
ceil_test = np.array([np.nan, np.nan, 152.39, 152.40, 914.30, 914.40, 2000.0])
vis_test = np.array([16000.0, 800.0, 16000.0, 16000.0, 16000.0, 8046.72, np.nan])
res = classify_faa_flight_category(ceil_test, vis_test)
assert res["categories"].tolist() == ["VFR", "LIFR", "LIFR", "IFR", "MVFR", "VFR", "Invalid"]
assert res["counts"] == {"LIFR": 2, "IFR": 1, "MVFR": 1, "VFR": 2, "Invalid": 1}
print(res["categories"].tolist())
```

Verified output (local Python 3.14 / numpy 2.4.2, December 10, 2026): clear sky (`NaN`) with `16 km` visibility scores `VFR`, clear sky with `800 m` fog scores `LIFR`, `152.39 m` vs `152.40 m` splits `LIFR`/`IFR`, `914.3 m` scores `MVFR`, `914.4 m + 8046.72 m` scores `VFR`, and missing visibility stays `Invalid`.

## 2. HRRR `NaN` vs. NBM `CEIL` `88886` / `88888` Sentinels & NBM `.idx` Selector

Unlike HRRR (which writes `NaN` for clear ceilings), **NOAA NBM `CEIL`** encodes **`88,886`** (`cloud ceiling`) and **`88,888`** (`cloud base`) for clear/unlimited skies—taking an unmasked spatial mean inflates ceiling averages by `> 100×`. Furthermore, `cfgrib` maps deterministic and probabilistic NBM ceiling records to the same short name (`ceil`), so parse `.idx` descriptions first:

```python
import re
import numpy as np

NBM_SENTINELS = {
    "nbm_ceiling": 88886.0,
    "nbm_base": 88888.0,
}


def mask_clear_sky_ceiling(values, product="nbm_ceiling"):
    """Separate cloudy heights from HRRR NaN or NBM 88886/88888 clear-sky sentinels."""
    arr = np.asarray(values, dtype=float)
    p = product.strip().lower()
    if p == "hrrr":
        clear_mask = np.isnan(arr)
        cloudy_m = np.where(clear_mask | (arr < 0.0), np.nan, arr)
    elif p in NBM_SENTINELS:
        sentinel = NBM_SENTINELS[p]
        clear_mask = np.isfinite(arr) & (arr >= sentinel - 0.5)
        cloudy_m = np.where(clear_mask | ~np.isfinite(arr) | (arr < 0.0), np.nan, arr)
    else:
        raise ValueError(f"Unsupported ceiling product {product!r}")

    return {
        "cloudy_m": cloudy_m,
        "clear_mask": clear_mask,
        "clear_cells": int(clear_mask.sum()),
        "cloudy_cells": int(np.isfinite(cloudy_m).sum()),
        "cloudy_mean_m": float(np.nanmean(cloudy_m)) if np.isfinite(cloudy_m).any() else float("nan"),
    }


def parse_nbm_ceil_idx(idx_text):
    """Parse NBM .idx lines to distinguish deterministic CEIL from prob <152.4/<304.8/<914.5."""
    lines = [ln.strip() for ln in idx_text.splitlines() if ln.strip()]
    recs = []
    for ln in lines:
        parts = ln.split(":")
        if len(parts) < 6:
            continue
        extra = ":".join(parts[6:])
        m_prob = re.search(r"prob\s*<\s*([0-9.]+)", extra)
        recs.append({
            "rec": int(parts[0]),
            "start": int(parts[1]),
            "var": parts[3],
            "level": parts[4],
            "fcst": parts[5],
            "prob_lt_m": float(m_prob.group(1)) if m_prob else None,
            "kind": ("prob_ceiling" if m_prob else ("det_ceiling" if parts[4] == "cloud ceiling" else "det_base")),
        })
    for i, rec in enumerate(recs):
        rec["end"] = (recs[i + 1]["start"] - 1) if (i + 1 < len(recs)) else None
        rec["range_header"] = f"bytes={rec['start']}-{rec['end']}" if rec["end"] is not None else f"bytes={rec['start']}-"
    return recs


# Quantify the unmasked NBM 88886 spatial-mean bug
nbm_ceil = np.array([300.0, 600.0, 88886.0, 88886.0, 88886.0])
raw_buggy_mean = float(np.mean(nbm_ceil))
masked = mask_clear_sky_ceiling(nbm_ceil, product="nbm_ceiling")
assert abs(raw_buggy_mean - 53511.6) < 0.1
assert masked["clear_cells"] == 3 and masked["cloudy_cells"] == 2
assert masked["cloudy_mean_m"] == 450.0

nbm_base = np.array([150.0, 88888.0])
base_masked = mask_clear_sky_ceiling(nbm_base, product="nbm_base")
assert base_masked["clear_cells"] == 1 and base_masked["cloudy_mean_m"] == 150.0

sample_nbm_idx = "\n".join([
    "110:42000000:d=2026120812:CEIL:cloud ceiling:6 hour fcst:",
    "111:43467347:d=2026120812:CEIL:cloud base:6 hour fcst:",
    "112:44500000:d=2026120812:CEIL:cloud ceiling:6 hour fcst:prob <152.4:",
    "113:45021036:d=2026120812:CEIL:cloud ceiling:6 hour fcst:prob <304.8:",
    "114:45880258:d=2026120812:CEIL:cloud ceiling:6 hour fcst:prob <914.5:",
    "115:47112105:d=2026120812:VIS:surface:6 hour fcst:",
])
nbm_recs = [r for r in parse_nbm_ceil_idx(sample_nbm_idx) if r["var"] == "CEIL"]
assert [r["kind"] for r in nbm_recs] == ["det_ceiling", "det_base", "prob_ceiling", "prob_ceiling", "prob_ceiling"]
assert [r["prob_lt_m"] for r in nbm_recs if r["prob_lt_m"] is not None] == [152.4, 304.8, 914.5]
print({"raw_buggy_mean": raw_buggy_mean, "masked_mean": masked["cloudy_mean_m"], "nbm_kinds": [r["kind"] for r in nbm_recs]})
```

Verified output (local Python 3.14 / numpy 2.4.2, December 10, 2026): exposes the raw unmasked `88,886` mean trap (`53,511.6 m` vs true `450.0 m` cloudy mean), handles `88,888` cloud-base sentinels, and separates NBM `.idx` deterministic vs probabilistic (`<152.4`, `<304.8`, `<914.5 m`) records.

## 3. Random-Maximum (`LCDC` / `MCDC` / `HCDC`) Cloud Overlap & GOES-19 `DQF` Guard

Never sum `LCDC + MCDC + HCDC` (`%`)—overlapping cloud decks routinely exceed `100%` (`186,312` CONUS cells in the Dec 8 HRRR check). Standard NWP total cloud fraction `TCDC` applies **maximum-random overlap** (Geleyn & Hollingsworth 1979): adjacent cloudy layers (`H->M->L`) overlap maximally, whereas layers separated by clear air (`M = 0%`) overlap randomly, bounded strictly in `[0, 100%]`. Also unpack GOES-19 `uint8` `DQF` (`_FillValue=255`) safely as `int32` before gating `DQF == 0`:

```python
import numpy as np


def combine_cloud_layers_pct(lcdc_pct, mcdc_pct, hcdc_pct):
    """Compute max-random, random, maximum, and buggy naive-sum cloud cover from % layers."""
    low = np.clip(np.asarray(lcdc_pct, dtype=float) / 100.0, 0.0, 1.0)
    mid = np.clip(np.asarray(mcdc_pct, dtype=float) / 100.0, 0.0, 1.0)
    high = np.clip(np.asarray(hcdc_pct, dtype=float) / 100.0, 0.0, 1.0)

    # Top-down Geleyn & Hollingsworth (1979) 3-layer maximum-random overlap
    c = high.copy()
    prev = high
    for cur in (mid, low):
        denom = np.where(prev < 1.0 - 1e-12, 1.0 - prev, 1.0)
        next_c = 1.0 - (1.0 - c) * (1.0 - np.maximum(prev, cur)) / denom
        c = np.where(prev >= 1.0 - 1e-12, 1.0, next_c)
        prev = cur

    max_ov = np.maximum(np.maximum(low, mid), high) * 100.0
    rnd_ov = (1.0 - (1.0 - high) * (1.0 - mid) * (1.0 - low)) * 100.0
    naive_sum = np.asarray(lcdc_pct, float) + np.asarray(mcdc_pct, float) + np.asarray(hcdc_pct, float)

    return {
        "max_random_pct": np.clip(c * 100.0, 0.0, 100.0),
        "random_pct": rnd_ov,
        "max_pct": max_ov,
        "naive_sum_pct": naive_sum,
        "naive_exceeds_100_count": int((naive_sum > 100.0).sum()),
    }


def filter_goes_cloud_dqf(ht_m, phase_u8, dqf_u8):
    """Safely cast uint8 GOES-19 cloud arrays to int32 and filter DQF == 0."""
    dqf = np.ma.filled(np.ma.asarray(dqf_u8).astype(np.int32), -1)
    phase = np.ma.filled(np.ma.asarray(phase_u8).astype(np.int32), -1)
    ht = np.where(dqf == 0, np.asarray(ht_m, dtype=float), np.nan)
    return {
        "valid_dqf0_count": int((dqf == 0).sum()),
        "valid_ht_m": ht,
        "valid_phase": np.where(dqf == 0, phase, -1),
    }


# Verify edge cases: separated (random), continuous (max), partial dip, and 100% overcast (no 0/0 NaN)
ov = combine_cloud_layers_pct(
    lcdc_pct=np.array([60.0, 50.0, 60.0, 40.0]),
    mcdc_pct=np.array([0.0, 80.0, 30.0, 100.0]),
    hcdc_pct=np.array([80.0, 60.0, 50.0, 50.0]),
)
assert abs(float(ov["max_random_pct"][0]) - 92.0) < 1e-9          # separated clear mid -> random 92%
assert abs(float(ov["max_random_pct"][1]) - 80.0) < 1e-9          # continuous -> max 80%
assert abs(float(ov["max_random_pct"][2]) - 71.428571) < 1e-4     # partial dip -> between max(60) & random(86)
assert float(ov["max_random_pct"][3]) == 100.0                    # 100% mid layer -> 100% without NaN
assert ov["naive_exceeds_100_count"] == 4

dqf_masked = np.ma.MaskedArray([0, 0, 2, 255], mask=[False, False, False, True], dtype=np.uint8)
goes_out = filter_goes_cloud_dqf([5200.0, 11400.0, 18500.0, np.nan], np.array([1, 4, 5, 255], dtype=np.uint8), dqf_masked)
assert goes_out["valid_dqf0_count"] == 2 and np.isnan(goes_out["valid_ht_m"][2])
print({"max_random_pct": np.round(ov["max_random_pct"], 2).tolist(), "naive_sum_pct": ov["naive_sum_pct"].tolist()})
```

Verified output (local Python 3.14 / numpy 2.4.2, December 10, 2026): computes exact random-maximum overlaps `[92.0, 80.0, 71.43, 100.0]%` (`<= 100%` everywhere, zero `NaN` on overcast `100%` layers) while naive summation inflates to `[140, 190, 140, 190]%`, and safely masks `uint8` GOES-19 `DQF != 0` pixels.

## Verification status of this file

| Item | Label | Check |
| --- | --- | --- |
| `classify_faa_flight_category` (`LIFR`/`IFR`/`MVFR`/`VFR` + `NaN` ceiling) | Documented (arithmetic + boundary verified) | local Python 3.14 / numpy 2.4.2, December 10, 2026 |
| `mask_clear_sky_ceiling` (`NaN`, `88886`, `88888`) & `parse_nbm_ceil_idx` | Documented (synthetic fixture verified) | local Python 3.14 / numpy 2.4.2, December 10, 2026 |
| `combine_cloud_layers_pct` (max-random overlap) & `filter_goes_cloud_dqf` | Documented (arithmetic cross-checked) | local Python 3.14 / numpy 2.4.2, December 10, 2026 |
| Preserved Dec 8 HRRR, NBM, & GOES-19 `ACHAC`/`ACTPC`/`ACMC` decodes | Preserved evidence | Dec 8, 2026 ([cloud-fog-vis-sources.md](cloud-fog-vis-sources.md)) |
