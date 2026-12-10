# NWS point forecasts, NDFD, ACIS, and MOS Python recipes

Executed and syntax-verified Python workflows for resolving `api.weather.gov/points` to quantitative `forecastGridData` series with ISO-8601 duration expansion (`PT1H`, `PT6H`, `P4D`), `wmoUnit:*` conversions, and `qualityControl` `'V'`/`'Z'` filtering on `/stations/{id}/observations/latest`; building NOAA RCC ACIS `POST /StnData` requests with `'T'` trace / `'M'` missing / `'S'`-`'A'` accumulation parsing; and decoding NBM/GFS MOS guidance (`-88` ceiling/cloud-base sentinel and post-November-3-2026 retired `nam_mos` guard). See [NDFD, zones, and MOS guide](ndfd-and-mos-guide.md) and [verified point samples](verified-point-samples.md) for verified endpoints.

## 1. `api.weather.gov/points` -> `forecastGridData` ISO-8601 duration expansion + `qualityControl` filter

Round coordinates to **4 decimal places** (`35.2226,-97.4395`) to avoid `api.weather.gov` precision redirects. Inside `forecastGridData`, each `validTime` uses `<start>/<duration>` where durations span `PT1H`, `PT6H`, or even `P4D` (`probabilityOfPrecipitation`). Handle **intensive** quantities (repeat across covered hours: `temperature`, `probabilityOfPrecipitation`, `windGust`) separately from **extensive** accumulations (`quantitativePrecipitation`: compute hourly average rate `value / hours` rather than duplicating total depth across 6 hours!). On `/stations/{id}/observations/latest`, retain `qualityControl` (`'V'` verified vs `'Z'` missing/unchecked).

