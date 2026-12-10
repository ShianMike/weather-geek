# Agrometeorology GDD, Chill Hours, EDDI, and Crop Drought Overlap Recipes

Standalone Python recipes (`stdlib` + `numpy` + `shapely`) for computing **Modified 86/50 °F (`30/10 °C`) Corn GDD** vs. uncapped GDD, counting spring/autumn frost (`<= 0 °C`) and hard-freeze (`<= -2.22 °C`) days, calculating orchard **Chill Hours** (`0–7.2 °C` Weinberger, `< 7.2 °C`, and **Utah Chill Units**), decoding NOAA PSL **`EDDI`** `(224, 464)` `0.125°` CONUS Esri ASCII grids (`NODATA_value=-9999`), and overlapping disjoint **USDM** drought bands + `EDDI` flash drought across crop domains. See [agrometeorology and crop drought sources](agro-drought-sources.md) for verified December 2026 checks and endpoints.

## 1. Modified 86/50 GDD, freeze counts & Chill-Hours / Utah Chill-Units calculators

Modified 86/50 Corn GDD clamps **both** daily $T_{\max}$ and $T_{\min}$ to $[10\,^\circ\text{C}, 30\,^\circ\text{C}]$ ($[50\,^\circ\text{F}, 86\,^\circ\text{F}]$) before averaging, preventing extreme summer heat ($> 30\,^\circ\text{C}$) from inflating phenological progress. Orchard dormancy models require hourly temperatures: standard Weinberger chill hours count hours in $[0.0, 7.2\,^\circ\text{C}]$, whereas the **Utah Chill Unit** model (Richardson et al., 1974) weights temperatures piecewise and subtracts chill units during warm spells ($> 15.9\,^\circ\text{C}$).

```python
import numpy as np


def compute_daily_gdd(tmax_c, tmin_c, base_c=10.0, cap_c=30.0, fill_value=-999.0):
    """Compute Modified 86/50 (30/10 degC) GDD vs. uncapped GDD for a single day."""
    tx, tn = float(tmax_c), float(tmin_c)
    if tx == fill_value or tn == fill_value or not (np.isfinite(tx) and np.isfinite(tn)):
        return None
    tx_mod = min(max(tx, base_c), cap_c)
    tn_mod = min(max(tn, base_c), cap_c)
    mod_c = max(0.0, 0.5 * (tx_mod + tn_mod) - base_c)
    raw_c = max(0.0, 0.5 * (tx + tn) - base_c)
    return {
        "modified_c": mod_c,
        "modified_f": mod_c * 1.8,
        "unmodified_c": raw_c,
        "unmodified_f": raw_c * 1.8,
        "exceeded_30c_cap": tx > cap_c,
    }


def summarize_gdd_and_frost(tmax_c_seq, tmin_c_seq, base_c=10.0, cap_c=30.0, fill_value=-999.0):
    """Accumulate Modified 86/50 vs. uncapped GDD and count frost/hard-freeze days."""
    mod_c_sum = 0.0
    raw_c_sum = 0.0
    valid_days = 0
    days_gt_cap = 0
    frost_days = 0
    hard_freeze_days = 0

    for tx, tn in zip(tmax_c_seq, tmin_c_seq):
        res = compute_daily_gdd(tx, tn, base_c=base_c, cap_c=cap_c, fill_value=fill_value)
        if res is None:
            continue
        valid_days += 1
        mod_c_sum += res["modified_c"]
        raw_c_sum += res["unmodified_c"]
        if res["exceeded_30c_cap"]:
            days_gt_cap += 1
        if float(tn) <= 0.0:
            frost_days += 1
        if float(tn) <= -2.222222:
            hard_freeze_days += 1

    return {
        "valid_days": valid_days,
        "days_gt_30c": days_gt_cap,
        "modified_gdd_c": round(mod_c_sum, 2),
        "modified_gdd_f": round(mod_c_sum * 1.8, 2),
        "unmodified_gdd_c": round(raw_c_sum, 2),
        "unmodified_gdd_f": round(raw_c_sum * 1.8, 2),
        "frost_days_le_0c": frost_days,
        "hard_freeze_days_le_28f": hard_freeze_days,
    }


def compute_chill_metrics(hourly_temp_c, fill_value=-999.0):
    """Compute Weinberger (0..7.2 C), sub-7.2 C, and Utah Chill Units from hourly degC."""
    arr = np.asarray(hourly_temp_c, dtype=float)
    valid = np.isfinite(arr) & (arr != float(fill_value))
    temps = arr[valid]

    weinberger_0_72 = int(np.count_nonzero((temps >= 0.0) & (temps <= 7.2)))
    below_72_all = int(np.count_nonzero(temps < 7.2))

    # Richardson et al. (1974) Utah Chill Unit piecewise thresholds (degC)
    utah = np.zeros_like(temps, dtype=float)
    utah[(temps > 1.4) & (temps <= 2.4)] = 0.5
    utah[(temps > 2.4) & (temps <= 9.1)] = 1.0
    utah[(temps > 9.1) & (temps <= 12.4)] = 0.5
    utah[(temps > 15.9) & (temps <= 18.0)] = -0.5
    utah[temps > 18.0] = -1.0

    return {
        "valid_hours": int(temps.size),
        "weinberger_chill_hours_0_to_7p2c": weinberger_0_72,
        "hours_below_7p2c": below_72_all,
        "utah_chill_units": round(float(np.sum(utah)), 2),
    }
```

