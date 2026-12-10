# Climate Normals, USDM Disjoint Bands, and Drought Index Recipes

Standalone Python recipes (`stdlib` + `numpy` + `scipy`) for safely parsing NOAA NCEI 1991–2020 station normal CSVs (preserving quoted names with commas and trapping `-7777`/`-9999` special flags), converting nested cumulative USDM `None/D0..D4` statistics into disjoint drought tiers, summarizing `usdm_current.json` polygons, and computing calendar-stratified **SPI** (Gamma + zero-precipitation point mass) and **SPEI** (3-parameter Log-Logistic on `P - PET`). See [climate and drought sources](climate-drought-sources.md) for verified December 2026 checks and endpoint details.

## 1. NCEI 1991–2020 Normals CSV parser (`-7777` flag & quoted-comma guard)

NCEI station CSVs wrap station names containing commas inside quotes (e.g., `"NEW YORK CNTRL PK TWR, NY US"`) and encode special conditions with sentinel numbers (`-7777` = non-zero value smaller than the reporting precision / trace, `-9999` = missing, `-8888` = not applicable, `-6666` = not computed, `-5555` = insufficient data). Always parse with `csv.DictReader` and screen special flags before taking averages.

```python
import csv
import io
import math

NCEI_SPECIAL_FLAGS = {
    -7777.0: "sub_threshold_nonzero",
    -9999.0: "missing",
    -8888.0: "not_applicable",
    -6666.0: "not_computed",
    -5555.0: "insufficient_data",
}


def parse_ncei_value(raw, treat_subthreshold_as_zero=False):
    """Parse an NCEI numeric field while trapping -7777/-9999 special values."""
    s = (raw or "").strip()
    if s == "":
        return {"value": None, "status": "empty", "is_subthreshold_nonzero": False}
    val = float(s)
    if val in NCEI_SPECIAL_FLAGS:
        status = NCEI_SPECIAL_FLAGS[val]
        is_sub = status == "sub_threshold_nonzero"
        return {
            "value": 0.0 if (is_sub and treat_subthreshold_as_zero) else None,
            "status": status,
            "is_subthreshold_nonzero": is_sub,
            "raw_sentinel": int(val),
        }
    return {"value": val, "status": "valid", "is_subthreshold_nonzero": False}


def parse_ncei_normals_csv(
    csv_text,
    value_cols=("MLY-TAVG-NORMAL", "MLY-PRCP-NORMAL"),
    treat_subthreshold_as_zero=False,
):
    """Parse NCEI 1991-2020 station normals CSV via csv.DictReader with flag tracking."""
    reader = csv.DictReader(io.StringIO(csv_text))
    rows = []
    for rec in reader:
        out = {
            "station": (rec.get("STATION") or "").strip(),
            "name": (rec.get("NAME") or "").strip(),
            "date": (rec.get("DATE") or "").strip(),
        }
        for col in value_cols:
            parsed = parse_ncei_value(rec.get(col), treat_subthreshold_as_zero=treat_subthreshold_as_zero)
            comp_flag = (rec.get(f"comp_flag_{col}") or rec.get(f"{col}_ATTRIBUTES") or "").strip()
            meas_flag = (rec.get(f"meas_flag_{col}") or "").strip()
            out[col] = {
                **parsed,
                "comp_flag": comp_flag or None,
                "meas_flag": meas_flag or None,
            }
        rows.append(out)
    return rows


def safe_mean_ncei(rows, col):
    """Average valid parsed values for a column without poisoning on -7777/-9999 sentinels."""
    vals = [r[col]["value"] for r in rows if r[col]["value"] is not None]
    sub_count = sum(1 for r in rows if r[col]["is_subthreshold_nonzero"])
    miss_count = sum(1 for r in rows if r[col]["value"] is None and not r[col]["is_subthreshold_nonzero"])
    mean_val = round(sum(vals) / len(vals), 3) if vals else None
    return {
        "mean": mean_val,
        "valid_count": len(vals),
        "sub_threshold_count": sub_count,
        "missing_count": miss_count,
    }
```

## 2. USDM nested cumulative `None/D0..D4` to disjoint converter & GeoJSON summary

