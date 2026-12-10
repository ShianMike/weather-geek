# Himawari full-disk point workflow

## Scope and setup

Use this recipe for **Himawari-8 or -9, HSD 1.3 full disk, B01 reflectance (%) or B13 brightness temperature (K)**. It uses a single available segment to read the full-disk navigation, then fetches the one containing the requested point. It verifies the selected segment against its own first image line and metadata. For other bands, use a reader that supports the requested band and choose its calibration explicitly. [JMA AHI band table](https://www.data.jma.go.jp/mscweb/en/himawari89/space_segment/spsg_ahi.html) · [JMA HSD format](https://www.data.jma.go.jp/mscweb/en/himawari89/space_segment/hsd_sample/HS_D_users_guide_en_v13.pdf)

To replay the checked workflow, save the fenced example **outside the skill folder** as `ahi_point.py` and run it in an isolated Python environment with `satpy==0.60.0` from the official package registry. Use a new output directory for each run. UTC input is an exact nominal slot with minutes divisible by ten. Example:

```text
python ahi_point.py --platform H09 --at 2025-06-09T04:00Z --band B13 --point -33.8688 151.2093 --output ahi-sydney
```

The output keeps the nominal time, actual HSD segment observation interval, and local pixel center separate. S3 listing, download and file writes are limited to the chosen public NOAA bucket and a new local output directory. The download verifies the listed ETag, byte length and HSD structure, and records a separate SHA-256.

```python
import argparse
import bz2
import hashlib
import json
import math
import re
import struct
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

from pyproj import CRS, Transformer
from satpy import Scene


BANDS = {
    "B01": ("R10", 11000, "reflectance", "%"),
    "B13": ("R20", 5500, "brightness_temperature", "K"),
}
MJD_EPOCH = datetime(1858, 11, 17, tzinfo=timezone.utc)


def utc(value):
    return value.isoformat(timespec="milliseconds").replace("+00:00", "Z")


def get(url, limit, etag=None):
    headers = {"User-Agent": "WeatherGeek-Himawari/1.0"}
    if etag:
        headers["If-Match"] = etag
    with urlopen(Request(url, headers=headers), timeout=25) as reply:
        body = reply.read(limit + 1)
        if len(body) > limit or (etag and reply.headers.get("ETag") != etag):
            raise ValueError("response exceeds its size limit or differs from the listed object")
        return body


def list_scene(platform, nominal, band):
    resolution = BANDS[band][0]
    base = f"https://noaa-himawari{int(platform[1:])}.s3.amazonaws.com/"
    prefix = f"AHI-L1b-FLDK/{nominal:%Y/%m/%d/%H%M}/HS_{platform}_{nominal:%Y%m%d_%H%M}_{band}_FLDK_{resolution}_"
    url = base + "?" + urlencode({"list-type": 2, "prefix": prefix, "max-keys": 30})
    xml = ET.fromstring(get(url, 100_000))
    if xml.tag.rsplit("}", 1)[-1] != "ListBucketResult" or xml.findtext("{*}IsTruncated") != "false":
        raise ValueError("the provider did not return a complete listing")
    entries = {}
    for obj in xml.findall("{*}Contents"):
        key = obj.findtext("{*}Key", "")
        match = re.fullmatch(re.escape(prefix) + r"S(0[1-9]|10)10\.DAT\.bz2", key)
        if not match:
            continue
        seq = int(match[1])
        size = int(obj.findtext("{*}Size", "0"))
        etag = obj.findtext("{*}ETag", "")
        if seq in entries or not 0 < size <= 32_000_000 or not etag:
            raise ValueError("invalid or repeated segment in the archive listing")
        entries[seq] = (key, size, etag)
    return base, entries


def decompress_hsd(compressed, limit):
    raw = bytearray()
    remaining = compressed
    while remaining:
        if not remaining.startswith(b"BZh"):
            raise ValueError("invalid bzip2 member or trailing data")
        decoder = bz2.BZ2Decompressor()
        raw.extend(decoder.decompress(remaining, max_length=limit - len(raw) + 1))
        if len(raw) > limit:
            raise ValueError("HSD stream exceeds the decoded size limit")
        if not decoder.eof:
            raise ValueError("truncated HSD stream")
        remaining = decoder.unused_data
    return raw


def read_hsd(compressed, expected_name, platform, nominal, band, seq):
    limit = BANDS[band][1] ** 2 // 5 + 65_536
    raw = decompress_hsd(compressed, limit)
    basic = raw[:282]
    if len(basic) != 282 or basic[:6] != bytes((1, 26, 1, 11, 0, 0)):
        raise ValueError("expected 11 HSD header blocks in little-endian HSD")
    trim = lambda field: field.rstrip(b"\x00 ").decode("ascii")
    if (trim(basic[6:22]) != f"Himawari-{int(platform[1:])}" or basic[38:42] != b"FLDK"
        or trim(basic[82:114]) != "1.3" or trim(basic[114:242]) != expected_name
        or struct.unpack_from("<H", basic, 44)[0] != int(nominal.strftime("%H%M"))):
        raise ValueError("HSD header identity does not match the requested object")
    start_mjd, end_mjd, _, header_size, data_size = struct.unpack_from("<dddII", basic, 46)
    start, end = (MJD_EPOCH + timedelta(days=t) for t in (start_mjd, end_mjd))
    if not nominal <= start <= end <= nominal + timedelta(minutes=10):
        raise ValueError("HSD segment observation bounds are outside the requested slot")
    blocks = {}
    offset = 0
    for number in range(1, 12):
        width = 4 if number == 10 else 2
        length = int.from_bytes(raw[offset + 1:offset + 1 + width], "little")
        if offset >= header_size or raw[offset] != number or length < 1 + width or offset + length > header_size:
            raise ValueError("invalid HSD header block")
        blocks[number] = raw[offset:offset + length]
        offset += length
    storage_bits, cols, rows, compression = struct.unpack_from("<HHHB", blocks[2], 3)
    if (offset != header_size or header_size + data_size != len(raw)
        or data_size != 2 * rows * cols or storage_bits != 16 or compression != 0
        or cols != BANDS[band][1] or rows * 10 != cols):
        raise ValueError("invalid HSD byte length or unsupported full-disk storage geometry")
    total, actual_seq, first = struct.unpack_from("<BBH", blocks[7], 3)
    if (total, actual_seq, first) != (10, seq, 1 + (seq - 1) * rows):
        raise ValueError("HSD segment header does not match the listed segment")
    band_num, _, bits, error, outside = struct.unpack_from("<HdHHH", blocks[5], 3)
    if band_num != int(band[1:]) or not 1 <= bits <= 14 or error == outside:
        raise ValueError("invalid HSD band or count metadata")
    projection = struct.unpack_from("<dIIffddd", blocks[3], 3)
    return {
        "raw": raw, "header_size": header_size, "cols": cols, "rows": rows, "first": first,
        "projection": projection, "start": start, "end": end, "quality": basic[78],
        "error": error, "outside": outside, "bits": bits,
    }


def locate(header, lat, lon):
    sublon, cfac, lfac, coff, loff, distance, semi_a, semi_b = header["projection"]
    if not (0 < semi_b <= semi_a < distance and cfac and lfac):
        raise ValueError("invalid HSD projection")
    height = (distance - semi_a) * 1000
    crs = CRS.from_proj4(
        f"+proj=geos +sweep=y +lon_0={sublon} +h={height} +a={semi_a*1000} +b={semi_b*1000} +units=m"
    )
    transform = Transformer.from_crs(crs.geodetic_crs, crs, always_xy=True)
    x, y = transform.transform(lon, lat)
    if not (math.isfinite(x) and math.isfinite(y)):
        return None
    col = math.floor(coff - 0.5 + math.degrees(x / height) * cfac / 65536)
    row = math.floor(loff - 0.5 - math.degrees(y / height) * lfac / 65536)
    size = header["cols"]
    return (row, col) if 0 <= row < size and 0 <= col < size else None


def quality_status(header, count, value):
    if count == header["outside"]:
        return "outside-scan"
    if count == header["error"]:
        return "error-pixel"
    if count >= 1 << header["bits"] or not math.isfinite(value):
        return "invalid-or-masked"
    return "quality-caution" if header["quality"] else "valid"


def point_sample(args):
    nominal = datetime.strptime(args.at, "%Y-%m-%dT%H:%MZ").replace(tzinfo=timezone.utc)
    if nominal.minute % 10:
        raise ValueError("choose an exact ten-minute UTC slot")
    lat, lon = args.point
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError("point must be latitude, longitude in degrees")
    if args.output.exists() or args.output.is_symlink():
        raise ValueError("choose a new output directory")
    base, entries = list_scene(args.platform, nominal, args.band)
    result = {
        "collection": "AHI-L1b-FLDK", "platform": args.platform, "band": args.band,
        "nominal_utc": utc(nominal), "requested_latitude": lat, "requested_longitude": lon,
        "available_segments": sorted(entries), "value": None,
    }
    if not entries:
        return dict(result, status="scene-unavailable")

    def read_segment(seq):
        key, size, etag = entries[seq]
        url = base + quote(key, safe="/")
        packed = get(url, size, etag)
        if len(packed) != size:
            raise ValueError("compressed HSD size does not match the listing")
        name = Path(key).name
        header = read_hsd(packed, name.removesuffix(".bz2"), args.platform, nominal, args.band, seq)
        return header, packed, name, url, etag

    probe_seq = min(entries)
    probe = read_segment(probe_seq)
    location = locate(probe[0], lat, lon)
    if location is None:
        return dict(result, status="outside-disk")
    row, col = location
    seq = row // probe[0]["rows"] + 1
    result.update(segment=seq, full_disk_row=row, column=col)
    if seq not in entries:
        return dict(result, status="segment-unavailable")
    header, packed, name, url, etag = probe if seq == probe_seq else read_segment(seq)
    local_row = row + 1 - header["first"]
    if locate(header, lat, lon) != location or not 0 <= local_row < header["rows"]:
        raise ValueError("point does not match the selected HSD segment's own navigation")

    args.output.mkdir()
    local = args.output / name.removesuffix(".bz2")
    with local.open("xb") as out:
        out.write(header["raw"])
    _, _, calibration, units = BANDS[args.band]
    scene = Scene(reader="ahi_hsd", filenames=[str(local)], reader_kwargs={"calib_mode": "nominal"})
    scene.load([args.band], calibration=calibration, pad_data=False)
    data = scene[args.band]
    area = data.attrs["area"]
    sat_col, sat_row = map(int, area.get_array_indices_from_lonlat(lon, lat))
    if (sat_row, sat_col) != (local_row, col) or data.attrs["units"] != units:
        raise ValueError("reader disagrees with HSD navigation or units")
    pixel_lon, pixel_lat = area.get_lonlat(local_row, col)
    value = float(data.isel(y=local_row, x=col).compute().item())
    count = struct.unpack_from("<H", header["raw"],
                              header["header_size"] + 2 * (local_row * header["cols"] + col))[0]
    status = quality_status(header, count, value)
    return dict(
        result, status=status, raw_count=count, units=units, segment_row=local_row,
        value=value if status in {"valid", "quality-caution"} else None,
        cell_longitude=float(pixel_lon), cell_latitude=float(pixel_lat),
        segment_start_utc=utc(header["start"]), segment_end_utc=utc(header["end"]),
        quality_flag_1=header["quality"], source_url=url, s3_etag=etag,
        compressed_sha256=hashlib.sha256(packed).hexdigest(), bytes=len(packed), local_hsd=str(local),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--platform", choices=["H08", "H09"], required=True)
    parser.add_argument("--at", required=True, metavar="YYYY-MM-DDTHH:MMZ")
    parser.add_argument("--band", choices=BANDS, required=True)
    parser.add_argument("--point", nargs=2, type=float, metavar=("LAT", "LON"), required=True)
    parser.add_argument("--output", type=Path, required=True)
    try:
        print(json.dumps(point_sample(parser.parse_args()), indent=2, allow_nan=False))
    except (ValueError, OSError, EOFError, OverflowError, struct.error, ET.ParseError, HTTPError) as exc:
        parser.exit(1, f"Himawari point workflow: {exc}\n")
```

For an existing-reader check, this recipe compares its header-derived selection to Satpy's segment-local index. The [regression cases](regressions.md) include an independent check against JMA's calibration and inverse-navigation equations.