## 2. NOAA PSL `EDDI` `(224, 464)` Esri ASCII raster decoder (`NODATA_value`)

`NOAA PSL EDDI` CONUS grids (`EDDI_ETrs_12wk_YYYYMMDD.asc`) use a 6-line Esri ASCII header (`ncols=464, nrows=224, xllcorner=-125.0, yllcorner=25.0, cellsize=0.125, NODATA_value=-9999`), store rows **north-to-south** (descending latitude), and encode inverse-normal mapped z-scores where **positive values (`>= +0.8` ED0, `>= +1.3` ED1, `>= +2.0` ED3) indicate abnormally high evaporative demand (flash-drought stress)**.

```python
def parse_eddi_esri_ascii(asc_text, expected_shape=None):
    """Decode NOAA PSL EDDI Esri ASCII (.asc) grid, build N->S coords, and mask NODATA_value."""
    lines = [ln.strip() for ln in asc_text.splitlines() if ln.strip()]
    if len(lines) < 7:
        raise ValueError("Esri ASCII raster requires 6 header lines plus gridded rows")

    header = {}
    for ln in lines[:6]:
        parts = ln.split()
        if len(parts) < 2:
            raise ValueError(f"Malformed Esri ASCII header line: {ln!r}")
        key = parts[0].lower()
        header[key] = int(parts[1]) if key in ("ncols", "nrows") else float(parts[1])

    ncols = int(header["ncols"])
    nrows = int(header["nrows"])
    xll = float(header["xllcorner"])
    yll = float(header["yllcorner"])
    cellsize = float(header["cellsize"])
    nodata = float(header.get("nodata_value", -9999.0))

    if expected_shape is not None and (nrows, ncols) != tuple(expected_shape):
        raise ValueError(f"Expected grid shape {expected_shape}, got {(nrows, ncols)}")

    body_vals = np.fromstring(" ".join(lines[6:]), sep=" ", dtype=float)
    if body_vals.size != nrows * ncols:
        raise ValueError(f"Expected {nrows * ncols} cells, parsed {body_vals.size}")

    raw = body_vals.reshape((nrows, ncols))
    valid_mask = np.isfinite(raw) & (raw != nodata)
    eddi = np.where(valid_mask, raw, np.nan)

    # Esri ASCII rows run North-to-South (top row is yll + (nrows - 0.5)*cellsize)
    lats_desc = yll + (nrows - 0.5 - np.arange(nrows, dtype=float)) * cellsize
    lons_asc = xll + (np.arange(ncols, dtype=float) + 0.5) * cellsize

    valid_vals = eddi[valid_mask]
    n_valid = int(valid_vals.size)
    return {
        "header": header,
        "eddi": eddi,
        "lats_desc": lats_desc,
        "lons_asc": lons_asc,
        "valid_cells": n_valid,
        "min": round(float(np.min(valid_vals)), 4) if n_valid else None,
        "p50": round(float(np.median(valid_vals)), 4) if n_valid else None,
        "max": round(float(np.max(valid_vals)), 4) if n_valid else None,
        "pct_ed0_ge_0p8": round(float(np.mean(valid_vals >= 0.8) * 100.0), 2) if n_valid else None,
        "pct_ed1_ge_1p3": round(float(np.mean(valid_vals >= 1.3) * 100.0), 2) if n_valid else None,
        "pct_ed2_ge_1p6": round(float(np.mean(valid_vals >= 1.6) * 100.0), 2) if n_valid else None,
        "pct_ed3_ge_2p0": round(float(np.mean(valid_vals >= 2.0) * 100.0), 2) if n_valid else None,
    }
```

