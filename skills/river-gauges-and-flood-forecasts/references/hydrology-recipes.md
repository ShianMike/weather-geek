# River gauges, USGS OGC v1, NWM, and flood-API recipes

Executed and syntax-verified Python recipes (`netCDF4` + `numpy` + stdlib) for querying USGS OGC Water Data API v1 (`Provisional` vs `Approved`, `USGS-` ID prefix, mandatory `monitoring_location_id` filter), joining NOAA NWPS (`kcfs` -> `ft³/s`) to NOAA National Water Model (NWM) `channel_rt` NetCDF (`feature_id` / `reachId`, packed `m³/s` -> `ft³/s`), enforcing ECCC Hydrometric time/station bounds against stale returns, preserving UK Environment Agency `mASD` site-datum tags, and decoding Poland IMGW-PIB Hydro water levels (`cm` -> `m`) and alarm tiers. See [hydrology sources](hydrology-sources.md) for verified byte digests and endpoints.

## 1. USGS OGC Water Data API v1 (`Provisional` vs `Approved`) & NWPS `kcfs -> ft³/s` crosswalk

USGS legacy `waterservices.usgs.gov/nwis/iv/` retires on **February 22, 2027**. On the primary **USGS OGC Water Data API v1**, always prepend `USGS-`, always filter `continuous/items` by `monitoring_location_id` (unfiltered `parameter_code=72019` across all U.S. sites times out), query each `parameter_code` separately, and preserve `approval_status` (`Provisional` vs `Approved`). Meanwhile, NOAA NWPS `/stageflow` reports discharge in **`kcfs`** (`1 kcfs = 1,000 ft³/s`).

```python
import json
from datetime import datetime, timezone
from urllib.parse import urlencode

CFS_PER_CMS = 35.3146667
USGS_OGC_BASE = "https://api.waterdata.usgs.gov/ogcapi/v1"


def normalize_usgs_location_id(site_id: str) -> str:
    """Ensure USGS- prefix required by USGS OGC Water Data API v1."""
    s = (site_id or "").strip()
    if not s:
        raise ValueError("site_id is required; unfiltered continuous/items queries can time out.")
    return s if s.upper().startswith("USGS-") else f"USGS-{s}"


def build_usgs_ogc_continuous_url(
    site_id: str,
    parameter_code: str,
    start_utc: str,
    end_utc: str,
    limit: int = 500,
) -> str:
    """Build single-parameter USGS OGC v1 continuous/items query URL."""
    loc_id = normalize_usgs_location_id(site_id)
    param = (parameter_code or "").strip()
    if not param:
        raise ValueError("parameter_code (e.g., '00060', '00065', '72019') is required.")
    qs = urlencode({
        "monitoring_location_id": loc_id,
        "parameter_code": param,
        "datetime": f"{start_utc}/{end_utc}",
        "limit": int(limit),
        "f": "json",
    })
    return f"{USGS_OGC_BASE}/collections/continuous/items?{qs}"


def _to_float_or_none(val):
    if val is None or val == "":
        return None
    return float(val)


def parse_usgs_ogc_continuous(geojson_text: str) -> dict:
    """Parse USGS OGC v1 continuous GeoJSON features, separating Provisional vs Approved."""
    fc = json.loads(geojson_text)
    records = []
    approval_counts = {"Approved": 0, "Provisional": 0, "other": 0}
    for feat in fc.get("features", []):
        props = feat.get("properties") or {}
        status = props.get("approval_status") or "Unknown"
        if status in ("Approved", "Provisional"):
            approval_counts[status] += 1
        else:
            approval_counts["other"] += 1
        records.append({
            "monitoring_location_id": props.get("monitoring_location_id"),
            "parameter_code": props.get("parameter_code"),
            "time_utc": props.get("time"),
            "value": _to_float_or_none(props.get("value")),
            "unit": props.get("unit_of_measure"),
            "approval_status": status,
            "qualifier": props.get("qualifier"),
        })
    return {
        "record_count": len(records),
        "approval_counts": approval_counts,
        "records": records,
    }


def parse_nwps_gauge_and_stageflow(gauge_json: str, stageflow_json: str) -> dict:
    """Extract NWPS lid/usgsId/reachId join keys and convert kcfs flows to ft3/s and m3/s."""
    gauge = json.loads(gauge_json)
    sf = json.loads(stageflow_json)

    flood_cats = ((gauge.get("status") or {}).get("flood") or {}).get("categories")
    reach_raw = gauge.get("reachId")
    reach_id = int(reach_raw) if reach_raw is not None else None

    def _convert_series(block: dict) -> list[dict]:
        sec_units = (block or {}).get("secondaryUnits", "kcfs")
        mult = 1000.0 if str(sec_units).lower() == "kcfs" else 1.0
        out = []
        for pt in (block or {}).get("data", []):
            sec_val = _to_float_or_none(pt.get("secondary"))
            cfs = round(sec_val * mult, 3) if sec_val is not None else None
            cms = round(cfs / CFS_PER_CMS, 3) if cfs is not None else None
            out.append({
                "valid_time": pt.get("validTime"),
                "stage_ft": _to_float_or_none(pt.get("primary")),
                "flow_raw": sec_val,
                "flow_raw_units": sec_units,
                "flow_cfs": cfs,
                "flow_cms": cms,
            })
        return out

    obs = _convert_series(sf.get("observed") or {})
    fcst = _convert_series(sf.get("forecast") or {})
    return {
        "lid": gauge.get("lid"),
        "usgsId": gauge.get("usgsId"),
        "reachId": reach_id,
        "flood_categories_present": bool(flood_cats),
        "observed_count": len(obs),
        "forecast_count": len(fcst),
        "latest_observed": obs[-1] if obs else None,
        "observed": obs,
        "forecast": fcst,
    }
```

