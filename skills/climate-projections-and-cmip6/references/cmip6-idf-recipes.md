# CMIP6 Projections, Non-Standard Calendars, and NOAA Atlas 14 IDF Recipes

Standalone Python recipes (`stdlib` + `numpy` + `xarray` + `cftime`) for selecting revised `_v2.0.nc` files in NASA NEX-GDDP-CMIP6, normalizing `0..360` longitudes and `K`/`kg m⁻² s⁻¹` units, analyzing `360_day` (`UKESM1-0-LL`) vs. `proleptic_gregorian` (`ACCESS-CM2`) time series safely via `cftime`, filtering `s3://cmip6-pds/pangeo-cmip6.csv`, and routing/parsing NOAA Atlas 14 **PDS (`fe_text.csv`)** vs. **AMS (`fe_text_mean.csv`)** extreme precipitation tables (including Pacific Northwest `Error 3.0` detection). See [CMIP6 and extreme rainfall sources](cmip6-idf-sources.md) for verified December 2026 checks and endpoints.

## 1. NEX-GDDP-CMIP6 `_v2.0.nc` selector & unit/longitude normalizer

Unversioned `..._<YYYY>.nc` and revised `..._<YYYY>_v2.0.nc` objects coexist in the same `s3://nex-gddp-cmip6` prefix. Deduplicate by model year preferring the highest version tuple, convert negative West longitudes to `[0, 360)` (`0.125..359.875`), and transform `tas*` (`K -> °C`) and `pr` (`kg m⁻² s⁻¹ -> mm day⁻¹`).

```python
import re
import numpy as np

NEX_KEY_RE = re.compile(r"^(?P<stem>.+?)_(?P<year>\d{4})(?:_v(?P<ver>\d+(?:\.\d+)*))?\.nc$")


def _version_tuple(ver_str):
    if not ver_str:
        return (0,)
    return tuple(int(part) for part in ver_str.split("."))


def select_latest_nex_gddp_keys(keys):
    """Deduplicate NEX-GDDP-CMIP6 object keys per year, preferring _v2.0.nc over unversioned."""
    best = {}
    all_by_year = {}
    for key in keys:
        filename = key.rsplit("/", 1)[-1]
        m = NEX_KEY_RE.match(filename)
        if not m:
            continue
        year = int(m.group("year"))
        ver = _version_tuple(m.group("ver"))
        all_by_year.setdefault(year, []).append(key)
        if year not in best or ver > best[year][0]:
            best[year] = (ver, key)

    selected = [best[yr][1] for yr in sorted(best)]
    selected_set = set(selected)
    superseded = [k for yr in sorted(all_by_year) for k in all_by_year[yr] if k not in selected_set]
    return {"selected": selected, "superseded": superseded, "years": sorted(best)}


def lon_to_360(lon_deg):
    """Convert [-180, 180] longitude to NEX-GDDP [0, 360) convention."""
    return float(lon_deg) % 360.0


def convert_nex_units(values, var_name):
    """Convert NEX-GDDP-CMIP6 native SI units (K, kg m-2 s-1) to degC or mm/day."""
    arr = np.asarray(values, dtype=float)
    var = var_name.lower()
    if var in ("tas", "tasmax", "tasmin"):
        return arr - 273.15
    if var == "pr":
        return arr * 86400.0
    raise ValueError(f"Unsupported NEX-GDDP variable for unit conversion: {var_name!r}")


def fetch_nex_gddp_s3_keys(model="ACCESS-CM2", ssp="ssp245", member="r1i1p1f1", var="tasmax"):
    """list S3 XML keys and prefer _v2.0.nc."""
    import xml.etree.ElementTree as ET
    import requests

    prefix = f"NEX-GDDP-CMIP6/{model}/{ssp}/{member}/{var}/"
    url = f"https://nex-gddp-cmip6.s3-us-west-2.amazonaws.com/?list-type=2&prefix={prefix}"
    resp = requests.get(url, timeout=30)
    resp.raise_for_status()
    root = ET.fromstring(resp.text)
    ns = {"s3": "http://s3.amazonaws.com/doc/2006-03-01/"}
    keys = [el.text for el in root.findall(".//s3:Key", ns) if el.text]
    return select_latest_nex_gddp_keys(keys)
```

