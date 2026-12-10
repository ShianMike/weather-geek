"""Decode WMO FM 12 SYNOP surface weather bulletins."""

from pathlib import Path
import re


MAX_SYNOP_BYTES = 8 * 1024 * 1024

WIND_UNITS = {
    "0": ("m/s", "estimated"),
    "1": ("m/s", "anemometer"),
    "3": ("kt", "estimated"),
    "4": ("kt", "anemometer"),
}

PRECIP_INDICATORS = {
    "0": "included in Section 1 and Section 3",
    "1": "included in Section 1",
    "2": "included in Section 3",
    "3": "omitted (no precipitation)",
    "4": "omitted (not available)",
}

WEATHER_INDICATORS = {
    "1": "manned station, weather group included",
    "2": "manned station, omitted (no significant weather)",
    "3": "manned station, omitted (not observed)",
    "4": "automated station, weather group included (Code Table 4677)",
    "5": "automated station, omitted (no significant weather)",
    "6": "automated station, omitted (not observed)",
    "7": "automated station, weather group included (Code Table 4680)",
}

CLOUD_BASE_HEIGHTS = {
    "0": "0 to 50 m",
    "1": "50 to 100 m",
    "2": "100 to 200 m",
    "3": "200 to 300 m",
    "4": "300 to 600 m",
    "5": "600 to 1000 m",
    "6": "1000 to 1500 m",
    "7": "1500 to 2000 m",
    "8": "2000 to 2500 m",
    "9": "2500 m or more, or no clouds",
    "/": "unknown or obscured",
}

TENDENCY_MEANINGS = {
    0: "increasing, then decreasing; same or higher than 3 h ago",
    1: "increasing, then steady or increasing more slowly",
    2: "increasing steadily or unsteadily",
    3: "decreasing or steady, then increasing; or increasing more rapidly",
    4: "steady; same pressure as 3 h ago",
    5: "decreasing, then increasing; same or lower than 3 h ago",
    6: "decreasing, then steady or decreasing more slowly",
    7: "decreasing steadily or unsteadily",
    8: "steady or increasing, then decreasing; or decreasing more rapidly",
}

PRECIP_DURATIONS = {
    "1": 6,
    "2": 12,
    "3": 18,
    "4": 24,
    "5": 1,
    "6": 2,
    "7": 3,
    "8": 9,
    "9": 15,
}

PAST_WEATHER = {
    0: "cloud covering 1/2 or less of sky",
    1: "cloud covering more than 1/2 part of period",
    2: "cloud covering more than 1/2 throughout period",
    3: "sandstorm, duststorm or blowing snow",
    4: "fog, ice fog, or thick haze",
    5: "drizzle",
    6: "rain",
    7: "snow, or rain and snow mixed",
    8: "shower(s)",
    9: "thunderstorm(s)",
}

COMMON_PRESENT_WEATHER = {
    0: "cloud development not observed",
    1: "clouds generally dissolving or becoming less developed",
    2: "state of sky on the whole unchanged",
    3: "clouds generally forming or developing",
    4: "visibility reduced by smoke",
    5: "haze",
    10: "mist",
    20: "drizzle or snow grains not falling as shower(s) during past hour",
    21: "rain (not freezing) during past hour",
    25: "shower(s) of rain during past hour",
    29: "thunderstorm during past hour",
    45: "fog or ice fog, sky invisible",
    51: "light continuous drizzle",
    53: "moderate continuous drizzle",
    61: "light continuous rain",
    63: "moderate continuous rain",
    65: "heavy continuous rain",
    71: "light continuous snow",
    73: "moderate continuous snow",
    80: "slight rain shower(s)",
    81: "moderate or heavy rain shower(s)",
    95: "slight or moderate thunderstorm without hail",
    97: "heavy thunderstorm without hail",
    99: "heavy thunderstorm with hail",
}


def decode_pressure_hpa(four_digits):
    """Decode FM 12 4-digit pressure in tenths of hPa across 950.0–1049.9 hPa rollover."""
    if "/" in four_digits:
        return None
    if not re.fullmatch(r"\d{4}", four_digits):
        raise ValueError(f"invalid 4-digit pressure digits: {four_digits!r}")
    tenths = int(four_digits)
    if tenths < 5000:
        return round(1000.0 + tenths / 10.0, 1)
    return round(tenths / 10.0, 1)


def decode_signed_tenths(sign_char, three_digits):
    """Decode snTTT / snTdTdTd signed tenths of degrees C (sn: 0=+, 1=-)."""
    if "/" in sign_char or "/" in three_digits:
        return None
    if sign_char not in ("0", "1") or not re.fullmatch(r"\d{3}", three_digits):
        raise ValueError(f"invalid signed tenths temperature digits: {sign_char}{three_digits}")
    sign = 1 if sign_char == "0" else -1
    return round(sign * int(three_digits) / 10.0, 1)