```python
import datetime as dt
import re

ISO_DURATION_RE = re.compile(r"^P(?:(?P<days>\d+)D)?(?:T(?:(?P<hours>\d+)H)?(?:(?P<minutes>\d+)M)?)?$")


def format_nws_points_url(lat: float, lon: float) -> str:
    """Format /points/{lat:.4f},{lon:.4f} rounded to 4 decimals to prevent redirects."""
    return f"https://api.weather.gov/points/{lat:.4f},{lon:.4f}"


def parse_iso8601_duration(dur_str: str) -> dt.timedelta:
    """Parse NWS gridpoint ISO-8601 duration strings such as PT1H, PT6H, P4D, or P1DT12H."""
    m = ISO_DURATION_RE.fullmatch(dur_str.strip())
    if not m or not any(m.group(k) for k in ("days", "hours", "minutes")):
        raise ValueError(f"Unsupported ISO-8601 duration: {dur_str!r}")
    return dt.timedelta(
        days=int(m.group("days") or 0),
        hours=int(m.group("hours") or 0),
        minutes=int(m.group("minutes") or 0),
    )


def convert_wmo_unit(value: float | None, uom: str | None) -> tuple[float | None, str]:
    """Convert common NDFD wmoUnit:* values to explicit scientific/metric units."""
    if value is None:
        return None, "missing"
    if uom == "wmoUnit:degC":
        return float(value), "degC"
    if uom == "wmoUnit:km_h-1":
        return round(float(value) / 3.6, 4), "m/s"
    if uom in ("wmoUnit:mm", "wmoUnit:percent", "wmoUnit:m", "wmoUnit:degree_(angle)"):
        return float(value), uom.split(":", 1)[1]
    return float(value), uom or "unknown"


def expand_grid_series(param_obj: dict, extensive_accum: bool = False) -> list[dict]:
    """Expand a forecastGridData parameter series into hourly UTC records without duplicating QPF totals."""
    uom = param_obj.get("uom")
    hourly_rows: list[dict] = []
    for entry in param_obj.get("values", []):
        start_s, dur_s = entry["validTime"].split("/", 1)
        t0 = dt.datetime.fromisoformat(start_s).astimezone(dt.timezone.utc)
        td = parse_iso8601_duration(dur_s)
        total_hours = int(td.total_seconds() // 3600)
        if total_hours < 1 or td.total_seconds() % 3600 != 0:
            raise ValueError(f"Expected integer-hour grid interval, got {dur_s!r}")

        val_conv, unit_label = convert_wmo_unit(entry.get("value"), uom)
        if val_conv is not None and extensive_accum:
            hourly_val = round(val_conv / total_hours, 4)
            unit_label = f"{unit_label}/h"
        else:
            hourly_val = val_conv

        for h in range(total_hours):
            step_start = t0 + dt.timedelta(hours=h)
            hourly_rows.append({
                "valid_start_utc": step_start.isoformat().replace("+00:00", "Z"),
                "valid_end_utc": (step_start + dt.timedelta(hours=1)).isoformat().replace("+00:00", "Z"),
                "source_duration": dur_s,
                "value": hourly_val,
                "unit": unit_label,
                "raw_interval_total": val_conv if extensive_accum else None,
            })
    return hourly_rows


def filter_latest_observation_qc(obs_props: dict, fields: tuple[str, ...]) -> dict[str, dict]:
    """Extract NWS observation quantities with explicit qualityControl ('V' vs 'Z') status."""
    out: dict[str, dict] = {}
    for field in fields:
        item = obs_props.get(field) or {}
        qc = item.get("qualityControl")
        val = item.get("value")
        out[field] = {
            "value": val if (qc == "V" and val is not None) else None,
            "raw_value": val,
            "unitCode": item.get("unitCode"),
            "qualityControl": qc,
            "verified": qc == "V" and val is not None,
        }
    return out


assert format_nws_points_url(35.2226123, -97.4395432) == "https://api.weather.gov/points/35.2226,-97.4395"

# Replicate forecastGridData sample shapes (PT1H temperature, PT6H QPF, P4D PoP, km_h-1 windGust)
sample_grid = {
    "temperature": {"uom": "wmoUnit:degC", "values": [{"validTime": "2026-12-09T00:00:00+00:00/PT1H", "value": 8.333333}]},
    "probabilityOfPrecipitation": {"uom": "wmoUnit:percent", "values": [{"validTime": "2026-12-09T00:00:00+00:00/P4D", "value": 0}]},
    "quantitativePrecipitation": {"uom": "wmoUnit:mm", "values": [{"validTime": "2026-12-09T00:00:00+00:00/PT6H", "value": 6.0}]},
    "windGust": {"uom": "wmoUnit:km_h-1", "values": [{"validTime": "2026-12-09T00:00:00+00:00/PT1H", "value": 7.408}]},
}
pop_hourly = expand_grid_series(sample_grid["probabilityOfPrecipitation"], extensive_accum=False)
qpf_hourly = expand_grid_series(sample_grid["quantitativePrecipitation"], extensive_accum=True)
gust_hourly = expand_grid_series(sample_grid["windGust"], extensive_accum=False)
assert len(pop_hourly) == 96  # P4D -> 96 hourly steps
assert len(qpf_hourly) == 6 and sum(r["value"] for r in qpf_hourly) == 6.0
assert abs(gust_hourly[0]["value"] - (7.408 / 3.6)) < 1e-3

# Replicate KOUN /stations/KOUN/observations/latest QC check
koun_obs = {
    "temperature": {"unitCode": "wmoUnit:degC", "value": 2, "qualityControl": "V"},
    "barometricPressure": {"unitCode": "wmoUnit:Pa", "value": None, "qualityControl": "Z"},
}
qc_out = filter_latest_observation_qc(koun_obs, ("temperature", "barometricPressure"))
assert qc_out["temperature"]["verified"] and qc_out["temperature"]["value"] == 2
assert not qc_out["barometricPressure"]["verified"] and qc_out["barometricPressure"]["qualityControl"] == "Z"
print("Expanded P4D steps:", len(pop_hourly), "| QPF 6h sum:", sum(r["value"] for r in qpf_hourly), "mm | KOUN temp:", qc_out["temperature"]["value"])
```

Live NWS `points -> forecastGridData` fetcher (`Documented, Replay pending`):

```python
import requests


def fetch_point_grid_data(lat: float, lon: float, user_agent: str, timeout_s: int = 20) -> dict:
    """Resolve /points/{lat:.4f},{lon:.4f} and download its forecastGridData JSON."""
    headers = {"User-Agent": user_agent, "Accept": "application/geo+json"}
    pts = requests.get(format_nws_points_url(lat, lon), headers=headers, timeout=timeout_s)
    pts.raise_for_status()
    grid_url = pts.json()["properties"]["forecastGridData"]
    grid_resp = requests.get(grid_url, headers=headers, timeout=timeout_s)
    grid_resp.raise_for_status()
    return grid_resp.json()
```

## 2. NOAA RCC ACIS `POST /StnData` builder & `'T'` trace handling

NOAA Regional Climate Centers' Applied Climate Information System (**ACIS**, `https://data.rcc-acis.org/StnData`) returns daily/monthly records and `1991–2020` normals (`normal: "1"`) as string cells where `"T"` denotes **trace precipitation** (`< 0.01 in`), `"M"` denotes missing, `"S"` denotes value accumulated into a subsequent day (`"1.24A"`). Never coerce `"T"` directly to `float(0.0)` without recording trace-day flags separately.