## 2. `360_day` (`UKESM1-0-LL`) vs. `proleptic_gregorian` (`ACCESS-CM2`) `cftime` handling

CMIP6 GCMs mix calendars: `UKESM1-0-LL` uses `calendar="360_day"` (`12 × 30` days, including `2015-02-30`!), while `ACCESS-CM2` uses `proleptic_gregorian` (`365`/`366` days) and `CESM2`/`GFDL` often use `noleap` (`365` days). Never cast `cftime` coordinates blindly to `np.datetime64`, and always normalize annual exceedance counts to a common `365-day` basis when comparing multi-model ensembles.

```python
import cftime
import xarray as xr


def summarize_cftime_series(da_kelvin, hot_thresh_c=35.0):
    """Compute calendar-aware annual/seasonal stats and 365-day-normalized exceedance counts."""
    time_idx = da_kelvin.indexes["time"]
    calendar = getattr(time_idx, "calendar", "unknown")
    n_days = int(da_kelvin.sizes["time"])
    da_c = da_kelvin - 273.15

    monthly_mean = {int(m): round(float(v), 3) for m, v in zip(
        da_c.groupby("time.month").mean().month.values,
        da_c.groupby("time.month").mean().values,
    )}
    seasonal_mean = {str(s): round(float(v), 3) for s, v in zip(
        da_c.groupby("time.season").mean().season.values,
        da_c.groupby("time.season").mean().values,
    )}
    raw_hot_days = int((da_c > hot_thresh_c).sum().item())
    norm_365_hot_days = round(raw_hot_days * (365.0 / n_days), 2)
    return {
        "calendar": calendar,
        "n_days": n_days,
        "annual_mean_c": round(float(da_c.mean().item()), 3),
        "annual_max_c": round(float(da_c.max().item()), 3),
        "monthly_mean_c": monthly_mean,
        "seasonal_mean_c": seasonal_mean,
        "raw_hot_days": raw_hot_days,
        "normalized_365_hot_days": norm_365_hot_days,
    }
```

## 3. Pangeo CMIP6 catalog filter (`pangeo-cmip6.csv`)

`s3://cmip6-pds/pangeo-cmip6.csv` (`83.97 MB`, HTTP `206` capable) indexes Zarr stores across multiple publication versions (`vYYYYMMDD`). Stream via `csv.DictReader` and deduplicate to the newest `version` per `(source_id, experiment_id, member_id, table_id, variable_id, grid_label)`.

```python
import csv
import io


def filter_pangeo_cmip6_catalog(
    csv_text_or_lines,
    experiment_id="ssp245",
    table_id="day",
    variable_id="tasmax",
    source_ids=None,
    member_id=None,
    grid_label=None,
    latest_version_only=True,
):
    """Filter Pangeo CMIP6 CSV rows and optionally keep only the newest version per run."""
    stream = io.StringIO(csv_text_or_lines) if isinstance(csv_text_or_lines, str) else csv_text_or_lines
    reader = csv.DictReader(stream)
    source_filter = set(source_ids) if source_ids else None
    matched = {}
    all_rows = []
    for rec in reader:
        if experiment_id and rec.get("experiment_id") != experiment_id:
            continue
        if table_id and rec.get("table_id") != table_id:
            continue
        if variable_id and rec.get("variable_id") != variable_id:
            continue
        if source_filter and rec.get("source_id") not in source_filter:
            continue
        if member_id and rec.get("member_id") != member_id:
            continue
        if grid_label and rec.get("grid_label") != grid_label:
            continue
        all_rows.append(rec)
        if latest_version_only:
            sig = (
                rec.get("source_id"),
                rec.get("experiment_id"),
                rec.get("member_id"),
                rec.get("table_id"),
                rec.get("variable_id"),
                rec.get("grid_label"),
            )
            ver = rec.get("version") or ""
            if sig not in matched or ver > matched[sig]["version"]:
                matched[sig] = rec
    return list(matched.values()) if latest_version_only else all_rows


def open_pangeo_cmip6_zarr(zstore):
    """open anonymous CMIP6 Zarr with cftime."""
    return xr.open_zarr(
        zstore,
        consolidated=True,
        storage_options={"anon": True},
        use_cftime=True,
    )
```

## 4. NOAA Atlas 14 `fe_text.csv` (PDS) & `fe_text_mean.csv` (AMS) guard & parser

