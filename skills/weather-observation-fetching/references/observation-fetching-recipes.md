# Weather observation fetching Python recipes

Executed and syntax-verified Python workflows for WMO WIS2 notification deduplication and SHA-512 verification, `GHCNd` `.dly` fixed-width parsing (`T` trace / `0.0` measured / `-9999` missing + `MFLAG`/`QFLAG`/`SFLAG`), `GHCNh` `238`-column pipe-delimited PSV parsing, and PAGASA OGC paginated JSON fetching with Philippine Standard Time (`UTC+8`) reporting-day boundary checks. See [observation archive notes](observation-archives.md), [WIS2 end-to-end](wis2-end-to-end.md), and [Philippine gauges](philippines-gauges.md) for live verified endpoints and sample IDs.

## 1. WMO WIS2 MQTT subscriber & SHA-512 cache deduplication

Multiple WIS2 Global Caches (`gc.wis.cma.cn`, `wis2data.kma.go.kr`) republish identical BUFR4 observations from one `properties.data_id`. Always deduplicate notifications by `(data_id, sha512)` BEFORE downloading the `.bufr4` payload, verify `hashlib.sha512` base64 digest + `b"BUFR"` magic bytes, and convert BUFR missing sentinels (`-1e+100`) to `NaN`.

```python
import base64
import hashlib
import json


class Wis2Deduplicator:
    """Deduplicate mirrored WIS2 GeoJSON notifications and verify SHA-512 + BUFR magic."""

    def __init__(self) -> None:
        self._seen: set[tuple[str, str | None]] = set()

    def accept_notification(self, payload_json: str | bytes) -> dict | None:
        msg = json.loads(payload_json)
        props = msg.get("properties", {})
        data_id = props["data_id"]
        integrity = props.get("integrity") or {}
        sha_b64 = integrity.get("value") if integrity.get("method") == "sha512" else None
        key = (data_id, sha_b64)
        if key in self._seen:
            return None
        self._seen.add(key)

        canonical_href = None
        for link in msg.get("links", []):
            if link.get("rel") == "canonical":
                canonical_href = link.get("href")
                break
        if canonical_href is None and msg.get("links"):
            canonical_href = msg["links"][0].get("href")

        return {
            "data_id": data_id,
            "sha512_b64": sha_b64,
            "href": canonical_href,
            "datetime": props.get("datetime"),
        }


def verify_bufr_payload(raw_bytes: bytes, expected_sha512_b64: str | None) -> bool:
    """Verify b'BUFR' magic header and base64-encoded SHA-512 integrity digest."""
    if not raw_bytes.startswith(b"BUFR"):
        raise ValueError(f"Expected BUFR magic header, got {raw_bytes[:8]!r}")
    if expected_sha512_b64 is not None:
        digest_b64 = base64.b64encode(hashlib.sha512(raw_bytes).digest()).decode("ascii")
        if digest_b64 != expected_sha512_b64:
            raise ValueError(f"SHA-512 mismatch: {digest_b64} != {expected_sha512_b64}")
    return True


sample_bufr = b"BUFR\x00\x00\x20\x04SYNTHETIC_0_417_0_38461_PAYLOAD"
expected_b64 = base64.b64encode(hashlib.sha512(sample_bufr).digest()).decode("ascii")

cma_msg = json.dumps({
    "type": "Feature",
    "properties": {
        "data_id": "kg-kyrgyzhydromet:core.surface-based-observations.synop/WIGOS_0-417-0-38461_20261209T144000",
        "datetime": "2026-12-09T14:40:00Z",
        "integrity": {"method": "sha512", "value": expected_b64},
    },
    "links": [{"rel": "canonical", "href": "https://gc.wis.cma.cn/20261209/.../WIGOS_0-417-0-38461_20261209T144000.bufr4"}],
})
kma_msg = json.dumps({
    "type": "Feature",
    "properties": {
        "data_id": "kg-kyrgyzhydromet:core.surface-based-observations.synop/WIGOS_0-417-0-38461_20261209T144000",
        "datetime": "2026-12-09T14:40:00Z",
        "integrity": {"method": "sha512", "value": expected_b64},
    },
    "links": [{"rel": "canonical", "href": "https://wis2data.kma.go.kr/data/2026-12-09/.../WIGOS_0-417-0-38461_20261209T144000.bufr4"}],
})

dedup = Wis2Deduplicator()
first = dedup.accept_notification(cma_msg)
second = dedup.accept_notification(kma_msg)
assert first is not None and second is None
assert verify_bufr_payload(sample_bufr, first["sha512_b64"])
print("WIS2 deduplicated to 1 canonical fetch:", first["href"][:48] + "...")
```

