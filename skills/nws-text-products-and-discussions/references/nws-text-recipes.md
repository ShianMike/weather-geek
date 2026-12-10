# NWS text product, VTEC, and IEM API Python recipes

Executed and syntax-verified Python workflows for building `User-Agent`-compliant NOAA NWS `/products` queries (rejecting absent standalone codes like `MCD`/`MPD`/`MAV`), parsing P-VTEC and H-VTEC strings across **2024–2025 Hazard Simplification** (`WC->EC/CW`, `EH->XH`), expanding `>` UGC zone ranges and 4/5/8/9-digit `LAT...LON` polygons, enforcing IEM AFOS/API v1 parameter rules (`pil <= 6`, 3-letter `wfo`, required `cycle`), and detecting retired IEM `/geojson/` HTML redirects. See [VTEC, UGC, CAP, and delivery](vtec-ugc-cap-and-delivery.md), [NWEM, WEA, and IEM API](nwem-wea-and-iem-api.md), and [verified NWS samples](verified-nws-samples.md) for live verified outputs.

## 1. Compliant `User-Agent` NWS `/products` query builder & invalid-code guard

`api.weather.gov` requires a descriptive `User-Agent` header (identifying app/script + contact URL or email) and explicitly omits standalone `MCD`, `MPD`, `BLU`, and MOS codes (`MAV`, `MEX`, `MET`, `NBH`, `NBS`, `NBE`, `NBX`) from `/products/types`. Group `PMD` sub-bulletins by `wmoCollectiveId` (`FXUS01`–`FXUS21`, `FXCA20`).

```python
NON_API_PRODUCT_ROUTES = {
    "MCD": "Use /products/types/SWO live or IEM pil=SWOMCD / /api/1/nws/spc_mcd.geojson",
    "MPD": "Use WPC metwatch_mpd.php live or IEM pil=FFGMPD / /api/1/nws/wpc_mpd.geojson",
    "BLU": "Absent from api.weather.gov/products/types",
    "MAV": "Absent from /products/types; use NOMADS gfs_mos/prod/ or IEM mos.json?model=GFS",
    "MEX": "Absent from /products/types; use NOMADS gfs_mos/prod/ or IEM mos.json?model=GFS",
    "MET": "Retired Nov 3, 2026 (SCN26-47); use pre-retirement IEM mos.json?model=NAM&runtime=...",
    "NBH": "Absent from /products/types; use NOMADS blend/prod/ or IEM AFOS/mos.json",
    "NBS": "Absent from /products/types; use NOMADS blend/prod/ or IEM mos.json?model=NBS",
    "NBE": "Absent from /products/types; use NOMADS blend/prod/ or IEM AFOS",
    "NBX": "Absent from /products/types; use NOMADS blend/prod/",
}

PMD_WMO_TO_SUBPIL = {
    "FXUS01": "PMDSPD",
    "FXUS02": "PMDEPD",
    "FXUS03": "PMDEP3",
    "FXUS04": "PMDEP4",
    "FXUS05": "PMDEP5",
    "FXUS06": "PMDEP6",
    "FXUS07": "PMDEP7",
    "FXUS20": "PMDSA",
    "FXCA20": "PMDCA",
    "FXUS21": "PMDTHR",
}


def build_nws_products_request(
    product_code: str,
    user_agent: str,
    location_id: str | None = None,
    accept: str = "application/ld+json",
) -> dict:
    """Build headers and endpoint URL for api.weather.gov/products with code/User-Agent guards."""
    ua = (user_agent or "").strip()
    if len(ua) < 8 or ua.lower().startswith(("python-requests", "curl/", "mozilla/5.0")):
        raise ValueError(f"Provide an identifying NWS User-Agent with contact info, got {user_agent!r}")
    code = product_code.strip().upper()
    if code in NON_API_PRODUCT_ROUTES:
        raise ValueError(f"{code} is not a /products/types code: {NON_API_PRODUCT_ROUTES[code]}")
    url = f"https://api.weather.gov/products/types/{code}"
    if location_id:
        url = f"{url}/locations/{location_id.strip().upper()}"
    return {
        "url": url,
        "headers": {"User-Agent": ua, "Accept": accept},
    }


req_afd = build_nws_products_request("afd", "WeatherGeekSkill/1.0 (ops@example.org)", location_id="oun")
assert req_afd["url"] == "https://api.weather.gov/products/types/AFD/locations/OUN"
assert PMD_WMO_TO_SUBPIL["FXUS01"] == "PMDSPD"

try:
    build_nws_products_request("MPD", "WeatherGeekSkill/1.0 (ops@example.org)")
    raise AssertionError("Expected ValueError for MPD")
except ValueError as exc:
    print("Blocked non-API code:", exc)

try:
    build_nws_products_request("AFD", "python-requests/2.32.0")
    raise AssertionError("Expected ValueError for generic User-Agent")
except ValueError as exc:
    print("Blocked generic User-Agent:", exc)
```

