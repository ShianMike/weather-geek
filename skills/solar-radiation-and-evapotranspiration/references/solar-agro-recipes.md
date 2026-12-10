# Solar Irradiance, SURFRAD Closure, and FAO-56 ET0 Recipes

Standalone Python recipes (`stdlib` + `numpy`) for masking per-variable `-999.0` CERES radiation lag fills in NASA `POWER` JSON payloads, converting daily radiant exposure (`kW-hr m⁻² day⁻¹` <-> `MJ m⁻² day⁻¹` <-> daily-mean `W m⁻²`), parsing NOAA **SURFRAD** `tbl*.dat` 1-minute radiometer tables (`-9999.9` sentinels, `qc == 0` flags, shortwave component-sum & longwave net-radiation closure), and computing **FAO-56 Penman-Monteith** daily reference evapotranspiration (`ET₀`) with `10 m -> 2 m` logarithmic wind scaling. See [solar and agrometeorological sources](solar-agro-sources.md) for verified December 2026 checks and endpoints.

## 1. NASA `POWER` `-999.0` CERES latency-fill masker & irradiance units

NASA POWER blends fast-updating MERRA-2 surface meteorology (`T2M`, `PRECTOTCORR`, `GWETTOP`) with slower CERES SYN1deg satellite irradiance (`ALLSKY_SFC_SW_DWN`, `CLRSKY_SFC_SW_DWN`, `ALLSKY_SFC_UV_INDEX`). Filter `header.fill_value` (`-999.0`) **independently per parameter** and never confuse `community=RE` (`kW-hr m⁻² d⁻¹`) with `community=AG` (`MJ m⁻² d⁻¹`).

```python
import math
import numpy as np


def convert_daily_irradiance(values, from_unit, to_unit):
    """Convert daily solar irradiance between kWh/m2/day, MJ/m2/day, and daily-mean W/m2."""
    norm = {
        "kwh": "kwh",
        "kw-hr/m^2/day": "kwh",
        "kwh/m2/day": "kwh",
        "mj": "mj",
        "mj/m^2/day": "mj",
        "mj/m2/day": "mj",
        "wm2": "wm2",
        "w/m^2": "wm2",
        "w/m2": "wm2",
    }
    src = norm[from_unit.strip().lower()]
    dst = norm[to_unit.strip().lower()]
    arr = np.asarray(values, dtype=float)
    # Canonical intermediate: MJ m-2 day-1
    if src == "kwh":
        mj = arr * 3.6
    elif src == "mj":
        mj = arr
    else:
        mj = arr * 0.0864

    if dst == "mj":
        return mj
    if dst == "kwh":
        return mj / 3.6
    return mj / 0.0864


def parse_nasa_power_daily(payload):
    """Parse NASA POWER daily point JSON, filtering -999.0 CERES lag fills per parameter."""
    header = payload.get("header") or {}
    fill_val = float(header.get("fill_value", -999.0))
    coords = (payload.get("geometry") or {}).get("coordinates") or [None, None, None]
    param_meta = payload.get("parameters") or {}
    param_series = (payload.get("properties") or {}).get("parameter") or {}

    cleaned = {}
    summary = {}
    for var, date_map in param_series.items():
        dates = sorted(date_map.keys())
        valid_dates = []
        valid_series = {}
        fill_dates = []
        for dt_key in dates:
            raw = float(date_map[dt_key])
            if raw == fill_val or not math.isfinite(raw):
                fill_dates.append(dt_key)
                valid_series[dt_key] = None
            else:
                valid_dates.append(dt_key)
                valid_series[dt_key] = raw

        trailing_fills = 0
        for dt_key in reversed(dates):
            if valid_series[dt_key] is None:
                trailing_fills += 1
            else:
                break

        cleaned[var] = valid_series
        summary[var] = {
            "units": (param_meta.get(var) or {}).get("units"),
            "total_days": len(dates),
            "valid_days": len(valid_dates),
            "last_valid_date": valid_dates[-1] if valid_dates else None,
            "trailing_fill_days": trailing_fills,
        }

    return {
        "coordinates": {"lon": coords[0], "lat": coords[1], "elev_m": coords[2]},
        "fill_value": fill_val,
        "summary": summary,
        "series": cleaned,
    }


def fetch_nasa_power_daily(lat, lon, start_yyyymmdd, end_yyyymmdd, params, community="AG"):
    """query NASA POWER daily JSON."""
    import requests

    url = "https://power.larc.nasa.gov/api/temporal/daily/point"
    query = {
        "parameters": ",".join(params),
        "community": community,
        "longitude": lon,
        "latitude": lat,
        "start": start_yyyymmdd,
        "end": end_yyyymmdd,
        "format": "JSON",
    }
    resp = requests.get(url, params=query, timeout=30)
    resp.raise_for_status()
    return parse_nasa_power_daily(resp.json())
```