def _decode_visibility(vv_token):
    if vv_token == "//":
        return None, None
    vv = int(vv_token)
    if vv == 0:
        return 0.0, "less_than_0.1_km"
    if 1 <= vv <= 50:
        return round(vv * 0.1, 1), "exact"
    if 56 <= vv <= 80:
        return float(vv - 50), "exact"
    if 81 <= vv <= 88:
        return float(30 + (vv - 80) * 5), "exact"
    if vv == 89:
        return 70.0, "greater_than_70_km"
    decade_km = {90: 0.05, 91: 0.2, 92: 0.5, 93: 1.0, 94: 2.0, 95: 4.0, 96: 10.0, 97: 20.0, 98: 50.0, 99: 50.0}
    if vv in decade_km:
        qualifier = "greater_than_or_equal_50_km" if vv == 99 else "decade_code"
        return decade_km[vv], qualifier
    return None, "reserved"


def decode_irixhvv(token):
    """Decode Section 1 iRiXhVV visibility and inclusion indicator group."""
    if not re.fullmatch(r"[0-9/]{5}", token):
        raise ValueError(f"invalid iRiXhVV group: {token!r}")
    ir, ix, h_code, vv_tok = token[0], token[1], token[2], token[3:5]
    vis_km, vis_qual = _decode_visibility(vv_tok)
    return {
        "raw": token,
        "precipitation_indicator": ir,
        "precipitation_meaning": PRECIP_INDICATORS.get(ir),
        "weather_indicator": ix,
        "weather_meaning": WEATHER_INDICATORS.get(ix),
        "lowest_cloud_base_code": h_code,
        "lowest_cloud_base_meaning": CLOUD_BASE_HEIGHTS.get(h_code),
        "visibility_code": vv_tok,
        "visibility_km": vis_km,
        "visibility_qualifier": vis_qual,
    }


def decode_nddff(token, wind_unit=None, ext_wind_token=None):
    """Decode Section 1 Nddff cloud cover and surface wind (with optional 00fff >= 99)."""
    if not re.fullmatch(r"[0-9/]{5}", token):
        raise ValueError(f"invalid Nddff group: {token!r}")
    n_tok, dd_tok, ff_tok = token[0], token[1:3], token[3:5]
    cloud_oktas = None if n_tok == "/" else int(n_tok)
    sky_obscured = n_tok == "9"

    if dd_tok == "//":
        wind_dir = None
    elif dd_tok == "99":
        wind_dir = "VRB"
    else:
        wind_dir = int(dd_tok) * 10

    if ff_tok == "//":
        wind_speed = None
    elif ff_tok == "99" and ext_wind_token and re.fullmatch(r"00\d{3}", ext_wind_token):
        wind_speed = int(ext_wind_token[2:])
    else:
        wind_speed = int(ff_tok)

    return {
        "raw": token,
        "cloud_cover_oktas": cloud_oktas,
        "sky_obscured": sky_obscured,
        "wind_direction_deg": wind_dir,
        "wind_speed": wind_speed,
        "wind_unit": wind_unit,
    }


def decode_tendency(token):
    """Decode 5appp 3-hour barometric pressure tendency (characteristic a, change hPa)."""
    if not re.fullmatch(r"5[0-8/][0-9/]{3}", token):
        raise ValueError(f"invalid 5appp group: {token!r}")
    a_tok, ppp_tok = token[1], token[2:]
    characteristic = None if a_tok == "/" else int(a_tok)
    magnitude = None if "/" in ppp_tok else round(int(ppp_tok) / 10.0, 1)
    signed_change = None
    if characteristic is not None and magnitude is not None:
        if characteristic in (0, 1, 2, 3):
            signed_change = magnitude
        elif characteristic == 4:
            signed_change = 0.0
        elif characteristic in (5, 6, 7, 8):
            signed_change = round(-magnitude, 1)
    return {
        "raw": token,
        "characteristic": characteristic,
        "meaning": TENDENCY_MEANINGS.get(characteristic),
        "change_hpa": signed_change,
        "magnitude_hpa": magnitude,
    }


def decode_precip(token):
    """Decode 6RRRtR precipitation amount (mm), trace (990), tenths (991-999), and period."""
    if not re.fullmatch(r"6[0-9/]{4}", token):
        raise ValueError(f"invalid 6RRRtR group: {token!r}")
    rrr, tr = token[1:4], token[4]
    period_hours = PRECIP_DURATIONS.get(tr)
    if "/" in rrr:
        status = "missing"
        amount_mm = None
    elif rrr == "000":
        status = "none"
        amount_mm = 0.0
    elif rrr == "990":
        status = "trace"
        amount_mm = 0.0
    else:
        val = int(rrr)
        if 991 <= val <= 999:
            status = "measurable"
            amount_mm = round((val - 990) / 10.0, 1)
        else:
            status = "measurable"
            amount_mm = float(val)
    return {
        "raw": token,
        "amount_mm": amount_mm,
        "status": status,
        "period_hours": period_hours,
        "duration_code": None if tr == "/" else tr,
    }