Live `api.weather.gov/products` fetcher (`Documented, Replay pending`):

```python
import requests


def fetch_nws_products_json(product_code: str, user_agent: str, location_id: str | None = None, timeout_s: int = 20) -> dict:
    """Fetch recent NWS text product metadata from api.weather.gov."""
    req = build_nws_products_request(product_code, user_agent, location_id=location_id)
    resp = requests.get(req["url"], headers=req["headers"], timeout=timeout_s)
    resp.raise_for_status()
    return resp.json()
```

## 2. P-VTEC / H-VTEC parser (2024–2025 Hazard Simplification), UGC ranges, and `LAT...LON` polygons

Decode operational/test/experimental P-VTEC (`/k.aaa.cccc.pp.s.####.begin-end/`), H-VTEC (`/nwsli.s.ic.begin.crest.end.fr/`), **2024–2025 Hazard Simplification** renames (`WC.W -> EC.W`, `WC.Y -> CW.Y`, `EH.W -> XH.W`), `>` UGC zone ranges (`LMZ344>346`), and both WFO space-delimited (`4`/`5`-digit west lon like `11336`) and national-center concatenated (`8`/`9`-digit `SWOMCD` / `FFGMPD` EOF) `LAT...LON` polygon strings.

```python
import datetime as dt
import re

PVTEC_RE = re.compile(
    r"/(?P<k>[OPEXT])\.(?P<action>[A-Z]{3})\.(?P<office>[A-Z0-9]{4})\."
    r"(?P<phen>[A-Z]{2})\.(?P<sig>[A-Z])\.(?P<etn>\d{4})\."
    r"(?P<begin>\d{6}T\d{4}Z)-(?P<end>\d{6}T\d{4}Z)/"
)
HVTEC_RE = re.compile(
    r"/(?P<nwsli>[A-Z0-9]{5})\.(?P<severity>[0-3NU])\.(?P<cause>[A-Z]{2})\."
    r"(?P<begin>\d{6}T\d{4}Z)\.(?P<crest>\d{6}T\d{4}Z)\.(?P<end>\d{6}T\d{4}Z)\."
    r"(?P<record>[A-Z]{2})/"
)

HAZARD_SIMPLIFICATION_FORWARD = {
    "WC.W": "EC.W",  # Wind Chill Warning -> Extreme Cold Warning (Fall 2024)
    "WC.Y": "CW.Y",  # Wind Chill Advisory -> Cold Weather Advisory (Fall 2024)
    "EH.W": "XH.W",  # Excessive Heat Warning -> Extreme Heat Warning (Spring 2025)
}
HAZARD_SIMPLIFICATION_REVERSE = {v: k for k, v in HAZARD_SIMPLIFICATION_FORWARD.items()}


def _vtec_ts(tok: str) -> str | None:
    if tok == "000000T0000Z":
        return None
    return dt.datetime.strptime(tok, "%y%m%dT%H%MZ").replace(tzinfo=dt.timezone.utc).isoformat().replace("+00:00", "Z")


def normalize_hazard_simplification(phen: str, sig: str) -> dict[str, object]:
    """Normalize pre- and post-2024/2025 VTEC phenomena/significance pairs for cross-year queries."""
    code = f"{phen}.{sig}"
    canonical = HAZARD_SIMPLIFICATION_FORWARD.get(code, code)
    legacy = HAZARD_SIMPLIFICATION_REVERSE.get(canonical)
    equivalent_set = tuple(sorted({code, canonical} | ({legacy} if legacy else set())))
    return {
        "raw": code,
        "canonical_post_2025": canonical,
        "legacy_pre_2025": legacy,
        "query_equivalents": equivalent_set,
    }


def parse_vtec_from_text(text: str) -> dict[str, list[dict]]:
    """Extract P-VTEC and H-VTEC tokens with open/UFN sentinels and Hazard Simplification normalization."""
    pvtecs = []
    for m in PVTEC_RE.finditer(text):
        hs = normalize_hazard_simplification(m.group("phen"), m.group("sig"))
        pvtecs.append({
            "raw": m.group(0),
            "class": m.group("k"),
            "action": m.group("action"),
            "office": m.group("office"),
            "phen": m.group("phen"),
            "sig": m.group("sig"),
            "etn": int(m.group("etn")),
            "begin_utc": _vtec_ts(m.group("begin")),
            "end_utc": _vtec_ts(m.group("end")),
            "open_begin": m.group("begin") == "000000T0000Z",
            "ufn_end": m.group("end") == "000000T0000Z",
            "hazard_simp": hs,
        })

    hvtecs = []
    for m in HVTEC_RE.finditer(text):
        nwsli = m.group("nwsli")
        hvtecs.append({
            "raw": m.group(0),
            "nwsli": nwsli,
            "is_areal_placeholder": nwsli == "00000",
            "severity": m.group("severity"),
            "cause": m.group("cause"),
            "begin_utc": _vtec_ts(m.group("begin")),
            "crest_utc": _vtec_ts(m.group("crest")),
            "end_utc": _vtec_ts(m.group("end")),
            "record": m.group("record"),
        })
    return {"pvtec": pvtecs, "hvtec": hvtecs}


def expand_ugc_string(ugc_line: str) -> dict:
    """Expand compact UGC strings including '>' ranges (e.g. LMZ344>346-092200-)."""
    tokens = [t for t in ugc_line.strip().rstrip("-").split("-") if t]
    purge_token = tokens.pop() if tokens and re.fullmatch(r"\d{6}", tokens[-1]) else None
    prefix = ""
    expanded: list[str] = []
    for tok in tokens:
        m_full = re.match(r"^([A-Z]{2}[CZ])(.+)$", tok)
        if m_full:
            prefix, body = m_full.group(1), m_full.group(2)
        else:
            body = tok
        if ">" in body:
            start_s, end_s = body.split(">", 1)
            for num in range(int(start_s), int(end_s) + 1):
                expanded.append(f"{prefix}{num:03d}")
        else:
            expanded.append(f"{prefix}{int(body):03d}")
    return {"ugcs": expanded, "purge_ddhhmm": purge_token}


def parse_lat_lon_polygon(bulletin_text: str) -> list[tuple[float, float]]:
    """Parse WFO space-delimited (4/5-digit lon) and SPC/WPC 8/9-digit concatenated LAT...LON blocks."""
    m = re.search(r"LAT\.\.\.LON\s+([\s\S]*?)(?:\n\s*TIME\.\.\.MOT|\n\s*\$\$|\Z)", bulletin_text)
    if not m:
        return []
    tokens = re.findall(r"\d{4,9}", m.group(1))
    coords: list[tuple[float, float]] = []
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        if len(tok) in (8, 9):  # Concatenated SWOMCD / FFGMPD / SAW0-9 token
            lat = int(tok[:4]) / 100.0
            lon = -int(tok[4:]) / 100.0
            coords.append((lat, lon))
            i += 1
        elif len(tok) == 4 and i + 1 < len(tokens) and len(tokens[i + 1]) in (4, 5):
            lat = int(tok) / 100.0
            lon = -int(tokens[i + 1]) / 100.0
            coords.append((lat, lon))
            i += 2
        else:
            raise ValueError(f"Unrecognized LAT...LON token sequence near {tok!r}")
    return coords


sample_fls = "/O.CON.KMLB.FL.W.0006.000000T0000Z-000000T0000Z/\n/COCF1.3.ER.261102T1745Z.261121T1700Z.000000T0000Z.UU/"
sample_wc = "/O.NEW.KFGF.WC.Y.0008.240114T0600Z-240115T1800Z/\n/O.NEW.KPSR.EH.W.0007.240705T1700Z-240708T0300Z/"
v_fls = parse_vtec_from_text(sample_fls)
v_hs = parse_vtec_from_text(sample_wc)

assert v_fls["pvtec"][0]["open_begin"] and v_fls["pvtec"][0]["ufn_end"]
assert not v_fls["hvtec"][0]["is_areal_placeholder"] and v_fls["hvtec"][0]["nwsli"] == "COCF1"
assert v_hs["pvtec"][0]["hazard_simp"]["canonical_post_2025"] == "CW.Y"
assert v_hs["pvtec"][1]["hazard_simp"]["canonical_post_2025"] == "XH.W"

ugcs = expand_ugc_string("LHZ345-LMZ323-341-342-344>346-092200-")
assert ugcs["ugcs"] == ["LHZ345", "LMZ323", "LMZ341", "LMZ342", "LMZ344", "LMZ345", "LMZ346"]
assert ugcs["purge_ddhhmm"] == "092200"

poly_wfo = parse_lat_lon_polygon("LAT...LON 4619 11336 4625 11310 4605 11305\nTIME...MOT...LOC 2100Z")
poly_mpd = parse_lat_lon_polygon("LAT...LON 36968025 36508110 401210145")  # Runs directly to EOF
assert poly_wfo[0] == (46.19, -113.36)
assert poly_mpd == [(36.96, -80.25), (36.50, -81.10), (40.12, -101.45)]
print("VTEC/UGC/LAT..LON verified -> canonical HS:", [p["hazard_simp"]["canonical_post_2025"] for p in v_hs["pvtec"]])
```