## 2. NOAA SURFRAD `tbl*.dat` parser & SW/LW closure check

SURFRAD daily `.dat` files open with a 2-line site header (`station_name`, `lat lon elev_m`) followed by 48-column 1-minute rows: 8 time/geometry fields plus 20 paired `(value, qc_flag)` measurements (`dw_solar`, `uw_solar`, `direct_n`, `diffuse`, `dw_ir`, ..., `uw_ir`, ..., `netsolar`, `netir`, `totalnet`, ..., `pressure`). Mask both `-9999.9` sentinels and `qc != 0` flags before verifying shortwave component closure ($GHI \approx DNI \cos\theta_z + DHI$) and all-wave net closure ($R_n = SW_{\text{net}} + LW_{\text{net}}$).

```python
SURFRAD_PAIRED_VARS = (
    "dw_solar", "uw_solar", "direct_n", "diffuse",
    "dw_ir", "dw_casetemp", "dw_dometemp",
    "uw_ir", "uw_casetemp", "uw_dometemp",
    "uvb", "par", "netsolar", "netir", "totalnet",
    "temp", "rh", "windspd", "winddir", "pressure",
)


def parse_surfrad_dat(dat_text, sentinel_cutoff=-9990.0):
    """Parse NOAA SURFRAD 2-line header + 48-column 1-minute .dat file honoring -9999.9 & qc==0."""
    lines = [ln.strip() for ln in dat_text.splitlines() if ln.strip()]
    if len(lines) < 3:
        raise ValueError("SURFRAD .dat file requires 2 header lines plus data rows")
    station_name = lines[0]
    meta_parts = lines[1].split()
    site_meta = {
        "station_name": station_name,
        "lat": float(meta_parts[0]),
        "lon": float(meta_parts[1]),
        "elev_m": float(meta_parts[2]),
    }

    rows = []
    for ln in lines[2:]:
        cols = ln.split()
        if len(cols) < 8 + 2 * len(SURFRAD_PAIRED_VARS):
            raise ValueError(f"Expected >= 48 columns in SURFRAD row, got {len(cols)}")
        row = {
            "year": int(cols[0]),
            "jday": int(cols[1]),
            "month": int(cols[2]),
            "day": int(cols[3]),
            "hour": int(cols[4]),
            "minute": int(cols[5]),
            "dt": float(cols[6]),
            "zen": float(cols[7]),
            "_qc": {},
        }
        idx = 8
        for var in SURFRAD_PAIRED_VARS:
            val = float(cols[idx])
            qc = int(cols[idx + 1])
            idx += 2
            row["_qc"][var] = qc
            row[var] = val if (qc == 0 and val > sentinel_cutoff and math.isfinite(val)) else None
        rows.append(row)

    return {"site": site_meta, "rows": rows}


def check_surfrad_closure(row):
    """Verify shortwave component closure (DNI*cos(zen)+DHI vs GHI) and net SW/LW/total closure."""
    out = {}
    dw, dn, df, zen = row.get("dw_solar"), row.get("direct_n"), row.get("diffuse"), row.get("zen")
    if None not in (dw, dn, df, zen) and zen < 90.0:
        ghi_sum = dn * math.cos(math.radians(zen)) + df
        out["ghi_component_sum_wm2"] = round(ghi_sum, 2)
        out["sw_closure_resid_wm2"] = round(dw - ghi_sum, 2)
    else:
        out["ghi_component_sum_wm2"] = None
        out["sw_closure_resid_wm2"] = None

    uw = row.get("uw_solar")
    dw_ir, uw_ir = row.get("dw_ir"), row.get("uw_ir")
    net_sw = (dw - uw) if (dw is not None and uw is not None) else None
    net_lw = (dw_ir - uw_ir) if (dw_ir is not None and uw_ir is not None) else None
    net_all = (net_sw + net_lw) if (net_sw is not None and net_lw is not None) else None

    out["net_sw_calc_wm2"] = round(net_sw, 2) if net_sw is not None else None
    out["net_lw_calc_wm2"] = round(net_lw, 2) if net_lw is not None else None
    out["total_net_calc_wm2"] = round(net_all, 2) if net_all is not None else None
    if net_all is not None and row.get("totalnet") is not None:
        out["net_total_resid_wm2"] = round(row["totalnet"] - net_all, 2)
    else:
        out["net_total_resid_wm2"] = None
    return out
```

