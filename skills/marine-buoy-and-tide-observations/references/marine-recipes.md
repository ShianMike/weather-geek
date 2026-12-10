# Marine buoy, wave spectra, CO-OPS tide datum, and Argo CTD recipes

Executed and syntax-verified Python recipes (`netCDF4` + `numpy` + stdlib) for parsing NOAA NDBC `realtime2` (`MM`) vs `historical/stdmet` (`99.00`/`999`/`99.0`) buoy records while retaining `VIS` units (`nmi` vs `mi`), integrating NDBC `*.data_spec` wave spectral density via trapezoidal $H_{m0} = 4\sqrt{\int S(f)\,df}$, enforcing NOAA CO-OPS `datum=NAVD` (never `NAVD88`), computing `MLLW - NAVD` offsets and non-tidal surge residuals with `q='v'` vs `q='p'` QC separation, and filtering Argo GDAC NetCDF profiles by `DATA_MODE` (`R`/`A`/`D`) and `QC == '1'` (including legacy floats lacking `PSAL`). See [marine observation sources](marine-sources.md) for verified byte digests and endpoints.

## 1. NDBC `stdmet` parser (`realtime2` `MM` vs `historical` `99.00`/`999`/`99.0`)

NDBC `realtime2/<STN>.txt` uses **`MM`** for missing observations, whereas `historical/stdmet/<STN>h<YYYY>.txt.gz` uses numeric sentinels (`999` for directions `WDIR`/`MWD` and temperatures `ATMP`/`WTMP`/`DEWP`, `99.00` for wave/wind/tide/visibility `WVHT`/`DPD`/`APD`/`WSPD`/`GST`/`VIS`/`PTDY`/`TIDE`, `9999.0` for `PRES`), and older historical files report `VIS` in `mi` instead of `nmi`. Never compute means or maxima without masking column-specific sentinels while keeping calm `0.0` valid.

```python
import json
import os
import tempfile
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode
import numpy as np
import netCDF4

NDBC_HISTORICAL_SENTINELS = {
    "WDIR": 999.0,
    "WD": 999.0,
    "MWD": 999.0,
    "WSPD": 99.0,
    "GST": 99.0,
    "WVHT": 99.0,
    "DPD": 99.0,
    "APD": 99.0,
    "PRES": 9999.0,
    "BAR": 9999.0,
    "ATMP": 999.0,
    "WTMP": 999.0,
    "DEWP": 999.0,
    "VIS": 99.0,
    "PTDY": 99.0,
    "TIDE": 99.0,
}


def parse_ndbc_stdmet(text: str) -> dict:
    """Parse NDBC realtime2 or historical stdmet text, masking MM and numeric sentinels."""
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if not lines or not lines[0].startswith("#"):
        raise ValueError("NDBC stdmet payload missing '#' header line.")

    col_names = lines[0].lstrip("#").split()
    units = {}
    data_start = 1
    if len(lines) > 1 and lines[1].startswith("#"):
        unit_tokens = lines[1].lstrip("#").split()
        units = {col_names[i]: unit_tokens[i] for i in range(min(len(col_names), len(unit_tokens)))}
        data_start = 2

    missing_counts = {c: 0 for c in col_names}
    rows = []
    for ln in lines[data_start:]:
        if ln.startswith("#"):
            continue
        parts = ln.split()
        if len(parts) < 5:
            continue
        yr = int(parts[0])
        if yr < 100:
            yr += 1900 if yr >= 70 else 2000
        mo, dy, hr = int(parts[1]), int(parts[2]), int(parts[3])
        mn = int(parts[4]) if "mm" in col_names else 0
        dt_utc = f"{yr:04d}-{mo:02d}-{dy:02d}T{hr:02d}:{mn:02d}:00Z"

        rec = {"time_utc": dt_utc}
        for i in range(4 if "mm" not in col_names else 5, min(len(col_names), len(parts))):
            col = col_names[i]
            tok = parts[i]
            if tok == "MM":
                rec[col] = None
                missing_counts[col] += 1
                continue
            val = float(tok)
            sentinel = NDBC_HISTORICAL_SENTINELS.get(col)
            if sentinel is not None and abs(val - sentinel) < 1e-6:
                rec[col] = None
                missing_counts[col] += 1
            else:
                rec[col] = val
        rows.append(rec)

    return {
        "columns": col_names,
        "units": units,
        "record_count": len(rows),
        "missing_counts": {k: v for k, v in missing_counts.items() if v > 0},
        "rows": rows,
    }
```