## 2. NOAA National Water Model (`channel_rt`) NetCDF reach extraction (`m³/s -> ft³/s`)

NWM `channel_rt` files store `streamflow` across ~2.78 million reaches (`feature_id`) as packed integers (`scale_factor ≈ 0.01`, `add_offset = 0.0`, `_FillValue = -999900`) in **`m3 s-1`**. `netCDF4.Dataset` unpacks and masks automatically by default; check `np.ma.is_masked` explicitly and multiply valid `m³/s` by `35.3146667` (`CFS_PER_CMS`) when reconciling against USGS/NWPS `ft³/s`.

```python
import numpy as np
import netCDF4


def extract_nwm_reach_streamflow(nc_path: str, reach_id: int) -> dict:
    """Locate reachId in NWM channel_rt NetCDF and unpack m3/s -> ft3/s cleanly."""
    target_id = int(reach_id)
    with netCDF4.Dataset(nc_path, "r") as ds:
        fids = np.asarray(ds.variables["feature_id"][:], dtype=np.int64)
        matches = np.flatnonzero(fids == target_id)
        if matches.size == 0:
            raise KeyError(f"reachId={target_id} not found among {fids.size} NWM reaches.")
        idx = int(matches[0])

        sf_var = ds.variables["streamflow"]
        val = sf_var[idx]
        is_masked = bool(np.ma.is_masked(val))
        cms = None if is_masked else float(val)
        cfs = round(cms * CFS_PER_CMS, 3) if cms is not None else None
        kcfs = round(cfs / 1000.0, 4) if cfs is not None else None

        return {
            "reach_id": target_id,
            "feature_index": idx,
            "total_reaches": int(fids.size),
            "init_time": getattr(ds, "model_initialization_time", None),
            "valid_time": getattr(ds, "model_output_valid_time", None),
            "units": getattr(sf_var, "units", "m3 s-1"),
            "masked": is_masked,
            "streamflow_cms": round(cms, 4) if cms is not None else None,
            "streamflow_cfs": cfs,
            "streamflow_kcfs": kcfs,
        }
```

## 3. ECCC Hydrometric OGC, UK Environment Agency Flood (`mASD`), & Poland IMGW Hydro parsers

- **Canada ECCC:** Unbounded `items?limit=2` queries can return stale historical-month rows (`2026-11-08`); require `STATION_NUMBER` or `datetime` bounds and flag stale timestamps.
- **UK Environment Agency:** Telemetry commonly uses **`mASD`** (Meters Above Site Datum), distinct from Ordnance Datum (`mAOD`).
- **Poland IMGW-PIB Hydro (`/api/data/hydro`):** Reports `stan_wody` in **`cm`** (`÷ 100` for `m`) alongside `stan_ostrzegawczy` (warning) and `stan_alarmowy` (alarm).