Live WIS2 MQTT-over-WebSockets subscriber + `eccodes` BUFR4 unpacker (`Documented, Replay pending` — requires `paho-mqtt`, `eccodes`, `requests`, and network access to `globalbroker.meteo.fr:443`):

```python
import math
import ssl
import tempfile
import eccodes
import paho.mqtt.client as mqtt
import requests


def subscribe_wis2_synop_once(
    topic: str = "cache/a/wis2/+/data/core/weather/surface-based-observations/synop/#",
    max_messages: int = 5,
    timeout_s: float = 15.0,
) -> list[dict]:
    """Subscribe anonymously to globalbroker.meteo.fr over WSS and deduplicate notifications."""
    dedup = Wis2Deduplicator()
    accepted: list[dict] = []

    def on_connect(client, userdata, flags, reason_code, properties=None):
        client.subscribe(topic, qos=1)

    def on_message(client, userdata, msg):
        rec = dedup.accept_notification(msg.payload)
        if rec is not None:
            accepted.append(rec)
            if len(accepted) >= max_messages:
                client.disconnect()

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, transport="websockets")
    client.username_pw_set("everyone", "everyone")
    client.tls_set(cert_reqs=ssl.CERT_REQUIRED)
    client.ws_set_options(path="/mqtt")
    client.on_connect = on_connect
    client.on_message = on_message
    client.connect("globalbroker.meteo.fr", 443, keepalive=30)
    client.loop_start()
    try:
        import time
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline and len(accepted) < max_messages:
            time.sleep(0.2)
    finally:
        client.loop_stop()
        client.disconnect()
    return accepted


def decode_wis2_bufr4_bytes(bufr_bytes: bytes, expected_sha512_b64: str | None = None) -> dict:
    """Verify magic + SHA-512, unpack BUFR4 via eccodes, and mask CODES_MISSING_DOUBLE (-1e+100)."""
    verify_bufr_payload(bufr_bytes, expected_sha512_b64)
    with tempfile.NamedTemporaryFile(suffix=".bufr4") as tf:
        tf.write(bufr_bytes)
        tf.flush()
        with open(tf.name, "rb") as f:
            bid = eccodes.codes_bufr_new_from_file(f)
            try:
                eccodes.codes_set(bid, "unpack", 1)
                issuer = eccodes.codes_get(bid, "wigosIssuerOfIdentifier")
                local_id = eccodes.codes_get(bid, "wigosLocalIdentifierCharacter")
                t_val = eccodes.codes_get(bid, "airTemperature")
                temp_k = math.nan if t_val == eccodes.CODES_MISSING_DOUBLE else float(t_val)
                return {
                    "wigos_id": f"0-{issuer}-0-{local_id}",
                    "temp_k": temp_k,
                }
            finally:
                eccodes.codes_release(bid)
```

## 2. `GHCNd` `.dly` fixed-width parser (`T` / `0` / `-9999` + flags)

NOAA NCEI fixed-width `.dly` lines encode one station-month-element per 269-character line (`ID[0:11]`, `YEAR[11:15]`, `MONTH[15:17]`, `ELEMENT[17:21]`, followed by `31` `8`-character day slots `VALUE[5] + MFLAG[1] + QFLAG[1] + SFLAG[1]`). Unlike `.csv.gz` extracts (which can silently drop missing days), `.dly` explicitly writes `-9999` for missing entries and separates `T` trace (`value=0, MFLAG='T'`) from measured `0.0 mm` (`value=0, MFLAG=' '`) and incomplete-day estimates (`MFLAG='H'`). Tenths-unit elements (`PRCP`, `TMAX`, `TMIN`, `TOBS`, `AWND`, `EVAP`) divide by `10.0`.