## 2. NDBC wave spectral density (`*.data_spec`) trapezoidal $H_{m0}$ integration

NDBC raw spectral density (`<STN>.data_spec`) lists `YYYY MM DD hh mm sep_freq S(f0) (f0) S(f1) (f1) ...`. Integrate $m_0 = \int S(f)\,df$ with `np.trapezoid` and compute $H_{m0} = 4\sqrt{m_0}$, peak period $T_p = 1/f_p$, and zero-crossing period $T_{m02} = \sqrt{m_0 / m_2}$, cross-checking against summary `WVHT` (`±0.2 m` rounding/band-limit tolerance).

```python
import re

SPEC_PAIR_RE = re.compile(r"([+-]?\d+(?:\.\d+)?|MM)\s*\(([+-]?\d+(?:\.\d+)?)\)")


def _trapz(y, x):
    fn = getattr(np, "trapezoid", None) or getattr(np, "trapz")
    return float(fn(y, x))


def parse_ndbc_data_spec_line(line: str) -> dict:
    """Parse one NDBC .data_spec row into sorted valid (freqs_hz, energy_m2_hz) arrays."""
    s = line.strip()
    if not s or s.startswith("#"):
        raise ValueError("Expected non-comment .data_spec data line.")
    hdr = s.split(None, 6)
    yr, mo, dy, hr, mn = int(hdr[0]), int(hdr[1]), int(hdr[2]), int(hdr[3]), int(hdr[4])
    sep_freq = None if hdr[5] == "MM" else float(hdr[5])

    freqs, energy = [], []
    skipped_mm = 0
    for e_tok, f_tok in SPEC_PAIR_RE.findall(s):
        if e_tok == "MM":
            skipped_mm += 1
            continue
        e_val, f_val = float(e_tok), float(f_tok)
        if np.isfinite(e_val) and np.isfinite(f_val) and e_val >= 0.0 and f_val > 0.0:
            freqs.append(f_val)
            energy.append(e_val)

    order = np.argsort(freqs)
    return {
        "time_utc": f"{yr:04d}-{mo:02d}-{dy:02d}T{hr:02d}:{mn:02d}:00Z",
        "sep_freq_hz": sep_freq,
        "skipped_mm_bins": skipped_mm,
        "freqs_hz": np.asarray(freqs, dtype=np.float64)[order],
        "energy_m2_hz": np.asarray(energy, dtype=np.float64)[order],
    }


def integrate_wave_spectrum_hm0(
    freqs_hz,
    energy_m2_hz,
    reported_wvht_m: float | None = None,
    tol_m: float = 0.2,
) -> dict:
    """Compute spectral moments m0, m2, Hm0 = 4*sqrt(m0), Tp, and Tm02 via trapezoidal rule."""
    f = np.asarray(freqs_hz, dtype=np.float64)
    s = np.asarray(energy_m2_hz, dtype=np.float64)
    valid = np.isfinite(f) & np.isfinite(s) & (f > 0.0) & (s >= 0.0)
    f, s = f[valid], s[valid]
    if f.size < 2:
        raise ValueError("Need at least two valid frequency bins for trapezoidal integration.")
    order = np.argsort(f)
    f, s = f[order], s[order]

    m0 = _trapz(s, f)
    m2 = _trapz((f ** 2) * s, f)
    hm0 = 4.0 * np.sqrt(m0)
    tp_s = 1.0 / f[int(np.argmax(s))]
    tm02_s = np.sqrt(m0 / m2) if m2 > 0.0 else None

    out = {
        "bin_count": int(f.size),
        "m0_m2": round(m0, 6),
        "hm0_m": round(float(hm0), 3),
        "tp_s": round(float(tp_s), 2),
        "tm02_s": round(float(tm02_s), 2) if tm02_s is not None else None,
    }
    if reported_wvht_m is not None:
        diff = float(hm0) - float(reported_wvht_m)
        out["reported_wvht_m"] = float(reported_wvht_m)
        out["hm0_minus_wvht_m"] = round(diff, 3)
        out["within_tolerance"] = abs(diff) <= tol_m
    return out
```

## 3. NOAA CO-OPS `MLLW` vs `NAVD` datum offset, non-tidal residual, & `q='v'` QC filter

