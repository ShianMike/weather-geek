# International weather bulletins and discussions Python recipes

Executed and syntax-verified Python workflows for parsing all seven national meteorological bulletin ecosystems in [global bulletin routes](global-bulletin-routes.md) and [verified international samples](verified-international-samples.md): ECCC `citypageweather-realtime` GeoJSON + `FXCN06` upper-wind WMO tables, Japan JMA `overview_forecast` & `warning` JSON (`utf-8` + `+09:00` JST), Germany DWD `text_forecasts/txt/` **`cp1252`** bulletins (demonstrating strict `utf-8` failure), Hong Kong HKO quiet-state `{}` / `{"swt": []}` guards, New Zealand MetService CAP RSS -> CAP 1.2 XML, UK Met Office `WarningsRSS`, and Philippines PAGASA HTML forecast/synopsis parsing.

## 1. ECCC `citypageweather` GeoJSON + `FXCN06` upper-wind WMO decoder

ECCC `citypageweather-realtime` exposes bilingual (`en`/`fr`) forecasts and embedded `warnings` lists, while MSC Datamart `dd.weather.gc.ca/today/bulletins/alphanumeric/<YYYYMMDD>/<TT>/<CCCC>/<HH>/` serves raw WMO bulletins such as `FXCN06` upper-level winds/temperatures (`ddff` below 24,000 ft or `ddff+TT`/`ddff-TT` aloft, with `dd >= 51` adding `100 kt` to `ff`, e.g., `7411-15` -> `240°, 111 kt, -15 °C`, and `9900` = light and variable).

```python
import json
import re


def parse_eccc_citypage_feature(geojson_obj: dict) -> list[dict]:
    """Extract site ID, bilingual names, active warnings, and forecast periods from ECCC GeoJSON."""
    sites = []
    for feat in geojson_obj.get("features", []):
        props = feat.get("properties", {})
        name = props.get("name", {})
        warnings = props.get("warnings") or []
        fgroup = (props.get("forecastGroup") or {}).get("forecasts") or []
        sites.append({
            "id": feat.get("id"),
            "name_en": name.get("en") if isinstance(name, dict) else name,
            "name_fr": name.get("fr") if isinstance(name, dict) else None,
            "warning_count": len(warnings),
            "forecast_periods": len(fgroup),
            "first_period": (fgroup[0].get("period", {}).get("textForecastName", {}).get("en") if fgroup else None),
        })
    return sites


FD_GROUP_RE = re.compile(r"^(?P<dd>\d{2})(?P<ff>\d{2})(?P<temp>[+-]\d{2})?$")


def decode_fxcn06_wind_group(group: str) -> dict:
    """Decode one WMO/ECCC FD upper-wind/temp group (e.g. 2028, 2254+00, 7411-15, 9900)."""
    tok = group.strip()
    m = FD_GROUP_RE.fullmatch(tok)
    if not m:
        raise ValueError(f"Invalid FD wind/temp group: {group!r}")
    dd = int(m.group("dd"))
    ff = int(m.group("ff"))
    temp_s = m.group("temp")
    temp_c = int(temp_s) if temp_s is not None else None

    if dd == 99 and ff == 0:
        return {"raw": tok, "dir_deg": None, "speed_kt": 0, "temp_c": temp_c, "light_and_variable": True}
    if dd >= 51:
        dir_deg = (dd - 50) * 10
        speed_kt = ff + 100
    else:
        dir_deg = dd * 10
        speed_kt = ff
    return {"raw": tok, "dir_deg": dir_deg, "speed_kt": speed_kt, "temp_c": temp_c, "light_and_variable": False}


def build_eccc_datamart_dir(yyyymmdd: str, tt: str, office: str, hour_utc: str) -> str:
    """Construct MSC Datamart alphanumeric directory URL."""
    return f"https://dd.weather.gc.ca/today/bulletins/alphanumeric/{yyyymmdd}/{tt.upper()}/{office.upper()}/{int(hour_utc):02d}/"


city_sample = {
    "type": "FeatureCollection",
    "features": [{
        "type": "Feature",
        "id": "bc-27",
        "properties": {
            "name": {"en": "Vernon", "fr": "Vernon"},
            "warnings": [],
            "forecastGroup": {"forecasts": [{"period": {"textForecastName": {"en": "Today"}}}]},
        },
    }],
}
parsed_city = parse_eccc_citypage_feature(city_sample)
assert parsed_city[0]["id"] == "bc-27" and parsed_city[0]["warning_count"] == 0

w_low = decode_fxcn06_wind_group("2028")
w_zero = decode_fxcn06_wind_group("2254+00")
w_jet = decode_fxcn06_wind_group("7411-15")  # Verified FXCN06_CWAO_091520___40908 token
w_lgt = decode_fxcn06_wind_group("9900-05")
assert w_low == {"raw": "2028", "dir_deg": 200, "speed_kt": 28, "temp_c": None, "light_and_variable": False}
assert w_zero == {"raw": "2254+00", "dir_deg": 220, "speed_kt": 54, "temp_c": 0, "light_and_variable": False}
assert w_jet == {"raw": "7411-15", "dir_deg": 240, "speed_kt": 111, "temp_c": -15, "light_and_variable": False}
assert w_lgt["light_and_variable"] and w_lgt["temp_c"] == -5
print("ECCC citypage:", parsed_city[0], "| FXCN06 7411-15:", w_jet)
```

