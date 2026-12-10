# Weather data archive retrieval Python recipes

Executed and syntax-verified Python workflows for crawling IEM MTArchive Apache directories and AWS S3 ListObjectsV2 XML buckets (with archive epoch routing), decoding DWD CDC **`cp1252`** station catalogs (`KL_Tageswerte_Beschreibung_Stationen.txt`) without falling into the strict `utf-8` `UnicodeDecodeError` trap, and auditing NOAA NCEI `.tar`/`.tar.gz` and `.csv.gz` archive manifests with SHA-256 provenance and path-traversal guards. See [archive directories](archive-directories.md) for repository boundaries and prior hosted verification checks.

## 1. IEM MTArchive directory & AWS S3 XML crawler + epoch router

Operational rolling archives expire quickly while permanent mirrors have distinct start dates — for example, AWS `s3://noaa-mrms-pds` begins `2020-10-01`, so pre-October-2020 NCEP MRMS queries must route to **IEM MTArchive** (`https://mtarchive.geol.iastate.edu/{YYYY}/{MM}/{DD}/mrms/ncep/`). Parse Apache directory HTML safely (`urljoin`, dropping parent links `../`) and paginate S3 ListObjectsV2 XML (`IsTruncated` + `NextContinuationToken`).

```python
import datetime as dt
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from urllib.parse import urlencode, urljoin

S3_NS = {"s3": "http://s3.amazonaws.com/doc/2006-03-01/"}


class _ApacheIndexParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.hrefs: list[str] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag.lower() == "a":
            for k, v in attrs:
                if k.lower() == "href" and v:
                    self.hrefs.append(v)


def parse_mtarchive_directory(html_text: str, base_url: str) -> dict[str, list[str]]:
    """Parse Apache directory listing HTML into absolute subdirectory and file URLs."""
    parser = _ApacheIndexParser()
    parser.feed(html_text)
    dirs: list[str] = []
    files: list[str] = []
    for href in parser.hrefs:
        if href.startswith("?") or href in ("../", "/"):
            continue
        if href.startswith("/"):
            continue
        full_url = urljoin(base_url.rstrip("/") + "/", href)
        if href.endswith("/"):
            dirs.append(full_url)
        else:
            files.append(full_url)
    return {"dirs": dirs, "files": files}


def parse_s3_list_v2_xml(xml_text: str) -> dict:
    """Parse one S3 ListObjectsV2 XML page into keys, prefixes, and continuation state."""
    root = ET.fromstring(xml_text)
    objects = []
    for item in root.findall("s3:Contents", S3_NS):
        objects.append({
            "key": item.findtext("s3:Key", default="", namespaces=S3_NS),
            "size": int(item.findtext("s3:Size", default="0", namespaces=S3_NS)),
            "last_modified": item.findtext("s3:LastModified", default="", namespaces=S3_NS),
        })
    prefixes = [
        p.findtext("s3:Prefix", default="", namespaces=S3_NS)
        for p in root.findall("s3:CommonPrefixes", S3_NS)
    ]
    is_truncated = root.findtext("s3:IsTruncated", default="false", namespaces=S3_NS).lower() == "true"
    next_token = root.findtext("s3:NextContinuationToken", default=None, namespaces=S3_NS)
    return {
        "objects": objects,
        "prefixes": prefixes,
        "is_truncated": is_truncated,
        "next_token": next_token,
    }


def crawl_s3_list_v2(bucket_url: str, prefix: str, fetch_xml_fn, max_pages: int = 10) -> list[dict]:
    """Paginate an S3 ListObjectsV2 endpoint until IsTruncated is false."""
    all_objects: list[dict] = []
    token: str | None = None
    for _ in range(max_pages):
        params = {"list-type": "2", "prefix": prefix}
        if token:
            params["continuation-token"] = token
        xml_text = fetch_xml_fn(f"{bucket_url.rstrip('/')}/?{urlencode(params)}")
        page = parse_s3_list_v2_xml(xml_text)
        all_objects.extend(page["objects"])
        if not page["is_truncated"] or not page["next_token"]:
            break
        token = page["next_token"]
    return all_objects


def route_mrms_archive(target_date: dt.date, product: str = "MESH_Max_1440min") -> dict[str, str]:
    """Select IEM MTArchive vs NOAA AWS S3 across the Oct 2020 MRMS epoch boundary."""
    aws_start = dt.date(2020, 10, 1)
    if target_date < aws_start:
        return {
            "repository": "IEM MTArchive",
            "url": f"https://mtarchive.geol.iastate.edu/{target_date:%Y/%m/%d}/mrms/ncep/{product}/",
        }
    return {
        "repository": "NOAA NODD AWS (noaa-mrms-pds)",
        "url": f"https://noaa-mrms-pds.s3.amazonaws.com/?list-type=2&prefix=CONUS/{product}/{target_date:%Y%m%d}/",
    }


mt_html = """<html><body><pre>
<a href="../">Parent Directory</a>
<a href="?C=N;O=D">Name</a>
<a href="FLASH/">FLASH/</a>
<a href="MESH/">MESH/</a>
<a href="MultiSensor_QPE_01H_Pass2/">MultiSensor_QPE_01H_Pass2/</a>
<a href="MRMS_PrecipRate_00.00_20240521-000000.grib2.gz">MRMS_PrecipRate_00.00_20240521-000000.grib2.gz</a>
</pre></body></html>"""
mt_parsed = parse_mtarchive_directory(mt_html, "https://mtarchive.geol.iastate.edu/2024/05/21/mrms/ncep/")
assert len(mt_parsed["dirs"]) == 3 and len(mt_parsed["files"]) == 1

s3_pages = {
    "page1": """<ListBucketResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/">
      <IsTruncated>true</IsTruncated><NextContinuationToken>tok2</NextContinuationToken>
      <Contents><Key>CONUS/MESH/20240521/MRMS_MESH_00.50_20240521-000000.grib2.gz</Key><Size>123456</Size><LastModified>2024-05-21T00:02:00Z</LastModified></Contents>
    </ListBucketResult>""",
    "page2": """<ListBucketResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/">
      <IsTruncated>false</IsTruncated>
      <Contents><Key>CONUS/MESH/20240521/MRMS_MESH_00.50_20240521-000200.grib2.gz</Key><Size>124000</Size><LastModified>2024-05-21T00:04:00Z</LastModified></Contents>
    </ListBucketResult>""",
}
s3_objs = crawl_s3_list_v2(
    "https://noaa-mrms-pds.s3.amazonaws.com",
    "CONUS/MESH/20240521/",
    lambda url: s3_pages["page2"] if "continuation-token=tok2" in url else s3_pages["page1"],
)
assert len(s3_objs) == 2
assert route_mrms_archive(dt.date(2019, 5, 20))["repository"] == "IEM MTArchive"
assert route_mrms_archive(dt.date(2024, 5, 21))["repository"].startswith("NOAA NODD")
print("MTArchive dirs:", len(mt_parsed["dirs"]), "| S3 paginated objs:", len(s3_objs))
```