CO-OPS `datagetter` requires `datum=NAVD` (passing `NAVD88` causes API errors), uses `q='p'` for preliminary 6-minute telemetry vs `q='v'` for verified observations, and carries a four-flag bitfield `f` (e.g., `1,0,0,0` inferred/edited vs `0,0,0,0` clean).

```python
COOPS_API_URL = "https://api.tidesandcurrents.noaa.gov/api/prod/datagetter"


def build_coops_url(
    station: str,
    product: str = "water_level",
    datum: str = "MLLW",
    begin_date: str = "20261208",
    end_date: str = "20261208",
    units: str = "metric",
    time_zone: str = "gmt",
) -> str:
    """Build NOAA CO-OPS datagetter URL, guarding against invalid datum='NAVD88'."""
    d_norm = (datum or "").strip().upper()
    if d_norm == "NAVD88":
        raise ValueError("NOAA CO-OPS API expects datum='NAVD', not 'NAVD88'.")
    qs = urlencode({
        "station": station.strip(),
        "product": product,
        "datum": d_norm,
        "begin_date": begin_date,
        "end_date": end_date,
        "units": units,
        "time_zone": time_zone,
        "format": "json",
    })
    return f"{COOPS_API_URL}?{qs}"


def parse_coops_json(json_text: str, product: str = "water_level", verified_only: bool = False) -> dict:
    """Parse CO-OPS water_level or predictions JSON while tracking q ('p' vs 'v') and f flags."""
    payload = json.loads(json_text)
    if "error" in payload:
        raise ValueError(f"CO-OPS API error: {payload['error']}")
    key = "predictions" if product == "predictions" and "predictions" in payload else "data"

    records = []
    q_counts = {"v": 0, "p": 0, "other": 0}
    flagged_count = 0
    for row in payload.get(key, []):
        q = row.get("q")
        f = row.get("f")
        if q in ("v", "p"):
            q_counts[q] += 1
        elif q is not None:
            q_counts["other"] += 1
        if f and f != "0,0,0,0":
            flagged_count += 1
        if verified_only and q != "v":
            continue
        val_str = row.get("v")
        records.append({
            "t": row.get("t"),
            "v_m": float(val_str) if val_str not in (None, "") else None,
            "q": q,
            "f": f,
        })

    return {
        "station": (payload.get("metadata") or {}).get("id"),
        "product": product,
        "q_counts": q_counts,
        "non_zero_flag_count": flagged_count,
        "records": records,
    }


def compute_coops_datum_and_residual(
    mllw_obs_json: str,
    navd_obs_json: str,
    mllw_pred_json: str,
    verified_only: bool = False,
) -> dict:
    """Align MLLW obs, NAVD obs, and MLLW harmonic predictions to compute datum offset and surge residual."""
    mllw = parse_coops_json(mllw_obs_json, "water_level", verified_only=verified_only)
    navd = parse_coops_json(navd_obs_json, "water_level", verified_only=verified_only)
    pred = parse_coops_json(mllw_pred_json, "predictions", verified_only=False)

    navd_by_t = {r["t"]: r["v_m"] for r in navd["records"] if r["v_m"] is not None}
    pred_by_t = {r["t"]: r["v_m"] for r in pred["records"] if r["v_m"] is not None}

    aligned = []
    for r in mllw["records"]:
        t, v_mllw = r["t"], r["v_m"]
        if v_mllw is None:
            continue
        v_navd = navd_by_t.get(t)
        v_pred = pred_by_t.get(t)
        aligned.append({
            "t_gmt": t,
            "mllw_m": v_mllw,
            "navd_m": v_navd,
            "pred_mllw_m": v_pred,
            "mllw_minus_navd_m": round(v_mllw - v_navd, 4) if v_navd is not None else None,
            "residual_m": round(v_mllw - v_pred, 4) if v_pred is not None else None,
            "q": r["q"],
            "f": r["f"],
        })

    return {
        "aligned_count": len(aligned),
        "mllw_q_counts": mllw["q_counts"],
        "aligned": aligned,
    }
```

## 4. Argo GDAC NetCDF (`DATA_MODE`, `JULD`, `*_ADJUSTED`, `QC == '1'` profile filter)