def decode_weather(token):
    """Decode 7wwW1W2 present and past weather group."""
    if not re.fullmatch(r"7[0-9/]{4}", token):
        raise ValueError(f"invalid 7wwW1W2 group: {token!r}")
    ww_tok, w1_tok, w2_tok = token[1:3], token[3], token[4]
    ww = None if "/" in ww_tok else int(ww_tok)
    w1 = None if w1_tok == "/" else int(w1_tok)
    w2 = None if w2_tok == "/" else int(w2_tok)
    return {
        "raw": token,
        "present_weather_code": ww,
        "present_weather_meaning": COMMON_PRESENT_WEATHER.get(ww) if ww is not None else None,
        "past_weather_1": w1,
        "past_weather_1_meaning": PAST_WEATHER.get(w1) if w1 is not None else None,
        "past_weather_2": w2,
        "past_weather_2_meaning": PAST_WEATHER.get(w2) if w2 is not None else None,
    }


def _parse_section0_header(tokens, start_idx, *, allow_bare=True):
    """Consume optional AAXX YYGGiw header returning (meta, next_idx)."""
    idx = start_idx
    message_type = "AAXX"
    saw_prefix = False
    if idx < len(tokens) and tokens[idx] in ("AAXX", "BBXX", "OOXX"):
        message_type = tokens[idx]
        saw_prefix = True
        idx += 1
    if idx < len(tokens) and re.fullmatch(r"\d{4}[0134/]", tokens[idx]):
        yyggiw = tokens[idx]
        day, hour, iw = int(yyggiw[:2]), int(yyggiw[2:4]), yyggiw[4]
        if not (1 <= day <= 31 and 0 <= hour <= 23):
            return None, start_idx
        if not saw_prefix:
            if not allow_bare or idx + 2 >= len(tokens):
                return None, start_idx
            # Only accept bare YYGGiw when tokens[idx+1] is IIiii (not iRiXhVV) and tokens[idx+2] looks like iRiXhVV.
            if re.fullmatch(r"[0-4][1-7][0-9/]{3}", tokens[idx + 1]) or not re.fullmatch(
                r"[0-4][1-7][0-9/]{3}", tokens[idx + 2]
            ):
                return None, start_idx
        idx += 1
        unit, method = WIND_UNITS.get(iw, (None, None))
        return {
            "message_type": message_type,
            "day_utc": day,
            "hour_utc": hour,
            "wind_indicator": iw,
            "wind_unit": unit,
            "wind_measurement": method,
        }, idx
    return None, start_idx


