# Radar product discovery Python recipes

Executed and syntax-verified Python workflows for programmatic radar route selection (filtering by region, quantity, retention window, numeric vs display format, and authentication), parsing the four primary catalog protocols (AWS S3 XML, STAC/OGC API JSON, Apache HTML directory listings, THREDDS XML), sniffing downloaded binary headers against HTML/CAPTCHA error traps, and recording SHA-256 provenance.

## 1. Programmatic radar route selector with retention and access screening

Match a requested `(region, quantity, age_hours, require_numeric)` tuple against verified public and key-gated routes before making HTTP calls. Reject display-only layers (`IDR00004`, WMS/GIFs) when numeric data are required, warn on expired rolling caches (OPERA `24 h`, MRRL `48 h`, CHMI `~3.5 d`), and flag auth/CAPTCHA gates (`KNMI 401`, `CEMADEN CAPTCHA`, `CWA key`).

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class RadarRoute:
    route_id: str
    region: str
    quantities: tuple[str, ...]
    data_type: str       # "polar_volume" | "numeric_grid" | "display_image"
    retention_hours: float | None  # None = multi-year archive
    auth: str            # "keyless" | "api_key" | "captcha" | "request"
    endpoint: str


ROUTES = [
    RadarRoute("nexrad-l2", "US", ("DBZH", "VEL", "ZDR", "RHOHV"), "polar_volume", None, "keyless", "https://unidata-nexrad-level2.s3.amazonaws.com/"),
    RadarRoute("mrms-pds", "US", ("DBZH", "QPE", "MESH", "AZSHEAR", "ZDR", "RHOHV"), "numeric_grid", None, "keyless", "https://noaa-mrms-pds.s3.amazonaws.com/"),
    RadarRoute("opera-ord", "EU", ("DBZH", "RATE", "ACRR", "PVOL"), "numeric_grid", 24.0, "keyless", "https://api.meteogate.eu/eu-eumetnet-weather-radar/"),
    RadarRoute("opera-odyssey", "EU", ("DBZH", "RATE", "ACRR"), "numeric_grid", None, "request", "mailto:support.opera@eumetnet.eu"),
    RadarRoute("dwd-opendata", "DE", ("DBZH", "VEL", "ACRR"), "polar_volume", 48.0, "keyless", "https://opendata.dwd.de/weather/radar/"),
    RadarRoute("dwd-radklim", "DE", ("ACRR",), "numeric_grid", None, "keyless", "https://opendata.dwd.de/climate_environment/CDC/grids_germany/hourly/radolan/reproc/2017_002/"),
    RadarRoute("fmi-aws", "FI", ("DBZH", "TH", "VEL"), "polar_volume", None, "keyless", "https://fmi-opendata-radar-volume-hdf5.s3.eu-west-1.amazonaws.com/"),
    RadarRoute("dmi-stac", "DK", ("DBZH", "PVOL"), "numeric_grid", 180 * 24.0, "keyless", "https://opendataapi.dmi.dk/v1/radardata/collections"),
    RadarRoute("chmi-czrad", "CZ", ("DBZH", "ZDR", "RHOHV", "ACRR"), "polar_volume", 84.0, "keyless", "https://opendata.chmi.cz/meteorology/weather/radar/"),
    RadarRoute("aura-rq0", "AU", ("DBZH", "VRADH", "TH"), "polar_volume", None, "keyless", "https://thredds.nci.org.au/thredds/catalog/rq0/catalog.html"),
    RadarRoute("bom-idr00004", "AU", ("DBZH",), "display_image", 24.0, "keyless", "https://www.bom.gov.au/products/IDR00004.loop.shtml"),
    RadarRoute("mrrl-interrad", "GLOBAL", ("DBZH", "VEL"), "polar_volume", 48.0, "keyless", "https://feeds.mrrl.net/polling/"),
    RadarRoute("knmi-opendata", "NL", ("DBZH", "ACRR"), "numeric_grid", None, "api_key", "https://api.dataplatform.knmi.nl/open-data/v1/datasets"),
    RadarRoute("cemaden-br", "BR", ("DBZH", "ZDR", "RHOHV"), "polar_volume", None, "captcha", "https://mapainterativo.cemaden.gov.br/download/downradares.php"),
]


def select_radar_routes(region: str, quantity: str, age_hours: float, require_numeric: bool = True) -> dict:
    """Rank accessible radar routes and surface explicit retention/auth exclusions."""
    eligible, excluded = [], []
    for r in ROUTES:
        if r.region not in (region, "GLOBAL") or quantity not in r.quantities:
            continue
        if require_numeric and r.data_type == "display_image":
            excluded.append((r.route_id, "display_only"))
            continue
        if r.retention_hours is not None and age_hours > r.retention_hours:
            excluded.append((r.route_id, f"expired_{int(r.retention_hours)}h_rolling"))
            continue
        if r.auth in ("captcha", "api_key"):
            excluded.append((r.route_id, f"gated_{r.auth}"))
            continue
        eligible.append(r)
    return {"eligible": [r.route_id for r in eligible], "excluded": excluded}


print("EU historical (30 days = 720h) ACRR:", select_radar_routes("EU", "ACRR", age_hours=720.0))
print("AU live (2h) numeric DBZH:", select_radar_routes("AU", "DBZH", age_hours=2.0, require_numeric=True))
print("BR DBZH:", select_radar_routes("BR", "DBZH", age_hours=12.0))
```

## 2. Parse S3 XML, STAC JSON (DMI singular asset), Apache HTML, and THREDDS XML

All four open-radar listing formats parse with Python's standard library (`xml.etree.ElementTree`, `json`, `html.parser`). Note DMI STAC items use `asset.data.href` (singular `asset`, not `assets`)! Live network fetches are `Documented, Replay pending`.

```python
import json
import xml.etree.ElementTree as ET
from html.parser import HTMLParser