Argo NetCDF profiles represent time as `JULD` (days since `1950-01-01 00:00:00Z`), encode `DATA_MODE` (`'R'` real-time, `'A'` real-time adjusted, `'D'` delayed-mode QC), store per-level byte/char QC arrays (`'1'` = good, `'2'` = probably good), and may omit `PSAL` entirely on legacy temperature-only floats (`D13857_001.nc`).

```python
ARGO_EPOCH = datetime(1950, 1, 1, 0, 0, 0, tzinfo=timezone.utc)


def _decode_char_scalar(arr) -> str:
    raw = np.asarray(arr)
    if raw.dtype.kind in ("S", "U"):
        return "".join(x.decode("utf-8", "ignore") if isinstance(x, (bytes, np.bytes_)) else str(x) for x in raw.ravel()).strip()
    return str(raw.item()).strip()


def _decode_qc_row(row) -> list[str]:
    out = []
    for ch in np.asarray(row).ravel():
        if np.ma.is_masked(ch):
            out.append("9")
        elif isinstance(ch, (bytes, np.bytes_)):
            out.append(ch.decode("utf-8", "ignore") or "9")
        else:
            out.append(str(ch) or "9")
    return out


def extract_argo_qc_profiles(
    nc_path: str,
    allowed_qc: tuple[str, ...] = ("1",),
    prefer_adjusted: bool = True,
) -> dict:
    """Decode Argo GDAC NetCDF profiles, selecting *_ADJUSTED on A/D modes and keeping QC == '1'."""
    with netCDF4.Dataset(nc_path, "r") as ds:
        n_prof = ds.dimensions["N_PROF"].size
        has_psal = "PSAL" in ds.variables
        juld = np.asarray(ds.variables["JULD"][:], dtype=np.float64)
        lats = np.asarray(ds.variables["LATITUDE"][:], dtype=np.float64)
        lons = np.asarray(ds.variables["LONGITUDE"][:], dtype=np.float64)

        mode_counts = {"R": 0, "A": 0, "D": 0, "other": 0}
        profiles = []
        for i in range(n_prof):
            mode = _decode_char_scalar(ds.variables["DATA_MODE"][i]) if "DATA_MODE" in ds.variables else "R"
            if mode in ("R", "A", "D"):
                mode_counts[mode] += 1
            else:
                mode_counts["other"] += 1

            plat = _decode_char_scalar(ds.variables["PLATFORM_NUMBER"][i]) if "PLATFORM_NUMBER" in ds.variables else "unknown"
            use_adj = prefer_adjusted and mode in ("A", "D") and "PRES_ADJUSTED" in ds.variables and "TEMP_ADJUSTED" in ds.variables

            pres_var = ds.variables["PRES_ADJUSTED" if use_adj else "PRES"]
            temp_var = ds.variables["TEMP_ADJUSTED" if use_adj else "TEMP"]
            pres_qc_var = ds.variables.get("PRES_ADJUSTED_QC" if use_adj else "PRES_QC")
            temp_qc_var = ds.variables.get("TEMP_ADJUSTED_QC" if use_adj else "TEMP_QC")

            pres_arr = np.ma.filled(pres_var[i, :], np.nan).astype(np.float64)
            temp_arr = np.ma.filled(temp_var[i, :], np.nan).astype(np.float64)
            pres_qc = _decode_qc_row(pres_qc_var[i, :]) if pres_qc_var is not None else ["1"] * pres_arr.size
            temp_qc = _decode_qc_row(temp_qc_var[i, :]) if temp_qc_var is not None else ["1"] * temp_arr.size

            if has_psal:
                psal_name = "PSAL_ADJUSTED" if (use_adj and "PSAL_ADJUSTED" in ds.variables) else "PSAL"
                psal_qc_name = "PSAL_ADJUSTED_QC" if psal_name == "PSAL_ADJUSTED" else "PSAL_QC"
                psal_arr = np.ma.filled(ds.variables[psal_name][i, :], np.nan).astype(np.float64)
                psal_qc = _decode_qc_row(ds.variables[psal_qc_name][i, :]) if psal_qc_name in ds.variables else ["1"] * psal_arr.size
            else:
                psal_arr = np.full_like(pres_arr, np.nan)
                psal_qc = ["9"] * pres_arr.size

            levels = []
            for k in range(pres_arr.size):
                if not (np.isfinite(pres_arr[k]) and np.isfinite(temp_arr[k])):
                    continue
                if pres_qc[k] not in allowed_qc or temp_qc[k] not in allowed_qc:
                    continue
                if has_psal and (not np.isfinite(psal_arr[k]) or psal_qc[k] not in allowed_qc):
                    continue
                levels.append({
                    "pres_dbar": round(float(pres_arr[k]), 3),
                    "temp_c": round(float(temp_arr[k]), 3),
                    "psal_psu": round(float(psal_arr[k]), 3) if has_psal else None,
                })

            obs_time = None
            if np.isfinite(juld[i]) and juld[i] < 90000.0:
                obs_time = (ARGO_EPOCH + timedelta(days=float(juld[i]))).isoformat().replace("+00:00", "Z")

            profiles.append({
                "profile_index": i,
                "platform": plat,
                "data_mode": mode,
                "used_adjusted": use_adj,
                "has_psal": has_psal,
                "time_utc": obs_time,
                "lat": round(float(lats[i]), 4),
                "lon": round(float(lons[i]), 4),
                "good_levels": len(levels),
                "levels": levels,
            })

    return {
        "n_prof": n_prof,
        "has_psal": has_psal,
        "mode_counts": mode_counts,
        "profiles": profiles,
    }
```