## 3. USDM agricultural overlap (cumulative-to-disjoint + `shapely` crop polygons + `EDDI`)

Never report `USDM` `D0` (`58.15%`) and `D1` (`37.83%`) as additive areas (`None + D0 == 100%` because categories are cumulative). Convert tabular USDM shares to disjoint bands (`D0_only = D0 - D1`), subtract nested USDM `DM=0..4` geometries before intersecting with crop regions, and combine with `EDDI >= 1.3` to isolate acute flash drought inside active agricultural belts.

```python
from shapely.geometry import shape


def usdm_cumulative_to_disjoint_pct(row):
    """Convert cumulative USDM (None, D0..D4) percentages into mutually exclusive agro bands."""
    none_p = float(row["None"])
    d0, d1, d2, d3, d4 = float(row["D0"]), float(row["D1"]), float(row["D2"]), float(row["D3"]), float(row["D4"])
    if abs((none_p + d0) - 100.0) > 0.05:
        raise ValueError(f"None + D0 should equal 100%, got {none_p + d0:.3f}%")
    return {
        "None_only": round(none_p, 2),
        "D0_only": round(d0 - d1, 2),
        "D1_only": round(d1 - d2, 2),
        "D2_only": round(d2 - d3, 2),
        "D3_only": round(d3 - d4, 2),
        "D4_only": round(d4, 2),
        "D1_plus_formal_drought": round(d1, 2),
    }


def compute_crop_usdm_overlap(crop_polygon, dm_polygons):
    """Compute disjoint USDM drought percentages overlapping a Shapely crop-belt polygon.

    Note: for multi-state CONUS reporting, project geometries to an equal-area CRS (e.g., EPSG:5070)
    prior to area ratios; for compact regional boxes cos(lat) scaling cancels out.
    """
    total_area = crop_polygon.area
    if total_area <= 0.0:
        raise ValueError("Crop polygon must have positive area")

    norm_dm = {int(k): (v if hasattr(v, "area") else shape(v)) for k, v in dm_polygons.items()}
    disjoint_pct = {}
    drought_sum = 0.0
    for dm in range(5):
        geom_curr = norm_dm.get(dm)
        if geom_curr is None or geom_curr.is_empty:
            disjoint_pct[f"D{dm}_only"] = 0.0
            continue
        higher = norm_dm.get(dm + 1)
        band = geom_curr.difference(higher) if (higher is not None and not higher.is_empty) else geom_curr
        pct = (crop_polygon.intersection(band).area / total_area) * 100.0
        disjoint_pct[f"D{dm}_only"] = round(pct, 2)
        drought_sum += pct

    disjoint_pct["None_only"] = round(max(0.0, 100.0 - drought_sum), 2)
    disjoint_pct["D1_plus_formal_drought"] = round(
        sum(disjoint_pct[f"D{dm}_only"] for dm in range(1, 5)),
        2,
    )
    return disjoint_pct


def compute_eddi_usdm_compound_mask(eddi_grid, crop_mask, usdm_d1_plus_mask, eddi_threshold=1.3):
    """Compute share of valid cropland facing both USDM D1+ drought and EDDI flash-drought demand."""
    eddi = np.asarray(eddi_grid, dtype=float)
    crop = np.asarray(crop_mask, dtype=bool) & np.isfinite(eddi)
    d1p = np.asarray(usdm_d1_plus_mask, dtype=bool)
    n_crop = int(np.count_nonzero(crop))
    if n_crop == 0:
        raise ValueError("No valid cropland cells inside domain")
    flash = crop & (eddi >= eddi_threshold)
    ongoing = crop & d1p
    compound = flash & ongoing
    return {
        "valid_crop_cells": n_crop,
        "pct_crop_eddi_stress": round(float(np.count_nonzero(flash) / n_crop * 100.0), 2),
        "pct_crop_usdm_d1_plus": round(float(np.count_nonzero(ongoing) / n_crop * 100.0), 2),
        "pct_crop_compound_flash_and_d1_plus": round(float(np.count_nonzero(compound) / n_crop * 100.0), 2),
    }
```