## 2. JMA `overview_forecast` & `warning` JSON parser (`utf-8`, `+09:00` JST)

JMA prefecture JSON endpoints (`/bosai/forecast/data/overview_forecast/<AREA>.json` and `/bosai/warning/data/warning/<AREA>.json`, e.g., `130000` Tokyo) use `UTF-8` and explicit `+09:00` JST timestamps. Guard against the verified retired `HTTP 404` paths (`/bosai/information/data/list.json` and `/bosai/forecast/data/overview_week/130000.json`).

```python
import datetime as dt
import json

JMA_RETIRED_PATHS = (
    "/bosai/information/data/list.json",
    "/bosai/forecast/data/overview_week/",
)


def check_jma_endpoint_url(url: str) -> str:
    """Reject documented JMA 404 routes before requesting."""
    for bad in JMA_RETIRED_PATHS:
        if bad in url:
            raise ValueError(f"JMA path {bad!r} returned HTTP 404; use overview_forecast/<AREA>.json or warning/<AREA>.json")
    return url


def parse_jma_overview_and_warning(overview_bytes: bytes, warning_bytes: bytes) -> dict:
    """Decode JMA overview_forecast and warning JSONs preserving UTF-8 Japanese text and JST/+09:00."""
    ov = json.loads(overview_bytes.decode("utf-8"))
    wn = json.loads(warning_bytes.decode("utf-8"))

    rep_time = dt.datetime.fromisoformat(ov["reportDatetime"])
    active_warnings = []
    for area_type in wn.get("areaTypes", []):
        for area in area_type.get("areas", []):
            area_code = area.get("code")
            for w in area.get("warnings", []):
                status = w.get("status", "")
                if status and status != "解除":  # Exclude cancelled/lifted warnings
                    active_warnings.append({
                        "area_code": area_code,
                        "code": w.get("code"),
                        "status": status,
                    })

    return {
        "publishingOffice": ov.get("publishingOffice"),
        "reportDatetime": ov["reportDatetime"],
        "reportDatetime_utc": rep_time.astimezone(dt.timezone.utc).isoformat().replace("+00:00", "Z"),
        "headlineText": ov.get("headlineText"),
        "text": ov.get("text"),
        "warning_headline": wn.get("headlineText"),
        "active_warnings": active_warnings,
    }


ov_fixture = json.dumps({
    "publishingOffice": "気象庁",
    "reportDatetime": "2026-12-09T16:39:00+09:00",
    "headlineText": "",
    "text": "東京地方は、晴れとなっています。",
}, ensure_ascii=False).encode("utf-8")
wn_fixture = json.dumps({
    "headlineText": "東京地方では、強風や乾燥に注意してください。",
    "areaTypes": [{"areas": [
        {"code": "1310100", "warnings": [{"code": "15", "status": "発表"}, {"code": "10", "status": "解除"}]}
    ]}],
}, ensure_ascii=False).encode("utf-8")

jma_out = parse_jma_overview_and_warning(ov_fixture, wn_fixture)
assert jma_out["publishingOffice"] == "気象庁"
assert jma_out["reportDatetime_utc"] == "2026-12-09T07:39:00Z"
assert jma_out["active_warnings"] == [{"area_code": "1310100", "code": "15", "status": "発表"}]
print("JMA parsed:", jma_out["publishingOffice"], jma_out["reportDatetime_utc"], jma_out["active_warnings"])
```