## 3. FAO-56 Penman-Monteith daily reference `ET₀` (Allen et al., 1998)

FAO-56 Penman-Monteith requires wind speed at **$2\text{ m}$ height ($u_2$)** and solar radiation ($R_s$) in **$\text{MJ m}^{-2}\text{ day}^{-1}$**. Feeding raw $10\text{ m}$ anemometer wind without Eq. 47 logarithmic reduction (`u2 = u_z * 4.87 / ln(67.8*z - 5.42)`) inflates aerodynamic drying and biases daily $ET_0$ high.

```python
def sat_vapor_pressure_kpa(temp_c):
    """FAO-56 Eq. 11 saturation vapor pressure e0(T) in kPa."""
    return 0.6108 * math.exp((17.27 * float(temp_c)) / (float(temp_c) + 237.3))


def wind_height_to_2m(wind_ms, height_m=10.0):
    """FAO-56 Eq. 47 logarithmic wind profile reduction to standard 2 m height."""
    z = float(height_m)
    if abs(z - 2.0) < 1e-9:
        return float(wind_ms)
    if z <= 0.1:
        raise ValueError(f"Anemometer height must exceed 0.1 m, got {height_m}")
    return float(wind_ms) * 4.87 / math.log(67.8 * z - 5.42)


def compute_fao56_et0(
    tmax_c,
    tmin_c,
    rs_mj_m2_day,
    wind_ms,
    lat_deg,
    elev_m,
    doy,
    rh_max=None,
    rh_min=None,
    rh_mean=None,
    tdew_c=None,
    wind_height_m=2.0,
):
    """Compute daily FAO-56 Penman-Monteith reference ET0 (mm/day) with full intermediates."""
    tx, tn = float(tmax_c), float(tmin_c)
    tmean = 0.5 * (tx + tn)
    rs = float(rs_mj_m2_day)
    u2 = wind_height_to_2m(wind_ms, wind_height_m)

    # Atmospheric pressure (Eq. 7) & psychrometric constant (Eq. 8)
    pressure_kpa = 101.3 * (((293.0 - 0.0065 * float(elev_m)) / 293.0) ** 5.26)
    gamma = 0.000665 * pressure_kpa

    # Mean saturation vapor pressure (Eq. 12) & slope delta (Eq. 13)
    e_tx = sat_vapor_pressure_kpa(tx)
    e_tn = sat_vapor_pressure_kpa(tn)
    es = 0.5 * (e_tx + e_tn)
    delta = 4098.0 * sat_vapor_pressure_kpa(tmean) / ((tmean + 237.3) ** 2)

    # Actual vapor pressure ea (Eqs. 14, 17, or 19)
    if tdew_c is not None:
        ea = sat_vapor_pressure_kpa(tdew_c)
    elif rh_max is not None and rh_min is not None:
        ea = 0.5 * (e_tn * (float(rh_max) / 100.0) + e_tx * (float(rh_min) / 100.0))
    elif rh_mean is not None:
        ea = (float(rh_mean) / 100.0) * es
    else:
        raise ValueError("Provide tdew_c, (rh_max, rh_min), or rh_mean to compute actual vapor pressure")
    vpd = max(0.0, es - ea)

    # Extraterrestrial & clear-sky solar radiation (Eqs. 21-25, 37)
    phi = math.radians(float(lat_deg))
    j = int(doy)
    dr = 1.0 + 0.033 * math.cos(2.0 * math.pi * j / 365.0)
    decl = 0.409 * math.sin(2.0 * math.pi * j / 365.0 - 1.39)
    cos_ws = max(-1.0, min(1.0, -math.tan(phi) * math.tan(decl)))
    ws = math.acos(cos_ws)
    ra = ((24.0 * 60.0) / math.pi) * 0.0820 * dr * (
        ws * math.sin(phi) * math.sin(decl) + math.cos(phi) * math.cos(decl) * math.sin(ws)
    )
    rso = (0.75 + 2.0e-5 * float(elev_m)) * ra

    # Net shortwave (albedo=0.23, Eq. 38) & net outgoing longwave (Eq. 39)
    rns = 0.77 * rs
    rs_ratio = max(0.25, min(1.0, rs / rso)) if rso > 0.0 else 1.0
    sigma = 4.903e-9
    rnl = sigma * (0.5 * ((tx + 273.16) ** 4 + (tn + 273.16) ** 4)) * (
        0.34 - 0.14 * math.sqrt(max(ea, 0.0))
    ) * (1.35 * rs_ratio - 0.35)
    rn = rns - rnl
    g_soil = 0.0  # Daily soil heat flux approximated as 0 (Eq. 42)

    # Penman-Monteith daily ET0 (Eq. 6)
    num = 0.408 * delta * (rn - g_soil) + gamma * (900.0 / (tmean + 273.0)) * u2 * vpd
    den = delta + gamma * (1.0 + 0.34 * u2)
    et0 = max(0.0, num / den)

    return {
        "u2_ms": round(u2, 3),
        "pressure_kpa": round(pressure_kpa, 2),
        "es_kpa": round(es, 3),
        "ea_kpa": round(ea, 3),
        "vpd_kpa": round(vpd, 3),
        "ra_mj_m2_day": round(ra, 2),
        "rso_mj_m2_day": round(rso, 2),
        "rn_mj_m2_day": round(rn, 2),
        "et0_mm_day": round(et0, 3),
    }
```