```python
ECCC_HYDROMETRIC_ITEMS = "https://api.weather.gc.ca/collections/hydrometric-realtime/items"


def build_eccc_hydrometric_url(
    station_number: str | None = None,
    start_utc: str | None = None,
    end_utc: str | None = None,
    limit: int = 100,
) -> str:
    """Require STATION_NUMBER or datetime bounds so ECCC OGC does not return stale unsorted rows."""
    if not station_number and not (start_utc or end_utc):
        raise ValueError(
            "Pass station_number or datetime bounds (start_utc/end_utc); unfiltered ECCC queries can return stale records."
        )
    params = {"limit": int(limit), "f": "json"}
    if station_number:
        params["STATION_NUMBER"] = station_number.strip().upper()
    if start_utc and end_utc:
        params["datetime"] = f"{start_utc}/{end_utc}"
    elif start_utc:
        params["datetime"] = f"{start_utc}/.."
    return f"{ECCC_HYDROMETRIC_ITEMS}?{urlencode(params)}"


def parse_eccc_hydrometric(geojson_text: str, max_age_hours: float = 24.0, reference_utc: str | None = None) -> dict:
    """Parse ECCC Hydrometric OGC GeoJSON and flag stale records older than max_age_hours."""
    fc = json.loads(geojson_text)
    ref_dt = (
        datetime.fromisoformat(reference_utc.replace("Z", "+00:00"))
        if reference_utc
        else datetime.now(timezone.utc)
    )
    records = []
    stale_count = 0
    for feat in fc.get("features", []):
        props = feat.get("properties") or {}
        dt_str = props.get("DATETIME")
        is_stale = False
        if dt_str:
            obs_dt = datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
            age_h = (ref_dt - obs_dt).total_seconds() / 3600.0
            is_stale = age_h > max_age_hours
            if is_stale:
                stale_count += 1
        records.append({
            "station_number": props.get("STATION_NUMBER"),
            "station_name": props.get("STATION_NAME"),
            "datetime_utc": dt_str,
            "level_m": _to_float_or_none(props.get("LEVEL")),
            "level_symbol": props.get("LEVEL_SYMBOL"),
            "discharge_cms": _to_float_or_none(props.get("DISCHARGE")),
            "discharge_symbol": props.get("DISCHARGE_SYMBOL"),
            "is_stale": is_stale,
        })
    return {"record_count": len(records), "stale_count": stale_count, "records": records}


def parse_uk_ea_floods_and_stations(floods_json: str, stations_json: str) -> dict:
    """Parse UK Environment Agency flood alerts & station metadata, preserving mASD datum warnings."""
    floods_data = json.loads(floods_json)
    stations_data = json.loads(stations_json)

    floods = [
        {
            "flood_area_id": item.get("floodAreaID"),
            "severity_level": item.get("severityLevel"),
            "severity": item.get("severity"),
            "time_raised": item.get("timeRaised"),
        }
        for item in floods_data.get("items", [])
    ]

    stations = []
    for stn in stations_data.get("items", []):
        measures_raw = stn.get("measures") or []
        if isinstance(measures_raw, dict):
            measures_raw = [measures_raw]
        parsed_measures = []
        for m in measures_raw:
            unit = m.get("unitName")
            parsed_measures.append({
                "parameter": m.get("parameter"),
                "unit_name": unit,
                "period_s": m.get("period"),
                "datum_warning": (
                    "site_datum_mASD_not_Ordnance_Datum_mAOD" if unit == "mASD" else "check_datum"
                ),
            })
        stations.append({
            "station_reference": stn.get("stationReference"),
            "label": stn.get("label"),
            "measures": parsed_measures,
        })
    return {"flood_count": len(floods), "station_count": len(stations), "floods": floods, "stations": stations}


def parse_imgw_hydro_records(imgw_json: str) -> dict:
    """Parse Poland IMGW-PIB Hydro JSON (stan_wody in cm -> m) and classify alarm states."""
    rows = json.loads(imgw_json)
    parsed = []
    status_counts = {"alarm": 0, "warning": 0, "normal": 0, "unknown": 0}
    for row in rows:
        level_cm = _to_float_or_none(row.get("stan_wody"))
        warn_cm = _to_float_or_none(row.get("stan_ostrzegawczy"))
        alarm_cm = _to_float_or_none(row.get("stan_alarmowy"))
        flow_raw = row.get("przeplyw") if "przeplyw" in row else row.get("przelyw")
        flow_cms = _to_float_or_none(flow_raw)

        if level_cm is not None and alarm_cm is not None and level_cm >= alarm_cm:
            state = "alarm"
        elif level_cm is not None and warn_cm is not None and level_cm >= warn_cm:
            state = "warning"
        elif level_cm is not None:
            state = "normal"
        else:
            state = "unknown"
        status_counts[state] += 1

        parsed.append({
            "station_id": row.get("id_stacji"),
            "station": row.get("stacja"),
            "river": row.get("rzeka"),
            "level_cm": level_cm,
            "level_m": round(level_cm / 100.0, 2) if level_cm is not None else None,
            "warning_cm": warn_cm,
            "alarm_cm": alarm_cm,
            "discharge_cms": flow_cms,
            "alert_state": state,
        })
    return {"station_count": len(parsed), "status_counts": status_counts, "stations": parsed}
```