## 3. DWD `cp1252` `text_forecasts/txt/` decoder (vs `utf-8` decode trap)

DWD OpenData plain-text forecasts (`https://opendata.dwd.de/weather/text_forecasts/txt/`, e.g., `SXDL31_DWAV_LATEST` and `FPDL13_*`) are encoded in **`cp1252`** without a BOM. Always decode raw response bytes explicitly with `cp1252` — decoding as strict `utf-8` crashes with `UnicodeDecodeError` on German umlauts and `ß`.

```python
import re


def decode_dwd_text_bulletin(raw_bytes: bytes) -> dict:
    """Decode DWD text_forecasts/txt/ payload with cp1252 and extract WMO header & title."""
    text = raw_bytes.decode("cp1252")
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    wmo_header = lines[0] if lines and re.match(r"^[A-Z]{4}\d{2}\s+[A-Z]{4}\s+\d{6}", lines[0]) else None
    return {
        "encoding": "cp1252",
        "wmo_header": wmo_header,
        "line_count": len(lines),
        "text": text,
    }


dwd_sample_str = (
    "SXEU31 DWAV 090810\n"
    "SYNOPTISCHE ÜBERSICHT KURZFRIST\n"
    "Mit örtlichen Niederschlägen und stürmischen Böen über Süddeutschland; Großwetterlage.\n"
)
dwd_bytes = dwd_sample_str.encode("cp1252")

try:
    dwd_bytes.decode("utf-8")
    raise AssertionError("Expected UnicodeDecodeError under strict UTF-8")
except UnicodeDecodeError as exc:
    print("Confirmed DWD UTF-8 failure:", type(exc).__name__)

dwd_decoded = decode_dwd_text_bulletin(dwd_bytes)
assert dwd_decoded["wmo_header"] == "SXEU31 DWAV 090810"
assert "ÜBERSICHT" in dwd_decoded["text"] and "Niederschlägen" in dwd_decoded["text"]
print("DWD cp1252 header:", dwd_decoded["wmo_header"])
```

## 4. HKO `{}` / `{"swt": []}` quiet-state guard (`warnsum`, `warningInfo`, `swt`, `flw`, `fnd`)

When no tropical cyclone, rainstorm, or weather tips are in force in Hong Kong, HKO Open Data returns `{}` (`2 B`) for `warnsum`/`warningInfo` and `{"swt": []}` (`10 B`) for `swt`. Treat empty containers explicitly as `active_count = 0` rather than raising `KeyError`.