Querying `fe_text.csv?...&series=ams` returns `<b>ERROR input type</b>`, and combining `&series=pds&type=ams` returns HTTP `500`. Route **PDS (`ARI`)** to `fe_text.csv` and **AMS (`AEP`)** to `fe_text_mean.csv`, flag `Error 3.0` for unmapped Pacific Northwest states (`WA`, `OR`, `ID`, `MT`, `WY`), and separate the `mean`, `upper_90`, and `lower_90` confidence tables cleanly.

```python
from urllib.parse import urlencode


def build_atlas14_url(lat, lon, data="depth", units="english", series="pds"):
    """Build NOAA Atlas 14 PFDS CSV URL routing PDS -> fe_text.csv and AMS -> fe_text_mean.csv."""
    data_norm = data.lower()
    units_norm = units.lower()
    series_norm = series.lower()
    if data_norm not in ("depth", "intensity"):
        raise ValueError(f"data must be 'depth' or 'intensity', got {data!r}")
    if units_norm not in ("english", "metric"):
        raise ValueError(f"units must be 'english' or 'metric', got {units!r}")
    if series_norm not in ("pds", "ams"):
        raise ValueError(f"series must be 'pds' or 'ams', got {series!r}")
    endpoint = "fe_text.csv" if series_norm == "pds" else "fe_text_mean.csv"
    params = urlencode({
        "lat": round(float(lat), 5),
        "lon": round(float(lon), 5),
        "data": data_norm,
        "units": units_norm,
        "series": series_norm,
    })
    return f"https://hdsc.nws.noaa.gov/cgi-bin/hdsc/new/{endpoint}?{params}"


def parse_atlas14_csv(text):
    """Parse NOAA Atlas 14 fe_text.csv (PDS) or fe_text_mean.csv (AMS) response."""
    stripped = text.strip()
    if "Error 3.0" in stripped or "not within a project area" in stripped.lower():
        return {
            "in_project_area": False,
            "error": "Error 3.0: Selected location is outside NOAA Atlas 14 (e.g., WA/OR/ID/MT/WY await Atlas 15)",
            "metadata": {},
            "tables": {},
        }
    if "ERROR input type" in stripped:
        raise ValueError("NOAA Atlas 14 rejected endpoint/series pair; use fe_text_mean.csv for series=ams")

    metadata = {}
    tables = {}
    current_section = None
    periods = []

    for raw_ln in stripped.splitlines():
        ln = raw_ln.strip()
        if not ln:
            continue
        upper = ln.upper()
        if "PRECIPITATION FREQUENCY ESTIMATES" in upper:
            current_section = "mean"
            tables.setdefault(current_section, {})
            periods = []
            continue
        if "UPPER BOUND" in upper:
            current_section = "upper_90"
            tables.setdefault(current_section, {})
            periods = []
            continue
        if "LOWER BOUND" in upper:
            current_section = "lower_90"
            tables.setdefault(current_section, {})
            periods = []
            continue

        if current_section is None:
            if ":" in ln:
                k, v = ln.split(":", 1)
                metadata[k.strip()] = v.strip()
            continue

        cols = [c.strip() for c in next(csv.reader([ln])) if c.strip() != ""]
        if not cols:
            continue
        head_low = cols[0].lower()
        if head_low.startswith("by duration for") or head_low == "duration":
            # Header row, e.g. ['by duration for ARI (years):', '1', '2', '5', '10', ..., '1000']
            periods = cols[1:]
            continue
        if ":" in cols[0] and periods:
            duration = cols[0].rstrip(":").strip()
            vals = {}
            for p_label, raw_val in zip(periods, cols[1:]):
                vals[p_label] = float(raw_val)
            tables[current_section][duration] = vals

    return {
        "in_project_area": True,
        "error": None,
        "metadata": metadata,
        "periods": periods,
        "tables": tables,
    }
```

## 5. Executed synthetic verification demo