## 5. Executed synthetic verification demo

```python
def run_marine_self_checks() -> dict:
    # 1. NDBC realtime2 MM vs historical 99.00/999 + VIS unit tracking
    rt_txt = (
        "#YY  MM DD hh mm WDIR WSPD GST  WVHT   DPD   APD MWD   PRES  ATMP  WTMP  DEWP  VIS PTDY  TIDE\n"
        "#yr  mo dy hr mn degT m/s  m/s     m   sec   sec degT   hPa  degC  degC  degC  nmi  hPa    ft\n"
        "2026 12 08 13 20 260  8.0 10.0  0.9     3   4.5 270 1018.6  8.1  10.2  3.0   MM   MM    MM\n"
        "2026 12 08 13 30 250  0.0  0.0  0.0    MM    MM  MM 1018.8  8.0  10.2  3.0   MM   MM    MM\n"
    )
    rt = parse_ndbc_stdmet(rt_txt)
    assert rt["units"]["VIS"] == "nmi" and rt["rows"][0]["VIS"] is None
    assert rt["rows"][1]["WVHT"] == 0.0 and rt["rows"][1]["WSPD"] == 0.0  # preserve calm 0.0

    hist_txt = (
        "#YY  MM DD hh mm WDIR WSPD GST  WVHT   DPD   APD MWD   PRES  ATMP  WTMP  DEWP  VIS   TIDE\n"
        "#yr  mo dy hr mn degT m/s  m/s     m   sec   sec degT   hPa  degC  degC  degC   mi     ft\n"
        "2024 01 01 00 00 999 99.0 99.0 99.00 99.00 99.00 999 9999.0 999.0 999.0 999.0 99.0  99.00\n"
    )
    hist = parse_ndbc_stdmet(hist_txt)
    assert hist["units"]["VIS"] == "mi" and hist["missing_counts"]["WVHT"] == 1
    assert hist["rows"][0]["MWD"] is None and hist["rows"][0]["PRES"] is None

    # 2. Spectral Hm0 trapezoidal check (exact box spectrum + multi-bin realistic spectrum)
    box_res = integrate_wave_spectrum_hm0([0.05, 0.30], [1.0, 1.0])
    assert box_res["m0_m2"] == 0.25 and box_res["hm0_m"] == 2.0  # 4 * sqrt(0.25) = 2.000 exact

    spec_row = parse_ndbc_data_spec_line(
        "2026 12 09 14 40 0.145 0.00 (0.032) 0.80 (0.060) 10.50 (0.080) 13.50 (0.100) 6.75 (0.140) 2.00 (0.200) MM (0.250)"
    )
    spec_res = integrate_wave_spectrum_hm0(
        spec_row["freqs_hz"], spec_row["energy_m2_hz"], reported_wvht_m=4.2, tol_m=0.2
    )
    assert spec_row["skipped_mm_bins"] == 1 and spec_res["within_tolerance"] is True and spec_res["tp_s"] == 10.0

    # 3. CO-OPS NAVD88 block, MLLW-NAVD datum offset, residual, & q='v' filter
    try:
        build_coops_url("8518750", datum="NAVD88")
        raise AssertionError("NAVD88 should be rejected by CO-OPS URL builder")
    except ValueError as exc:
        assert "NAVD" in str(exc)

    mllw_obs = json.dumps({"metadata": {"id": "8518750"}, "data": [
        {"t": "2026-12-08 13:48", "v": "1.454", "q": "p", "f": "1,0,0,0"},
        {"t": "2024-01-01 00:00", "v": "0.589", "q": "v", "f": "0,0,0,0"},
    ]})
    navd_obs = json.dumps({"metadata": {"id": "8518750"}, "data": [
        {"t": "2026-12-08 13:48", "v": "0.608", "q": "p", "f": "1,0,0,0"},
        {"t": "2024-01-01 00:00", "v": "-0.257", "q": "v", "f": "0,0,0,0"},
    ]})
    mllw_pred = json.dumps({"predictions": [
        {"t": "2026-12-08 13:48", "v": "1.382"},
        {"t": "2024-01-01 00:00", "v": "0.520"},
    ]})
    all_tide = compute_coops_datum_and_residual(mllw_obs, navd_obs, mllw_pred, verified_only=False)
    ver_tide = compute_coops_datum_and_residual(mllw_obs, navd_obs, mllw_pred, verified_only=True)
    assert all_tide["aligned"][0]["mllw_minus_navd_m"] == 0.846
    assert all_tide["aligned"][0]["residual_m"] == 0.072
    assert ver_tide["aligned_count"] == 1 and ver_tide["aligned"][0]["q"] == "v"

    # 4. Real netCDF4 Argo profile (R/A modes + QC '1' vs '4' + legacy float omitting PSAL)
    with tempfile.TemporaryDirectory() as tmpdir:
        argo_nc = os.path.join(tmpdir, "argo_prof.nc")
        with netCDF4.Dataset(argo_nc, "w") as ds:
            ds.createDimension("N_PROF", 2)
            ds.createDimension("N_LEVELS", 3)
            ds.createDimension("STRING8", 8)
            ds.createVariable("JULD", "f8", ("N_PROF",))[:] = [27735.5, 27735.6]
            ds.createVariable("LATITUDE", "f8", ("N_PROF",))[:] = [25.045, 26.100]
            ds.createVariable("LONGITUDE", "f8", ("N_PROF",))[:] = [-95.428, -94.200]
            dm = ds.createVariable("DATA_MODE", "S1", ("N_PROF",))
            dm[:] = np.array([b"R", b"A"], dtype="S1")
            pn = ds.createVariable("PLATFORM_NUMBER", "S1", ("N_PROF", "STRING8"))
            pn[0, :] = netCDF4.stringtoarr("2904124", 8)
            pn[1, :] = netCDF4.stringtoarr("2904125", 8)
            ds.createVariable("PRES", "f4", ("N_PROF", "N_LEVELS"))[:] = [[1.0, 10.0, 20.0], [2.0, 12.0, 22.0]]
            ds.createVariable("PRES_ADJUSTED", "f4", ("N_PROF", "N_LEVELS"))[:] = [[1.0, 10.0, 20.0], [2.1, 12.1, 22.1]]
            ds.createVariable("TEMP", "f4", ("N_PROF", "N_LEVELS"))[:] = [[24.501, 24.1, 23.0], [25.0, 24.4, 23.2]]
            ds.createVariable("TEMP_ADJUSTED", "f4", ("N_PROF", "N_LEVELS"))[:] = [[24.501, 24.1, 23.0], [25.05, 24.45, 23.25]]
            ds.createVariable("PSAL", "f4", ("N_PROF", "N_LEVELS"))[:] = [[36.751, 36.8, 36.9], [36.5, 36.6, 36.7]]
            ds.createVariable("PSAL_ADJUSTED", "f4", ("N_PROF", "N_LEVELS"))[:] = [[36.751, 36.8, 36.9], [36.52, 36.62, 36.72]]
            for qname, row0, row1 in [
                ("PRES_QC", [b"1", b"1", b"4"], [b"1", b"1", b"1"]),
                ("PRES_ADJUSTED_QC", [b"1", b"1", b"4"], [b"1", b"4", b"1"]),
                ("TEMP_QC", [b"1", b"1", b"1"], [b"1", b"1", b"1"]),
                ("TEMP_ADJUSTED_QC", [b"1", b"1", b"1"], [b"1", b"1", b"1"]),
                ("PSAL_QC", [b"1", b"4", b"1"], [b"1", b"1", b"1"]),
                ("PSAL_ADJUSTED_QC", [b"1", b"1", b"1"], [b"1", b"1", b"1"]),
            ]:
                qv = ds.createVariable(qname, "S1", ("N_PROF", "N_LEVELS"))
                qv[0, :] = np.array(row0, dtype="S1")
                qv[1, :] = np.array(row1, dtype="S1")

        argo = extract_argo_qc_profiles(argo_nc, allowed_qc=("1",))
        assert argo["profiles"][0]["platform"] == "2904124" and argo["profiles"][0]["good_levels"] == 1  # level 1 PSAL_QC='4', level 2 PRES_QC='4'
        assert argo["profiles"][1]["used_adjusted"] is True and argo["profiles"][1]["good_levels"] == 2

        legacy_nc = os.path.join(tmpdir, "legacy_temp_only.nc")
        with netCDF4.Dataset(legacy_nc, "w") as ds:
            ds.createDimension("N_PROF", 1)
            ds.createDimension("N_LEVELS", 2)
            ds.createVariable("JULD", "f8", ("N_PROF",))[:] = [18000.0]
            ds.createVariable("LATITUDE", "f8", ("N_PROF",))[:] = [30.0]
            ds.createVariable("LONGITUDE", "f8", ("N_PROF",))[:] = [-40.0]
            ds.createVariable("PRES", "f4", ("N_PROF", "N_LEVELS"))[:] = [[5.0, 25.0]]
            ds.createVariable("TEMP", "f4", ("N_PROF", "N_LEVELS"))[:] = [[19.2, 18.4]]
            ds.createVariable("PRES_QC", "S1", ("N_PROF", "N_LEVELS"))[:] = [[b"1", b"1"]]
            ds.createVariable("TEMP_QC", "S1", ("N_PROF", "N_LEVELS"))[:] = [[b"1", b"1"]]

        legacy = extract_argo_qc_profiles(legacy_nc)
        assert legacy["has_psal"] is False and legacy["profiles"][0]["good_levels"] == 2

    return {
        "ndbc_hist_wvht_missing": hist["missing_counts"]["WVHT"],
        "hm0_exact_box_m": box_res["hm0_m"],
        "coops_mllw_minus_navd_m": all_tide["aligned"][0]["mllw_minus_navd_m"],
        "coops_residual_m": all_tide["aligned"][0]["residual_m"],
        "argo_good_levels": [p["good_levels"] for p in argo["profiles"]],
        "legacy_no_psal_levels": legacy["profiles"][0]["good_levels"],
    }


if __name__ == "__main__":
    print(run_marine_self_checks())
```

