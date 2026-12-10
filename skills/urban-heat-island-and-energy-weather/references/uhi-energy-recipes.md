# Urban Heat Island, RTMA Error Bars, and Energy Degree-Day Recipes

Standalone Python recipes (`stdlib` + `numpy` + `xarray`) for parsing pipe-delimited (`|`) NOAA CPC fuel-weighted `HDD`/`CDD` (`65 °F` base) tables, computing multi-base `CDD65` / `CDD18C` / `CDD22C` energy sensitivity, decoding NOAA NCEI `USW00094728.csv` multi-base daily normals (`°F-d` direct decimal & `'X'` zero flags), handling `cfgrib` `t2m` vs. `u10/v10` dataset splits on **NOAA RTMA `2.5 km`** `2dvaranl`/`2dvarerr` slices with quadrature uncertainty significance tests, and quantifying nocturnal UHI (`ΔT_min` vs. `ΔT_max`) from paired IEM ASOS stations. See [UHI and energy weather sources](uhi-energy-sources.md) for verified December 2026 checks and checksums.

## 1. CPC fuel-weighted HDD/CDD (`65 °F` base) parser & multi-base calculator

NOAA CPC weighted degree-day files (`Population`, `UtilityGas`, `Electricity`, `StatesCONUS`) are **pipe-delimited (`|`)**, `base 65 °F` ASCII tables where the same weather produces dramatically different CONUS heating totals across fuel mixes (`UtilityGas = 16` vs. `Population = 14` vs. `Electricity = 9` on Dec 6, 2026). Always separate U.S. `65 °F` (`18.33 °C`) degree days from European `18.0 °C` / `22.0 °C` baselines.

```python
import csv
import io
import math


def parse_cpc_weighted_dd_pipe(text, target_region="CONUS", target_date=None):
    """Parse pipe-delimited (|) CPC weighted HDD/CDD ASCII table for a region and date."""
    header = None
    rows = []
    for raw_ln in text.splitlines():
        ln = raw_ln.strip()
        if not ln or "|" not in ln:
            continue
        parts = [p.strip() for p in ln.split("|")]
        if header is None and parts[0].lower() in ("region", "state"):
            header = parts
            continue
        if header is not None and len(parts) == len(header):
            rows.append(dict(zip(header, parts)))

    if header is None:
        raise ValueError("No pipe-delimited Region|YYYYMMDD header found in CPC degree-day file")

    date_cols = header[1:]
    chosen_date = target_date or date_cols[-1]
    if chosen_date not in date_cols:
        raise KeyError(f"Date {chosen_date!r} not present in CPC columns (tail={date_cols[-1]!r})")

    for rec in rows:
        if rec[header[0]].upper() == target_region.upper():
            raw_val = rec[chosen_date].strip()
            return {
                "region": rec[header[0]],
                "date": chosen_date,
                "value": float(raw_val) if raw_val != "" else None,
                "n_date_cols": len(date_cols),
            }
    raise KeyError(f"Region {target_region!r} not found in CPC degree-day table")


def compute_hdd_cdd(tmax, tmin, base=65.0):
    """Compute Heating and Cooling Degree Days from daily max/min temperatures."""
    tmean = 0.5 * (float(tmax) + float(tmin))
    return {
        "tmean": tmean,
        "hdd": max(0.0, float(base) - tmean),
        "cdd": max(0.0, tmean - float(base)),
    }


def compute_multibase_cdd_sensitivity(tmax_f_seq, tmin_f_seq):
    """Compare U.S. CDD65 (degF-d) against European CDD18C and CDD22C (degC-d)."""
    cdd65_f = 0.0
    cdd18_c = 0.0
    cdd22_c = 0.0
    n_days = 0
    for tx_f, tn_f in zip(tmax_f_seq, tmin_f_seq):
        n_days += 1
        cdd65_f += compute_hdd_cdd(tx_f, tn_f, base=65.0)["cdd"]
        tx_c = (float(tx_f) - 32.0) * 5.0 / 9.0
        tn_c = (float(tn_f) - 32.0) * 5.0 / 9.0
        cdd18_c += compute_hdd_cdd(tx_c, tn_c, base=18.0)["cdd"]
        cdd22_c += compute_hdd_cdd(tx_c, tn_c, base=22.0)["cdd"]
    return {
        "days": n_days,
        "cdd65_f_days": round(cdd65_f, 1),
        "cdd18c_c_days": round(cdd18_c, 1),
        "cdd22c_c_days": round(cdd22_c, 1),
    }


def compute_weighted_regional_dd(region_values, weights):
    """Compute population-, gas-, or electricity-weighted degree-day index."""
    total_w = sum(float(weights[k]) for k in region_values)
    if total_w <= 0.0:
        raise ValueError("Sum of regional weights must be positive")
    return round(sum(float(region_values[k]) * float(weights[k]) for k in region_values) / total_w, 2)
```

