"""Decode NHC tropical cyclone aircraft reconnaissance bulletins (HDOB, VDM, RECCO, TEMP DROP)."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
import re


MAX_RECON_BYTES = 8 * 1024 * 1024
VALID_TYPES = ("auto", "hdob", "vdm", "recco", "temp_drop")

WMO_HEADER_PATTERN = re.compile(r"^(U[RZA][A-Z]{2}\d{2})\s+([A-Z0-9]{4})\s+(\d{6})(?:\s+([A-Z]{3}))?$")
HDOB_LINE_PATTERN = re.compile(r"^\d{6}\s+\d{4}[NS]\s+\d{5}[EW]\s+")
VDM_FIELD_PATTERN = re.compile(r"^([A-U])\.\s*(.*)$")
RECCO_LINE_PATTERN = re.compile(r"^9(?:777|222|555)9\b")


def normalize_type(value):
    """Normalize CLI --type aliases to canonical recon bulletin identifiers."""
    norm = value.strip().lower().replace("-", "_")
    if norm == "drop":
        norm = "temp_drop"
    if norm not in VALID_TYPES:
        raise ValueError(f"unsupported recon bulletin type {value!r}; expected one of {', '.join(VALID_TYPES)}")
    return norm


def _hdob_mb(digits):
    if "/" in digits:
        return None
    val = int(digits) / 10.0
    return round(val + 1000.0 if val < 100.0 else val, 1)


def _decode_degmin(token, lat_digits):
    """Decode ddmmN or dddmmW strings to signed decimal degrees."""
    hemi = token[-1].upper()
    digits = token[:-1]
    if "/" in digits:
        return None
    deg = int(digits[:lat_digits])
    minutes = int(digits[lat_digits:])
    val = deg + minutes / 60.0
    if hemi in ("S", "W"):
        val = -val
    elif hemi not in ("N", "E"):
        raise ValueError(f"invalid hemisphere in coordinate token: {token!r}")
    return round(val, 4)


def _signed_tenths(token):
    if "/" in token:
        return None
    return round(int(token) / 10.0, 1)


def _fm37_wind(group):
    """Decode FM 37 dddff wind group (when speed >= 100 kt, direction has +500)."""
    if not group or "/" in group or len(group) != 5 or not group.isdigit():
        return None
    direction = int(group[:3])
    speed = int(group[3:])
    if direction >= 500:
        direction -= 500
        speed += 100
    return {"dir_deg": direction % 360, "speed_kt": speed, "raw": group}


def detect_bulletin_type(text):
    """Auto-detect HDOB, VDM, RECCO, or TEMP DROP bulletin format from text."""
    upper = text.upper()
    lines = [line.strip() for line in upper.splitlines() if line.strip()]
    if not lines:
        raise ValueError("recon bulletin text is empty")

    for line in lines[:5]:
        if re.match(r"^U[RZ]NT15|^U[RZ]PN15|^U[RZ]PA15", line) or " HDOB " in f" {line} ":
            return "hdob"
        if re.match(r"^U[RZ]NT12|^U[RZ]PN12", line) or "VORTEX DATA MESSAGE" in line:
            return "vdm"
        if re.match(r"^UZNT13|^UZPN13", line) or "TEMP DROP" in line:
            return "temp_drop"
        if re.match(r"^URNT11|^URPN11", line):
            return "recco"

    if any(HDOB_LINE_PATTERN.match(line) for line in lines):
        return "hdob"
    vdm_fields = [line for line in lines if re.match(r"^[A-U]\.\s+", line)]
    if len(vdm_fields) >= 3:
        return "vdm"
    if any(RECCO_LINE_PATTERN.match(line) for line in lines):
        return "recco"
    if "62626" in upper or "61616" in upper or re.search(r"\b(?:XXAA|TTAA|XXBB|TTBB)\b", upper):
        return "temp_drop"
    raise ValueError("unable to recognize recon bulletin type; supply --type explicitly")


def _extract_wmo_header(lines):
    for line in lines[:3]:
        match = WMO_HEADER_PATTERN.fullmatch(line.strip().upper())
        if match:
            return {
                "ttaaii": match.group(1),
                "cccc": match.group(2),
                "yygggg": match.group(3),
                "bbb": match.group(4),
                "raw": line.strip(),
            }
    return None


def parse_hdob(text):
    """Parse an NHC High-Density Observation (HDOB) bulletin."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    wmo_header = _extract_wmo_header(lines)
    mission = None
    base_date = None
    records = []

    previous_seconds = None
    for line in lines:
        mission_match = re.search(r"^(.+?\bHDOB\s+\d{1,3}\s+(\d{8}))\b", line, re.IGNORECASE)
        if mission_match:
            mission = re.sub(r"\s+", " ", mission_match.group(1).strip())
            base_date = datetime.strptime(mission_match.group(2), "%Y%m%d").date()
            continue

        tokens = line.split()
        if len(tokens) != 13 or not re.fullmatch(r"\d{6}", tokens[0]):
            continue
        if not re.fullmatch(r"\d{4}[NS]", tokens[1], re.IGNORECASE) or not re.fullmatch(
            r"\d{5}[EW]", tokens[2], re.IGNORECASE
        ):
            continue

        hhmmss, lat_tok, lon_tok, pppp, ggggg, xxxx, ttt, tdd, wwwsss, mmm, kkk, ppp, ff = tokens
        hh, mm, ss = int(hhmmss[:2]), int(hhmmss[2:4]), int(hhmmss[4:6])
        if not (0 <= hh <= 23 and 0 <= mm <= 59 and 0 <= ss <= 59):
            raise ValueError(f"invalid HDOB UTC time token: {hhmmss}")
        sec_of_day = hh * 3600 + mm * 60 + ss
        if base_date is not None:
            if previous_seconds is not None and sec_of_day < previous_seconds - 43200:
                base_date = base_date + timedelta(days=1)
            previous_seconds = sec_of_day
            timestamp = (
                datetime(base_date.year, base_date.month, base_date.day, hh, mm, ss, tzinfo=timezone.utc)
                .isoformat()
                .replace("+00:00", "Z")
            )
        else:
            timestamp = f"{hhmmss[:2]}:{hhmmss[2:4]}:{hhmmss[4:6]}Z"

        fl_pressure = _hdob_mb(pppp)
        geopotential = None if "/" in ggggg else int(ggggg)
        extrap_slp = None
        d_value = None
        if "/" not in xxxx:
            if fl_pressure is not None and fl_pressure < 550.0:
                raw_x = int(xxxx)
                d_value = 5000 - raw_x if raw_x >= 5000 else raw_x
            else:
                extrap_slp = _hdob_mb(xxxx)

        dir_part, spd_part = wwwsss[:3], wwwsss[3:]
        fl_wind_dir = None if ("/" in dir_part or dir_part == "999") else int(dir_part)
        fl_wind_spd = None if ("/" in spd_part or spd_part == "999") else int(spd_part)

        records.append(
            {
                "timestamp_utc": timestamp,
                "latitude": _decode_degmin(lat_tok, 2),
                "longitude": _decode_degmin(lon_tok, 3),
                "fl_pressure_hpa": fl_pressure,
                "geopotential_alt_m": geopotential,
                "extrap_slp_hpa": extrap_slp,
                "d_value_m": d_value,
                "temp_c": _signed_tenths(ttt),
                "dewpoint_c": _signed_tenths(tdd),
                "fl_wind_30s_dir_deg": fl_wind_dir,
                "fl_wind_30s_kt": fl_wind_spd,
                "fl_wind_10s_max_kt": None if (mmm == "999" or "/" in mmm) else int(mmm),
                "sfmr_wind_kt": None if (kkk == "999" or "/" in kkk) else int(kkk),
                "sfmr_rain_mmhr": None if (ppp == "999" or "/" in ppp) else int(ppp),
                "qc_positional": ff[0],
                "qc_met": ff[1] if len(ff) > 1 else None,
            }
        )

    if not records:
        raise ValueError("no valid HDOB data lines found")

    slps = [rec["extrap_slp_hpa"] for rec in records if rec["extrap_slp_hpa"] is not None]
    fl_winds = [
        w
        for rec in records
        for w in (rec["fl_wind_10s_max_kt"], rec["fl_wind_30s_kt"])
        if w is not None
    ]
    sfmr_winds = [rec["sfmr_wind_kt"] for rec in records if rec["sfmr_wind_kt"] is not None]
    return {
        "bulletin_type": "hdob",
        "wmo_header": wmo_header,
        "mission": mission,
        "record_count": len(records),
        "records": records,
        "summary": {
            "timestamps": [rec["timestamp_utc"] for rec in records],
            "latitude": records[-1]["latitude"],
            "longitude": records[-1]["longitude"],
            "min_extrap_slp_hpa": min(slps) if slps else None,
            "extrap_slp_hpa": min(slps) if slps else None,
            "max_fl_wind_kt": max(fl_winds) if fl_winds else None,
            "fl_wind_kt": max(fl_winds) if fl_winds else None,
            "max_sfmr_wind_kt": max(sfmr_winds) if sfmr_winds else None,
            "sfmr_wind_kt": max(sfmr_winds) if sfmr_winds else None,
            "dropwindsonde": None,
        },
    }