Live crawler helper (`Documented, Replay pending` — pass `http_get_text` to `crawl_s3_list_v2` or `parse_mtarchive_directory`):

```python
import requests


def http_get_text(url: str, timeout_s: int = 30) -> str:
    """Fetch Apache directory HTML or S3 ListObjectsV2 XML safely."""
    resp = requests.get(url, timeout=timeout_s, headers={"User-Agent": "WeatherGeekSkill/1.0"})
    resp.raise_for_status()
    return resp.text
```

## 2. DWD CDC `cp1252` station catalog decoder (vs `utf-8` decode trap)

DWD Climate Data Center (`https://opendata.dwd.de/climate_environment/CDC/`) station metadata tables such as `KL_Tageswerte_Beschreibung_Stationen.txt` are encoded in **`cp1252`** (Windows-1252) without a BOM. Decoding strictly as `utf-8` raises `UnicodeDecodeError` on German diacritics (`München`, `Göttingen`, `Weißensee`, `Baden-Württemberg`, `Thüringen`). Preserve `Stations_id` as a 5-digit zero-padded string (`"00003"`).

```python
import re


def decode_dwd_cdc_station_catalog(raw_bytes: bytes) -> list[dict]:
    """Decode DWD CDC cp1252 station catalog bytes into structured station metadata."""
    text = raw_bytes.decode("cp1252")
    lines = [ln.rstrip("\r\n") for ln in text.splitlines() if ln.strip()]
    if len(lines) < 3:
        raise ValueError("Expected header, separator line, and at least one station row")

    # Line 0: column headers, Line 1: dashes ('----------- ...')
    # Format: Stations_id von_datum bis_datum Stationshoehe geoBreite geoLaenge Stationsname Bundesland [Abgabe]
    row_re = re.compile(
        r"^(?P<id>\d{5})\s+(?P<von>\d{8})\s+(?P<bis>\d{8})\s+"
        r"(?P<elev>-?\d+(?:\.\d+)?)\s+(?P<lat>-?\d+\.\d+)\s+(?P<lon>-?\d+\.\d+)\s+"
        r"(?P<rest>.+?)\s*$"
    )
    stations: list[dict] = []
    for line in lines[2:]:
        m = row_re.match(line)
        if not m:
            continue
        # Stationsname and Bundesland (plus optional Abgabe) are separated by >= 2 spaces
        tail_parts = re.split(r"\s{2,}", m.group("rest").strip())
        name = tail_parts[0]
        state = tail_parts[1] if len(tail_parts) > 1 else ""
        abgabe = tail_parts[2] if len(tail_parts) > 2 else None
        stations.append({
            "station_id": m.group("id"),  # 5-char string keeping leading zeros
            "begin_yyyymmdd": m.group("von"),
            "end_yyyymmdd": m.group("bis"),
            "elev_m": float(m.group("elev")),
            "lat": float(m.group("lat")),
            "lon": float(m.group("lon")),
            "name": name,
            "state": state,
            "abgabe": abgabe,
        })
    return stations


sample_catalog_text = (
    "Stations_id von_datum bis_datum Stationshoehe     geoBreite     geoLaenge Stationsname                             Bundesland                     Abgabe\n"
    "----------- --------- --------- ------------- ------------- ------------- ---------------------------------------- ------------------------------ ------\n"
    "00003 18910101 20110331            202     50.7827    6.0941 Aachen                                   Nordrhein-Westfalen            Frei\n"
    "01691 19470101 20261208            167     51.5002    9.9507 Göttingen                                Niedersachsen                  Frei\n"
    "03379 19540601 20261208            515     48.1631   11.5429 München-Stadt                            Bayern                         Frei\n"
    "05440 19610101 20261208            144     51.1981   11.0642 Weißensee                                Thüringen                      Frei\n"
)
raw_cp1252 = sample_catalog_text.encode("cp1252")

try:
    raw_cp1252.decode("utf-8")
    raise AssertionError("Expected strict UTF-8 decode to fail on cp1252 umlauts")
except UnicodeDecodeError as exc:
    print("Confirmed strict UTF-8 trap on DWD CDC bytes:", type(exc).__name__)

cdc_rows = decode_dwd_cdc_station_catalog(raw_cp1252)
assert len(cdc_rows) == 4
assert cdc_rows[0]["station_id"] == "00003"
assert cdc_rows[2]["name"] == "München-Stadt"
assert cdc_rows[3]["name"] == "Weißensee" and cdc_rows[3]["state"] == "Thüringen"
print("Decoded DWD CDC rows:", [(r["station_id"], r["name"], r["state"]) for r in cdc_rows])
```