```python
import json


def parse_hko_payload(data_type: str, raw_bytes: bytes) -> dict:
    """Parse HKO warnsum, warningInfo, swt, flw, or fnd JSON with quiet-state handling."""
    doc = json.loads(raw_bytes.decode("utf-8"))
    dt_lower = data_type.lower()

    if dt_lower in ("warnsum", "warninginfo"):
        if not doc:
            return {"dataType": data_type, "active_count": 0, "warnings": {}}
        if dt_lower == "warnsum":
            return {"dataType": data_type, "active_count": len(doc), "warnings": doc}
        details = doc.get("details", [])
        return {"dataType": data_type, "active_count": len(details), "warnings": details}

    if dt_lower == "swt":
        tips = doc.get("swt") or []
        return {"dataType": "swt", "active_count": len(tips), "tips": tips}

    if dt_lower == "flw":
        return {
            "dataType": "flw",
            "updateTime": doc.get("updateTime"),
            "generalSituation": doc.get("generalSituation"),
            "forecastDesc": doc.get("forecastDesc"),
            "outlook": doc.get("outlook"),
        }

    if dt_lower == "fnd":
        return {
            "dataType": "fnd",
            "updateTime": doc.get("updateTime"),
            "days": len(doc.get("weatherForecast", [])),
            "has_sea_temp": "seaTemp" in doc,
            "has_soil_temp": "soilTemp" in doc,
        }

    raise ValueError(f"Unsupported HKO dataType: {data_type!r}")


assert parse_hko_payload("warnsum", b"{}")["active_count"] == 0
assert parse_hko_payload("warningInfo", b"{}")["active_count"] == 0
assert parse_hko_payload("swt", b'{"swt": []}')["active_count"] == 0
flw_out = parse_hko_payload("flw", b'{"updateTime":"2026-12-09T16:45:00+08:00","generalSituation":"Dry","forecastDesc":"Fine","outlook":"Cool"}')
assert flw_out["updateTime"].endswith("+08:00")
print("HKO quiet guard OK; flw updateTime:", flw_out["updateTime"])
```

## 5. NZ MetService CAP RSS -> CAP 1.2 XML parser

MetService New Zealand publishes an RSS 2.0 channel (`https://alerts.metservice.com/cap/rss`) whose `<item><link>` entries resolve to OASIS CAP 1.2 XML alerts containing `<event>`, `<severity>`, `<areaDesc>`, and `<polygon>` coordinates.

```python
import xml.etree.ElementTree as ET

CAP_NS = "urn:oasis:names:tc:emergency:cap:1.2"


def parse_metservice_rss_links(rss_xml: bytes) -> list[dict]:
    """Extract CAP alert titles and URLs from MetService RSS 2.0 XML."""
    root = ET.fromstring(rss_xml)
    items = []
    for item in root.findall("./channel/item"):
        items.append({
            "title": (item.findtext("title") or "").strip(),
            "link": (item.findtext("link") or "").strip(),
            "pubDate": (item.findtext("pubDate") or "").strip(),
        })
    return items


def parse_metservice_cap_xml(cap_xml: bytes) -> dict:
    """Parse one MetService CAP 1.2 XML alert into structured metadata and polygon vertices."""
    root = ET.fromstring(cap_xml)
    ns = {"cap": CAP_NS}
    info = root.find("cap:info", ns) or root.find("info")
    areas = []
    if info is not None:
        for area in (info.findall("cap:area", ns) or info.findall("area")):
            poly_txt = (area.findtext("cap:polygon", default="", namespaces=ns) or area.findtext("polygon", default="")).strip()
            vertices = []
            for pair in poly_txt.split():
                lat_s, lon_s = pair.split(",", 1)
                vertices.append((float(lat_s), float(lon_s)))
            areas.append({
                "areaDesc": (area.findtext("cap:areaDesc", default="", namespaces=ns) or area.findtext("areaDesc", default="")).strip(),
                "vertices": vertices,
            })
    return {
        "identifier": (root.findtext("cap:identifier", default="", namespaces=ns) or root.findtext("identifier", default="")).strip(),
        "msgType": (root.findtext("cap:msgType", default="", namespaces=ns) or root.findtext("msgType", default="")).strip(),
        "event": (info.findtext("cap:event", default="", namespaces=ns) or info.findtext("event", default="")).strip() if info is not None else "",
        "severity": (info.findtext("cap:severity", default="", namespaces=ns) or info.findtext("severity", default="")).strip() if info is not None else "",
        "areas": areas,
    }


nz_rss = b"""<rss version="2.0"><channel><title>MetService Severe Weather</title>
<item><title>Strong Wind Watch</title><link>https://alerts.metservice.com/cap/alert?id=2.49.0.0.554.0.severeweather.nz.20261209075032946.0</link></item>
</channel></rss>"""
nz_cap = b"""<alert xmlns="urn:oasis:names:tc:emergency:cap:1.2">
  <identifier>2.49.0.0.554.0.severeweather.nz.20261209075032946.0</identifier>
  <msgType>Alert</msgType>
  <info>
    <event>wind</event><severity>Minor</severity>
    <area><areaDesc>Christchurch and Banks Peninsula</areaDesc><polygon>-43.5,172.6 -43.9,173.1 -43.8,172.4 -43.5,172.6</polygon></area>
  </info>
</alert>"""

rss_items = parse_metservice_rss_links(nz_rss)
cap_parsed = parse_metservice_cap_xml(nz_cap)
assert len(rss_items) == 1 and cap_parsed["event"] == "wind" and cap_parsed["severity"] == "Minor"
assert cap_parsed["areas"][0]["areaDesc"] == "Christchurch and Banks Peninsula"
print("MetService CAP:", cap_parsed["event"], cap_parsed["severity"], "vertices:", len(cap_parsed["areas"][0]["vertices"]))
```