def parse_s3_keys(xml_text: str) -> list[str]:
    ns = {"s3": "http://s3.amazonaws.com/doc/2006-03-01/"}
    root = ET.fromstring(xml_text)
    return [el.text for el in root.findall(".//s3:Contents/s3:Key", ns) if el.text]


def parse_dmi_stac_items(stac_json_text: str) -> list[str]:
    doc = json.loads(stac_json_text)
    hrefs = []
    for feat in doc.get("features", []):
        href = feat.get("asset", {}).get("data", {}).get("href") or feat.get("assets", {}).get("data", {}).get("href")
        if href:
            hrefs.append(href)
    return hrefs


def parse_thredds_datasets(catalog_xml_text: str) -> list[str]:
    ns = {"th": "http://www.unidata.ucar.edu/namespaces/thredds/InvCatalog/v1.0"}
    root = ET.fromstring(catalog_xml_text)
    return [ds.attrib["urlPath"] for ds in root.findall(".//th:dataset[@urlPath]", ns)]


class _DirHTMLParser(HTMLParser):
    def __init__(self, suffix: str):
        super().__init__()
        self.suffix = suffix
        self.links: list[str] = []

    def handle_starttag(self, tag: str, attrs):
        if tag.lower() == "a":
            for k, v in attrs:
                if k.lower() == "href" and v and v.endswith(self.suffix):
                    self.links.append(v)


def parse_apache_dir(html_text: str, suffix: str = ".hdf") -> list[str]:
    p = _DirHTMLParser(suffix)
    p.feed(html_text)
    return p.links


print("S3:", parse_s3_keys('<ListBucketResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/"><Contents><Key>2026/12/08/fianj/202612080000_fianj_PVOL.h5</Key></Contents></ListBucketResult>'))
print("DMI STAC:", parse_dmi_stac_items('{"features":[{"asset":{"data":{"href":"https://opendataapi.dmi.dk/v1/radardata/download/dksam_202612081205.vol.h5"}}}]}'))
print("THREDDS:", parse_thredds_datasets('<catalog xmlns="http://www.unidata.ucar.edu/namespaces/thredds/InvCatalog/v1.0"><dataset name="d" urlPath="rq0/39/2026/vol/39_20261208.pvol.zip"/></catalog>'))
print("Apache:", parse_apache_dir('<a href="T_PAYB60_C_OKPR_20261208132526.hdf">file</a>', suffix=".hdf"))
```

## 3. Binary magic-header sniffer and provenance record builder

Always verify the downloaded payload's leading bytes before passing it to an HDF5/GRIB2/MetPy decoder: portals like IMGW `Volumy/BRZ/` or CEMADEN return HTML (`<!DOCTYPE html>` / `<html>`) with `HTTP 200` on anonymous or CAPTCHA-gated downloads.

```python
import hashlib


def inspect_radar_payload(payload: bytes, source_url: str, route_id: str) -> dict:
    """Verify binary container magic bytes vs HTML error/CAPTCHA trap and compute SHA-256."""
    head = payload[:32]
    if head.startswith(b"\x89HDF\r\n\x1a\n"):
        fmt = "HDF5/ODIM"
    elif head.startswith(b"AR2V"):
        fmt = "NEXRAD_ARCHIVE_II"
    elif head.startswith(b"GRIB"):
        fmt = "GRIB2"
    elif head.startswith(b"\x1f\x8b"):
        fmt = "GZIP"
    elif head.startswith(b"PK\x03\x04"):
        fmt = "ZIP"
    elif head.lstrip()[:15].lower().startswith((b"<!doctype", b"<html")):
        fmt = "HTML_ERROR_OR_CAPTCHA"
    else:
        fmt = "UNKNOWN"

    return {
        "route_id": route_id,
        "source_url": source_url,
        "bytes": len(payload),
        "sha256": hashlib.sha256(payload).hexdigest(),
        "detected_format": fmt,
        "evidence_tier": "Blocked_HTML" if fmt == "HTML_ERROR_OR_CAPTCHA" else "Sample checked",
    }


print(inspect_radar_payload(b"\x89HDF\r\n\x1a\n" + b"\x00" * 16, "https://example.org/scan.h5", "fmi-aws"))
print(inspect_radar_payload(b"<!DOCTYPE html><title>CAPTCHA</title>", "https://example.org/brz.vol", "imgw-vol"))
```

## Verification status

| Recipe / Check | Evidence tier | Verification notes |
| --- | --- | --- |
| Radar route selector (`US`, `EU`, `DE`, `AU`, `BR` retention & auth) | `Documented` (executed locally) | Python 3.14.0, Dec 10, 2026. |
| S3 XML, DMI STAC, THREDDS XML, and Apache HTML parsers | `Documented` (executed locally) | Python 3.14.0, Dec 10, 2026 (synthetic catalog responses). |
| Binary magic-header sniffer (`HDF5`/`AR2V`/`GRIB`/`HTML`) + SHA-256 | `Documented` (executed locally) | Python 3.14.0, Dec 10, 2026. |
| Live HTTP listing & payload retrieval across portals | `Documented, Replay pending` | Endpoint checks across all listed portals verified Dec 8–9 (`product-routes.md`). |