def _vdm_clean(value):
    text = (value or "").strip()
    return None if text in ("", "NA", "/", "//", "///") else text


def _parse_vdm_latlon(text):
    clean = _vdm_clean(text)
    if not clean:
        return None, None
    dec = re.match(
        r"([\d.]+)\s*(?:deg|°)?\s*([NS])\s+([\d.]+)\s*(?:deg|°)?\s*([EW])",
        clean,
        re.IGNORECASE,
    )
    if dec:
        lat = float(dec.group(1)) * (1 if dec.group(2).upper() == "N" else -1)
        lon = float(dec.group(3)) * (1 if dec.group(4).upper() == "E" else -1)
        return round(lat, 4), round(lon, 4)

    dm = re.match(
        r"(\d+)\s*(?:deg|°)\s*([\d.]+)\s*(?:min|')\s*([NS])\s+"
        r"(\d+)\s*(?:deg|°)\s*([\d.]+)\s*(?:min|')\s*([EW])",
        clean,
        re.IGNORECASE,
    )
    if dm:
        lat = (int(dm.group(1)) + float(dm.group(2)) / 60.0) * (1 if dm.group(3).upper() == "N" else -1)
        lon = (int(dm.group(4)) + float(dm.group(5)) / 60.0) * (1 if dm.group(6).upper() == "E" else -1)
        return round(lat, 4), round(lon, 4)
    return None, None