Verified local execution output (`Python 3.14.0` / `netCDF4 1.7.4` / `numpy 2.4.2`, synthetic fixtures): `{'ndbc_hist_wvht_missing': 1, 'hm0_exact_box_m': 2.0, 'coops_mllw_minus_navd_m': 0.846, 'coops_residual_m': 0.072, 'argo_good_levels': [1, 2], 'legacy_no_psal_levels': 2}`, confirming NDBC `MM`/`99.00`/`999` masking, analytical/spectral $H_{m0}$ trapezoidal integration, CO-OPS `NAVD88` blocking, `MLLW - NAVD` offset and residual, and NetCDF4 Argo `DATA_MODE`/`QC='1'` + missing-`PSAL` legacy handling.

## Verification status of this file

| Item | Label | Check |
| --- | --- | --- |
| NDBC `stdmet` (`MM` vs `99.00`/`999`) & `.data_spec` $H_{m0}$ integration | Documented (synthetic + analytical check verified) | Local Python 3.14 / `numpy 2.4.2`, December 10, 2026 |
| NOAA CO-OPS `datum=NAVD` guard, `MLLW-NAVD` offset, surge residual, & `q='v'` | Documented (synthetic fixture verified) | Local Python 3.14, December 10, 2026 |
| Argo GDAC NetCDF (`DATA_MODE`, `*_ADJUSTED`, `QC='1'`, missing `PSAL` legacy) | Documented (synthetic NetCDF4 round-trip verified) | Local Python 3.14 / `netCDF4 1.7.4`, December 10, 2026 |
| Live NDBC / CO-OPS / Argo GDAC HTTP fetches | Documented (Dec 8–9 checks preserved in sibling ref) | See [marine observation sources](marine-sources.md) |