```python
import re


def build_acis_stndata_payload(
    sid: str,
    sdate: str,
    edate: str,
    elems: list[dict | str] | None = None,
) -> dict:
    """Build a valid JSON request body for POST https://data.rcc-acis.org/StnData."""
    if elems is None:
        elems = [
            {"name": "maxt"},
            {"name": "mint"},
            {"name": "pcpn"},
            {"name": "pcpn", "normal": "1"},
        ]
    return {"sid": sid, "sdate": sdate, "edate": edate, "elems": elems}


def parse_acis_cell(raw_cell: object) -> dict:
    """Parse one ACIS StnData cell preserving Trace ('T'), Missing ('M'), and S/A accumulation codes."""
    tok = str(raw_cell).strip()
    if tok == "T":
        return {"value": 0.0, "state": "trace", "raw": tok}
    if tok == "M":
        return {"value": None, "state": "missing", "raw": tok}
    if tok == "S":
        return {"value": None, "state": "subsequent_accum", "raw": tok}
    m_acc = re.fullmatch(r"(-?\d+(?:\.\d+)?)A", tok)
    if m_acc:
        return {"value": float(m_acc.group(1)), "state": "multi_day_accum_end", "raw": tok}
    return {"value": float(tok), "state": "measured", "raw": tok}


def parse_acis_stndata_response(payload: dict, col_names: tuple[str, ...]) -> list[dict]:
    """Decode ACIS /StnData JSON response rows into typed records with trace/missing tracking."""
    records: list[dict] = []
    for row in payload.get("data", []):
        date_str = row[0]
        rec: dict[str, object] = {"date": date_str}
        for name, cell in zip(col_names, row[1:]):
            rec[name] = parse_acis_cell(cell)
        records.append(rec)
    return records


req_body = build_acis_stndata_payload("OKCthr", "2024-05-03", "2024-05-05")
mock_acis_resp = {
    "meta": {"uid": 32814, "name": "OKLAHOMA CITY AREA"},
    "data": [
        ["2024-05-03", "79", "61", "T", "0.16"],     # Verified Dec 9 OKCthr values
        ["2024-05-04", "75", "58", "0.00", "0.16"],
        ["2024-05-05", "72", "M", "1.24A", "0.16"],
    ],
}
acis_rows = parse_acis_stndata_response(mock_acis_resp, ("maxt", "mint", "pcpn", "pcpn_normal"))
assert acis_rows[0]["pcpn"]["state"] == "trace" and acis_rows[0]["pcpn"]["value"] == 0.0
assert acis_rows[0]["pcpn_normal"]["value"] == 0.16
assert acis_rows[2]["mint"]["state"] == "missing" and acis_rows[2]["pcpn"]["state"] == "multi_day_accum_end"
trace_days = sum(1 for r in acis_rows if r["pcpn"]["state"] == "trace")
print("ACIS OKCthr parsed rows:", len(acis_rows), "| trace_days:", trace_days, "| req keys:", list(req_body))
```

Live ACIS `POST /StnData` helper (`Documented, Replay pending`):

```python
import requests


def post_acis_stndata(sid: str, sdate: str, edate: str, elems: list[dict | str] | None = None, timeout_s: int = 20) -> dict:
    """POST a query to NOAA RCC ACIS /StnData."""
    body = build_acis_stndata_payload(sid, sdate, edate, elems=elems)
    resp = requests.post("https://data.rcc-acis.org/StnData", json=body, timeout=timeout_s)
    resp.raise_for_status()
    return resp.json()
```

## 3. `NBM` / `MOS` (`-88` ceiling sentinel & retired `nam_mos` guard)

Per NOAA **`SCN26-47`**, **`NAM MOS` (`MET` / `nam_mos`) retired on November 3, 2026**; live NOMADS (`nam_mos/prod/`) and post-retirement IEM `mos.json?model=NAM` queries return **`HTTP 404`**. Enforce a pre-flight retirement guard routing live callers to **NBM (`NBS`/`NBH`/`NBE`/`NBX`)** or **GFS MOS (`MAV`/`MEX`)**, while permitting historical pre-retirement (`< 2026-11-03`) IEM `mos.json?model=NAM&runtime=...` queries. When decoding IEM `NBS`/`NBH` JSON rows, convert **`-88`** on `cig` (ceiling height) and `lcb` (lowest cloud base) to `"unlimited_or_clear"` (`None` numeric value) rather than plotting negative cloud heights.

