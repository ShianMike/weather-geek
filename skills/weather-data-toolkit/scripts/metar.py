"""Retrieve airport observations from the NOAA Aviation Weather Center."""

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


METAR_URL = "https://aviationweather.gov/api/data/metar"
MAX_RESPONSE_BYTES = 2 * 1024 * 1024
MAX_REPORT_FILE_BYTES = 2 * 1024 * 1024

REPORT_TYPES = ("METAR", "SPECI")
STATION_PATTERN = re.compile(r"[A-Z0-9]{4}")
OBSERVATION_TIME_PATTERN = re.compile(r"(\d{2})(\d{2})(\d{2})Z")
SEA_LEVEL_PRESSURE_PATTERN = re.compile(r"SLP(\d{3})")
TEMPERATURE_REMARK_PATTERN = re.compile(r"T([01])(\d{3})([01])(\d{3})")
PRECIPITATION_PATTERN = re.compile(r"([P67])(\d{4}|////)")
PEAK_WIND_PATTERN = re.compile(r"(\d{3})(\d{2})/(\d{1,4})")
RVR_PATTERN = re.compile(r"R(\d{2}[LRC]?)/(\d{4}(?:V\d{4})?)(FT)?(?:/([DUN]))?")
PRECIPITATION_INTERVALS = {
    "P": "hourly",
    "6": "3_or_6_hourly",
    "7": "24_hourly",
}
RVR_TRENDS = {"D": "decreasing", "U": "increasing", "N": "no_change"}


def utc_text(value):
    return value.isoformat().replace("+00:00", "Z")


def decode_automated_station(code):
    return {
        "code": code,
        "precipitation_discriminator": code.startswith("AO2"),
        "augmented": code.endswith("A"),
    }


def decode_sea_level_pressure(token):
    """SLPxxx omits the thousands digit; values roll over in 950.0 to 1049.9 hPa."""
    match = SEA_LEVEL_PRESSURE_PATTERN.fullmatch(token)
    if not match:
        raise ValueError(f"unrecognized sea level pressure group: {token}")
    tenths = int(match.group(1))
    hpa = 1000.0 + tenths / 10.0 if tenths <= 499 else 900.0 + tenths / 10.0
    return {"hpa": round(hpa, 1), "raw": token}


def decode_temperature_remark(token):
    """TsnTTTsnTdTdTd reports temperature and dew point in tenths of a degree."""
    match = TEMPERATURE_REMARK_PATTERN.fullmatch(token)
    if not match:
        raise ValueError(f"unrecognized temperature remark group: {token}")
    air_sign, air, dew_sign, dew = match.groups()
    return {
        "air_temperature_c": (1 if air_sign == "0" else -1) * int(air) / 10.0,
        "dew_point_c": (1 if dew_sign == "0" else -1) * int(dew) / 10.0,
        "raw": token,
    }


def decode_precipitation(token, observation_hour):
    """P, 6, and 7 groups: hundredths of an inch; 0000 is a trace and //// is missing."""
    match = PRECIPITATION_PATTERN.fullmatch(token)
    if not match:
        raise ValueError(f"unrecognized precipitation group: {token}")
    code, digits = match.groups()
    entry = {
        "interval": PRECIPITATION_INTERVALS[code],
        "period_hours": 1 if code == "P" else (24 if code == "7" else None),
        "raw": token,
        "amount_in": None,
        "status": "missing",
    }
    if digits == "////":
        return entry
    if code == "6":
        hour = observation_hour if observation_hour is not None else -1
        if hour % 6 == 0:
            entry["period_hours"] = 6
        elif hour % 3 == 0:
            entry["period_hours"] = 3
    entry["amount_in"] = int(digits) / 100.0
    entry["status"] = "trace" if digits == "0000" else "measurable"
    return entry


def decode_peak_wind(direction, speed, time_token):
    return {
        "direction_deg": int(direction),
        "speed_kt": int(speed),
        "time_past_hour": time_token,
        "minute_past_hour": int(time_token) if len(time_token) <= 2 else None,
        "raw": f"PK WND {direction}{speed}/{time_token}",
    }