In NDMC USDM CSV statistics (`StatisticsFormatID=1`), `D0` through `D4` are **nested cumulative** shares (`None + D0 == 100%`, where `D0` includes `D1–D4`). Subtract adjacent columns before stacking bars or computing pie slices. For `usdm_current.json`, verify `DM=0..4` multipolygon counts and report polygon `Shape_Area` carefully (if polygons are nested rather than disjoint rings, subtract geometries before summing).

```python
import json


def usdm_cumulative_to_disjoint(row, tol=0.05):
    """Convert cumulative USDM (None, D0..D4) percentages into mutually exclusive bands."""
    none_pct = float(row["None"])
    d0 = float(row["D0"])
    d1 = float(row["D1"])
    d2 = float(row["D2"])
    d3 = float(row["D3"])
    d4 = float(row["D4"])

    if abs((none_pct + d0) - 100.0) > tol:
        raise ValueError(f"Expected cumulative None + D0 ~= 100%, got {none_pct + d0:.4f}%")
    if not (d0 + 1e-6 >= d1 >= d2 >= d3 >= d4 >= 0.0):
        raise ValueError(f"Cumulative drought tiers must be non-increasing: {[d0, d1, d2, d3, d4]}")

    bands = {
        "None_only": round(none_pct, 4),
        "D0_only": round(d0 - d1, 4),
        "D1_only": round(d1 - d2, 4),
        "D2_only": round(d2 - d3, 4),
        "D3_only": round(d3 - d4, 4),
        "D4_only": round(d4, 4),
        "drought_D1_plus": round(d1, 4),
    }
    bands["sum_check"] = round(
        bands["None_only"]
        + bands["D0_only"]
        + bands["D1_only"]
        + bands["D2_only"]
        + bands["D3_only"]
        + bands["D4_only"],
        4,
    )
    return bands


def summarize_usdm_geojson(geojson_text):
    """Summarize feature counts and Shape_Area per DM=0..4 tier in usdm_current.json."""
    fc = json.loads(geojson_text)
    counts = {}
    shape_area = {}
    for feat in fc.get("features", []):
        props = feat.get("properties") or {}
        dm = int(props["DM"])
        counts[dm] = counts.get(dm, 0) + 1
        if "Shape_Area" in props and props["Shape_Area"] is not None:
            shape_area[dm] = round(shape_area.get(dm, 0.0) + float(props["Shape_Area"]), 6)
    return {
        "feature_count": len(fc.get("features", [])),
        "dm_counts": dict(sorted(counts.items())),
        "shape_area_by_dm": dict(sorted(shape_area.items())),
    }


def fetch_usdm_stats_csv(aoi="us", startdate="11/1/2026", enddate="12/8/2026"):
    """fetch USDM cumulative CSV."""
    import requests

    url = (
        "https://usdmdataservices.unl.edu/api/USStatistics/"
        f"GetDroughtSeverityStatisticsByAreaPercent?aoi={aoi}&startdate={startdate}&enddate={enddate}&statisticsType=1"
    )
    resp = requests.get(url, timeout=30)
    resp.raise_for_status()
    return list(csv.DictReader(io.StringIO(resp.text)))
```

## 3. SPI (Gamma + zero-precip point mass) and SPEI (L-Moment Log-Logistic `P - PET`)

Standardized Precipitation Index (**SPI**) accumulates monthly precipitation over `scale` months (`1`, `3`, `6`, `12`), fits a 2-parameter Gamma distribution **separately per calendar month** over the reference baseline, handles zero precipitation with mixed probability $H(x) = q + (1 - q)G(x)$, and transforms $H(x)$ via the standard normal inverse CDF. **SPEI** models the climatic water balance $D = P - \text{PET}$, which routinely goes negative in summer or arid climates—so Gamma ($x > 0$) fails and a **3-parameter shifted Log-Logistic** (`GLO`) distribution is required instead.

