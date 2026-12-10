"""Active NWS watches, warnings, and advisories from api.weather.gov."""

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode

from geo import checked_point
from http_data import get_bytes


ALERTS_URL = "https://api.weather.gov/alerts/active"
USER_AGENT = "WeatherDataToolkit/0.2 (weather-geek command-line toolkit)"
MAX_RESPONSE_BYTES = 16 * 1024 * 1024

# VTEC: /product.ACTION.OFFF.PHEN.SIGN.ETN.begin-end/ (NWS VTEC Users Guide).
VTEC_PATTERN = re.compile(
    r"/(?P<product>[OTEX])\.(?P<action>[A-Z]{3})\.(?P<office>[A-Z0-9]{4})\."
    r"(?P<phenomenon>[A-Z]{2})\.(?P<significance>[A-Z])\.(?P<etn>\d{4})\."
    r"(?P<begin>[0-9TZ]*)-(?P<end>[0-9TZ]*)/"
)

VTEC_ACTIONS = {
    "NEW": "new event",
    "CON": "event continues",
    "EXA": "area extended to the east",
    "EXB": "area extended to the west",
    "EXT": "event extended in time",
    "CAN": "event cancelled",
    "EXP": "event expiring",
    "UPG": "event upgraded",
    "COR": "correction to a previous report",
}


def utc_text(value):
    return value.isoformat().replace("+00:00", "Z")


def parse_vtec_datetime(token):
    if not token:
        return None
    match = re.fullmatch(r"(\d{2})(\d{2})(\d{2})T(\d{2})(\d{2})Z", token)
    if not match:
        return None
    year, month, day, hour, minute = (int(part) for part in match.groups())
    year += 2000 if year <= 69 else 1900
    try:
        return utc_text(datetime(year, month, day, hour, minute, tzinfo=timezone.utc))
    except ValueError:
        return None


def decode_vtec(raw):
    match = VTEC_PATTERN.fullmatch(raw)
    if not match:
        raise ValueError(f"unrecognized VTEC string: {raw}")
    begin = match.group("begin")
    end = match.group("end")
    return {
        "raw": raw,
        "product_class": match.group("product"),
        "action": match.group("action"),
        "action_meaning": VTEC_ACTIONS.get(match.group("action")),
        "office": match.group("office"),
        "phenomenon": match.group("phenomenon"),
        "significance": match.group("significance"),
        "event_tracking_number": int(match.group("etn")),
        "begin_utc": parse_vtec_datetime(begin),
        "begin_raw": begin or None,
        "end_utc": parse_vtec_datetime(end),
        "end_raw": end or None,
    }


def ugc_codes(properties):
    geocode = properties.get("geocode")
    if isinstance(geocode, dict) and isinstance(geocode.get("UGC"), list):
        return [code for code in geocode["UGC"] if isinstance(code, str)]
    zones = properties.get("affectedZones")
    if isinstance(zones, list):
        return [
            part for zone in zones if isinstance(zone, str) for part in [zone.rsplit("/", 1)[-1]]
        ]
    return []


def same_codes(properties):
    geocode = properties.get("geocode")
    if isinstance(geocode, dict) and isinstance(geocode.get("SAME"), list):
        return [code for code in geocode["SAME"] if isinstance(code, str)]
    return []


def decode_feature(feature):
    properties = feature["properties"]
    vtec = properties.get("vtec")
    records = [decode_vtec(raw) for raw in (vtec or []) if isinstance(raw, str)]
    geometry = feature.get("geometry")
    geometry_type = geometry.get("type") if isinstance(geometry, dict) else None
    return {
        "id": properties.get("id") or feature.get("id"),
        "event": properties.get("event"),
        "headline": properties.get("headline"),
        "message_type": properties.get("messageType"),
        "severity": properties.get("severity"),
        "urgency": properties.get("urgency"),
        "certainty": properties.get("certainty"),
        "sender": properties.get("sender"),
        "sender_name": properties.get("senderName"),
        "sent": properties.get("sent"),
        "effective": properties.get("effective"),
        "onset": properties.get("onset"),
        "expires": properties.get("expires"),
        "ends": properties.get("ends"),
        "area_description": properties.get("areaDesc"),
        "vtec": records,
        "geometry_type": geometry_type,
        "area_basis": "polygon" if geometry_type else "ugc_zones",
        "ugc_codes": ugc_codes(properties),
        "same_codes": same_codes(properties),
    }


def parse_alerts(body, *, mode, source_url=None, file=None):
    try:
        data = json.loads(body)
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("alert response is not valid JSON") from exc
    if not isinstance(data, dict) or not isinstance(data.get("features"), list):
        raise ValueError("alert response must contain a list of features")
    alerts = []
    for feature in data["features"]:
        if not isinstance(feature, dict) or not isinstance(feature.get("properties"), dict):
            raise ValueError("alert response contains a feature without properties")
        alerts.append(decode_feature(feature))
    return {
        "source": "NOAA National Weather Service api.weather.gov",
        "mode": mode,
        "request_url": source_url,
        "file": file,
        "retrieved_at_utc": utc_text(datetime.now(timezone.utc)),
        "count": len(alerts),
        "alerts": alerts,
    }


def area_code(value):
    code = value.strip().upper()
    if not re.fullmatch(r"[A-Z]{2}", code):
        raise ValueError("area must be a two-letter state or marine code, such as TX")
    return code


def build_url(area=None, point=None):
    if (area is None) == (point is None):
        raise ValueError("choose exactly one of --area, --point, or --file")
    params = {}
    if area is not None:
        params["area"] = area_code(area)
    if point is not None:
        latitude, longitude = checked_point(*point)
        params["point"] = f"{latitude},{longitude}"
    return f"{ALERTS_URL}?{urlencode(params)}"


def fetch_alerts(area=None, point=None):
    url = build_url(area=area, point=point)
    body = get_bytes(
        url, max_bytes=MAX_RESPONSE_BYTES, accept="application/geo+json", user_agent=USER_AGENT
    )
    return parse_alerts(body, mode="live", source_url=url)


def read_alert_file(path):
    path = Path(path)
    body = path.read_bytes()
    if len(body) > MAX_RESPONSE_BYTES:
        raise ValueError(f"alert file exceeds the {MAX_RESPONSE_BYTES}-byte limit")
    return parse_alerts(body, mode="offline", file=str(path))