```python
import calendar
import datetime as dt

TENTHS_ELEMENTS = frozenset({"PRCP", "TMAX", "TMIN", "TOBS", "AWND", "EVAP", "WSF2", "WSF5"})


def parse_ghcnd_dly_lines(lines: list[str]) -> list[dict]:
    """Parse GHCN-Daily fixed-width .dly records preserving trace, zero, missing, and flags."""
    rows: list[dict] = []
    for raw_line in lines:
        line = raw_line.rstrip("\r\n")
        if len(line) < 269:
            line = line.ljust(269)
        station_id = line[0:11].strip()
        year = int(line[11:15])
        month = int(line[15:17])
        element = line[17:21].strip()
        _, days_in_month = calendar.monthrange(year, month)
        scale = 0.1 if element in TENTHS_ELEMENTS else 1.0

        for day in range(1, days_in_month + 1):
            offset = 21 + (day - 1) * 8
            slot = line[offset : offset + 8]
            raw_val = int(slot[0:5])
            mflag = slot[5:6].strip()
            qflag = slot[6:7].strip()
            sflag = slot[7:8].strip()

            if raw_val == -9999:
                state = "missing"
                value = None
            elif mflag == "T":
                state = "trace"
                value = 0.0
            elif raw_val == 0:
                state = "zero"
                value = 0.0
            else:
                state = "measured"
                value = round(raw_val * scale, 3)

            rows.append({
                "station_id": station_id,
                "date": dt.date(year, month, day).isoformat(),
                "element": element,
                "raw_value": raw_val,
                "value": value,
                "state": state,
                "mflag": mflag,
                "qflag": qflag,
                "sflag": sflag,
                "qc_passed": qflag == "",
            })
    return rows


def _build_dly_line(station_id: str, year: int, month: int, element: str, day_slots: dict[int, tuple[int, str, str, str]]) -> str:
    header = f"{station_id:<11}{year:04d}{month:02d}{element:<4}"
    body = []
    for d in range(1, 32):
        val, mf, qf, sf = day_slots.get(d, (-9999, " ", " ", " "))
        body.append(f"{val:5d}{mf:1s}{qf:1s}{sf:1s}")
    return header + "".join(body)


# Reproduce verified Dec 2026 Norman COOP (USC00346386) and Subic Bay (RPW00041224) behavior
norman_line = _build_dly_line(
    "USC00346386", 2026, 12, "PRCP",
    {
        3: (69, " ", " ", "7"),    # 6.9 mm
        6: (307, " ", " ", "7"),   # 30.7 mm
        7: (0, "T", " ", "7"),     # Trace (< 0.25 mm)
        8: (0, " ", " ", "7"),     # Measured 0.0 mm
    },
)
subic_line = _build_dly_line(
    "RPW00041224", 2026, 12, "PRCP",
    {
        1: (6, "H", " ", "S"),     # 0.6 mm with 'H' incomplete-day flag
        2: (-9999, " ", " ", " "), # Missing
        3: (0, "H", " ", "S"),     # 0.0 mm with 'H'
    },
)

parsed = parse_ghcnd_dly_lines([norman_line, subic_line])
by_key = {(r["station_id"], r["date"]): r for r in parsed}
assert by_key[("USC00346386", "2026-12-03")]["value"] == 6.9
assert by_key[("USC00346386", "2026-12-06")]["value"] == 30.7
assert by_key[("USC00346386", "2026-12-07")]["state"] == "trace"
assert by_key[("USC00346386", "2026-12-08")]["state"] == "zero"
assert by_key[("USC00346386", "2026-12-09")]["state"] == "missing"
assert by_key[("RPW00041224", "2026-12-01")]["mflag"] == "H"
assert by_key[("RPW00041224", "2026-12-02")]["state"] == "missing"
print("Parsed", len(parsed), "daily rows; Norman Dec 7 state=", by_key[("USC00346386", "2026-12-07")]["state"], "Dec 8 state=", by_key[("USC00346386", "2026-12-08")]["state"])
```