def decode_rvr(token):
    match = RVR_PATTERN.fullmatch(token)
    if not match:
        return None
    runway, visibility, unit, trend = match.groups()
    low, _, high = visibility.partition("V")
    return {
        "raw": token,
        "runway": runway,
        "visibility_min": int(low),
        "visibility_max": int(high) if high else None,
        "unit": "feet" if unit == "FT" else "meters",
        "trend": RVR_TRENDS.get(trend),
    }


def decode_remarks(report):
    """Decode the remark groups of one raw METAR or SPECI report."""
    tokens = report.split()
    if not tokens:
        raise ValueError("supply a raw METAR or SPECI report, for example 'METAR KOUN 121253Z ...'")
    index = 0
    report_type = None
    correction = False
    if tokens[0] in REPORT_TYPES:
        report_type = tokens[0]
        index = 1
    if tokens[index : index + 1] == ["COR"]:
        correction = True
        index += 1
    if index >= len(tokens) or not STATION_PATTERN.fullmatch(tokens[index]):
        raise ValueError("the report must start with a four-character station identifier")
    station = tokens[index]
    index += 1

    observed_day = observed_time = observation_hour = None
    remark_start = len(tokens)
    for position in range(index, len(tokens)):
        if tokens[position] == "RMK":
            remark_start = position + 1
            break
        time_match = OBSERVATION_TIME_PATTERN.fullmatch(tokens[position])
        if time_match:
            observed_day = int(time_match.group(1))
            observed_time = f"{time_match.group(2)}{time_match.group(3)}Z"
            observation_hour = int(time_match.group(2))
    if observed_day is None:
        raise ValueError("the report is missing its observation time group, such as 121253Z")

    decoded = {
        "report_type": report_type,
        "correction": correction,
        "station_id": station,
        "observed_day_utc": observed_day,
        "observed_time_utc": observed_time,
        "remarks_raw": " ".join(tokens[remark_start:]) or None,
        "automated_station": None,
        "sea_level_pressure": None,
        "precise_temperatures": None,
        "precipitation": [],
        "peak_wind": None,
        "pressure_tendency": None,
        "runway_visual_range": [],
        "undecoded_remarks": [],
    }

    for token in tokens[index:]:
        rvr = decode_rvr(token)
        if rvr:
            decoded["runway_visual_range"].append(rvr)

    position = remark_start
    while position < len(tokens):
        token = tokens[position]
        following = tokens[position + 1 : position + 3]
        if token in ("AO1", "AO2", "AO1A", "AO2A"):
            decoded["automated_station"] = decode_automated_station(token)
        elif token == "SLPNO":
            decoded["sea_level_pressure"] = {"hpa": None, "raw": token, "status": "not_available"}
        elif SEA_LEVEL_PRESSURE_PATTERN.fullmatch(token):
            decoded["sea_level_pressure"] = decode_sea_level_pressure(token)
        elif TEMPERATURE_REMARK_PATTERN.fullmatch(token):
            decoded["precise_temperatures"] = decode_temperature_remark(token)
        elif PRECIPITATION_PATTERN.fullmatch(token):
            decoded["precipitation"].append(decode_precipitation(token, observation_hour))
        elif (
            token == "PK"
            and following[:1] == ["WND"]
            and position + 2 < len(tokens)
            and PEAK_WIND_PATTERN.fullmatch(tokens[position + 2])
        ):
            direction, speed, time_token = PEAK_WIND_PATTERN.fullmatch(tokens[position + 2]).groups()
            decoded["peak_wind"] = decode_peak_wind(direction, speed, time_token)
            position += 2
        elif token == "PRESFR":
            decoded["pressure_tendency"] = {"code": token, "meaning": "pressure falling rapidly"}
        elif token == "PRESRR":
            decoded["pressure_tendency"] = {"code": token, "meaning": "pressure rising rapidly"}
        elif token == "RVRNO":
            decoded["runway_visual_range"].append(
                {"raw": token, "status": "not_available", "runway": None}
            )
        else:
            decoded["undecoded_remarks"].append(token)
        position += 1
    return decoded


