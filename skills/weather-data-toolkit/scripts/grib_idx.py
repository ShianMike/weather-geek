"""Parse GRIB2 .idx sidecars and ECMWF .index JSON-lines into HTTP byte ranges."""

import json
import re
from pathlib import Path
from urllib.parse import urlparse

from http_data import get_bytes


MAX_INDEX_BYTES = 16 * 1024 * 1024


def _assign_open_ranges(records):
    """Fill end_byte, byte_length, and range_header from subsequent offsets.

    Sub-messages packed inside one GRIB2 message (for example 4.1 and 4.2 in
    wgrib2 .idx listings) share the same starting byte offset. Their end byte
    is one byte before the next strictly greater offset, or open-ended for the
    final offset in the file.
    """
    n = len(records)
    for index, record in enumerate(records):
        if record.get("end_byte") is not None:
            start = record["start_byte"]
            end = record["end_byte"]
            record["byte_length"] = end - start + 1
            record["range_header"] = f"bytes={start}-{end}"
            continue

        start = record["start_byte"]
        next_greater = None
        for probe in range(index + 1, n):
            candidate = records[probe]["start_byte"]
            if candidate > start:
                next_greater = candidate
                break
        if next_greater is not None:
            end = next_greater - 1
            record["end_byte"] = end
            record["byte_length"] = end - start + 1
            record["range_header"] = f"bytes={start}-{end}"
        else:
            record["end_byte"] = None
            record["byte_length"] = None
            record["range_header"] = f"bytes={start}-"
    return records


def parse_wgrib2_idx(text):
    """Parse wgrib2/NCEP .idx inventory lines into normalized byte-range records."""
    records = []
    previous_offset = -1
    for line_no, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.strip()
        if not line:
            continue
        parts = line.split(":")
        if len(parts) < 6:
            raise ValueError(f"invalid GRIB2 .idx line {line_no}: expected at least 6 colon-delimited fields")
        msg_no, offset_text, ref_time, variable, level, forecast_time = parts[:6]
        if not offset_text.isdecimal():
            raise ValueError(f"invalid byte offset on .idx line {line_no}: {offset_text!r}")
        offset = int(offset_text)
        if offset < previous_offset:
            raise ValueError(f"non-monotonic byte offset on .idx line {line_no}: {offset} < {previous_offset}")
        previous_offset = offset

        extra = ":".join(parts[6:]).strip(": ") or None
        records.append(
            {
                "message_number": msg_no,
                "reference_time": ref_time or None,
                "variable": variable,
                "level": level,
                "forecast_time": forecast_time,
                "extra": extra,
                "start_byte": offset,
                "end_byte": None,
                "byte_length": None,
                "range_header": None,
                "raw": line,
            }
        )
    if not records:
        raise ValueError("GRIB2 .idx input contains no records")
    return _assign_open_ranges(records)


def _format_ecmwf_level(obj):
    levtype = obj.get("levtype")
    levelist = obj.get("levelist")
    if levelist is not None and levtype is not None:
        return f"{levelist} {levtype}"
    if levtype is not None:
        return str(levtype)
    if levelist is not None:
        return str(levelist)
    return ""


def parse_ecmwf_index(text):
    """Parse ECMWF Open Data JSON-lines .index sidecars into normalized byte-range records."""
    records = []
    previous_offset = -1
    for line_no, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"invalid JSON on ECMWF .index line {line_no}: {exc.msg}") from exc
        if not isinstance(obj, dict):
            raise ValueError(f"ECMWF .index line {line_no} must be a JSON object")

        offset = obj.get("_offset")
        if type(offset) is not int or offset < 0:
            raise ValueError(f"invalid _offset on ECMWF .index line {line_no}")
        if offset < previous_offset:
            raise ValueError(f"non-monotonic _offset on ECMWF .index line {line_no}: {offset} < {previous_offset}")
        previous_offset = offset

        length = obj.get("_length")
        end_byte = None
        if length is not None:
            if type(length) is not int or length <= 0:
                raise ValueError(f"invalid _length on ECMWF .index line {line_no}")
            end_byte = offset + length - 1

        date_part = str(obj.get("date", "")).strip()
        time_part = str(obj.get("time", "")).strip()
        ref_time = f"{date_part}{time_part}" if (date_part or time_part) else None
        step = obj.get("step")
        forecast_time = f"step {step}" if step is not None else ""
        metadata = {key: value for key, value in obj.items() if key not in ("_offset", "_length")}

        records.append(
            {
                "message_number": str(line_no),
                "reference_time": ref_time,
                "variable": str(obj.get("param", "")),
                "level": _format_ecmwf_level(obj),
                "forecast_time": forecast_time,
                "extra": str(obj.get("number")) if "number" in obj else None,
                "start_byte": offset,
                "end_byte": end_byte,
                "byte_length": length,
                "range_header": f"bytes={offset}-{end_byte}" if end_byte is not None else None,
                "metadata": metadata,
                "raw": line,
            }
        )
    if not records:
        raise ValueError("ECMWF .index input contains no records")
    return _assign_open_ranges(records)


def parse_index_text(text, *, var=None, level=None, pattern=None, source_url=None, file=None):
    """Auto-detect GRIB2 .idx or ECMWF .index JSON-lines, compute ranges, and filter."""
    stripped = text.lstrip()
    if not stripped:
        raise ValueError("GRIB index input is empty")

    if stripped.startswith("{"):
        fmt = "ecmwf_jsonlines"
        records = parse_ecmwf_index(text)
    else:
        fmt = "wgrib2_idx"
        records = parse_wgrib2_idx(text)

    compiled = None
    if pattern is not None:
        try:
            compiled = re.compile(pattern, re.IGNORECASE)
        except re.error as exc:
            raise ValueError(f"invalid --pattern regular expression: {exc}") from exc

    var_norm = var.strip().casefold() if var is not None else None
    level_norm = level.strip().casefold() if level is not None else None

    matched = []
    for record in records:
        if var_norm is not None and record["variable"].casefold() != var_norm:
            continue
        if level_norm is not None and level_norm not in record["level"].casefold():
            continue
        if compiled is not None and not compiled.search(record["raw"]):
            continue
        matched.append(record)

    return {
        "format": fmt,
        "file": file,
        "source_url": source_url,
        "total_records": len(records),
        "matched_count": len(matched),
        "filters": {
            "var": var,
            "level": level,
            "pattern": pattern,
        },
        "records": matched,
    }


def parse_index_file(path, *, var=None, level=None, pattern=None):
    """Read and parse a local GRIB2 .idx or ECMWF .index file."""
    path = Path(path)
    raw_bytes = path.read_bytes()
    if len(raw_bytes) > MAX_INDEX_BYTES:
        raise ValueError(f"index file exceeds the {MAX_INDEX_BYTES}-byte limit")
    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError("index file is not valid UTF-8 text") from exc
    return parse_index_text(text, var=var, level=level, pattern=pattern, file=str(path))


def fetch_index_url(url, *, var=None, level=None, pattern=None):
    """Fetch and parse a remote GRIB2 .idx or ECMWF .index URL."""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("index URL must be an http:// or https:// URL")
    raw_bytes = get_bytes(
        url,
        max_bytes=MAX_INDEX_BYTES,
        accept="text/plain, application/json, */*",
    )
    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError(f"index response from {url} is not valid UTF-8 text") from exc
    return parse_index_text(text, var=var, level=level, pattern=pattern, source_url=url)