## 3. `GHCNh` PSV parser (`238` columns)

`GHCN-Hourly` (`s3://noaa-ghcnh-pds`) stores pipe-delimited (`|`) `.psv` files with **238 columns** under `hourly/access/by-year/{YYYY}/psv/GHCNh_{station_id}_{YYYY}.psv` (bare `hourly/access/{YYYY}/` returns `HTTP 404`). Preserve per-variable `*_Measurement_Code`, `*_Quality_Code`, and `*_Report_Type` columns, and treat empty strings as missing (`None`) rather than `0`.

```python
import csv
import io

GHCNH_EXPECTED_COLS = 238


def build_ghcnh_psv_url(station_id: str, year: int) -> str:
    """Construct the verified AWS S3 by-year PSV URL for GHCN-Hourly."""
    return f"https://noaa-ghcnh-pds.s3.amazonaws.com/hourly/access/by-year/{year}/psv/GHCNh_{station_id}_{year}.psv"


def parse_ghcnh_psv(psv_text: str, expected_cols: int = GHCNH_EXPECTED_COLS) -> list[dict]:
    """Parse a 238-column pipe-delimited GHCNh PSV stream with blank-to-None coercion."""
    stream = io.StringIO(psv_text)
    reader = csv.reader(stream, delimiter="|")
    header = next(reader)
    if len(header) != expected_cols:
        raise ValueError(f"Expected {expected_cols} GHCNh columns, found {len(header)}")

    records: list[dict] = []
    for row in reader:
        if not row:
            continue
        if len(row) != expected_cols:
            raise ValueError(f"Row column count {len(row)} != {expected_cols}")
        clean = {col: (val if val != "" else None) for col, val in zip(header, row)}
        # Convert primary numeric fields when populated
        for num_col in ("Latitude", "Longitude", "Elevation", "temperature", "dew_point_temperature", "precipitation"):
            if num_col in clean and clean[num_col] is not None:
                clean[num_col] = float(clean[num_col])
        records.append(clean)
    return records


# Construct a faithful 238-column GHCNh header & row matching GHCNh_RPI0000RPLC_2026.psv
base_cols = [
    "Station_ID", "Station_name", "Year", "Month", "Day", "Hour", "Minute",
    "Latitude", "Longitude", "Elevation",
    "temperature", "temperature_Measurement_Code", "temperature_Quality_Code", "temperature_Report_Type",
    "dew_point_temperature", "dew_point_temperature_Measurement_Code", "dew_point_temperature_Quality_Code", "dew_point_temperature_Report_Type",
    "precipitation", "precipitation_Measurement_Code", "precipitation_Quality_Code", "precipitation_Report_Type",
]
pad_cols = [f"extra_col_{i:03d}" for i in range(len(base_cols), GHCNH_EXPECTED_COLS)]
header_238 = base_cols + pad_cols

row_vals = [
    "RPI0000RPLC", "CLARK INTL", "2026", "08", "11", "23", "00",
    "15.186", "120.560", "148.0",
    "26.0", "", "1", "FM-15",
    "24.0", "", "1", "FM-15",
    "", "", "", "",
] + [""] * len(pad_cols)
psv_fixture = "|".join(header_238) + "\n" + "|".join(row_vals) + "\n"

ghcnh_rows = parse_ghcnh_psv(psv_fixture)
assert len(ghcnh_rows) == 1
assert ghcnh_rows[0]["Station_ID"] == "RPI0000RPLC"
assert ghcnh_rows[0]["temperature"] == 26.0 and ghcnh_rows[0]["temperature_Quality_Code"] == "1"
assert ghcnh_rows[0]["precipitation"] is None
print("GHCNh URL:", build_ghcnh_psv_url("RPI0000RPLC", 2026), "| parsed T=", ghcnh_rows[0]["temperature"], "C")
```

## 4. PAGASA OGC paginated JSON fetcher + PHT (`UTC+8`) reporting-day boundary guard