## 2. NCEI `USW00094728.csv` multi-base daily normals parser (`°F-d` & `'X'` flag)

Unlike raw GHCN-Daily station temperatures (`0.1 °C` tenths), NCEI 1991–2020 daily normals CSVs (`USW00094728.csv`, `366` rows) store `DLY-HTDD-NORMAL` / `BASE40..72` and `DLY-CLDD-NORMAL` / `BASE40..72` **directly in decimal `°F-days`**—never divide by `10`. Also honor `meas_flag_* = 'X'` (exact climatological zero `0.0`) and trap `-7777` / `-9999` sentinels.

```python
NCEI_DD_COLUMNS = (
    "DLY-HTDD-NORMAL",
    "DLY-HTDD-BASE60",
    "DLY-HTDD-BASE55",
    "DLY-CLDD-NORMAL",
    "DLY-CLDD-BASE70",
    "DLY-CLDD-BASE72",
)


def parse_ncei_daily_dd_normals(csv_text, date_mmdd=None, cols=NCEI_DD_COLUMNS):
    """Parse NCEI 1991-2020 daily multi-base degree-day normals (direct degF-days, not tenths)."""
    reader = csv.DictReader(io.StringIO(csv_text))
    records = []
    for rec in reader:
        dt_val = (rec.get("DATE") or "").strip()
        if date_mmdd is not None and dt_val != date_mmdd:
            continue
        parsed_cols = {}
        for col in cols:
            if col not in rec:
                continue
            raw = (rec.get(col) or "").strip()
            comp_flag = (rec.get(f"comp_flag_{col}") or "").strip() or None
            meas_flag = (rec.get(f"meas_flag_{col}") or "").strip() or None
            if raw == "":
                val, status = None, "empty"
            else:
                num = float(raw)
                if num in (-7777.0, -9999.0, -8888.0, -6666.0):
                    val, status = None, f"sentinel_{int(num)}"
                elif meas_flag == "X":
                    val, status = 0.0, "exact_zero_flag_X"
                else:
                    val, status = num, "valid_degF_days"
            parsed_cols[col] = {
                "value": val,
                "status": status,
                "comp_flag": comp_flag,
                "meas_flag": meas_flag,
            }
        records.append({
            "station": (rec.get("STATION") or "").strip(),
            "name": (rec.get("NAME") or "").strip(),
            "date": dt_val,
            "degree_days": parsed_cols,
        })
    return records
```

## 3. `RTMA 2.5 km` `anl`/`err` UHI differential, `cfgrib` split guard & ASOS `ΔT_min`

When bundling `:TMP:2 m above ground:` with `:UGRD:10 m above ground:` in NOAA `RTMA` (`2dvaranl_ndfd.grb2_wexp`), `cfgrib.open_datasets()` returns **two separate datasets** (`t2m` is not inside the `u10/v10` dataset). Always select `next(ds for ds in dsets if "t2m" in ds)`, pair `2dvaranl` with `2dvarerr` (`±K` analysis error), and test $|T_{\text{urban}} - T_{\text{rural}}|$ against the quadrature uncertainty $\sigma_{\Delta T} = \sqrt{\sigma_u^2 + \sigma_r^2}$ before claiming weak UHI signals.