## 4. Executed synthetic verification demo

```python
def run_agro_drought_self_checks():
    # 1. Modified 86/50 GDD cap + frost/hard-freeze counts + Utah Chill Units
    gdd_jul = summarize_gdd_and_frost([34.0, 32.0, 28.0, -999.0], [20.0, 19.0, 16.0, -999.0])
    # Day1: mod=(30+20)/2-10=15 C, raw=(34+20)/2-10=17 C; Day2: 14.5 vs 15.5; Day3: 12 vs 12
    assert gdd_jul["valid_days"] == 3 and gdd_jul["days_gt_30c"] == 2
    assert gdd_jul["modified_gdd_c"] == 41.5 and gdd_jul["unmodified_gdd_c"] == 44.5

    gdd_nov = summarize_gdd_and_frost([8.0, 4.0, 1.0], [1.0, -1.0, -3.5])
    assert gdd_nov["frost_days_le_0c"] == 2 and gdd_nov["hard_freeze_days_le_28f"] == 1

    chill = compute_chill_metrics([-2.0, 4.0, 5.5, 11.0, 19.5, -999.0])
    # Weinberger [0..7.2]: 4.0, 5.5 -> 2; <7.2: -2.0, 4.0, 5.5 -> 3; Utah: 0 + 1.0 + 1.0 + 0.5 - 1.0 = 1.5
    assert chill["valid_hours"] == 5
    assert chill["weinberger_chill_hours_0_to_7p2c"] == 2
    assert chill["hours_below_7p2c"] == 3
    assert chill["utah_chill_units"] == 1.5

    # 2. PSL EDDI Esri ASCII decoder (preserving canonical (224, 464) header geometry & N->S axis)
    # Build a full (224, 464) CONUS synthetic Esri ASCII grid with -9999 ocean mask
    nrows, ncols = 224, 464
    eddi_synth = np.full((nrows, ncols), -9999.0, dtype=float)
    eddi_synth[40:180, 60:400] = 0.25
    eddi_synth[60:110, 140:260] = 1.45  # ED1 flash-drought core
    eddi_synth[70:90, 160:210] = 2.05   # ED3 peak core
    header = "\n".join([
        f"ncols         {ncols}",
        f"nrows         {nrows}",
        "xllcorner     -125.0",
        "yllcorner     25.0",
        "cellsize      0.125",
        "NODATA_value  -9999",
    ])
    body = "\n".join(" ".join(f"{v:.2f}" if v > -9000 else "-9999" for v in row) for row in eddi_synth)
    eddi_parsed = parse_eddi_esri_ascii(header + "\n" + body, expected_shape=(224, 464))
    assert eddi_parsed["eddi"].shape == (224, 464)
    assert eddi_parsed["lats_desc"][0] > eddi_parsed["lats_desc"][-1]
    assert abs(float(eddi_parsed["lats_desc"][-1]) - 25.0625) < 1e-6
    assert abs(float(eddi_parsed["lons_asc"][0]) - (-124.9375)) < 1e-6
    assert eddi_parsed["valid_cells"] == 140 * 340 and eddi_parsed["pct_ed3_ge_2p0"] > 2.0

    # 3. USDM cumulative -> disjoint + Shapely crop polygon overlap + EDDI compound stress
    usdm_conus = usdm_cumulative_to_disjoint_pct({
        "None": 41.85, "D0": 58.15, "D1": 37.83, "D2": 17.76, "D3": 8.16, "D4": 2.88,
    })
    assert usdm_conus["D0_only"] == 20.32

    from shapely.geometry import box
    corn_belt = box(-96.0, 40.0, -90.0, 44.0)  # 6x4 = 24 deg^2
    nested_dm = {
        0: box(-96.0, 40.0, -92.0, 44.0),  # 16/24 = 66.67% D0+
        1: box(-96.0, 40.0, -94.0, 44.0),  # 8/24  = 33.33% D1+
        2: box(-96.0, 40.0, -95.0, 44.0),  # 4/24  = 16.67% D2+
    }
    crop_overlap = compute_crop_usdm_overlap(corn_belt, nested_dm)
    assert abs(crop_overlap["D0_only"] - 33.33) < 0.05
    assert abs(crop_overlap["D1_only"] - 16.67) < 0.05
    assert abs(crop_overlap["D2_only"] - 16.67) < 0.05
    assert abs(crop_overlap["None_only"] - 33.33) < 0.05

    crop_mask = np.zeros((nrows, ncols), dtype=bool)
    crop_mask[50:120, 150:280] = True
    usdm_d1p_mask = np.zeros((nrows, ncols), dtype=bool)
    usdm_d1p_mask[65:115, 170:240] = True
    compound = compute_eddi_usdm_compound_mask(eddi_parsed["eddi"], crop_mask, usdm_d1p_mask)
    assert compound["pct_crop_compound_flash_and_d1_plus"] > 20.0

    return {
        "gdd_mod_c": gdd_jul["modified_gdd_c"],
        "gdd_raw_c": gdd_jul["unmodified_gdd_c"],
        "utah_chill": chill["utah_chill_units"],
        "eddi_shape": eddi_parsed["eddi"].shape,
        "eddi_pct_ed1": eddi_parsed["pct_ed1_ge_1p3"],
        "crop_d0_only_pct": crop_overlap["D0_only"],
        "crop_compound_pct": compound["pct_crop_compound_flash_and_d1_plus"],
    }


if __name__ == "__main__":
    print(run_agro_drought_self_checks())
```