## 3. IEM AFOS + API v1 query builders (`pil <= 6` limit guard)

IEM endpoints enforce strict parameter conventions discovered during verification:
- `/api/1/nws/afos/list.json?pil=...` rejects PILs longer than **6 characters** with **`HTTP 422`** (`"String should have at most 6 characters"`, e.g. `MIAREPNT2`); also block dead `PMDMPD` (`FFGMPD` is the active WPC MPD AFOS PIL).
- `/json/vtec_event.py?wfo=...` requires the **3-letter WFO** (`TSA`, not 4-letter `KTSA`, which returns `event=None`).
- `/api/1/nws/spc_outlook.geojson` requires `cycle` (`HTTP 422` if omitted).
- `/api/1/nws/sbw_by_line.json` requires snake_case `start_lat`/`start_lon`/`end_lat`/`end_lon` (`HTTP 422` otherwise).
- `/cgi-bin/request/gis/watchwarn.py` rejects `accept=geojson` (`HTTP 422`); accept `shapefile | excel | csv | kml`.

```python
import datetime as dt
from urllib.parse import urlencode


def build_iem_afos_list_url(pil: str, date_utc: dt.date | str) -> str:
    """Build /api/1/nws/afos/list.json URL enforcing IEM's 3-6 char PIL limit and FFGMPD note."""
    clean_pil = pil.strip().upper()
    if len(clean_pil) < 3 or len(clean_pil) > 6:
        raise ValueError(
            f"IEM afos/list.json enforces pil <= 6 chars (HTTP 422 for {clean_pil!r}, len={len(clean_pil)})"
        )
    if clean_pil == "PMDMPD":
        raise ValueError("PMDMPD returns 0 hits in IEM AFOS; use pil='FFGMPD' for WPC Mesoscale Precip Discussions")
    date_str = date_utc.isoformat() if isinstance(date_utc, dt.date) else date_utc
    return f"https://mesonet.agron.iastate.edu/api/1/nws/afos/list.json?{urlencode({'pil': clean_pil, 'date': date_str})}"


def build_iem_vtec_event_url(wfo: str, phenomena: str, significance: str, etn: int, year: int) -> str:
    """Build /json/vtec_event.py URL requiring 3-letter WFO (not 4-letter ICAO)."""
    clean_wfo = wfo.strip().upper()
    if len(clean_wfo) == 4 and clean_wfo.startswith("K"):
        raise ValueError(f"Use 3-letter WFO ({clean_wfo[1:]}) rather than 4-letter {clean_wfo} for vtec_event.py")
    if len(clean_wfo) != 3:
        raise ValueError(f"Expected 3-letter WFO code, got {wfo!r}")
    params = {
        "wfo": clean_wfo,
        "phenomena": phenomena.strip().upper(),
        "significance": significance.strip().upper(),
        "etn": int(etn),
        "year": int(year),
    }
    return f"https://mesonet.agron.iastate.edu/json/vtec_event.py?{urlencode(params)}"


def build_iem_api_v1_geojson_url(kind: str, valid_utc: str, day: int | None = None, cycle: int | None = None) -> str:
    """Build verified IEM API v1 GeoJSON URLs instead of retired /geojson/ redirects."""
    routes = {
        "spc_mcd": "https://mesonet.agron.iastate.edu/api/1/nws/spc_mcd.geojson",
        "wpc_mpd": "https://mesonet.agron.iastate.edu/api/1/nws/wpc_mpd.geojson",
        "spc_watch": "https://mesonet.agron.iastate.edu/api/1/spc_watch_outline.geojson",
        "spc_outlook": "https://mesonet.agron.iastate.edu/api/1/nws/spc_outlook.geojson",
    }
    if kind not in routes:
        raise KeyError(f"Unsupported IEM GeoJSON kind: {kind}")
    params: dict[str, object] = {"valid": valid_utc}
    if kind == "spc_outlook":
        if day is None or cycle is None:
            raise ValueError("spc_outlook.geojson requires both day and cycle (HTTP 422 if omitted)")
        params["day"] = int(day)
        params["cycle"] = int(cycle)
    return f"{routes[kind]}?{urlencode(params)}"


assert "pil=FFGMPD" in build_iem_afos_list_url("FFGMPD", "2024-09-27")
assert "wfo=TSA" in build_iem_vtec_event_url("TSA", "TO", "W", 47, 2024)
assert "cycle=20" in build_iem_api_v1_geojson_url("spc_outlook", "2024-05-07T00:00Z", day=1, cycle=20)

for bad_fn, args in [
    (build_iem_afos_list_url, ("MIAREPNT2", "2026-12-09")),
    (build_iem_afos_list_url, ("PMDMPD", "2024-09-27")),
    (build_iem_vtec_event_url, ("KTSA", "TO", "W", 47, 2024)),
    (build_iem_api_v1_geojson_url, ("spc_outlook", "2024-05-07T00:00Z")),
]:
    try:
        bad_fn(*args)
        raise AssertionError(f"Expected ValueError for {args}")
    except ValueError as exc:
        print("Caught IEM parameter trap:", exc)
```