```python
import datetime as dt
from urllib.parse import urlencode

NAM_MOS_RETIREMENT_UTC = dt.datetime(2026, 11, 3, 0, 0, tzinfo=dt.timezone.utc)


def build_mos_query(
    station: str,
    model: str,
    runtime_utc: dt.datetime | None = None,
) -> dict[str, str]:
    """Build NOMADS/IEM MOS routes while blocking post-Nov-3-2026 retired NAM MOS queries."""
    stn = station.strip().upper()
    mdl = model.strip().upper()
    if mdl in ("NAM", "MET", "NAM_MOS"):
        if runtime_utc is None or runtime_utc >= NAM_MOS_RETIREMENT_UTC:
            raise ValueError(
                "NAM MOS (MET / nam_mos) retired Nov 3, 2026 (SCN26-47; HTTP 404 live). "
                "Use model='NBS' or 'GFS' for current runs, or pass runtime_utc < 2026-11-03 for IEM archive."
            )
        rt = runtime_utc.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
        return {
            "source": "IEM MOS Archive (pre-retirement NAM)",
            "iem_json_url": f"https://mesonet.agron.iastate.edu/api/1/mos.json?{urlencode({'station': stn, 'model': 'NAM', 'runtime': rt})}",
        }

    if mdl not in ("GFS", "NBS", "NBH", "NBE", "NBX", "MEX"):
        raise ValueError(f"Unsupported MOS/NBM model code: {model!r}")

    params = {"station": stn, "model": mdl}
    if runtime_utc is not None:
        params["runtime"] = runtime_utc.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    nomads_hint = (
        "https://nomads.ncep.noaa.gov/pub/data/nccf/com/blend/prod/blend.<YYYYMMDD>/<HH>/text/blend_nb{h,s,e,x}tx.t<HH>z"
        if mdl.startswith("NB")
        else "https://nomads.ncep.noaa.gov/pub/data/nccf/com/gfs_mos/prod/gfs_mos.<YYYYMMDD>/mdl_gfs{mav,mex}.t<HH>z"
    )
    return {
        "source": f"IEM / NOMADS {mdl}",
        "iem_json_url": f"https://mesonet.agron.iastate.edu/api/1/mos.json?{urlencode(params)}",
        "nomads_pattern": nomads_hint,
    }


def decode_mos_json_rows(rows: list[dict]) -> list[dict]:
    """Decode IEM /api/1/mos.json rows while masking -88 ceiling/cloud-base sentinels."""
    decoded: list[dict] = []
    for row in rows:
        rec = dict(row)
        for sky_field in ("cig", "lcb"):
            raw_code = rec.get(sky_field)
            if raw_code == -88:
                rec[sky_field] = None
                rec[f"{sky_field}_state"] = "unlimited_or_clear"
            elif raw_code is None:
                rec[f"{sky_field}_state"] = "missing"
            else:
                rec[f"{sky_field}_state"] = "coded_category"
        decoded.append(rec)
    return decoded


# 1. Verify retired NAM MOS guard
try:
    build_mos_query("KOKC", "NAM")
    raise AssertionError("Should reject live NAM MOS query")
except ValueError as exc:
    print("Blocked live NAM MOS:", exc)

pre_ret_nam = build_mos_query("KOKC", "NAM", runtime_utc=dt.datetime(2024, 5, 6, 12, 0, tzinfo=dt.timezone.utc))
assert "model=NAM" in pre_ret_nam["iem_json_url"]

# 2. Verify -88 ceiling/lcb sentinel decoding (matching verified Dec 9 KOKC NBS sample)
nbs_sample = [{"ftime": "2026-12-09T12:00:00Z", "tmp": 51, "dpt": 31, "sky": 1, "gst": 11, "cig": -88, "lcb": -88}]
decoded_nbs = decode_mos_json_rows(nbs_sample)
assert decoded_nbs[0]["cig"] is None and decoded_nbs[0]["cig_state"] == "unlimited_or_clear"
assert decoded_nbs[0]["lcb"] is None and decoded_nbs[0]["lcb_state"] == "unlimited_or_clear"
print("Decoded NBS -88 sentinel cleanly:", decoded_nbs[0])
```

## Verification status

| Recipe / Check | Evidence tier | Verification notes |
| --- | --- | --- |
| `format_nws_points_url`, `expand_grid_series` (`PT1H`/`PT6H`/`P4D`), `filter_latest_observation_qc` | `Documented` (executed locally) | Python 3.14.0, Dec 10, 2026 (verified `P4D=96h`, `PT6H` QPF rate split, `KOUN` `'V'` vs `'Z'`). |
| `fetch_point_grid_data` & `post_acis_stndata` (live HTTP wrappers) | `Documented, Replay pending` | Syntax-checked via `ast.parse`; live `/points/35.2226,-97.4395` & `OKCthr` verified Dec 9, 2026 ([verified-point-samples.md](verified-point-samples.md)). |
| `build_acis_stndata_payload` & `parse_acis_stndata_response` (`'T'`/`'M'`/`'S'`/`'A'`) | `Documented` (executed locally) | Python 3.14.0, Dec 10, 2026 (`OKCthr` `2024-05-03` trace & normal fixture). |
| `build_mos_query` (`nam_mos` retirement guard) & `decode_mos_json_rows` (`-88` sentinel) | `Documented` (executed locally) | Python 3.14.0, Dec 10, 2026 (live `NAM` block, pre-Nov-3-2026 archive URL, `cig=-88`/`lcb=-88`). |