Verified local execution output (`Python 3.14.0` / `numpy 2.4.2` / `shapely 2.1.2`, synthetic fixtures): `{'gdd_mod_c': 41.5, 'gdd_raw_c': 44.5, 'utah_chill': 1.5, 'eddi_shape': (224, 464), 'eddi_pct_ed1': 12.61, 'crop_d0_only_pct': 33.33, 'crop_compound_pct': 34.62}`, confirming 86/50 GDD capping, Utah Chill Units, `(224, 464)` Esri ASCII `EDDI` N->S grid decoding, and disjoint `shapely` USDM + `EDDI` crop-belt overlap.

## Verification status of this file

| Item | Label | Check |
| --- | --- | --- |
| `compute_daily_gdd`, `summarize_gdd_and_frost`, & `compute_chill_metrics` | Documented (arithmetic + synthetic fixture verified) | Local Python 3.14, December 10, 2026 |
| `parse_eddi_esri_ascii` `(224, 464)` decoder & `NODATA_value` | Documented (synthetic CONUS `(224, 464)` verified) | Local Python 3.14 / `numpy 2.4.2`, December 10, 2026 |
| `compute_crop_usdm_overlap` & `compute_eddi_usdm_compound_mask` | Documented (synthetic `shapely` + grid overlap verified) | Local Python 3.14 / `shapely 2.1.2`, December 10, 2026 |
| Live NASA POWER `AG`, PSL `EDDI`, & USDM CSV downloads | Documented (Dec 8 checks preserved in sibling ref) | See [agro-drought-sources.md](agro-drought-sources.md) |