## 4. Executed synthetic verification demo

```python
import os
import tempfile


def run_hydrology_self_checks() -> dict:
    # 1. USGS OGC v1 URL guard & Provisional vs Approved parsing
    try:
        build_usgs_ogc_continuous_url("", "72019", "2026-12-08T12:00Z", "2026-12-08T14:00Z")
        raise AssertionError("Empty site_id should be blocked")
    except ValueError as exc:
        assert "timed out" in str(exc) or "time out" in str(exc)

    ogc_url = build_usgs_ogc_continuous_url("01646500", "00060", "2026-12-08T12:00Z", "2026-12-08T14:00Z")
    assert "USGS-01646500" in ogc_url and "parameter_code=00060" in ogc_url

    usgs_out = parse_usgs_ogc_continuous(json.dumps({
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {
                    "monitoring_location_id": "USGS-01646500",
                    "parameter_code": "00060",
                    "time": "2026-12-08T12:50:00+00:00",
                    "value": "8160",
                    "unit_of_measure": "ft^3/s",
                    "approval_status": "Provisional",
                    "qualifier": None,
                },
            },
            {
                "type": "Feature",
                "properties": {
                    "monitoring_location_id": "USGS-01646500",
                    "parameter_code": "00060",
                    "time": "2024-01-01T00:00:00+00:00",
                    "value": "9640",
                    "unit_of_measure": "ft^3/s",
                    "approval_status": "Approved",
                    "qualifier": None,
                },
            },
        ],
    }))
    assert usgs_out["approval_counts"] == {"Approved": 1, "Provisional": 1, "other": 0}
    assert usgs_out["records"][0]["value"] == 8160.0

    # 2. NWPS gauge crosswalk & kcfs -> ft3/s conversion
    nwps = parse_nwps_gauge_and_stageflow(
        json.dumps({"lid": "BRKM2", "usgsId": "01646500", "reachId": 4512772, "status": {"flood": {"categories": None}}}),
        json.dumps({
            "observed": {
                "primaryUnits": "ft",
                "secondaryUnits": "kcfs",
                "data": [{"validTime": "2026-12-08T12:50:00Z", "primary": 3.77, "secondary": 8.16}],
            },
            "forecast": {
                "primaryUnits": "ft",
                "secondaryUnits": "kcfs",
                "data": [{"validTime": "2026-12-08T18:00:00Z", "primary": 3.60, "secondary": 6.77}],
            },
        }),
    )
    assert nwps["reachId"] == 4512772 and nwps["flood_categories_present"] is False
    assert nwps["latest_observed"]["flow_cfs"] == 8160.0

    # 3. Real netCDF4 NWM channel_rt packed round-trip inside TemporaryDirectory
    with tempfile.TemporaryDirectory() as tmpdir:
        nc_path = os.path.join(tmpdir, "nwm_channel_rt_test.nc")
        with netCDF4.Dataset(nc_path, "w") as ds:
            ds.model_initialization_time = "2026-12-08_12:00:00"
            ds.model_output_valid_time = "2026-12-08_13:00:00"
            ds.createDimension("feature_id", 3)
            fid_var = ds.createVariable("feature_id", "i4", ("feature_id",))
            fid_var[:] = [101, 4512772, 999]
            sf_var = ds.createVariable("streamflow", "i4", ("feature_id",), fill_value=-999900)
            sf_var.units = "m3 s-1"
            sf_var.scale_factor = 0.01
            sf_var.add_offset = 0.0
            sf_var.set_auto_maskandscale(False)
            sf_var[:] = [1250, 22880, -999900]

        nwm_hit = extract_nwm_reach_streamflow(nc_path, nwps["reachId"])
        nwm_masked = extract_nwm_reach_streamflow(nc_path, 999)
        assert nwm_hit["streamflow_cms"] == 228.8 and round(nwm_hit["streamflow_cfs"], 1) == 8080.0
        assert nwm_masked["masked"] is True and nwm_masked["streamflow_cfs"] is None

    # 4. ECCC unfiltered guard + stale check, UK EA mASD check, IMGW cm -> m alarm check
    try:
        build_eccc_hydrometric_url()
        raise AssertionError("Unfiltered ECCC URL should be rejected")
    except ValueError:
        pass
    eccc = parse_eccc_hydrometric(
        json.dumps({
            "type": "FeatureCollection",
            "features": [{
                "type": "Feature",
                "properties": {"STATION_NUMBER": "05BL004", "DATETIME": "2026-11-08T07:00:00Z", "LEVEL": 1.152, "DISCHARGE": 3.57},
            }],
        }),
        max_age_hours=24.0,
        reference_utc="2026-12-08T12:00:00Z",
    )
    assert eccc["stale_count"] == 1

    uk = parse_uk_ea_floods_and_stations(
        json.dumps({"items": [{"floodAreaID": "061WAF23ThmsTrbs", "severityLevel": 3, "severity": "Flood alert"}]}),
        json.dumps({"items": [{"stationReference": "1029TH", "label": "Bourton Dickler", "measures": [{"parameter": "level", "unitName": "mASD", "period": 900}]}]}),
    )
    assert uk["stations"][0]["measures"][0]["datum_warning"] == "site_datum_mASD_not_Ordnance_Datum_mAOD"

    imgw = parse_imgw_hydro_records(json.dumps([
        {"id_stacji": "150190010", "stacja": "Krakow", "rzeka": "Wisla", "stan_wody": "540", "stan_ostrzegawczy": "370", "stan_alarmowy": "520", "przelyw": "410.5"},
        {"id_stacji": "150190011", "stacja": "Test", "rzeka": "Odra", "stan_wody": "180", "stan_ostrzegawczy": "300", "stan_alarmowy": "400", "przeplyw": None},
    ]))
    assert imgw["status_counts"] == {"alarm": 1, "warning": 0, "normal": 1, "unknown": 0}
    assert imgw["stations"][0]["level_m"] == 5.4

    return {
        "usgs_approvals": usgs_out["approval_counts"],
        "nwps_obs_cfs": nwps["latest_observed"]["flow_cfs"],
        "nwm_cfs": nwm_hit["streamflow_cfs"],
        "eccc_stale": eccc["stale_count"],
        "uk_datum_flag": uk["stations"][0]["measures"][0]["datum_warning"],
        "imgw_alarm_level_m": imgw["stations"][0]["level_m"],
    }


if __name__ == "__main__":
    print(run_hydrology_self_checks())
```