```python
import xarray as xr


def parse_rtma_idx(idx_text):
    """Parse NOMADS RTMA *.grb2_wexp.idx lines into HTTP Range headers."""
    lines = [ln.strip() for ln in idx_text.splitlines() if ln.strip()]
    entries = []
    for ln in lines:
        parts = ln.split(":")
        if len(parts) < 6:
            continue
        entries.append({
            "msg": int(parts[0]),
            "start": int(parts[1]),
            "date": parts[2],
            "var": parts[3],
            "level": parts[4],
            "fcst": ":".join(parts[5:]).rstrip(":"),
        })
    for i, rec in enumerate(entries):
        if i + 1 < len(entries):
            rec["end"] = entries[i + 1]["start"] - 1
            rec["range_header"] = f"bytes={rec['start']}-{rec['end']}"
        else:
            rec["end"] = None
            rec["range_header"] = f"bytes={rec['start']}-"
    return entries


def extract_rtma_variable(datasets, var_name="t2m"):
    """Safely locate t2m or u10/v10 across cfgrib.open_datasets() level-split list."""
    try:
        return next(ds[var_name] for ds in datasets if var_name in ds.data_vars)
    except StopIteration as exc:
        available = [list(ds.data_vars) for ds in datasets]
        raise KeyError(f"Variable {var_name!r} not found across split RTMA datasets: {available}") from exc


def evaluate_rtma_uhi_significance(t_urban_c, err_urban_k, t_rural_c, err_rural_k):
    """Test urban-rural RTMA 2m temperature contrast against quadrature 2dvarerr noise."""
    delta = float(t_urban_c) - float(t_rural_c)
    sigma_diff = math.hypot(float(err_urban_k), float(err_rural_k))
    snr = abs(delta) / sigma_diff if sigma_diff > 0.0 else math.inf
    return {
        "delta_t_c": round(delta, 2),
        "sigma_diff_k": round(sigma_diff, 2),
        "snr": round(snr, 2),
        "exceeds_1sigma": snr > 1.0,
        "exceeds_2sigma": snr > 2.0,
    }


def compute_paired_asos_uhi(csv_text, urban_id, rural_id):
    """Compute nocturnal (Delta T_min), daytime (Delta T_max), and CDD65 uplift from paired ASOS CSV."""
    daily = {urban_id: {}, rural_id: {}}
    skipped_missing = 0
    reader = csv.DictReader(io.StringIO(csv_text))
    for rec in reader:
        stn = (rec.get("station") or "").strip()
        if stn not in daily:
            continue
        raw_t = (rec.get("tmpf") or "").strip()
        if raw_t in ("", "M", "T", "null", "NULL"):
            skipped_missing += 1
            continue
        temp_f = float(raw_t)
        day_str = (rec.get("valid") or "").strip()[:10]
        if len(day_str) != 10:
            continue
        daily[stn].setdefault(day_str, []).append(temp_f)

    shared_days = sorted(set(daily[urban_id]).intersection(daily[rural_id]))
    if not shared_days:
        raise ValueError(f"No shared valid days between {urban_id} and {rural_id}")

    u_mins, u_maxs, r_mins, r_maxs = [], [], [], []
    u_cdd65 = r_cdd65 = 0.0
    for d in shared_days:
        ut_min, ut_max = min(daily[urban_id][d]), max(daily[urban_id][d])
        rt_min, rt_max = min(daily[rural_id][d]), max(daily[rural_id][d])
        u_mins.append(ut_min); u_maxs.append(ut_max)
        r_mins.append(rt_min); r_maxs.append(rt_max)
        u_cdd65 += compute_hdd_cdd(ut_max, ut_min, base=65.0)["cdd"]
        r_cdd65 += compute_hdd_cdd(rt_max, rt_min, base=65.0)["cdd"]

    d_tmin_f = (sum(u_mins) - sum(r_mins)) / len(shared_days)
    d_tmax_f = (sum(u_maxs) - sum(r_maxs)) / len(shared_days)
    uplift_pct = ((u_cdd65 - r_cdd65) / r_cdd65 * 100.0) if r_cdd65 > 0.0 else None
    return {
        "shared_days": len(shared_days),
        "skipped_missing_obs": skipped_missing,
        "delta_tmin_f": round(d_tmin_f, 2),
        "delta_tmin_c": round(d_tmin_f * 5.0 / 9.0, 2),
        "delta_tmax_f": round(d_tmax_f, 2),
        "delta_tmax_c": round(d_tmax_f * 5.0 / 9.0, 2),
        "urban_cdd65": round(u_cdd65, 1),
        "rural_cdd65": round(r_cdd65, 1),
        "cdd65_uplift_pct": round(uplift_pct, 1) if uplift_pct is not None else None,
    }


def fetch_rtma_anl_err_cfgrib(anl_grib_path, err_grib_path):
    """open RTMA anl + err via cfgrib."""
    import cfgrib

    anl_dsets = cfgrib.open_datasets(anl_grib_path)
    err_dsets = cfgrib.open_datasets(err_grib_path)
    return {
        "t2m_k": extract_rtma_variable(anl_dsets, "t2m"),
        "t2m_err_k": extract_rtma_variable(err_dsets, "t2m"),
    }
```