def parse_vdm(text):
    """Parse an NHC Vortex Data Message (VDM, 2018+ or legacy layout)."""
    lines = [line.rstrip() for line in text.splitlines() if line.strip()]
    wmo_header = _extract_wmo_header(lines)

    fields = {}
    current_key = None
    for line in lines:
        stripped = line.strip()
        match = VDM_FIELD_PATTERN.match(stripped)
        if match:
            current_key = match.group(1)
            fields[current_key] = match.group(2).strip()
        elif current_key == "U":
            fields["U"] = f"{fields['U']} {stripped}".strip()

    if not fields:
        raise ValueError("no VDM lettered fields (A. through U.) found")

    fix_time = _vdm_clean(fields.get("A"))
    lat, lon = _parse_vdm_latlon(fields.get("B"))

    fl_mb = min_height_m = None
    if m := re.match(r"(\d+)\s*mb\s+([-\d]+)\s*m", _vdm_clean(fields.get("C")) or "", re.IGNORECASE):
        fl_mb, min_height_m = int(m.group(1)), int(m.group(2))

    extrap_slp = None
    if m := re.search(r"(\d{3,4})\s*(?:mb|hpa)\b", _vdm_clean(fields.get("D")) or "", re.IGNORECASE):
        extrap_slp = float(int(m.group(1)))

    def parse_dir_wind(key):
        if m := re.match(r"(\d+)\s*deg\s+(\d+)\s*kt", _vdm_clean(fields.get(key)) or "", re.IGNORECASE):
            return {"dir_deg": int(m.group(1)), "speed_kt": int(m.group(2))}
        return None

    def parse_kt(key):
        if m := re.match(r"(\d+)\s*kt", _vdm_clean(fields.get(key)) or "", re.IGNORECASE):
            return int(m.group(1))
        return None

    def parse_loc(key):
        if m := re.match(r"(\d+)\s*deg\s+(\d+)\s*nm\s+(\d{2}:\d{2}:\d{2}Z)", _vdm_clean(fields.get(key)) or "", re.IGNORECASE):
            return {"bearing_deg": int(m.group(1)), "range_nm": int(m.group(2)), "time_utc": m.group(3)}
        return None

    sfc_wind = parse_dir_wind("E")
    inb_sfmr = parse_kt("H")
    inb_fl = parse_dir_wind("J")
    outb_sfmr = parse_kt("L")
    outb_fl = parse_dir_wind("N")

    eye_shape = eye_diam_nm = None
    if m := re.match(r"([CEN])(\d+)", _vdm_clean(fields.get("G")) or "", re.IGNORECASE):
        eye_shape, eye_diam_nm = m.group(1).upper(), int(m.group(2))

    u_text = _vdm_clean(fields.get("U")) or ""
    mission = None
    aircraft = mission_id = storm = ob_num = None
    if m := re.match(r"((?:AF|NOAA)\d+)\s+(\S+)\s+(\S+)\s+OB\s+(\d+)", u_text, re.IGNORECASE):
        aircraft, mission_id, storm, ob_num = m.group(1).upper(), m.group(2).upper(), m.group(3).upper(), int(m.group(4))
        mission = f"{aircraft} {mission_id} {storm} OB {ob_num:02d}"

    leg_max_fl_wind_kt = None
    if m := re.search(r"MAX FL WIND\s+(\d+)\s*KT", u_text, re.IGNORECASE):
        leg_max_fl_wind_kt = int(m.group(1))

    fl_candidates = [
        val
        for val in (
            inb_fl["speed_kt"] if inb_fl else None,
            outb_fl["speed_kt"] if outb_fl else None,
            leg_max_fl_wind_kt,
        )
        if val is not None
    ]
    sfmr_candidates = [val for val in (inb_sfmr, outb_sfmr) if val is not None]
    best_fl = max(fl_candidates) if fl_candidates else None
    best_sfmr = max(sfmr_candidates) if sfmr_candidates else None

    vdm_record = {
        "fix_time_raw": fix_time,
        "latitude": lat,
        "longitude": lon,
        "flight_level_hpa": fl_mb,
        "min_height_m": min_height_m,
        "extrap_slp_hpa": extrap_slp,
        "center_surface_wind": sfc_wind,
        "eye_characteristic": _vdm_clean(fields.get("F")),
        "eye_shape": eye_shape,
        "eye_diameter_nm": eye_diam_nm,
        "inbound_sfmr_kt": inb_sfmr,
        "inbound_sfmr_loc": parse_loc("I"),
        "inbound_fl_wind": inb_fl,
        "inbound_fl_loc": parse_loc("K"),
        "outbound_sfmr_kt": outb_sfmr,
        "outbound_sfmr_loc": parse_loc("M"),
        "outbound_fl_wind": outb_fl,
        "outbound_fl_loc": parse_loc("O"),
        "leg_max_fl_wind_kt": leg_max_fl_wind_kt,
        "aircraft": aircraft,
        "mission_id": mission_id,
        "storm": storm,
        "ob_number": ob_num,
        "raw_fields": fields,
    }
    return {
        "bulletin_type": "vdm",
        "wmo_header": wmo_header,
        "mission": mission,
        "record_count": 1,
        "records": [vdm_record],
        "vdm": vdm_record,
        "summary": {
            "timestamps": [fix_time] if fix_time else [],
            "latitude": lat,
            "longitude": lon,
            "extrap_slp_hpa": extrap_slp,
            "fl_wind_kt": best_fl,
            "sfmr_wind_kt": best_sfmr,
            "dropwindsonde": None,
        },
    }


