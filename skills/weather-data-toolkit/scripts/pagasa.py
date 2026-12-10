"""Find Philippine observing stations in PAGASA's WIS2 feature collection."""

import json
import re
from datetime import datetime, timezone
from math import isfinite
from urllib.parse import urlencode

from geo import checked_point
from http_data import ResourceNotFound, get_bytes


STATION_ITEMS = "https://wis.pagasa.dost.gov.ph/oapi/collections/stations/items"
PAGE_SIZE = 100
MAX_PAGES = 10
WIGOS_ID = re.compile(r"[0-9]-[0-9]{1,5}-[0-9]{1,5}-[A-Za-z0-9_-]{1,16}")


def read_json(url):
    data = get_bytes(url, max_bytes=2_000_000, accept="application/geo+json, application/json")
    try:
        document = json.loads(data)
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("PAGASA returned invalid station JSON") from exc
    if not isinstance(document, dict):
        raise ValueError("PAGASA returned an invalid station document")
    return document


def station_record(feature):
    try:
        properties = feature["properties"]
        identifier = properties["wigos_station_identifier"]
        name = properties["name"]
        if feature["type"] != "Feature" or not WIGOS_ID.fullmatch(identifier) or not isinstance(name, str):
            raise ValueError
        coordinates = feature["geometry"]
        if coordinates["type"] != "Point":
            raise ValueError
        longitude, latitude, *height = coordinates["coordinates"]
        checked_point(latitude, longitude)
        if len(height) > 1 or (height and not isfinite(height[0])):
            raise ValueError
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise ValueError("PAGASA returned an invalid station feature") from exc
    return {
        "wigos_id": identifier,
        "traditional_id": properties.get("traditional_station_identifier"),
        "name": name,
        "territory": properties.get("territory_name"),
        "facility_type": properties.get("facility_type"),
        "status": properties.get("status"),
        "latitude": latitude,
        "longitude": longitude,
        "reported_elevation_m": height[0] if height else None,
        "barometer_height_m": properties.get("barometer_height"),
        "topics": properties.get("topics"),
        "oscar_url": properties.get("url"),
        "source_url": f"{STATION_ITEMS}/{identifier}?f=json",
    }


def find_stations(*, query=None, wigos_id=None):
    if wigos_id:
        if not WIGOS_ID.fullmatch(wigos_id):
            raise ValueError("use a WIGOS station ID such as 0-20000-0-98430")
        url = f"{STATION_ITEMS}/{wigos_id}?f=json"
        try:
            record = station_record(read_json(url))
        except ResourceNotFound:
            records = []
        else:
            if record["wigos_id"] != wigos_id:
                raise ValueError("PAGASA returned a different WIGOS station than requested")
            records = [record]
    else:
        url = STATION_ITEMS
        by_id = {}
        offset = 0
        expected = None
        for _ in range(MAX_PAGES):
            page = read_json(f"{url}?{urlencode({'f': 'json', 'limit': PAGE_SIZE, 'offset': offset})}")
            features = page.get("features")
            links = page.get("links")
            matched = page.get("numberMatched")
            if (
                page.get("type") != "FeatureCollection"
                or not isinstance(features, list)
                or not isinstance(links, list)
                or any(not isinstance(link, dict) for link in links)
                or type(matched) is not int
                or matched < 0
            ):
                raise ValueError("PAGASA returned an invalid station collection")
            if expected is not None and expected != matched:
                raise ValueError("PAGASA station collection changed during pagination; rerun the lookup")
            expected = matched
            for feature in features:
                record = station_record(feature)
                identifier = record["wigos_id"]
                if identifier in by_id:
                    raise ValueError("PAGASA returned duplicate station IDs during pagination")
                by_id[identifier] = record
            offset += len(features)
            if offset == expected:
                break
            if offset > expected or not features or not any(link.get("rel") == "next" for link in links):
                raise ValueError("PAGASA station collection is incomplete")
        else:
            raise ValueError("PAGASA station collection exceeds the page limit; use an exact WIGOS ID")
        terms = (query or "").casefold().split()
        records = [
            record for record in by_id.values()
            if all(
                term in " ".join(str(record[field]) for field in ("name", "wigos_id", "traditional_id")).casefold()
                for term in terms
            )
        ]
        records.sort(key=lambda record: (record["name"].casefold(), record["wigos_id"]))
    return {
        "source": "PAGASA WIS2 station metadata",
        "source_url": url,
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "query": query,
        "requested_wigos_id": wigos_id,
        "stations": records,
    }