```python
def run_cmip6_idf_self_checks():
    # 1. NEX-GDDP-CMIP6 _v2.0.nc selection + longitude/unit conversions
    s3_keys = [
        "NEX-GDDP-CMIP6/ACCESS-CM2/ssp245/r1i1p1f1/tasmax/tasmax_day_ACCESS-CM2_ssp245_r1i1p1f1_gn_2015.nc",
        "NEX-GDDP-CMIP6/ACCESS-CM2/ssp245/r1i1p1f1/tasmax/tasmax_day_ACCESS-CM2_ssp245_r1i1p1f1_gn_2015_v2.0.nc",
        "NEX-GDDP-CMIP6/ACCESS-CM2/ssp245/r1i1p1f1/tasmax/tasmax_day_ACCESS-CM2_ssp245_r1i1p1f1_gn_2016_v2.0.nc",
    ]
    sel = select_latest_nex_gddp_keys(s3_keys)
    assert len(sel["selected"]) == 2 and sel["selected"][0].endswith("_2015_v2.0.nc")
    assert len(sel["superseded"]) == 1 and sel["superseded"][0].endswith("_2015.nc")
    assert abs(lon_to_360(-105.2705) - 254.7295) < 1e-4
    assert np.allclose(convert_nex_units([291.33, 308.29], "tasmax"), [18.18, 35.14], atol=1e-4)
    assert np.allclose(convert_nex_units([1e-4], "pr"), [8.64], atol=1e-6)

    # 2. cftime 360_day (UKESM1-0-LL) vs proleptic_gregorian (ACCESS-CM2)
    t_360 = xr.date_range("2015-01-01", periods=360, freq="D", calendar="360_day", use_cftime=True)
    t_365 = xr.date_range("2015-01-01", periods=365, freq="D", calendar="proleptic_gregorian", use_cftime=True)
    assert cftime.Datetime360Day(2015, 2, 30) in t_360
    try:
        t_360.to_datetimeindex(time_unit="us")
        raise AssertionError("to_datetimeindex should reject 360_day Feb 29/30 dates")
    except ValueError:
        pass

    vals_360 = 290.0 + 18.0 * np.sin(2.0 * np.pi * np.arange(360) / 360.0 - 0.5)
    vals_365 = 290.0 + 18.0 * np.sin(2.0 * np.pi * np.arange(365) / 365.0 - 0.5)
    s_360 = summarize_cftime_series(xr.DataArray(vals_360, coords={"time": t_360}, dims=["time"]), hot_thresh_c=33.0)
    s_365 = summarize_cftime_series(xr.DataArray(vals_365, coords={"time": t_365}, dims=["time"]), hot_thresh_c=33.0)
    assert s_360["calendar"] == "360_day" and s_360["n_days"] == 360
    assert s_365["calendar"] == "proleptic_gregorian" and s_365["n_days"] == 365
    assert abs(s_360["normalized_365_hot_days"] - s_365["normalized_365_hot_days"]) <= 2.0

    # 3. Pangeo CMIP6 CSV version deduplication
    pangeo_csv = (
        "activity_id,institution_id,source_id,experiment_id,member_id,table_id,variable_id,grid_label,zstore,dcpp_init_year,version\n"
        "ScenarioMIP,CSIRO-ARCCSS,ACCESS-CM2,ssp245,r1i1p1f1,day,tasmax,gn,s3://cmip6-pds/CMIP6/ScenarioMIP/CSIRO-ARCCSS/ACCESS-CM2/ssp245/r1i1p1f1/day/tasmax/gn/v20191108/,,20191108\n"
        "ScenarioMIP,CSIRO-ARCCSS,ACCESS-CM2,ssp245,r1i1p1f1,day,tasmax,gn,s3://cmip6-pds/CMIP6/ScenarioMIP/CSIRO-ARCCSS/ACCESS-CM2/ssp245/r1i1p1f1/day/tasmax/gn/v20210317/,,20210317\n"
        "ScenarioMIP,MOHC,UKESM1-0-LL,ssp245,r1i1p1f2,day,tasmax,gn,s3://cmip6-pds/CMIP6/ScenarioMIP/MOHC/UKESM1-0-LL/ssp245/r1i1p1f2/day/tasmax/gn/v20190507/,,20190507\n"
    )
    cat_hits = filter_pangeo_cmip6_catalog(pangeo_csv, experiment_id="ssp245", table_id="day", variable_id="tasmax")
    assert len(cat_hits) == 2 and cat_hits[0]["version"] == "20210317"

    # 4. NOAA Atlas 14 PDS vs AMS parser & PNW Error 3.0 guard (Boulder CO Vol 8 v2 fixture)
    assert "fe_text.csv" in build_atlas14_url(40.015, -105.2705, series="pds")
    assert "fe_text_mean.csv" in build_atlas14_url(40.015, -105.2705, series="ams")
    pds_text = (
        "NOAA Atlas 14, Volume 8, Version 2\n"
        "Data type: precipitation depth\n"
        "Units: english\n"
        "Series type: partial duration\n"
        "PRECIPITATION FREQUENCY ESTIMATES\n"
        "by duration for ARI (years):,2,10,100,1000\n"
        "24-hr:,2.06,3.25,5.49,8.21\n"
        "UPPER BOUND OF THE 90% CONFIDENCE INTERVAL\n"
        "by duration for ARI (years):,2,10,100,1000\n"
        "24-hr:,2.52,4.03,7.31,11.6\n"
    )
    ams_text = (
        "NOAA Atlas 14, Volume 8, Version 2\n"
        "Data type: precipitation depth\n"
        "Series type: annual maximum\n"
        "PRECIPITATION FREQUENCY ESTIMATES\n"
        "by duration for AEP (1/years):,1/2,1/10,1/100,1/1000\n"
        "24-hr:,1.87,3.21,5.49,8.21\n"
    )
    pds = parse_atlas14_csv(pds_text)
    ams = parse_atlas14_csv(ams_text)
    seattle = parse_atlas14_csv("Error 3.0: Selected location is not within a project area")
    assert pds["tables"]["mean"]["24-hr"]["2"] == 2.06 and pds["tables"]["upper_90"]["24-hr"]["2"] == 2.52
    assert ams["tables"]["mean"]["24-hr"]["1/2"] == 1.87
    assert pds["tables"]["mean"]["24-hr"]["2"] > ams["tables"]["mean"]["24-hr"]["1/2"]
    assert pds["tables"]["mean"]["24-hr"]["100"] == ams["tables"]["mean"]["24-hr"]["1/100"] == 5.49
    assert seattle["in_project_area"] is False
    return {
        "nex_selected_2015": sel["selected"][0].rsplit("/", 1)[-1],
        "ukesm_n_days": s_360["n_days"],
        "ukesm_norm365_hot_days": s_360["normalized_365_hot_days"],
        "pangeo_latest_access": cat_hits[0]["version"],
        "atlas14_24h_pds_2yr": pds["tables"]["mean"]["24-hr"]["2"],
        "atlas14_24h_ams_1_2": ams["tables"]["mean"]["24-hr"]["1/2"],
        "seattle_in_area": seattle["in_project_area"],
    }


if __name__ == "__main__":
    print(run_cmip6_idf_self_checks())
```