## 3. NCEI daily TAR / CSV.GZ archive manifest & integrity check

Before ingesting bulk archives (such as NOAA NCEI Storm Events `.csv.gz` files or daily `.tar`/`.tar.gz` bundles), check binary magic headers, reject unsafe `tar` paths (`..` or absolute paths), inspect creation date tags (`_dYYYY_cYYYYMMDD`), validate required CSV headers, and record SHA-256 digests without extracting untrusted paths to disk.

```python
import csv
import gzip
import hashlib
import io
import re
import tarfile

STORMEVENTS_RE = re.compile(
    r"StormEvents_(?P<table>[a-z]+)-ftp_v(?P<version>[0-9.]+)_d(?P<year>\d{4})_c(?P<created>\d{8})\.csv\.gz$"
)


def audit_tar_manifest(tar_bytes: bytes) -> dict:
    """Inspect a .tar or .tar.gz archive in memory, guarding path traversal and hashing members."""
    archive_sha256 = hashlib.sha256(tar_bytes).hexdigest()
    mode = "r:gz" if tar_bytes.startswith(b"\x1f\x8b") else "r:*"
    members_report = []
    with tarfile.open(fileobj=io.BytesIO(tar_bytes), mode=mode) as tf:
        for member in tf.getmembers():
            if member.name.startswith("/") or ".." in member.name.split("/"):
                raise ValueError(f"Unsafe tar member path rejected: {member.name!r}")
            if not member.isfile():
                continue
            with tf.extractfile(member) as fh:
                payload = fh.read()
            members_report.append({
                "name": member.name,
                "size": len(payload),
                "sha256": hashlib.sha256(payload).hexdigest(),
            })
    return {
        "archive_bytes": len(tar_bytes),
        "archive_sha256": archive_sha256,
        "file_count": len(members_report),
        "members": members_report,
    }


def audit_csv_gz_manifest(
    filename: str,
    gz_bytes: bytes,
    required_columns: tuple[str, ...] = ("EVENT_ID", "STATE", "EVENT_TYPE", "BEGIN_DATE_TIME"),
) -> dict:
    """Verify gzip magic, StormEvents version/creation metadata, required CSV headers, and row count."""
    if not gz_bytes.startswith(b"\x1f\x8b"):
        raise ValueError(f"{filename} lacks gzip magic bytes (got {gz_bytes[:8]!r})")
    m = STORMEVENTS_RE.search(filename)
    meta = m.groupdict() if m else {}

    with gzip.GzipFile(fileobj=io.BytesIO(gz_bytes), mode="rb") as gf:
        text_stream = io.TextIOWrapper(gf, encoding="utf-8", newline="")
        reader = csv.DictReader(text_stream)
        fieldnames = reader.fieldnames or []
        missing = [c for c in required_columns if c not in fieldnames]
        if missing:
            raise ValueError(f"{filename} missing required columns: {missing}")
        row_count = sum(1 for _ in reader)

    return {
        "filename": filename,
        "compressed_bytes": len(gz_bytes),
        "sha256": hashlib.sha256(gz_bytes).hexdigest(),
        "row_count": row_count,
        "columns": len(fieldnames),
        "archive_meta": meta,
    }


# 1. In-memory TAR.GZ manifest audit
tar_buf = io.BytesIO()
with tarfile.open(fileobj=tar_buf, mode="w:gz") as tf:
    data = b"DAY,PRCP_MM\n2026-12-08,0.0\n"
    info = tarfile.TarInfo(name="daily/20261208.csv")
    info.size = len(data)
    tf.addfile(info, io.BytesIO(data))
tar_audit = audit_tar_manifest(tar_buf.getvalue())
assert tar_audit["file_count"] == 1 and tar_audit["members"][0]["name"] == "daily/20261208.csv"

# 2. In-memory StormEvents CSV.GZ manifest audit
csv_buf = io.BytesIO()
with gzip.GzipFile(fileobj=csv_buf, mode="wb") as gf:
    gf.write(b"EVENT_ID,STATE,EVENT_TYPE,BEGIN_DATE_TIME\n1099001,OKLAHOMA,Tornado,2024-05-06 21:30:00\n")
gz_audit = audit_csv_gz_manifest("StormEvents_details-ftp_v1.0_d2024_c20261119.csv.gz", csv_buf.getvalue())
assert gz_audit["row_count"] == 1 and gz_audit["archive_meta"]["created"] == "20261119"
print("TAR audit:", tar_audit["file_count"], "file(s) | CSV.GZ audit:", gz_audit)
```

## Verification status

| Recipe / Check | Evidence tier | Verification notes |
| --- | --- | --- |
| `parse_mtarchive_directory`, `crawl_s3_list_v2`, & `route_mrms_archive` | `Documented` (executed locally) | Python 3.14.0, Dec 10, 2026 (HTML index + 2-page S3 XML continuation + pre/post Oct 2020 routing). |
| `http_get_text` (live Apache / S3 HTTP wrapper) | `Documented, Replay pending` | Syntax-checked via `ast.parse`; IEM MTArchive & NCEI Storm Events directory counts verified Dec 8, 2026 ([archive-directories.md](archive-directories.md)). |
| `decode_dwd_cdc_station_catalog` (`cp1252` vs `utf-8` error) | `Documented` (executed locally) | Python 3.14.0, Dec 10, 2026 (verified `UnicodeDecodeError` under `utf-8` and clean `cp1252` decode of `München-Stadt` / `Weißensee` / `00003`). |
| `audit_tar_manifest` & `audit_csv_gz_manifest` | `Documented` (executed locally) | Python 3.14.0, Dec 10, 2026 (in-memory `tar.gz` + `StormEvents` `csv.gz` SHA-256 & schema checks). |