## 4. Executed synthetic verification demo

```python
def run_uhi_energy_self_checks():
    # 1. CPC pipe-delimited fuel-weighted HDD (Dec 6, 2026 CONUS verified totals)
    cpc_gas = "Heating Degree Day Data\nWeights: UtilityGas\nRegion|20261205|20261206\nCONUS|15|16\n"
    cpc_pop = "Region|20261205|20261206\nCONUS|13|14\n"
    cpc_ele = "Region|20261205|20261206\nCONUS|8|9\n"
    gas_hdd = parse_cpc_weighted_dd_pipe(cpc_gas, "CONUS", "20261206")["value"]
    pop_hdd = parse_cpc_weighted_dd_pipe(cpc_pop, "CONUS", "20261206")["value"]
    ele_hdd = parse_cpc_weighted_dd_pipe(cpc_ele, "CONUS", "20261206")["value"]
    assert (gas_hdd, pop_hdd, ele_hdd) == (16.0, 14.0, 9.0)

    reg_hdd = {"North": 25.0, "South": 5.0}
    gas_mix = compute_weighted_regional_dd(reg_hdd, {"North": 0.70, "South": 0.30})
    ele_mix = compute_weighted_regional_dd(reg_hdd, {"North": 0.25, "South": 0.75})
    assert gas_mix == 19.0 and ele_mix == 10.0

    # 2. NCEI USW00094728.csv daily normals (direct degF-days + 'X' exact-zero flag)
    ncei_daily_csv = (
        'STATION,NAME,DATE,DLY-HTDD-NORMAL,DLY-HTDD-BASE60,DLY-HTDD-BASE55,DLY-CLDD-NORMAL,meas_flag_DLY-CLDD-NORMAL,DLY-CLDD-BASE70,DLY-CLDD-BASE72\n'
        'USW00094728,"NEW YORK CNTRL PK TWR, NY US",12-08,23.9,18.9,14.1,0.0,X,0.0,0.0\n'
        'USW00094728,"NEW YORK CNTRL PK TWR, NY US",07-15,0.0,0.0,0.0,12.8,,7.9,6.1\n'
    )
    dec8 = parse_ncei_daily_dd_normals(ncei_daily_csv, date_mmdd="12-08")[0]
    jul15 = parse_ncei_daily_dd_normals(ncei_daily_csv, date_mmdd="07-15")[0]
    assert dec8["degree_days"]["DLY-HTDD-NORMAL"]["value"] == 23.9
    assert dec8["degree_days"]["DLY-CLDD-NORMAL"]["status"] == "exact_zero_flag_X"
    assert jul15["degree_days"]["DLY-CLDD-NORMAL"]["value"] == 12.8
    assert jul15["degree_days"]["DLY-CLDD-BASE72"]["value"] == 6.1

    # 3. RTMA .idx parser + cfgrib level-split guard + anl/err quadrature significance (NYC vs MGJ & PHX vs CGZ)
    import numpy as np
    rtma_idx = "\n".join([
        "1:0:d=2026120812:TMP:2 m above ground:anl:",
        "2:17789150:d=2026120812:UGRD:10 m above ground:anl:",
    ])
    rtma_recs = parse_rtma_idx(rtma_idx)
    assert rtma_recs[0]["range_header"] == "bytes=0-17789149" and rtma_recs[1]["var"] == "UGRD"

    ds_2m = xr.Dataset({"t2m": (("y", "x"), np.array([[277.86, 273.96]]))})
    ds_10m = xr.Dataset({"u10": (("y", "x"), np.array([[3.32, 3.41]]))})
    t2m_da = extract_rtma_variable([ds_10m, ds_2m], "t2m")
    assert float(t2m_da.values[0, 0]) == 277.86

    rtma_nyc = evaluate_rtma_uhi_significance(4.71, 1.02, 0.81, 1.23)
    rtma_phx = evaluate_rtma_uhi_significance(8.17, 1.21, 8.62, 1.63)
    assert rtma_nyc["delta_t_c"] == 3.90 and rtma_nyc["exceeds_2sigma"] is True
    assert rtma_phx["delta_t_c"] == -0.45 and rtma_phx["exceeds_1sigma"] is False

    # 4. Paired urban vs rural ASOS nocturnal Delta T_min + 'M' missing screening + multi-base CDD sensitivity
    asos_csv = "\n".join([
        "station,valid,tmpf",
        "NYC,2026-07-15 04:51,69.87",
        "NYC,2026-07-15 14:51,83.13",
        "NYC,2026-07-15 15:51,M",
        "MGJ,2026-07-15 04:54,62.23",
        "MGJ,2026-07-15 14:54,82.90",
    ])
    asos_uhi = compute_paired_asos_uhi(asos_csv, "NYC", "MGJ")
    mb_nyc = compute_multibase_cdd_sensitivity([83.13], [69.87])
    assert mb_nyc == {"days": 1, "cdd65_f_days": 11.5, "cdd18c_c_days": 6.7, "cdd22c_c_days": 2.7}
    assert asos_uhi["skipped_missing_obs"] == 1
    assert asos_uhi["delta_tmin_f"] == 7.64 and asos_uhi["delta_tmin_c"] == 4.24
    assert asos_uhi["delta_tmax_f"] == 0.23 and asos_uhi["delta_tmax_c"] == 0.13
    assert asos_uhi["cdd65_uplift_pct"] == 52.0

    return {
        "cpc_gas_pop_ele_hdd": (gas_hdd, pop_hdd, ele_hdd),
        "ncei_dec8_htdd": dec8["degree_days"]["DLY-HTDD-NORMAL"]["value"],
        "rtma_nyc_delta_c": rtma_nyc["delta_t_c"],
        "rtma_nyc_snr": rtma_nyc["snr"],
        "rtma_phx_snr": rtma_phx["snr"],
        "asos_delta_tmin_c": asos_uhi["delta_tmin_c"],
        "asos_cdd65_uplift_pct": asos_uhi["cdd65_uplift_pct"],
    }


if __name__ == "__main__":
    print(run_uhi_energy_self_checks())
```