def _decode_recco_temp(two_digits):
    if "/" in two_digits or not two_digits.isdigit():
        return None
    val = int(two_digits)
    return float(-(val - 50) if val >= 50 else val)


def parse_recco(text):
    """Parse an NHC RECCO (URNT11/URPN11) reconnaissance observation bulletin."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    wmo_header = _extract_wmo_header(lines)
    raw_joined = " ".join(lines)

    mission = None
    if m := re.search(r"\bRMK\s+((?:AF|NOAA)\d+\s+\S+\s+\S+\s+OB\s+\d+)", raw_joined, re.IGNORECASE):
        mission = re.sub(r"\s+", " ", m.group(1).upper())

    rmk_sws_kt = None
    if m := re.search(r"\bSWS\s*=?\s*(\d+)\s*KTS?\b", raw_joined, re.IGNORECASE):
        rmk_sws_kt = int(m.group(1))

    rmk_slp = None
    if m := re.search(r"\b(?:EXTRAP\s+)?SLP\s*=?\s*(\d{3,4}(?:\.\d+)?)\s*(?:MB|HPA)?\b", raw_joined, re.IGNORECASE):
        rmk_slp = float(m.group(1))

    # Split into observation blocks starting at 97779 / 92229 / 95559
    tokens = raw_joined.split()
    block_indices = [idx for idx, tok in enumerate(tokens) if RECCO_LINE_PATTERN.fullmatch(tok)]
    if not block_indices:
        raise ValueError("no RECCO indicator group (97779/92229/95559) found")

    records = []
    for pos, start_idx in enumerate(block_indices):
        end_idx = block_indices[pos + 1] if pos + 1 < len(block_indices) else len(tokens)
        sub_tokens = []
        for tok in tokens[start_idx:end_idx]:
            if tok == "RMK":
                break
            sub_tokens.append(tok.rstrip("="))

        if len(sub_tokens) < 4:
            raise ValueError(f"truncated RECCO observation starting with {sub_tokens[0]}")

        indicator = sub_tokens[0]
        time_grp = sub_tokens[1]
        lat_grp = sub_tokens[2]
        lon_grp = sub_tokens[3]

        timestamp = None
        if re.fullmatch(r"\d{4}.", time_grp):
            timestamp = f"{time_grp[:2]}:{time_grp[2:4]}Z"

        lat = lon = None
        if len(lat_grp) == 5 and lat_grp[1] in "01235678" and lat_grp[2:].isdigit():
            octant = int(lat_grp[1])
            lat_val = int(lat_grp[2:]) / 10.0
            lat_sign = 1 if octant in (0, 1, 2, 3) else -1
            lat = round(lat_sign * lat_val, 2)
            if len(lon_grp) >= 3 and lon_grp[:3].isdigit():
                lon_val = int(lon_grp[:3]) / 10.0 + (100.0 if octant in (1, 2, 6, 7) else 0.0)
                lon_sign = -1 if octant in (0, 1, 5, 6) else 1
                lon = round(lon_sign * lon_val, 2)

        fl_alt_m = None
        if len(sub_tokens) > 4 and len(sub_tokens[4]) >= 3 and sub_tokens[4][:3].isdigit():
            fl_alt_m = int(sub_tokens[4][:3]) * 10

        fl_dir = fl_spd = None
        if len(sub_tokens) > 5 and len(sub_tokens[5]) == 5:
            wgrp = sub_tokens[5]
            if wgrp[:2].isdigit():
                fl_dir = int(wgrp[:2]) * 10
            if wgrp[2:].isdigit():
                fl_spd = int(wgrp[2:])

        temp_c = dewp_c = None
        if len(sub_tokens) > 6 and len(sub_tokens[6]) == 5:
            tgrp = sub_tokens[6]
            temp_c = _decode_recco_temp(tgrp[:2])
            dewp_c = _decode_recco_temp(tgrp[2:4])

        extrap_slp = rmk_slp
        height_group_m = None
        for grp in sub_tokens[7:]:
            if re.fullmatch(r"[/9](\d)(\d{3})", grp):
                j_code, hhh = grp[1], int(grp[2:])
                if j_code == "0":
                    extrap_slp = float(1000 + hhh if hhh < 500 else hhh)
                elif j_code in ("1", "2", "5", "7", "8"):
                    height_group_m = hhh * 10

        records.append(
            {
                "indicator": indicator,
                "timestamp_utc": timestamp,
                "latitude": lat,
                "longitude": lon,
                "altitude_m": fl_alt_m,
                "fl_wind_dir_deg": fl_dir,
                "fl_wind_kt": fl_spd,
                "temp_c": temp_c,
                "dewpoint_c": dewp_c,
                "extrap_slp_hpa": extrap_slp,
                "surface_wind_kt": rmk_sws_kt,
                "std_level_height_m": height_group_m,
                "raw_groups": sub_tokens,
            }
        )

    slps = [r["extrap_slp_hpa"] for r in records if r["extrap_slp_hpa"] is not None]
    fl_winds = [r["fl_wind_kt"] for r in records if r["fl_wind_kt"] is not None]
    return {
        "bulletin_type": "recco",
        "wmo_header": wmo_header,
        "mission": mission,
        "record_count": len(records),
        "records": records,
        "summary": {
            "timestamps": [r["timestamp_utc"] for r in records if r["timestamp_utc"]],
            "latitude": records[-1]["latitude"],
            "longitude": records[-1]["longitude"],
            "extrap_slp_hpa": min(slps) if slps else None,
            "fl_wind_kt": max(fl_winds) if fl_winds else None,
            "sfmr_wind_kt": rmk_sws_kt,
            "dropwindsonde": None,
        },
    }


def _parse_compact_latlon(token):
    m = re.fullmatch(r"(\d{4}[NS])(\d{5}[EW])", token.strip().upper())
    if not m:
        return None, None
    return _decode_degmin(m.group(1), 2), _decode_degmin(m.group(2), 3)


def parse_temp_drop(text):
    """Parse WMO FM 37 TEMP DROP bulletins including 61616 and 62626 recon blocks."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    wmo_header = _extract_wmo_header(lines)
    flat = re.sub(r"\s+", " ", " ".join(lines))

    mission = None
    if m := re.search(r"\b61616\s+((?:AF|NOAA)\d+\s+\S+\s+\S+\s+OB\s+\d+)", flat, re.IGNORECASE):
        mission = m.group(1).upper()

    surface_pressure_hpa = None
    surface_wind = None
    xxaa_flat = ""
    if part_a_match := re.search(r"\b(?:XXAA|TTAA)\b\s+(.*?)(?=\b(?:XXBB|TTBB|61616|62626|31313)\b|$)", flat, re.IGNORECASE):
        xxaa_flat = part_a_match.group(1)

    if xxaa_flat:
        xxaa_tokens = xxaa_flat.split()
        # WMO FM 37 Part A Section 1 begins with MiMiMjMj (stripped) YYGGa4 99LaLaLa QcLoLoLoLo MMMUaUo,
        # followed in Section 2 by surface group 99PPP TTTdDd ddff. Support both full Section 1+2 and shortened test forms.
        if (
            len(xxaa_tokens) >= 7
            and re.fullmatch(r"99\d{3}", xxaa_tokens[1])
            and re.fullmatch(r"99\d{3}", xxaa_tokens[4])
        ):
            ppp = int(xxaa_tokens[4][2:])
            surface_pressure_hpa = float(1000 + ppp if ppp < 500 else ppp)
            surface_wind = _fm37_wind(xxaa_tokens[6])
        elif m := re.search(r"\b99(\d{3})\s+\S+\s+([0-9/]{5})\b", xxaa_flat):
            ppp = int(m.group(1))
            surface_pressure_hpa = float(1000 + ppp if ppp < 500 else ppp)
            surface_wind = _fm37_wind(m.group(2))
        elif m := re.search(r"\b99(\d{3})\b", xxaa_flat):
            ppp = int(m.group(1))
            surface_pressure_hpa = float(1000 + ppp if ppp < 500 else ppp)

    block_62626 = ""
    if m := re.search(r"\b62626\s+(.+)$", flat, re.IGNORECASE):
        block_62626 = m.group(1).strip()

    classification = None
    if block_62626:
        first_tok = block_62626.split()[0].upper()
        if first_tok not in ("MBL", "DLM", "WL", "WL150", "LST", "REL", "SPL", "SPG", "AEV"):
            classification = first_tok

    def extract_layer_wind(pattern):
        if m := re.search(pattern, block_62626, re.IGNORECASE):
            return _fm37_wind(m.group(1))
        return None

    mbl_wind = extract_layer_wind(r"\bMBL\s+WND\s+([0-9/]{5})\b")
    dlm_wind = extract_layer_wind(r"\bDLM\s+WND\s+([0-9/]{5})\b")
    wl150_wind = extract_layer_wind(r"\bWL\s*150\s+([0-9/]{5})\b")
    lst_wind = extract_layer_wind(r"\bLST\s+WND\s+([0-9/]{5})\b")

    def extract_event(tag_pattern):
        # Support REL 2049N05789W 235953 or REL 2049N 05789W 235953
        if m := re.search(
            rf"\b(?:{tag_pattern})\s+(\d{{4}}[NS])\s*(\d{{5}}[EW])(?:\s+(\d{{6}}))?",
            block_62626,
            re.IGNORECASE,
        ):
            lat = _decode_degmin(m.group(1), 2)
            lon = _decode_degmin(m.group(2), 3)
            t = m.group(3)
            time_str = f"{t[:2]}:{t[2:4]}:{t[4:6]}Z" if t else None
            return {"latitude": lat, "longitude": lon, "time_utc": time_str}
        return None

    release = extract_event("REL")
    splash = extract_event("SPL|SPG")

    if not (mission or block_62626 or surface_pressure_hpa is not None):
        raise ValueError("no TEMP DROP 61616/62626 or XXAA surface groups found")

    timestamps = [ev["time_utc"] for ev in (release, splash) if ev and ev.get("time_utc")]
    ref_pos = splash or release or {}
    dropwindsonde = {
        "classification": classification,
        "surface_pressure_hpa": surface_pressure_hpa,
        "surface_wind": surface_wind,
        "mbl_wind": mbl_wind,
        "dlm_wind": dlm_wind,
        "wl150_wind": wl150_wind,
        "lst_wind": lst_wind,
        "release": release,
        "splash": splash,
        "raw_62626": block_62626 or None,
    }
    return {
        "bulletin_type": "temp_drop",
        "wmo_header": wmo_header,
        "mission": mission,
        "record_count": 1,
        "records": [dropwindsonde],
        "dropwindsonde": dropwindsonde,
        "summary": {
            "timestamps": timestamps,
            "latitude": ref_pos.get("latitude"),
            "longitude": ref_pos.get("longitude"),
            "extrap_slp_hpa": surface_pressure_hpa,
            "fl_wind_kt": None,
            "sfmr_wind_kt": wl150_wind["speed_kt"] if wl150_wind else (mbl_wind["speed_kt"] if mbl_wind else None),
            "dropwindsonde": dropwindsonde,
        },
    }


def parse_recon(text, *, bulletin_type="auto", file=None):
    """Parse an NHC recon bulletin from text with optional explicit bulletin_type."""
    resolved_type = normalize_type(bulletin_type)
    if resolved_type == "auto":
        resolved_type = detect_bulletin_type(text)

    if resolved_type == "hdob":
        parsed = parse_hdob(text)
    elif resolved_type == "vdm":
        parsed = parse_vdm(text)
    elif resolved_type == "recco":
        parsed = parse_recco(text)
    else:
        parsed = parse_temp_drop(text)

    parsed["file"] = file
    return parsed


def parse_recon_file(path, *, bulletin_type="auto"):
    """Read and parse a local NHC recon bulletin file."""
    path = Path(path)
    raw = path.read_bytes()
    if len(raw) > MAX_RECON_BYTES:
        raise ValueError(f"recon file exceeds the {MAX_RECON_BYTES}-byte limit")
    try:
        text = raw.decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        raise ValueError("recon file is not valid UTF-8 text") from exc
    return parse_recon(text, bulletin_type=bulletin_type, file=str(path))