Verified local execution output (`Python 3.14.0` / `numpy 2.4.2` / `xarray 2026.2.0` / `cftime 1.6.5`, synthetic fixtures): `{'nex_selected_2015': 'tasmax_day_ACCESS-CM2_ssp245_r1i1p1f1_gn_2015_v2.0.nc', 'ukesm_n_days': 360, 'ukesm_norm365_hot_days': 52.72, 'pangeo_latest_access': '20210317', 'atlas14_24h_pds_2yr': 2.06, 'atlas14_24h_ams_1_2': 1.87, 'seattle_in_area': False}`, confirming `_v2.0.nc` deduplication, `360_day` `cftime` handling (`2015-02-30`), Pangeo version filtering, and Atlas 14 PDS/AMS/Error 3.0 parsing.

## Verification status of this file

| Item | Label | Check |
| --- | --- | --- |
| `select_latest_nex_gddp_keys` & unit/longitude helpers | Documented (synthetic fixture verified) | Local Python 3.14, December 10, 2026 |
| `summarize_cftime_series` (`360_day` vs `proleptic_gregorian`) | Documented (synthetic `cftime`/`xarray` verified) | Local Python 3.14 / `cftime 1.6.5` / `xarray 2026.2.0`, December 10, 2026 |
| `filter_pangeo_cmip6_catalog` & `parse_atlas14_csv` (PDS/AMS/Error 3.0) | Documented (synthetic fixtures match Dec 8 Boulder/Seattle checks) | Local Python 3.14, December 10, 2026 |
| `fetch_nex_gddp_s3_keys` & `open_pangeo_cmip6_zarr` | Documented, Replay pending | `ast.parse` verified locally (`zarr` absent locally; Dec 8 checks in [cmip6-idf-sources.md](cmip6-idf-sources.md)) |