## 4. Legacy `/geojson/` HTML-redirect detector

Legacy IEM URLs (`/geojson/spc_mcd.geojson`, `/geojson/wpc_mpd.geojson`, `/geojson/spc_watch.geojson`) return **`HTTP 200`** with `45,549 B` of `text/html` after redirecting to `https://mesonet.agron.iastate.edu/api/`. Screen both the request URL (pre-flight rewrite) and the HTTP response (`final_url`, `Content-Type`, and leading bytes) before calling `json.loads()`.

```python
import json
from urllib.parse import urlparse

RETIRED_IEM_GEOJSON_PATHS = {
    "/geojson/spc_mcd.geojson": "/api/1/nws/spc_mcd.geojson?valid=...",
    "/geojson/wpc_mpd.geojson": "/api/1/nws/wpc_mpd.geojson?valid=...",
    "/geojson/spc_watch.geojson": "/api/1/spc_watch_outline.geojson?valid=...",
}


def inspect_geojson_response(
    requested_url: str,
    status_code: int,
    final_url: str,
    content_type: str,
    body_bytes: bytes,
) -> dict:
    """Detect silent HTTP 200 HTML redirects on retired /geojson/ endpoints before JSON decoding."""
    req_path = urlparse(requested_url).path
    if req_path in RETIRED_IEM_GEOJSON_PATHS:
        hint = RETIRED_IEM_GEOJSON_PATHS[req_path]
        raise ValueError(f"Retired IEM path {req_path} redirects to /api/ HTML; use {hint}")

    if status_code != 200:
        raise ValueError(f"HTTP {status_code} from {final_url}")

    ct_lower = (content_type or "").lower()
    head = body_bytes.lstrip()[:32].lower()
    if "html" in ct_lower or head.startswith((b"<!doctype", b"<html")) or urlparse(final_url).path.rstrip("/") == "/api":
        raise ValueError(
            f"Received HTML redirect page ({len(body_bytes)} B, final_url={final_url}) instead of GeoJSON"
        )
    if "json" not in ct_lower and not head.startswith((b"{", b"[")):
        raise ValueError(f"Unexpected Content-Type {content_type!r} for GeoJSON payload")

    return json.loads(body_bytes.decode("utf-8"))


for bad_url in (
    "https://mesonet.agron.iastate.edu/geojson/spc_mcd.geojson",
    "https://mesonet.agron.iastate.edu/geojson/wpc_mpd.geojson",
    "https://mesonet.agron.iastate.edu/geojson/spc_watch.geojson",
):
    try:
        inspect_geojson_response(bad_url, 200, "https://mesonet.agron.iastate.edu/api/", "text/html", b"<!DOCTYPE html>...")
        raise AssertionError("Should reject retired /geojson/ path")
    except ValueError as exc:
        print("Rejected retired path:", exc)

# Also verify runtime HTML-redirect trap on an unknown URL
try:
    inspect_geojson_response(
        "https://mesonet.agron.iastate.edu/geojson/unknown.geojson",
        200,
        "https://mesonet.agron.iastate.edu/api/",
        "text/html; charset=utf-8",
        b"<!DOCTYPE html><html><title>IEM API</title></html>",
    )
    raise AssertionError("Should reject HTTP 200 HTML redirect")
except ValueError as exc:
    print("Caught HTTP 200 HTML redirect:", exc)

valid_fc = inspect_geojson_response(
    "https://mesonet.agron.iastate.edu/api/1/nws/spc_mcd.geojson?valid=2024-05-07T01:00Z",
    200,
    "https://mesonet.agron.iastate.edu/api/1/nws/spc_mcd.geojson?valid=2024-05-07T01:00Z",
    "application/vnd.geo+json",
    b'{"type":"FeatureCollection","features":[]}',
)
assert valid_fc["type"] == "FeatureCollection"
```

