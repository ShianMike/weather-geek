# Air Quality Forecasts and Dust Python Recipes

Standalone (`stdlib` + `numpy`) helper recipes for classifying **2024 Revised U.S. EPA PM₂.₅ & 8-hr O₃ AQI** breakpoints, masking and comparing NOAA **UFS-AQM Grid `227`** raw vs. `_bc` fields (plus the `eccodes` reader avoiding `cfgrib`'s `OutOfBoundsTimedelta`), indexing **NOAA GEFS-Aerosols** `AOTK`/`PMTF`/`PMTC` byte ranges where `eccodes` maps `shortName='unknown'`, and normalizing **ECCC AQHI** GeoJSON and **FMI AQ WFS** `'NaN'` XML feeds. See [air quality and dust sources](aq-dust-sources.md) for preserved December 8, 2026 decodes.

## 1. Revised Feb 2024 EPA AQI Breakpoints (`PM₂.₅ <= 9.0` Good) & `8-hr O₃`

Effective May 6, 2024 (finalized February 2024), the U.S. EPA tightened the `24-hr PM₂.₅` `Good` upper breakpoint from `12.0` to **`9.0 µg m⁻³`** and lowered `Unhealthy` (`150.4 -> 125.4`), `Very Unhealthy` (`250.4 -> 225.4`), and `Hazardous` (`500.4 -> 325.4`) cutoffs. Always truncate `PM₂.₅` to `0.1 µg m⁻³` and `8-hr O₃` (`ppb`) to integer `1 ppb` before table lookup rather than rounding.

```python
import math
import numpy as np

# Revised Feb 2024 (effective May 6, 2024) 24-hr PM2.5 breakpoints (ug m^-3)
EPA_PM25_2024 = (
    (0.0, 9.0, 0, 50, "Good"),
    (9.1, 35.4, 51, 100, "Moderate"),
    (35.5, 55.4, 101, 150, "Unhealthy for Sensitive Groups"),
    (55.5, 125.4, 151, 200, "Unhealthy"),
    (125.5, 225.4, 201, 300, "Very Unhealthy"),
    (225.5, 325.4, 301, 500, "Hazardous"),
)

# Legacy pre-May 2024 24-hr PM2.5 breakpoints (ug m^-3) for reclassification audits
EPA_PM25_LEGACY = (
    (0.0, 12.0, 0, 50, "Good"),
    (12.1, 35.4, 51, 100, "Moderate"),
    (35.5, 55.4, 101, 150, "Unhealthy for Sensitive Groups"),
    (55.5, 150.4, 151, 200, "Unhealthy"),
    (150.5, 250.4, 201, 300, "Very Unhealthy"),
    (250.5, 350.4, 301, 400, "Hazardous"),
    (350.5, 500.4, 401, 500, "Hazardous"),
)

# 8-hr O3 breakpoints (ppb, integer-truncated); >200 ppb requires 1-hr O3 table
EPA_O3_8HR_PPB = (
    (0, 54, 0, 50, "Good"),
    (55, 70, 51, 100, "Moderate"),
    (71, 85, 101, 150, "Unhealthy for Sensitive Groups"),
    (86, 105, 151, 200, "Unhealthy"),
    (106, 200, 201, 300, "Very Unhealthy"),
)


def truncate_pm25_0p1(val_ugm3):
    """Truncate PM2.5 concentration to 0.1 ug m^-3 per EPA AQI Technical Assistance Doc."""
    return round(math.floor(float(val_ugm3) * 10.0 + 1e-9) / 10.0, 1)


def truncate_o3_ppb(val_ppb):
    """Truncate 8-hr O3 concentration (ppb) to integer."""
    return int(math.floor(float(val_ppb) + 1e-9))


def compute_pm25_aqi(val_ugm3, table=EPA_PM25_2024):
    """Compute scalar 24-hr PM2.5 AQI and category from ug m^-3."""
    if not math.isfinite(val_ugm3) or val_ugm3 < 0.0:
        return {"truncated_ugm3": None, "aqi": None, "category": "Invalid"}
    c = truncate_pm25_0p1(val_ugm3)
    for c_lo, c_hi, i_lo, i_hi, cat in table:
        if c_lo <= c <= c_hi:
            aqi = round(((i_hi - i_lo) / (c_hi - c_lo)) * (c - c_lo) + i_lo)
            return {"truncated_ugm3": c, "aqi": int(aqi), "category": cat, "exceeds_500": False}
    # Above upper Hazardous cutoff (325.4 under 2024 rules): extrapolate linearly, flag >500
    c_lo, c_hi, i_lo, i_hi, cat = table[-1]
    aqi = round(((i_hi - i_lo) / (c_hi - c_lo)) * (c - c_lo) + i_lo)
    return {"truncated_ugm3": c, "aqi": int(aqi), "category": cat, "exceeds_500": True}


def compute_o3_8hr_aqi(val_ppb):
    """Compute 8-hr O3 AQI from ppb (truncated to integer)."""
    if not math.isfinite(val_ppb) or val_ppb < 0.0:
        return {"truncated_ppb": None, "aqi": None, "category": "Invalid"}
    c = truncate_o3_ppb(val_ppb)
    for c_lo, c_hi, i_lo, i_hi, cat in EPA_O3_8HR_PPB:
        if c_lo <= c <= c_hi:
            aqi = round(((i_hi - i_lo) / (c_hi - c_lo)) * (c - c_lo) + i_lo)
            return {"truncated_ppb": c, "aqi": int(aqi), "category": cat, "requires_1hr_o3_table": False}
    return {"truncated_ppb": c, "aqi": None, "category": "Exceeds 8-hr range (>200 ppb)", "requires_1hr_o3_table": True}


def classify_pm25_grid_2024(pm25_ugm3):
    """Vectorized 2024 EPA PM2.5 category counts + legacy Good->Moderate shift audit."""
    arr = np.asarray(pm25_ugm3, dtype=float)
    valid = np.isfinite(arr) & (arr >= 0.0)
    trunc = np.floor(arr * 10.0 + 1e-9) / 10.0
    trunc = np.round(trunc, 1)

    good = valid & (trunc <= 9.0)
    moderate = valid & (trunc >= 9.1) & (trunc <= 35.4)
    usg = valid & (trunc >= 35.5) & (trunc <= 55.4)
    unhealthy = valid & (trunc >= 55.5) & (trunc <= 125.4)
    very_unhealthy = valid & (trunc >= 125.5) & (trunc <= 225.4)
    hazardous = valid & (trunc >= 225.5)
    reclassified = valid & (trunc >= 9.1) & (trunc <= 12.0)

    return {
        "valid_cells": int(valid.sum()),
        "Good": int(good.sum()),
        "Moderate": int(moderate.sum()),
        "USG": int(usg.sum()),
        "Unhealthy": int(unhealthy.sum()),
        "Very Unhealthy": int(very_unhealthy.sum()),
        "Hazardous": int(hazardous.sum()),
        "reclassified_from_legacy_good": int(reclassified.sum()),
    }


# Boundary & legacy comparison checks
b_good = compute_pm25_aqi(9.09)
b_mod = compute_pm25_aqi(9.10)
b_12_2024 = compute_pm25_aqi(12.0, EPA_PM25_2024)
b_12_old = compute_pm25_aqi(12.0, EPA_PM25_LEGACY)
b_vu = compute_pm25_aqi(125.5)
b_haz = compute_pm25_aqi(225.5)
o3_good = compute_o3_8hr_aqi(54.9)
o3_mod = compute_o3_8hr_aqi(55.0)

assert b_good["aqi"] == 50 and b_good["category"] == "Good"
assert b_mod["aqi"] == 51 and b_mod["category"] == "Moderate"
assert b_12_2024["aqi"] == 56 and b_12_2024["category"] == "Moderate"
assert b_12_old["aqi"] == 50 and b_12_old["category"] == "Good"
assert b_vu["aqi"] == 201 and b_vu["category"] == "Very Unhealthy"
assert b_haz["aqi"] == 301 and b_haz["category"] == "Hazardous"
assert o3_good["aqi"] == 50 and o3_good["category"] == "Good"
assert o3_mod["aqi"] == 51 and o3_mod["category"] == "Moderate"

grid_summary = classify_pm25_grid_2024(np.array([3.12, 9.09, 9.10, 11.8, 36.0, 166.6, np.nan]))
assert grid_summary == {
    "valid_cells": 6,
    "Good": 2,
    "Moderate": 2,
    "USG": 1,
    "Unhealthy": 0,
    "Very Unhealthy": 1,
    "Hazardous": 0,
    "reclassified_from_legacy_good": 2,
}
print({"b_9p09": b_good["aqi"], "b_12p0_2024": b_12_2024["aqi"], "b_12p0_legacy": b_12_old["aqi"], "grid": grid_summary})
```

Verified output (local Python 3.14, December 10, 2026): `9.09 µg m⁻³` truncates to `9.0` (`AQI 50 Good`), `9.10` scores `AQI 51 Moderate`, `12.0` shifts from legacy `AQI 50 Good` to `AQI 56 Moderate`, `125.5` enters `Very Unhealthy (201)`, `225.5` enters `Hazardous (301)`, and `54.9 ppb` vs `55.0 ppb` 8-hr O₃ split `Good (50)` vs `Moderate (51)`.

## 2. NOAA `UFS-AQM` `eccodes` Decode (`cfgrib` `OutOfBoundsTimedelta` Workaround) & Grid `227` Masking

Calling `cfgrib.open_datasets()` directly on NCEP AQM Grid `227` GRIB2 files raises `OutOfBoundsTimedelta: Cannot convert -7730941046400 seconds to timedelta64[ns] without overflow` due to statistical `PDT 4.8` time headers. Read messages directly with **`eccodes`** and mask the Grid `227` domain fill value **`missingValue = 9999.0`** before computing statistics or raw-vs-`_bc` shifts:

```python
import numpy as np


def mask_aqm_grid227(values, nj=1025, ni=1473, missing_value=9999.0):
    """Reshape UFS-AQM 1D/2D array and mask 9999.0 fill cells to NaN."""
    arr = np.asarray(values, dtype=float)
    if arr.ndim == 1:
        if arr.size != nj * ni:
            raise ValueError(f"Expected {nj * ni} Grid 227 cells, got {arr.size}")
        arr = arr.reshape((nj, ni))
    return np.where(np.isclose(arr, missing_value, atol=0.5) | (arr >= 9998.5), np.nan, arr)


def compare_raw_vs_bc(raw_2d, bc_2d):
    """Compare valid UFS-AQM raw vs _bc fields and count 2024 Good->Moderate reclassifications."""
    raw = np.asarray(raw_2d, dtype=float)
    bc = np.asarray(bc_2d, dtype=float)
    valid = np.isfinite(raw) & np.isfinite(bc)
    diff = bc[valid] - raw[valid]
    trunc_bc = np.round(np.floor(bc[valid] * 10.0 + 1e-9) / 10.0, 1)
    return {
        "valid_cells": int(valid.sum()),
        "raw_median": round(float(np.median(raw[valid])), 4),
        "bc_median": round(float(np.median(bc[valid])), 4),
        "mean_shift_bc_minus_raw": round(float(np.mean(diff)), 4),
        "reclassified_9p1_to_12p0": int(((trunc_bc >= 9.1) & (trunc_bc <= 12.0)).sum()),
    }


raw_syn = mask_aqm_grid227(np.array([[9999.0, 3.12, 9.80], [11.50, 166.41, 9999.0]]))
bc_syn = mask_aqm_grid227(np.array([[9999.0, 2.93, 9.40], [11.10, 166.60, 9999.0]]))
cmp_res = compare_raw_vs_bc(raw_syn, bc_syn)
assert cmp_res["valid_cells"] == 4
assert cmp_res["mean_shift_bc_minus_raw"] == -0.2
assert cmp_res["reclassified_9p1_to_12p0"] == 2
print(cmp_res)
```

Verified output (local Python 3.14, December 10, 2026): masks `9999.0` domain borders to `NaN` (`4` valid cells remaining), computes `mean_shift_bc_minus_raw = -0.2`, and flags `2` cells falling in `9.1–12.0 µg m⁻³`.

Syntax-verified **`eccodes`** reader (bypasses `cfgrib` `OutOfBoundsTimedelta`; requires the `eccodes` C shared library installed):

```python
# Documented: requires eccodes C library (syntax-verified; verified Dec 8, 2026)
import eccodes
import numpy as np


def read_ufsaqm_eccodes(grib_path, missing_value=9999.0):
    """Decode NOAA UFS-AQM Grid 227 messages directly with eccodes to bypass cfgrib timedelta overflow."""
    messages = []
    with open(grib_path, "rb") as f:
        while True:
            gid = eccodes.codes_grib_new_from_file(f)
            if gid is None:
                break
            try:
                ni = int(eccodes.codes_get(gid, "Ni"))
                nj = int(eccodes.codes_get(gid, "Nj"))
                mv = float(eccodes.codes_get(gid, "missingValue"))
                raw_vals = np.asarray(eccodes.codes_get_array(gid, "values"), dtype=float).reshape((nj, ni))
                fill = mv if np.isfinite(mv) else missing_value
                masked = np.where(np.isclose(raw_vals, fill, atol=0.5), np.nan, raw_vals)
                messages.append({
                    "shortName": eccodes.codes_get(gid, "shortName"),
                    "units": eccodes.codes_get(gid, "units"),
                    "dataDate": int(eccodes.codes_get(gid, "dataDate")),
                    "dataTime": int(eccodes.codes_get(gid, "dataTime")),
                    "forecastTime": int(eccodes.codes_get(gid, "forecastTime")),
                    "shape": (nj, ni),
                    "values": masked,
                })
            finally:
                eccodes.codes_release(gid)
    return messages
```

## 3. NOAA `GEFS-Aerosols` `AOTK` (`shortName='unknown'`) & Dust `.idx` Selector

In `gefs.chem.tHHz.a2d_0p25.fFFF.grib2`, `eccodes` decodes every `AOTK` spectral/species message as `shortName='unknown'` and `units='unknown'`. Parse the companion `.idx` text first so each HTTP `Range` request retains its exact aerosol species (`Total aerosol`, `Dust dry`, `Sulphate dry`), wavelength (`>=5.45e-07,<=5.65e-07` for `550 nm`), and surface `PMTF` (`<2.5 µm`) / `PMTC` (`<10 µm`) label (`µg m⁻³`):

```python
import re

WL_550NM_TOKEN = "aerosol_wavelength >=5.45e-07,<=5.65e-07"


def parse_gefs_chem_idx(idx_text):
    """Parse GEFS-Aerosols .idx into records with exact HTTP Range bounds and species/wavelength tags."""
    lines = [ln.strip() for ln in idx_text.splitlines() if ln.strip()]
    parsed = []
    for ln in lines:
        parts = ln.split(":")
        if len(parts) < 6:
            continue
        rec_num = int(parts[0])
        offset = int(parts[1])
        var = parts[3]
        level = parts[4]
        fcst = parts[5]
        extra = ":".join(parts[6:])
        m_species = re.search(r"aerosol=([^:]+)", extra)
        m_wl = re.search(r"aerosol_wavelength\s+([^:]+)", extra)
        parsed.append({
            "rec": rec_num,
            "start": offset,
            "var": var,
            "level": level,
            "fcst": fcst,
            "species": m_species.group(1) if m_species else None,
            "wavelength": m_wl.group(1) if m_wl else None,
            "raw_extra": extra,
        })
    for i, rec in enumerate(parsed):
        rec["end"] = (parsed[i + 1]["start"] - 1) if (i + 1 < len(parsed)) else None
        rec["range_header"] = f"bytes={rec['start']}-{rec['end']}" if rec["end"] is not None else f"bytes={rec['start']}-"
    return parsed


def select_gefs_aerosol_ranges(
    records,
    species_550nm=("Total aerosol", "Dust dry", "Sulphate dry"),
    include_pm=True,
):
    """Filter .idx records to 550 nm AOTK by species plus surface PMTF/PMTC."""
    selected = []
    for rec in records:
        if rec["var"] == "AOTK" and (WL_550NM_TOKEN in rec["raw_extra"]):
            if rec["species"] in species_550nm:
                selected.append(rec)
        elif include_pm and rec["var"] in ("PMTF", "PMTC") and rec["species"] in ("Total aerosol", "Dust dry"):
            selected.append(rec)
    return selected


sample_idx = "\n".join([
    "1:0:d=2026120800:AOTK:entire atmosphere (considered as a single layer):anl:aerosol=Total aerosol:aerosol_wavelength >=3.35e-07,<=3.45e-07:",
    "5:310200:d=2026120800:AOTK:entire atmosphere (considered as a single layer):anl:aerosol=Total aerosol:aerosol_wavelength >=5.45e-07,<=5.65e-07:",
    "11:645100:d=2026120800:AOTK:entire atmosphere (considered as a single layer):anl:aerosol=Dust dry:aerosol_wavelength >=5.45e-07,<=5.65e-07:",
    "17:980400:d=2026120800:AOTK:entire atmosphere (considered as a single layer):anl:aerosol=Sulphate dry:aerosol_wavelength >=5.45e-07,<=5.65e-07:",
    "25:1320000:d=2026120800:PMTF:surface:anl:aerosol=Dust dry:aerosol_size <2.5e-06:",
    "29:1650500:d=2026120800:PMTC:surface:anl:aerosol=Dust dry:aerosol_size <1e-05:",
    "32:1985000:d=2026120800:COLMD:entire atmosphere (considered as a single layer):anl:aerosol=Dust dry:",
])
recs = parse_gefs_chem_idx(sample_idx)
picks = select_gefs_aerosol_ranges(recs)
assert len(picks) == 5
assert picks[0]["species"] == "Total aerosol" and picks[0]["range_header"] == "bytes=310200-645099"
assert picks[1]["species"] == "Dust dry" and picks[1]["var"] == "AOTK"
assert picks[-1]["var"] == "PMTC" and picks[-1]["range_header"] == "bytes=1650500-1984999"
print([(p["var"], p["species"], p["range_header"]) for p in picks])
```

Verified output (local Python 3.14, December 10, 2026): isolates `5` target records (`3` `550 nm` `AOTK` species + `PMTF`/`PMTC` dust) while excluding `340 nm` `AOTK` and `COLMD`, and assigns exact byte ranges (`bytes=310200-645099`, ..., `bytes=1650500-1984999`).

## 4. `ECCC AQHI` GeoJSON & `FMI AQ WFS` XML (`'NaN'` Guard)

Normalize null values in Canadian `aqhi-observations-realtime` GeoJSON and literal `'NaN'` strings in Finnish `FMI` `BsWfsElement` WFS responses so offline sensor windows never silently pass as valid zero readings:

```python
import json
import math
import xml.etree.ElementTree as ET


def aqhi_risk_band(aqhi_val):
    """Map Canadian AQHI (1-10+) to official ECCC health-risk category."""
    if aqhi_val is None or not math.isfinite(aqhi_val):
        return "Unavailable"
    if aqhi_val <= 3.0:
        return "Low"
    if aqhi_val <= 6.0:
        return "Moderate"
    if aqhi_val <= 10.0:
        return "High"
    return "Very High"


def parse_eccc_aqhi_geojson(geojson_text):
    """Parse ECCC aqhi-observations-realtime / forecasts GeoJSON, filtering None AQHI."""
    fc = json.loads(geojson_text)
    valid, missing = [], 0
    for feat in fc.get("features", []):
        props = feat.get("properties") or {}
        geom = feat.get("geometry") or {}
        coords = geom.get("coordinates") or [None, None]
        raw_val = props.get("aqhi")
        if raw_val is None:
            missing += 1
            continue
        val = float(raw_val)
        if not math.isfinite(val):
            missing += 1
            continue
        valid.append({
            "location": props.get("location_name_en") or props.get("location_id"),
            "aqhi": val,
            "risk": aqhi_risk_band(val),
            "observed": props.get("observation_datetime"),
            "lon": coords[0],
            "lat": coords[1],
        })
    return {"valid": valid, "missing_count": missing}


def _local_name(tag):
    return tag.rsplit("}", 1)[-1]


def parse_fmi_aq_wfs_xml(xml_text):
    """Parse FMI BsWfsElement WFS XML and flag literal 'NaN' strings per species."""
    root = ET.fromstring(xml_text)
    rows = []
    by_param = {}
    for elem in root.iter():
        if _local_name(elem.tag) != "BsWfsElement":
            continue
        rec = {"time": None, "parameter": None, "raw_value": None, "value": None, "pos": None}
        for child in elem.iter():
            lname = _local_name(child.tag)
            txt = (child.text or "").strip()
            if lname == "Time":
                rec["time"] = txt
            elif lname == "ParameterName":
                rec["parameter"] = txt
            elif lname == "ParameterValue":
                rec["raw_value"] = txt
                if txt == "" or txt.upper() == "NAN":
                    rec["value"] = None
                else:
                    v = float(txt)
                    rec["value"] = v if math.isfinite(v) else None
            elif lname == "pos":
                rec["pos"] = txt
        rows.append(rec)
        p = rec["parameter"] or "unknown"
        bucket = by_param.setdefault(p, {"valid": 0, "nan_count": 0})
        if rec["value"] is None:
            bucket["nan_count"] += 1
        else:
            bucket["valid"] += 1
    return {
        "rows": rows,
        "summary_by_parameter": by_param,
        "all_nan": all(r["value"] is None for r in rows) if rows else True,
    }


eccc_sample = json.dumps({
    "type": "FeatureCollection",
    "features": [
        {"type": "Feature", "geometry": {"type": "Point", "coordinates": [-55.66, 48.94]},
         "properties": {"location_name_en": "Grand Falls - Windsor", "aqhi": 1.91, "observation_datetime": "2026-12-08T14:00:00Z"}},
        {"type": "Feature", "geometry": {"type": "Point", "coordinates": [-79.38, 43.65]},
         "properties": {"location_name_en": "Offline Station", "aqhi": None, "observation_datetime": "2026-12-08T14:00:00Z"}},
    ],
})
eccc_out = parse_eccc_aqhi_geojson(eccc_sample)
assert len(eccc_out["valid"]) == 1 and eccc_out["missing_count"] == 1
assert eccc_out["valid"][0]["risk"] == "Low" and eccc_out["valid"][0]["aqhi"] == 1.91

fmi_sample = """<wfs:FeatureCollection xmlns:wfs="http://www.opengis.net/wfs/2.0" xmlns:BsWfs="http://xml.fmi.fi/schema/wfs/2.0" xmlns:gml="http://www.opengis.net/gml/3.2">
  <wfs:member><BsWfs:BsWfsElement>
    <BsWfs:Location><gml:Point><gml:pos>60.17 24.94</gml:pos></gml:Point></BsWfs:Location>
    <BsWfs:Time>2026-12-08T13:00:00Z</BsWfs:Time>
    <BsWfs:ParameterName>PM25_PT1H_avg</BsWfs:ParameterName>
    <BsWfs:ParameterValue>NaN</BsWfs:ParameterValue>
  </BsWfs:BsWfsElement></wfs:member>
  <wfs:member><BsWfs:BsWfsElement>
    <BsWfs:Location><gml:Point><gml:pos>60.17 24.94</gml:pos></gml:Point></BsWfs:Location>
    <BsWfs:Time>2026-12-08T14:00:00Z</BsWfs:Time>
    <BsWfs:ParameterName>O3_PT1H_avg</BsWfs:ParameterName>
    <BsWfs:ParameterValue>42.5</BsWfs:ParameterValue>
  </BsWfs:BsWfsElement></wfs:member>
</wfs:FeatureCollection>"""
fmi_out = parse_fmi_aq_wfs_xml(fmi_sample)
assert fmi_out["summary_by_parameter"]["PM25_PT1H_avg"] == {"valid": 0, "nan_count": 1}
assert fmi_out["summary_by_parameter"]["O3_PT1H_avg"] == {"valid": 1, "nan_count": 0}
assert fmi_out["all_nan"] is False
print({"eccc_valid": len(eccc_out["valid"]), "fmi_summary": fmi_out["summary_by_parameter"]})
```

Verified output (local Python 3.14, December 10, 2026): filters `None` ECCC observations (`Grand Falls - Windsor = 1.91 -> Low`), converts FMI `'NaN'` strings to `None`, and reports per-species `valid` vs `nan_count` counts.

## Verification status of this file

| Item | Label | Check |
| --- | --- | --- |
| 2024 EPA `PM₂.₅` & `8-hr O₃` AQI truncation, breakpoints, & grid audit | Documented (arithmetic + fixture verified) | local Python 3.14 / numpy 2.4.2, December 10, 2026 |
| NOAA UFS-AQM Grid `227` `9999.0` masking & raw vs `_bc` diff | Documented (synthetic fixture verified) | local Python 3.14 / numpy 2.4.2, December 10, 2026 |
| `read_ufsaqm_eccodes` (`cfgrib` `OutOfBoundsTimedelta` bypass) | Documented (syntax-verified) | `ast.parse` locally; `eccodes` C decode verified Dec 8, 2026 ([aq-dust-sources.md](aq-dust-sources.md)) |
| GEFS-Aerosols `.idx` `AOTK` (`550 nm`) / `PMTF` / `PMTC` selector | Documented (synthetic fixture verified) | local Python 3.14, December 10, 2026 |
| ECCC AQHI GeoJSON & FMI AQ WFS `'NaN'` XML parser | Documented (synthetic fixture verified) | local Python 3.14, December 10, 2026 |
| Preserved Dec 8 UFS-AQM, GEFS-Aerosols, ECCC, & FMI decodes | Preserved evidence | Dec 8, 2026 ([aq-dust-sources.md](aq-dust-sources.md)) |