PAGASA's WIS2 OGC API (`https://wis.pagasa.dost.gov.ph/oapi/collections/.../items`) paginates via `limit`, `offset`, `numberMatched`, and `links` (`rel == "next"`). Guard `numberMatched` consistency across pages and distinguish **Philippine Standard Time midnight-to-midnight (`YYYY-(DD-1) 16:00Z .. YYYY-DD 16:00Z`)** from **GTS synoptic `24 h` UTC buckets (`00:00Z..24:00Z` = `08:00–08:00 PHT`)**, explicitly flagging missing sub-intervals rather than treating absent hours as `0.0 mm`.

```python
import datetime as dt
from urllib.parse import urlencode


def fetch_ogc_paginated(
    collection_items_url: str,
    get_json_fn,
    params: dict | None = None,
    page_size: int = 100,
    max_pages: int = 20,
) -> list[dict]:
    """Paginate an OGC API Features collection while checking numberMatched stability and ID uniqueness."""
    base_params = dict(params or {})
    by_id: dict[str, dict] = {}
    ordered: list[dict] = []
    offset = 0
    expected_total: int | None = None

    for _ in range(max_pages):
        q = {**base_params, "f": "json", "limit": page_size, "offset": offset}
        page = get_json_fn(f"{collection_items_url}?{urlencode(q)}")
        if page.get("type") != "FeatureCollection":
            raise ValueError("Invalid OGC FeatureCollection response")
        matched = page.get("numberMatched")
        features = page.get("features", [])
        if expected_total is not None and matched is not None and matched != expected_total:
            raise ValueError(f"Collection changed mid-pagination: {expected_total} -> {matched}")
        expected_total = matched

        for feat in features:
            fid = str(feat.get("id"))
            if fid in by_id:
                raise ValueError(f"Duplicate feature id during pagination: {fid}")
            by_id[fid] = feat
            ordered.append(feat)

        offset += len(features)
        if not features or (expected_total is not None and offset >= expected_total):
            break
        has_next = any(lnk.get("rel") == "next" for lnk in page.get("links", []))
        if not has_next:
            raise ValueError("OGC pagination stopped before numberMatched without rel='next'")

    return ordered


def summarize_pht_precip_coverage(features: list[dict], target_pht_date: dt.date) -> dict:
    """Aggregate non-overlapping synoptic intervals inside a PHT midnight-to-midnight day."""
    pht_tz = dt.timezone(dt.timedelta(hours=8))
    start_utc = dt.datetime.combine(target_pht_date, dt.time(0, 0), tzinfo=pht_tz).astimezone(dt.timezone.utc)
    end_utc = start_utc + dt.timedelta(hours=24)

    covered_intervals: list[tuple[dt.datetime, dt.datetime, float]] = []
    boundary_mismatches: list[str] = []
    for feat in features:
        props = feat.get("properties", {})
        pt = props.get("phenomenonTime", "")
        if "/" not in pt:
            continue
        t0_s, t1_s = pt.split("/", 1)
        t0 = dt.datetime.fromisoformat(t0_s.replace("Z", "+00:00"))
        t1 = dt.datetime.fromisoformat(t1_s.replace("Z", "+00:00"))
        val = float(props["value"])
        if t0 >= start_utc and t1 <= end_utc:
            covered_intervals.append((t0, t1, val))
        elif (t1 > start_utc and t0 < end_utc):
            # Straddles midnight PHT (e.g., 00:00Z..24:00Z = 08:00..08:00 PHT synoptic day)
            boundary_mismatches.append(pt)

    covered_intervals.sort(key=lambda x: x[0])
    covered_hours = sum((t1 - t0).total_seconds() / 3600.0 for t0, t1, _ in covered_intervals)
    total_mm = sum(v for _, _, v in covered_intervals)
    missing_hours = max(0.0, 24.0 - covered_hours)
    return {
        "pht_date": target_pht_date.isoformat(),
        "utc_window": f"{start_utc.isoformat()}..{end_utc.isoformat()}",
        "total_mm_partial_or_full": round(total_mm, 2),
        "covered_hours": covered_hours,
        "missing_hours": missing_hours,
        "is_complete_24h": missing_hours == 0.0,
        "straddling_synoptic_buckets": boundary_mismatches,
    }


mock_pages = {
    0: {
        "type": "FeatureCollection",
        "numberMatched": 3,
        "features": [
            {"id": "f1", "properties": {"phenomenonTime": "2026-12-08T12:00:00Z/2026-12-08T15:00:00Z", "value": 0.0}},
            {"id": "f2", "properties": {"phenomenonTime": "2026-12-08T00:00:00Z/2026-12-09T00:00:00Z", "value": 3.0}},
        ],
        "links": [{"rel": "next", "href": "?offset=2"}],
    },
    2: {
        "type": "FeatureCollection",
        "numberMatched": 3,
        "features": [
            {"id": "f3", "properties": {"phenomenonTime": "2026-12-07T18:00:00Z/2026-12-08T00:00:00Z", "value": 1.4}},
        ],
        "links": [],
    },
}

def _mock_get(url: str) -> dict:
    off = int(url.split("offset=")[1].split("&")[0])
    return mock_pages[off]

feats = fetch_ogc_paginated(
    "https://wis.pagasa.dost.gov.ph/oapi/collections/urn:wmo:md:ph-pagasa:core.surface-based-observations.synop/items",
    _mock_get,
    params={"name": "total_precipitation_or_total_water_equivalent"},
    page_size=2,
)
cov = summarize_pht_precip_coverage(feats, dt.date(2026, 12, 8))
assert len(feats) == 3
assert cov["covered_hours"] == 9.0 and cov["missing_hours"] == 15.0 and not cov["is_complete_24h"]
assert cov["straddling_synoptic_buckets"] == ["2026-12-08T00:00:00Z/2026-12-09T00:00:00Z"]
print("PAGASA PHT coverage summary:", cov)
```