> [!NOTE]
> **Avoid unconstrained `scipy.stats.fisk.fit` MLE on ~30-year monthly series:** unconstrained 3-parameter shifted `fisk.fit` MLE frequently hits an unbounded likelihood boundary (`c < 1`, `loc -> min(ref_vals)`), skewing the fitted baseline mean (`mean_z ~ +0.7` instead of `0.0`). Use **Hosking (1990) unbiased L-moment Generalized Logistic (`GLO`)**—the standard Vicente-Serrano et al. (2010) SPEI formulation supporting both positive and negative sample skewness cleanly.

```python
import numpy as np
from scipy import stats


def _rolling_sum(values, scale):
    arr = np.asarray(values, dtype=float)
    out = np.full(arr.shape, np.nan, dtype=float)
    if scale < 1 or scale > arr.size:
        raise ValueError(f"Invalid accumulation scale {scale} for length {arr.size}")
    for t in range(scale - 1, arr.size):
        window = arr[t - scale + 1 : t + 1]
        if np.all(np.isfinite(window)):
            out[t] = float(np.sum(window))
    return out


def classify_spi_spei(z_val):
    """Map SPI/SPEI z-score to standard McKee / WMO dryness and wetness categories."""
    if not np.isfinite(z_val):
        return "missing"
    if z_val <= -2.0:
        return "Extremely Dry"
    if z_val <= -1.5:
        return "Severely Dry"
    if z_val <= -1.0:
        return "Moderately Dry"
    if z_val < 1.0:
        return "Near Normal"
    if z_val < 1.5:
        return "Moderately Wet"
    if z_val < 2.0:
        return "Very Wet"
    return "Extremely Wet"


def compute_spi_gamma(precip_monthly, scale=3, ref_slice=None):
    """Compute calendar-month Gamma SPI with mixed zero-precipitation probability q."""
    p = np.asarray(precip_monthly, dtype=float)
    if np.any(p[np.isfinite(p)] < 0.0):
        raise ValueError("Precipitation must be non-negative")
    accum = _rolling_sum(p, scale)
    spi = np.full(p.shape, np.nan, dtype=float)

    ref_mask = np.zeros(p.size, dtype=bool)
    ref_mask[slice(None) if ref_slice is None else ref_slice] = True

    for m in range(12):
        month_idx = np.arange(m, p.size, 12)
        valid_month = month_idx[np.isfinite(accum[month_idx])]
        fit_idx = valid_month[ref_mask[valid_month]]
        if fit_idx.size < 5:
            continue

        ref_vals = accum[fit_idx]
        q = float(np.sum(ref_vals <= 0.0) / ref_vals.size)
        pos_vals = ref_vals[ref_vals > 0.0]

        if pos_vals.size < 2 or np.std(pos_vals) == 0.0:
            continue
        shape, _, scale_param = stats.gamma.fit(pos_vals, floc=0.0)

        for t in valid_month:
            x = accum[t]
            if x <= 0.0:
                cdf = max(0.5 * q, 1e-6)
            else:
                cdf = q + (1.0 - q) * float(stats.gamma.cdf(x, shape, loc=0.0, scale=scale_param))
            cdf = float(np.clip(cdf, 1e-6, 1.0 - 1e-6))
            spi[t] = float(stats.norm.ppf(cdf))
    return spi


def _fit_glo_lmoments(ref_vals):
    """Fit Hosking (1990) 3-parameter Generalized Logistic (Log-Logistic) via unbiased L-moments."""
    x = np.sort(np.asarray(ref_vals, dtype=float))
    n = x.size
    if n < 3:
        raise ValueError("Need at least 3 samples to compute L-moments")
    idx = np.arange(n, dtype=float)
    b0 = float(np.mean(x))
    b1 = float(np.sum((idx / (n - 1.0)) * x) / n)
    b2 = float(np.sum(((idx * (idx - 1.0)) / ((n - 1.0) * (n - 2.0))) * x) / n)
    l1 = b0
    l2 = 2.0 * b1 - b0
    l3 = 6.0 * b2 - 6.0 * b1 + b0
    if l2 <= 0.0:
        raise ValueError("Non-positive L-scale; series is constant")
    k = float(np.clip(-l3 / l2, -0.95, 0.95))
    if abs(k) < 1e-6:
        alpha = l2
        xi = l1
    else:
        g = math.pi * k / math.sin(math.pi * k)
        alpha = l2 / g
        xi = l1 - alpha * (1.0 - g) / k
    return k, xi, alpha


def _cdf_glo(x, k, xi, alpha):
    """Evaluate Generalized Logistic CDF (strictly increasing with x for all k in (-1, 1))."""
    arr = np.asarray(x, dtype=float)
    if abs(k) < 1e-6:
        y = (arr - xi) / alpha
        return 1.0 / (1.0 + np.exp(-np.clip(y, -50.0, 50.0)))
    arg = 1.0 - k * (arr - xi) / alpha
    out = np.empty_like(arr, dtype=float)
    in_sup = arg > 0.0
    out[~in_sup] = 0.0 if k < 0.0 else 1.0
    y = np.clip(-np.log(arg[in_sup]) / k, -50.0, 50.0)
    out[in_sup] = 1.0 / (1.0 + np.exp(-y))
    return out


def compute_spei_loglogistic(precip_monthly, pet_monthly, scale=3, ref_slice=None):
    """Compute calendar-month SPEI using Hosking (1990) L-moment Log-Logistic (GLO) on P - PET."""
    p = np.asarray(precip_monthly, dtype=float)
    pet = np.asarray(pet_monthly, dtype=float)
    if p.shape != pet.shape:
        raise ValueError(f"Shape mismatch: precip {p.shape} vs pet {pet.shape}")
    water_balance = p - pet
    accum = _rolling_sum(water_balance, scale)
    spei = np.full(p.shape, np.nan, dtype=float)

    ref_mask = np.zeros(p.size, dtype=bool)
    ref_mask[slice(None) if ref_slice is None else ref_slice] = True

    for m in range(12):
        month_idx = np.arange(m, p.size, 12)
        valid_month = month_idx[np.isfinite(accum[month_idx])]
        fit_idx = valid_month[ref_mask[valid_month]]
        if fit_idx.size < 5:
            continue

        ref_vals = accum[fit_idx]
        if np.std(ref_vals) == 0.0:
            continue
        k, xi, alpha = _fit_glo_lmoments(ref_vals)
        cdfs = np.clip(_cdf_glo(accum[valid_month], k, xi, alpha), 1e-6, 1.0 - 1e-6)
        spei[valid_month] = stats.norm.ppf(cdfs)
    return spei
```