def _decode_single_report(tokens, header_meta):
    if not tokens:
        return None
    idx = 0
    # Reports may repeat AAXX YYGGiw if parsed standalone without bulletin header
    local_header, idx = _parse_section0_header(tokens, idx, allow_bare=header_meta is None)
    meta = local_header or header_meta or {}

    if idx >= len(tokens) or not re.fullmatch(r"\d{5}", tokens[idx]):
        raise ValueError(f"expected 5-digit WMO station ID IIiii, got {tokens[idx] if idx < len(tokens) else None!r}")
    station_id = tokens[idx]
    idx += 1

    if idx + 1 >= len(tokens):
        raise ValueError(f"truncated SYNOP report for station {station_id}")

    irixhvv = decode_irixhvv(tokens[idx])
    idx += 1

    nddff_tok = tokens[idx]
    idx += 1
    ext_wind = None
    if nddff_tok[3:5] == "99" and idx < len(tokens) and re.fullmatch(r"00\d{3}", tokens[idx]):
        ext_wind = tokens[idx]
        idx += 1
    nddff = decode_nddff(nddff_tok, wind_unit=meta.get("wind_unit"), ext_wind_token=ext_wind)

    air_temp_c = None
    dewpoint_c = None
    relative_humidity_pct = None
    station_pressure_hpa = None
    slp_hpa = None
    pressure_tendency = None
    precipitation = None
    weather = None
    section1_extra = []
    section3_raw = []

    # Strictly walk Section 1 groups and stop when Section 3/4/5 (333/444/555) begins.
    while idx < len(tokens):
        tok = tokens[idx]
        if tok in ("333", "444", "555"):
            section3_raw = tokens[idx:]
            break
        if len(tok) != 5 or not re.fullmatch(r"[0-9/]{5}", tok):
            section1_extra.append(tok)
            idx += 1
            continue

        lead = tok[0]
        if lead == "1" and air_temp_c is None:
            air_temp_c = decode_signed_tenths(tok[1], tok[2:])
        elif lead == "2" and dewpoint_c is None and relative_humidity_pct is None:
            if tok[1] == "9":
                if "/" not in tok[2:]:
                    relative_humidity_pct = int(tok[2:])
            else:
                dewpoint_c = decode_signed_tenths(tok[1], tok[2:])
        elif lead == "3" and station_pressure_hpa is None:
            station_pressure_hpa = decode_pressure_hpa(tok[1:])
        elif lead == "4" and slp_hpa is None:
            slp_hpa = decode_pressure_hpa(tok[1:])
        elif lead == "5" and pressure_tendency is None:
            pressure_tendency = decode_tendency(tok)
        elif lead == "6" and precipitation is None:
            precipitation = decode_precip(tok)
        elif lead == "7" and weather is None:
            weather = decode_weather(tok)
        else:
            section1_extra.append(tok)
        idx += 1

    return {
        "station_id": station_id,
        "day_utc": meta.get("day_utc"),
        "hour_utc": meta.get("hour_utc"),
        "wind_unit": meta.get("wind_unit"),
        "iRiXhVV": irixhvv,
        "Nddff": nddff,
        "air_temperature_c": air_temp_c,
        "dewpoint_c": dewpoint_c,
        "relative_humidity_pct": relative_humidity_pct,
        "station_pressure_hpa": station_pressure_hpa,
        "sea_level_pressure_hpa": slp_hpa,
        "pressure_tendency": pressure_tendency,
        "precipitation": precipitation,
        "weather": weather,
        "section1_unparsed": section1_extra,
        "trailing_sections_raw": section3_raw,
    }


def parse_synop_bulletin(text, *, file=None):
    """Decode one or more WMO FM 12 SYNOP reports from text."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if not lines:
        raise ValueError("SYNOP input is empty")

    # Strip leading WMO comms header (e.g. SMXX01 KWBC 121200) or sequence number if present
    cleaned_lines = []
    for line in lines:
        if not cleaned_lines and re.fullmatch(r"(?:\d{3}|[A-Z]{4}\d{2}\s+[A-Z0-9]{4}\s+\d{6}(?:\s+[A-Z]{3})?)", line):
            continue
        cleaned_lines.append(line)

    joined = " ".join(cleaned_lines)
    all_tokens = joined.split()
    header_meta, start_idx = _parse_section0_header(all_tokens, 0)
    body_text = " ".join(all_tokens[start_idx:])
    if not body_text.strip():
        raise ValueError("SYNOP input contains no station reports")

    if "=" in body_text:
        segments = [seg.strip() for seg in body_text.split("=") if seg.strip()]
    else:
        segments = []
        for raw_line in cleaned_lines:
            line = raw_line.strip().rstrip("=")
            if not line:
                continue
            toks = line.split()
            if len(toks) <= 2 and all(
                tok in ("AAXX", "BBXX", "OOXX") or re.fullmatch(r"\d{4}[0134/]", tok) for tok in toks
            ):
                continue
            if re.fullmatch(r"\d{5}", toks[0]) or toks[0] in ("AAXX", "BBXX", "OOXX") or not segments:
                segments.append(line)
            else:
                segments[-1] = f"{segments[-1]} {line}"

    reports = []
    for seg in segments:
        seg_tokens = seg.split()
        # Skip standalone AAXX header lines when splitting by line without '='
        if len(seg_tokens) <= 2 and all(
            tok in ("AAXX", "BBXX", "OOXX") or re.fullmatch(r"\d{4}[0134/]", tok) for tok in seg_tokens
        ):
            _, _ = _parse_section0_header(seg_tokens, 0)
            continue
        report = _decode_single_report(seg_tokens, header_meta)
        if report is not None:
            reports.append(report)

    if not reports:
        raise ValueError("SYNOP input contains no decodable FM 12 station reports")

    return {
        "standard": "WMO FM 12 SYNOP",
        "file": file,
        "header": header_meta,
        "report_count": len(reports),
        "reports": reports,
    }


def parse_synop_file(path):
    """Read and decode a WMO FM 12 SYNOP text file."""
    path = Path(path)
    raw = path.read_bytes()
    if len(raw) > MAX_SYNOP_BYTES:
        raise ValueError(f"SYNOP file exceeds the {MAX_SYNOP_BYTES}-byte limit")
    try:
        text = raw.decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        raise ValueError("SYNOP file is not valid UTF-8 text") from exc
    return parse_synop_bulletin(text, file=str(path))