## 4. Executed synthetic verification demo

```python
def run_solar_agro_self_checks():
    # 1. NASA POWER -999.0 CERES lag-fill masking + unit conversion
    power_fixture = {
        "header": {"fill_value": -999.0},
        "geometry": {"coordinates": [-105.27, 40.01, 1801.15]},
        "parameters": {
            "T2M": {"units": "C"},
            "ALLSKY_SFC_SW_DWN": {"units": "kW-hr/m^2/day"},
            "CLRSKY_SFC_SW_DWN": {"units": "kW-hr/m^2/day"},
        },
        "properties": {
            "parameter": {
                "T2M": {"20261130": 1.2, "20261201": 0.4, "20261202": -0.31},
                "ALLSKY_SFC_SW_DWN": {"20261130": 2.15, "20261201": 1.7412, "20261202": -999.0},
                "CLRSKY_SFC_SW_DWN": {"20261130": -999.0, "20261201": -999.0, "20261202": -999.0},
            }
        },
    }
    pwr = parse_nasa_power_daily(power_fixture)
    assert pwr["summary"]["T2M"]["valid_days"] == 3 and pwr["summary"]["T2M"]["trailing_fill_days"] == 0
    assert pwr["summary"]["ALLSKY_SFC_SW_DWN"]["valid_days"] == 2
    assert pwr["summary"]["ALLSKY_SFC_SW_DWN"]["last_valid_date"] == "20261201"
    assert pwr["summary"]["CLRSKY_SFC_SW_DWN"]["valid_days"] == 0
    dec1_mj = round(float(convert_daily_irradiance(1.7412, "kW-hr/m^2/day", "MJ/m^2/day")), 3)
    assert dec1_mj == 6.268

    # 2. SURFRAD tbl*.dat 48-col parser (-9999.9 + qc==0 + SW/LW closure)
    # Build two 48-col rows: one qc=0 peak near Boulder Dec 6 18:18Z, one qc=1/-9999.9 masked
    def _surfrad_row(hr, mn, zen, pairs):
        head = f"2026 340 12 6 {hr} {mn} {hr + mn/60.0:.3f} {zen:.2f}"
        body = " ".join(f"{val:.1f} {qc}" for val, qc in pairs)
        return f"{head} {body}"

    good_pairs = [
        (348.2, 0), (92.4, 0), (212.7, 0), (246.7, 0),  # dw_sw, uw_sw, direct_n, diffuse
        (230.0, 0), (275.0, 0), (275.1, 0),             # dw_ir, dw_case, dw_dome
        (320.0, 0), (276.0, 0), (276.1, 0),             # uw_ir, uw_case, uw_dome
        (12.0, 0), (140.0, 0),                          # uvb, par
        (255.8, 0), (-90.0, 0), (165.8, 0),             # netsolar, netir, totalnet
        (4.5, 0), (35.0, 0), (3.2, 0), (270.0, 0), (835.0, 0),
    ]
    bad_pairs = [(-9999.9, 1) if i == 0 else (100.0, 1 if i == 4 else 0) for i in range(20)]
    dat_text = "\n".join([
        "Table Mountain CO",
        "40.125 -105.237 1689 m",
        _surfrad_row(18, 18, 62.50, good_pairs),
        _surfrad_row(18, 19, 62.55, bad_pairs),
    ])
    sf = parse_surfrad_dat(dat_text)
    assert len(sf["rows"]) == 2
    assert sf["rows"][0]["dw_solar"] == 348.2
    assert sf["rows"][1]["dw_solar"] is None and sf["rows"][1]["dw_ir"] is None
    cl = check_surfrad_closure(sf["rows"][0])
    assert abs(cl["sw_closure_resid_wm2"]) < 10.0 and cl["net_total_resid_wm2"] == 0.0

    # 3. FAO-56 Example 18 benchmark (Uccle, Belgium, July 6, doy=187) + u10 scaling guard
    uccle = compute_fao56_et0(
        tmax_c=21.5, tmin_c=12.3, rs_mj_m2_day=22.07,
        wind_ms=2.78, wind_height_m=10.0,
        lat_deg=50.80, elev_m=100.0, doy=187,
        rh_max=84.0, rh_min=63.0,
    )
    assert abs(uccle["u2_ms"] - 2.08) <= 0.02
    assert abs(uccle["rn_mj_m2_day"] - 13.28) <= 0.15
    assert abs(uccle["et0_mm_day"] - 3.88) <= 0.05

    uccle_unscaled_bug = compute_fao56_et0(
        tmax_c=21.5, tmin_c=12.3, rs_mj_m2_day=22.07,
        wind_ms=2.78, wind_height_m=2.0,  # erroneous unscaled 10 m wind passed as 2 m
        lat_deg=50.80, elev_m=100.0, doy=187,
        rh_max=84.0, rh_min=63.0,
    )
    assert uccle_unscaled_bug["et0_mm_day"] > uccle["et0_mm_day"] + 0.05

    return {
        "power_allsky_last_valid": pwr["summary"]["ALLSKY_SFC_SW_DWN"]["last_valid_date"],
        "power_dec1_mj": dec1_mj,
        "surfrad_sw_resid_wm2": cl["sw_closure_resid_wm2"],
        "uccle_u2_ms": uccle["u2_ms"],
        "uccle_et0_mm_day": uccle["et0_mm_day"],
        "uccle_u10_bug_mm_day": uccle_unscaled_bug["et0_mm_day"],
    }


if __name__ == "__main__":
    print(run_solar_agro_self_checks())
```