## 6. UK Met Office `WarningsRSS` parser (quiet 0-item & active feeds)

UK Met Office `https://www.metoffice.gov.uk/public/data/PWSCache/WarningsRSS/Region/UK` returns a valid `<rss><channel>` document with **0 `<item>` children** when no warnings are active (`~582 B`).

```python
import xml.etree.ElementTree as ET


def parse_ukmo_warnings_rss(rss_xml: bytes) -> dict:
    """Parse UK Met Office WarningsRSS cleanly across quiet (0 items) and active states."""
    root = ET.fromstring(rss_xml)
    channel = root.find("channel")
    if channel is None:
        raise ValueError("Missing <channel> in UKMO WarningsRSS")
    items = []
    for item in channel.findall("item"):
        items.append({
            "title": (item.findtext("title") or "").strip(),
            "link": (item.findtext("link") or "").strip(),
            "description": (item.findtext("description") or "").strip(),
            "pubDate": (item.findtext("pubDate") or "").strip(),
        })
    return {
        "channel_title": (channel.findtext("title") or "").strip(),
        "status": "no_active_warnings" if not items else "active_warnings",
        "item_count": len(items),
        "items": items,
    }


ukmo_quiet = b"""<?xml version="1.0" encoding="utf-8"?>
<rss version="2.0"><channel><title>Met Office Weather Warnings for UK</title>
<description>Warnings</description><language>en-gb</language></channel></rss>"""
ukmo_res = parse_ukmo_warnings_rss(ukmo_quiet)
assert ukmo_res["status"] == "no_active_warnings" and ukmo_res["item_count"] == 0
print("UKMO RSS quiet check:", ukmo_res)
```

## 7. PAGASA `/weather` & `/weather/weather-advisory` HTML synopsis parser

PAGASA public forecast and advisory endpoints (`https://www.pagasa.dost.gov.ph/weather` and `/weather/weather-advisory`) serve UTF-8 HTML (`131–147 KB`) rather than JSON. Strip `<script>`/`<style>` tags with stdlib `HTMLParser`, normalize whitespace, and extract `Synopsis` and `Issued at` blocks cleanly.