def decode_remarks_file(path):
    text = Path(path).read_text(encoding="utf-8")
    if len(text.encode("utf-8")) > MAX_REPORT_FILE_BYTES:
        raise ValueError("report file exceeds the 2 MB limit")
    reports = [decode_remarks(line) for line in text.splitlines() if line.strip()]
    if not reports:
        raise ValueError("report file contains no METAR or SPECI lines")
    return {"file": str(path), "reports": reports}


def fetch_metars(stations, hours):
    stations = list(dict.fromkeys(station.strip().upper() for station in stations))
    if not stations or any(not re.fullmatch(r"[A-Z]{4}", station) for station in stations):
        raise ValueError("supply one or more four-letter ICAO station identifiers")
    if not 1 <= hours <= 24:
        raise ValueError("METAR lookback must be between 1 and 24 hours")

    url = f"{METAR_URL}?{urlencode({'ids': ','.join(stations), 'format': 'json', 'hours': hours})}"
    request = Request(url, headers={"Accept": "application/json", "User-Agent": "WeatherDataToolkit/0.1"})
    try:
        with urlopen(request, timeout=15) as response:
            body = b"[]" if getattr(response, "status", 200) == 204 else response.read(MAX_RESPONSE_BYTES + 1)
    except HTTPError as exc:
        detail = "rate limit reached, retry later" if exc.code == 429 else exc.reason
        raise OSError(f"NOAA Aviation Weather Center returned HTTP {exc.code}: {detail}") from exc
    except (URLError, TimeoutError) as exc:
        raise OSError(f"Unable to reach the NOAA Aviation Weather Center: {exc}") from exc
    if len(body) > MAX_RESPONSE_BYTES:
        raise ValueError("METAR response is too large; request fewer stations or hours")

    try:
        items = json.loads(body)
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("METAR response is not valid JSON") from exc
    if not isinstance(items, list):
        raise ValueError("METAR response must contain a list of reports")

    reports = []
    for item in items:
        if (
            not isinstance(item, dict)
            or item.get("icaoId") not in stations
            or not isinstance(item.get("rawOb"), str)
            or type(item.get("obsTime")) is not int
        ):
            raise ValueError("METAR response is missing a valid station, observation time, or raw report")
        try:
            observed_at = datetime.fromtimestamp(item["obsTime"], tz=timezone.utc)
        except (OverflowError, OSError, ValueError) as exc:
            raise ValueError("METAR response contains an invalid observation time") from exc
        reports.append(
            {
                "station_id": item["icaoId"],
                "station_name": item.get("name"),
                "observed_at_utc": utc_text(observed_at),
                "reported_at_utc": item.get("reportTime"),
                "received_at_utc": item.get("receiptTime"),
                "report_type": item.get("metarType"),
                "latitude": item.get("lat"),
                "longitude": item.get("lon"),
                "air_temperature_c": item.get("temp"),
                "dew_point_c": item.get("dewp"),
                "wind_direction_deg_true": item.get("wdir"),
                "wind_speed_kt": item.get("wspd"),
                "wind_gust_kt": item.get("wgst"),
                "altimeter_hpa": item.get("altim"),
                "quality_field": item.get("qcField"),
                "raw_report": item["rawOb"],
            }
        )
    reports.sort(key=lambda report: report["observed_at_utc"], reverse=True)
    available_stations = {report["station_id"] for report in reports}
    return {
        "source": "NOAA Aviation Weather Center",
        "request_url": url,
        "retrieved_at_utc": utc_text(datetime.now(timezone.utc)),
        "lookback_hours": hours,
        "requested_stations": stations,
        "stations_without_reports": [station for station in stations if station not in available_stations],
        "reports": reports,
    }