## Verification status

| Recipe / Check | Evidence tier | Verification notes |
| --- | --- | --- |
| `build_nws_products_request` & `User-Agent`/code guards | `Documented` (executed locally) | Python 3.14.0, Dec 10, 2026 (rejects `MPD` and generic `python-requests` `User-Agent`). |
| `fetch_nws_products_json` | `Documented, Replay pending` | Syntax-checked via `ast.parse`; live `/products/types` (`338` codes) verified Dec 9, 2026 ([verified-nws-samples.md](verified-nws-samples.md)). |
| `parse_vtec_from_text`, `normalize_hazard_simplification`, `expand_ugc_string`, `parse_lat_lon_polygon` | `Documented` (executed locally) | Python 3.14.0, Dec 10, 2026 (`FLS` `COCF1`, `WC.Y->CW.Y`, `EH.W->XH.W`, `LMZ344>346`, `11336` & 8/9-digit `LAT...LON`). |
| `build_iem_afos_list_url` (`pil <= 6`), `build_iem_vtec_event_url`, `build_iem_api_v1_geojson_url` | `Documented` (executed locally) | Python 3.14.0, Dec 10, 2026 (asserted guards for `MIAREPNT2`, `PMDMPD`, `KTSA`, missing `cycle`). |
| `inspect_geojson_response` (retired `/geojson/` HTML redirect guard) | `Documented` (executed locally) | Python 3.14.0, Dec 10, 2026 (pre-flight & `HTTP 200 text/html` checks). |