```python
import re
from html.parser import HTMLParser


class _VisibleTextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._skip_depth = 0
        self.chunks: list[str] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag.lower() in ("script", "style", "noscript"):
            self._skip_depth += 1

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in ("script", "style", "noscript") and self._skip_depth > 0:
            self._skip_depth -= 1

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0:
            s = data.strip()
            if s:
                self.chunks.append(s)


def parse_pagasa_weather_html(html_text: str) -> dict:
    """Extract Issued-at timestamp and Synopsis narrative from PAGASA /weather HTML."""
    extractor = _VisibleTextExtractor()
    extractor.feed(html_text)
    flat_text = re.sub(r"\s+", " ", " ".join(extractor.chunks)).strip()

    issued_m = re.search(r"Issued at:\s*([^\n]+?(?:AM|PM)\s*,\s*[0-9A-Za-z ]+\d{4})", flat_text, re.IGNORECASE)
    syn_m = re.search(
        r"Synopsis\s+(.*?)(?:\s+Forecast Weather Conditions|\s+Strong to gale|\s+Coastal Waters|$)",
        flat_text,
        re.IGNORECASE,
    )
    return {
        "issued_at": issued_m.group(1).strip() if issued_m else None,
        "synopsis": syn_m.group(1).strip() if syn_m else None,
        "text_length": len(flat_text),
    }


pagasa_html = """<html><head><style>body{color:#000}</style><script>var x=1;</script></head><body>
<div class="panel">Issued at: 5:00 AM, 09 December 2026</div>
<div class="synopsis"><h3>Synopsis</h3><p>Easterlies affecting the country.</p></div>
<div class="forecast"><h3>Forecast Weather Conditions</h3><p>Metro Manila partly cloudy.</p></div>
</body></html>"""
pagasa_out = parse_pagasa_weather_html(pagasa_html)
assert pagasa_out["synopsis"] == "Easterlies affecting the country."
assert "2026" in pagasa_out["issued_at"]
print("PAGASA synopsis:", pagasa_out)
```

Live HTTP fetcher helper across all seven international NMS feeds (`Documented, Replay pending`):

```python
import requests


def fetch_international_bulletin(url: str, expected_encoding: str | None = None, timeout_s: int = 20) -> bytes | str:
    """Fetch an international NMS bulletin returning raw bytes unless expected_encoding is specified."""
    resp = requests.get(url, timeout=timeout_s, headers={"User-Agent": "WeatherGeekSkill/1.0"})
    resp.raise_for_status()
    if expected_encoding is not None:
        return resp.content.decode(expected_encoding)
    return resp.content
```

## Verification status

| Recipe / Check | Evidence tier | Verification notes |
| --- | --- | --- |
| ECCC `citypageweather` + `FXCN06` (`7411-15` -> `240°, 111 kt, -15 °C`) | `Documented` (executed locally) | Python 3.14.0, Dec 10, 2026 (`+100 kt` when `dd >= 51` & `9900` light/var). |
| JMA `overview_forecast` & `warning` JSON (`+09:00` JST & `404` guard) | `Documented` (executed locally) | Python 3.14.0, Dec 10, 2026 (`気象庁` UTF-8 + active vs `解除` filtering). |
| DWD `cp1252` `text_forecasts/txt/` decoder (`utf-8` error assertion) | `Documented` (executed locally) | Python 3.14.0, Dec 10, 2026 (confirmed `UnicodeDecodeError` under `utf-8`). |
| HKO `{}` / `{"swt": []}` quiet guard & MetService/UKMO/PAGASA parsers | `Documented` (executed locally) | Python 3.14.0, Dec 10, 2026 (RSS/CAP XML, UKMO 0-item RSS, PAGASA HTML synopsis). |
| `fetch_international_bulletin` (live HTTP wrapper) | `Documented, Replay pending` | Syntax-checked via `ast.parse`; live samples verified Dec 9, 2026 ([verified-international-samples.md](verified-international-samples.md)). |