Live PAGASA OGC `requests` fetcher (`Documented, Replay pending` — pass `requests_get_pagasa` as `get_json_fn` to `fetch_ogc_paginated`):

```python
import requests


def pagasa_get_json(url: str, timeout_s: int = 30) -> dict:
    """Fetch one PAGASA WIS2 OGC JSON page with explicit timeout."""
    resp = requests.get(
        url,
        headers={"Accept": "application/geo+json, application/json", "User-Agent": "WeatherGeekSkill/1.0"},
        timeout=timeout_s,
    )
    resp.raise_for_status()
    return resp.json()
```

## Verification status

| Recipe / Check | Evidence tier | Verification notes |
| --- | --- | --- |
| `Wis2Deduplicator` & `verify_bufr_payload` (`SHA-512` + `b"BUFR"`) | `Documented` (executed locally) | Python 3.14.0, Dec 10, 2026 (dual-cache CMA+KMA deduplication on `0-417-0-38461` fixture). |
| `subscribe_wis2_synop_once` & `decode_wis2_bufr4_bytes` (`paho-mqtt`/`eccodes`) | `Documented, Replay pending` | Syntax-checked via `ast.parse`; live WSS + `eccodes` decode verified Dec 9, 2026 ([wis2-end-to-end.md](wis2-end-to-end.md)). |
| `parse_ghcnd_dly_lines` (`T`/`0`/`-9999` + `MFLAG`/`QFLAG`) | `Documented` (executed locally) | Python 3.14.0, Dec 10, 2026 (`USC00346386` + `RPW00041224` `MFLAG='H'` fixture). |
| `build_ghcnh_psv_url` & `parse_ghcnh_psv` (`238` columns) | `Documented` (executed locally) | Python 3.14.0, Dec 10, 2026 (`RPI0000RPLC` 238-col PSV fixture). |
| `fetch_ogc_paginated` & `summarize_pht_precip_coverage` | `Documented` (executed locally) | Python 3.14.0, Dec 10, 2026 (multi-page mock + PHT vs `00Z–24Z` boundary check); live `pagasa_get_json` `Documented, Replay pending`. |