Verified local execution output (`Python 3.14.0` / `numpy 2.4.2`, synthetic fixtures + FAO-56 Example 18 benchmark): `{'power_allsky_last_valid': '20261201', 'power_dec1_mj': 6.268, 'surfrad_sw_resid_wm2': 3.29, 'uccle_u2_ms': 2.079, 'uccle_et0_mm_day': 3.88, 'uccle_u10_bug_mm_day': 3.975}`, confirming NASA POWER `-999.0` per-variable filtering, SURFRAD SW/LW closure, and exact FAO-56 Example 18 reproduction (`3.88 mm/day`).

## Verification status of this file

| Item | Label | Check |
| --- | --- | --- |
| `parse_nasa_power_daily` (`-999.0` per-variable masking) & unit math | Documented (synthetic fixture matches Dec 8 Boulder payload) | Local Python 3.14, December 10, 2026 |
| `parse_surfrad_dat` & `check_surfrad_closure` | Documented (synthetic 48-col fixture verified) | Local Python 3.14, December 10, 2026 |
| `compute_fao56_et0` & `wind_height_to_2m` | Documented (FAO-56 Example 18 Uccle benchmark cross-checked) | Local Python 3.14, December 10, 2026 |
| `fetch_nasa_power_daily` & live SURFRAD `.dat` HTTP fetches | Documented, Replay pending | `ast.parse` verified (Dec 8–9 checks preserved in [solar-agro-sources.md](solar-agro-sources.md)) |