Verified local execution output (`Python 3.14.0` / `netCDF4 1.7.4` / `numpy 2.4.2`, synthetic fixtures): `{'usgs_approvals': {'Approved': 1, 'Provisional': 1, 'other': 0}, 'nwps_obs_cfs': 8160.0, 'nwm_cfs': 8079.996, 'eccc_stale': 1, 'uk_datum_flag': 'site_datum_mASD_not_Ordnance_Datum_mAOD', 'imgw_alarm_level_m': 5.4}`, confirming USGS OGC `Provisional`/`Approved` separation, NWPS `kcfs -> ft³/s`, NWM packed NetCDF4 `m³/s -> ft³/s` round-trip and `_FillValue=-999900` masking, ECCC stale detection, UK EA `mASD` datum tagging, and IMGW `cm -> m` alarm classification.

## Verification status of this file

| Item | Label | Check |
| --- | --- | --- |
| USGS OGC v1 `Provisional`/`Approved` & NWPS `kcfs -> ft³/s` crosswalk | Documented (synthetic fixture verified) | Local Python 3.14, December 10, 2026 |
| NOAA NWM `channel_rt` packed NetCDF4 (`_FillValue=-999900`, `scale_factor=0.01`) | Documented (synthetic NetCDF4 round-trip verified) | Local Python 3.14 / `netCDF4 1.7.4`, December 10, 2026 |
| ECCC Hydrometric freshness, UK EA `mASD`, & IMGW `cm -> m` parsers | Documented (synthetic fixture verified) | Local Python 3.14, December 10, 2026 |
| Live NWPS / USGS OGC / NWM S3 / ECCC / UK EA / IMGW endpoints | Documented (Dec 8–9 checks preserved in sibling ref) | See [hydrology sources](hydrology-sources.md) |