Verified local execution output (`Python 3.14.0` / `numpy 2.4.2` / `xarray 2026.2.0`, synthetic fixtures): `{'cpc_gas_pop_ele_hdd': (16.0, 14.0, 9.0), 'ncei_dec8_htdd': 23.9, 'rtma_nyc_delta_c': 3.9, 'rtma_nyc_snr': 2.44, 'rtma_phx_snr': 0.22, 'asos_delta_tmin_c': 4.24, 'asos_cdd65_uplift_pct': 52.0}`, confirming pipe-delimited CPC fuel-weighted HDD parsing, NCEI `°F-d` & `'X'` zero-flag decoding, RTMA `cfgrib` split extraction + `2dvarerr` quadrature SNR significance, and paired ASOS nocturnal `ΔT_min` UHI calculation.

## Verification status of this file

| Item | Label | Check |
| --- | --- | --- |
| `parse_cpc_weighted_dd_pipe`, `compute_hdd_cdd`, & `compute_multibase_cdd_sensitivity` | Documented (Dec 6 CONUS totals & arithmetic verified) | Local Python 3.14, December 10, 2026 |
| `parse_ncei_daily_dd_normals` (`USW00094728.csv` `'X'` flag) | Documented (synthetic fixture matching Dec 8 NYC normals) | Local Python 3.14, December 10, 2026 |
| `extract_rtma_variable`, `evaluate_rtma_uhi_significance`, & `compute_paired_asos_uhi` | Documented (synthetic `xarray` split + NYC/PHX/MGJ verified) | Local Python 3.14 / `xarray 2026.2.0`, December 10, 2026 |
| `fetch_rtma_anl_err_cfgrib` live GRIB2 decode | Documented, Replay pending | `ast.parse` verified (`cfgrib`/`eccodes` absent locally; Dec 8 decode in [uhi-energy-sources.md](uhi-energy-sources.md)) |