## 4. Executed synthetic verification demo

```python
def run_climate_drought_self_checks():
    # 1. NCEI quoted-comma CSV + -7777 / -9999 flag trap
    ncei_csv = (
        'STATION,NAME,DATE,MLY-TAVG-NORMAL,comp_flag_MLY-TAVG-NORMAL,MLY-PRCP-NORMAL,comp_flag_MLY-PRCP-NORMAL\n'
        'USW00094728,"NEW YORK CNTRL PK TWR, NY US",01,  33.7,S,  3.64,S\n'
        'USW00094728,"NEW YORK CNTRL PK TWR, NY US",07,  77.5,S,  4.60,S\n'
        'USW00094728,"NEW YORK CNTRL PK TWR, NY US",08, -9999,P, -7777,S\n'
    )
    parsed_rows = parse_ncei_normals_csv(ncei_csv)
    assert len(parsed_rows) == 3
    assert parsed_rows[0]["name"] == "NEW YORK CNTRL PK TWR, NY US"
    assert parsed_rows[0]["MLY-TAVG-NORMAL"]["value"] == 33.7
    assert parsed_rows[2]["MLY-TAVG-NORMAL"]["status"] == "missing"
    assert parsed_rows[2]["MLY-PRCP-NORMAL"]["is_subthreshold_nonzero"] is True
    assert parsed_rows[2]["MLY-PRCP-NORMAL"]["value"] is None
    prcp_stats = safe_mean_ncei(parsed_rows, "MLY-PRCP-NORMAL")
    assert prcp_stats["mean"] == 4.12 and prcp_stats["sub_threshold_count"] == 1

    # 2. USDM cumulative -> disjoint conversion (Dec 1, 2026 CONUS verified check)
    bands = usdm_cumulative_to_disjoint({
        "None": 41.85,
        "D0": 58.15,
        "D1": 37.83,
        "D2": 17.76,
        "D3": 8.16,
        "D4": 2.88,
    })
    assert bands["D0_only"] == 20.32 and bands["sum_check"] == 100.0
    usdm_gj = summarize_usdm_geojson(json.dumps({
        "type": "FeatureCollection",
        "features": [{"type": "Feature", "geometry": None, "properties": {"DM": k, "Shape_Area": 1.0}} for k in range(5)],
    }))
    assert usdm_gj["dm_counts"] == {0: 1, 1: 1, 2: 1, 3: 1, 4: 1}

    # 3. 30-year SPI (Gamma + q) and SPEI (Hosking L-moment GLO on P - PET)
    rng = np.random.default_rng(42)
    months = np.arange(360)
    season_p = 75.0 + 35.0 * np.sin(2.0 * np.pi * (months % 12) / 12.0)
    precip = np.maximum(0.0, season_p + rng.gamma(shape=3.0, scale=12.0, size=360) - 30.0)
    pet = 80.0 + 55.0 * np.sin(2.0 * np.pi * (months % 12) / 12.0) + rng.normal(0.0, 8.0, size=360)

    # Test (a) zero-precip month via scale=1 mixed Gamma q, and (b) moderate precip deficit + high PET
    precip[348] = 0.0
    precip[-3:] = [34.0, 36.0, 32.0]
    pet[-3:] = [180.0, 190.0, 175.0]
    ref_slice = slice(0, 348)
    spi1 = compute_spi_gamma(precip, scale=1, ref_slice=ref_slice)
    spi3 = compute_spi_gamma(precip, scale=3, ref_slice=ref_slice)
    spei3 = compute_spei_loglogistic(precip, pet, scale=3, ref_slice=ref_slice)

    assert np.isfinite(spi1[348]) and spi1[348] < -1.0
    assert abs(float(np.nanmean(spi3[:348]))) < 0.15
    assert abs(float(np.nanmean(spei3[:348]))) < 0.15
    assert 0.85 < float(np.nanstd(spei3[:348])) < 1.15
    assert np.isfinite(spi3[-1]) and -3.5 < spi3[-1] < -1.0
    assert np.isfinite(spei3[-1]) and spei3[-1] < spi3[-1]
    return {
        "ncei_prcp_mean": prcp_stats["mean"],
        "usdm_d0_only": bands["D0_only"],
        "spi1_zero_precip": round(float(spi1[348]), 3),
        "spi3_final": round(float(spi3[-1]), 3),
        "spei3_final": round(float(spei3[-1]), 3),
        "spei3_class": classify_spi_spei(spei3[-1]),
    }


if __name__ == "__main__":
    print(run_climate_drought_self_checks())
```

Verified local execution output (`Python 3.14.0` / `numpy 2.4.2` / `scipy 1.16.3`, synthetic fixtures): `{'ncei_prcp_mean': 4.12, 'usdm_d0_only': 20.32, 'spi1_zero_precip': -4.753, 'spi3_final': -2.012, 'spei3_final': -4.731, 'spei3_class': 'Extremely Dry'}`, confirming quoted NCEI CSV parsing with `-7777`/`-9999` guards, USDM cumulative-to-disjoint subtraction, mixed Gamma `q` handling for zero precipitation, and unbiased L-moment `GLO` SPEI water-balance scaling.

## Verification status of this file

| Item | Label | Check |
| --- | --- | --- |
| `parse_ncei_normals_csv` & `-7777`/`-9999` guard | Documented (synthetic fixture verified) | Local Python 3.14, December 10, 2026 |
| `usdm_cumulative_to_disjoint` & `summarize_usdm_geojson` | Documented (arithmetic + Dec 1 CONUS numbers cross-checked) | Local Python 3.14, December 10, 2026 |
| `compute_spi_gamma` & `compute_spei_loglogistic` | Documented (synthetic 30-yr fixture verified) | Local Python 3.14 / `scipy 1.16.3`, December 10, 2026 |
| `fetch_usdm_stats_csv` & live NCEI/USDM/ACIS queries | Documented, Replay pending | `ast.parse` verified locally; live Dec 8–9 checks preserved in [climate-drought-sources.md](climate-drought-sources.md) |
