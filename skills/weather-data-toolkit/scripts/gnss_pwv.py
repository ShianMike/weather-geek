"""Compute GNSS Precipitable Water Vapor (PWV) from Saastamoinen ZHD and Bevis Tm."""

from datetime import datetime, timedelta, timezone
import gzip
from math import cos, isfinite, radians
from pathlib import Path
import re


MAX_TROP_BYTES = 16 * 1024 * 1024
RV_J_KG_K = 461.5
K2_PRIME = 22.1
K3 = 3.739e5
MISSING_SENTINEL_MM = 999.9

EPOCH_PATTERN = re.compile(r"^(\d{2}):(\d{3}):(\d{5})$")


def _check_finite(name, value):
    if not isfinite(value):
        raise ValueError(f"{name} must be a finite number")
    return float(value)


def validate_surface_inputs(*, lat, elev_m, pressure_hpa, temp_k):
    """Validate geographic and surface meteorological inputs for GNSS PWV derivation."""
    lat = _check_finite("latitude", lat)
    elev_m = _check_finite("elevation", elev_m)
    pressure_hpa = _check_finite("pressure_hpa", pressure_hpa)
    temp_k = _check_finite("temp_k", temp_k)

    if not -90.0 <= lat <= 90.0:
        raise ValueError("latitude must be between -90 and 90 degrees")
    if not -500.0 <= elev_m <= 10000.0:
        raise ValueError("elevation must be between -500 and 10000 meters")
    if not 100.0 <= pressure_hpa <= 1200.0:
        raise ValueError("surface pressure must be between 100 and 1200 hPa")
    if not 150.0 <= temp_k <= 350.0:
        raise ValueError("surface temperature must be in Kelvin between 150 and 350 K")
    return lat, elev_m, pressure_hpa, temp_k


def saastamoinen_zhd_mm(pressure_hpa, lat_deg, elev_m):
    """Zenith hydrostatic delay in mm (Saastamoinen / Davis et al. 1985)."""
    denom = 1.0 - 2.66e-3 * cos(2.0 * radians(lat_deg)) - 2.8e-7 * elev_m
    if not isfinite(denom) or denom <= 0.0:
        raise ValueError("invalid Saastamoinen geometric denominator")
    return 2.2768 * pressure_hpa / denom


def bevis_tm_k(temp_k):
    """Weighted mean atmospheric temperature Tm (K) from Bevis et al. (1992)."""
    return 70.2 + 0.72 * temp_k


def pi_factor(tm_k):
    """Askne & Nordius (1987) / Bevis et al. (1992) dimensionless PWV/ZWD factor Pi(Tm)."""
    return 1e5 / (RV_J_KG_K * (K2_PRIME + K3 / tm_k))


def _derive_pwv_values(trotot_mm, zhd_mm, pi):
    trotot_mm = _check_finite("trotot_mm", trotot_mm)
    if not 500.0 <= trotot_mm <= 4000.0:
        raise ValueError("trotot_mm must be between 500 and 4000 mm")
    zwd_mm = trotot_mm - zhd_mm
    if not isfinite(zwd_mm) or zwd_mm < 0.0:
        raise ValueError(
            f"non-physical negative ZWD ({zwd_mm:.2f} mm): ZHD ({zhd_mm:.2f} mm) exceeds TROTOT ({trotot_mm:.2f} mm)"
        )
    pwv_mm = pi * zwd_mm
    return round(zwd_mm, 2), round(pwv_mm, 2)


def compute_pwv_point(*, trotot_mm, lat, elev_m, pressure_hpa, temp_k):
    """Compute ZHD, ZWD, Bevis Tm & Pi, and PWV (mm) for a single TROTOT value."""
    lat, elev_m, pressure_hpa, temp_k = validate_surface_inputs(
        lat=lat, elev_m=elev_m, pressure_hpa=pressure_hpa, temp_k=temp_k
    )
    trotot_mm = _check_finite("trotot_mm", trotot_mm)
    if abs(trotot_mm - MISSING_SENTINEL_MM) < 0.05:
        raise ValueError("TROTOT 999.9 mm is the UNR IGS20 missing-value sentinel")

    zhd_mm = saastamoinen_zhd_mm(pressure_hpa, lat, elev_m)
    tm_k = bevis_tm_k(temp_k)
    pi = pi_factor(tm_k)
    zwd_mm, pwv_mm = _derive_pwv_values(trotot_mm, zhd_mm, pi)

    return {
        "mode": "point",
        "method": "Saastamoinen ZHD + Askne & Nordius (1987) / Bevis et al. (1992)",
        "inputs": {
            "trotot_mm": round(trotot_mm, 2),
            "latitude_deg": lat,
            "elevation_m": elev_m,
            "pressure_hpa": pressure_hpa,
            "temp_k": temp_k,
        },
        "zhd_mm": round(zhd_mm, 2),
        "zwd_mm": zwd_mm,
        "tm_k": round(tm_k, 2),
        "pi_factor": round(pi, 5),
        "pwv_mm": pwv_mm,
        "units": {"zhd_mm": "mm", "zwd_mm": "mm", "tm_k": "K", "pwv_mm": "mm (kg m-2)"},
    }


def _decode_sinex_epoch(token):
    match = EPOCH_PATTERN.fullmatch(token)
    if not match:
        raise ValueError(f"invalid SINEX epoch token: {token!r}")
    yy, doy, sec = (int(part) for part in match.groups())
    if not 1 <= doy <= 366 or not 0 <= sec < 86400:
        raise ValueError(f"out-of-range SINEX day-of-year or second: {token!r}")
    year = 2000 + yy if yy <= 69 else 1900 + yy
    moment = datetime(year, 1, 1, tzinfo=timezone.utc) + timedelta(days=doy - 1, seconds=sec)
    return moment.isoformat().replace("+00:00", "Z")


def parse_sinex_trop_text(text, *, lat, elev_m, pressure_hpa, temp_k, file=None):
    """Parse UNR IGS20 SINEX .trop solution rows and derive per-epoch GNSS PWV."""
    lat, elev_m, pressure_hpa, temp_k = validate_surface_inputs(
        lat=lat, elev_m=elev_m, pressure_hpa=pressure_hpa, temp_k=temp_k
    )
    lines = text.splitlines()
    if not any(line.strip() for line in lines):
        raise ValueError("SINEX .trop input is empty")

    has_sinex_markers = any(
        line.startswith(("%=TRO", "+TROP/SOLUTION", "-TROP/SOLUTION")) for line in lines
    )
    in_solution = False
    raw_rows = []
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("*"):
            continue
        if stripped.startswith("+TROP/SOLUTION"):
            in_solution = True
            continue
        if stripped.startswith("-TROP/SOLUTION"):
            break
        if has_sinex_markers and not in_solution:
            continue
        tokens = stripped.split()
        if len(tokens) < 4:
            continue
        if EPOCH_PATTERN.fullmatch(tokens[1]):
            raw_rows.append(tokens)

    if not raw_rows:
        raise ValueError("no +TROP/SOLUTION rows found in SINEX .trop file")

    zhd_mm = saastamoinen_zhd_mm(pressure_hpa, lat, elev_m)
    tm_k = bevis_tm_k(temp_k)
    pi = pi_factor(tm_k)

    epochs = []
    missing_sentinel_count = 0
    negative_zwd_count = 0
    site_id = None

    for tokens in raw_rows:
        site, epoch_tok, trotot_tok, stdev_tok = tokens[:4]
        if site_id is None:
            site_id = site
        epoch_utc = _decode_sinex_epoch(epoch_tok)
        try:
            trotot_val = float(trotot_tok)
            stdev_val = float(stdev_tok)
        except ValueError as exc:
            raise ValueError(f"non-numeric TROTOT/STDEV on epoch {epoch_tok}: {tokens[:4]}") from exc
        if not isfinite(trotot_val) or not isfinite(stdev_val):
            raise ValueError(f"non-finite TROTOT/STDEV value on epoch {epoch_tok}")

        if abs(trotot_val - MISSING_SENTINEL_MM) < 0.05:
            missing_sentinel_count += 1
            continue

        if not 500.0 <= trotot_val <= 4000.0:
            raise ValueError(f"out-of-range TROTOT ({trotot_val} mm) on epoch {epoch_tok}")

        zwd_raw = trotot_val - zhd_mm
        if zwd_raw < 0.0:
            negative_zwd_count += 1
            continue

        pwv_mm = round(pi * zwd_raw, 2)
        epochs.append(
            {
                "site": site,
                "epoch_utc": epoch_utc,
                "trotot_mm": round(trotot_val, 2),
                "stdev_mm": round(stdev_val, 2),
                "zwd_mm": round(zwd_raw, 2),
                "pwv_mm": pwv_mm,
            }
        )

    if not epochs:
        if negative_zwd_count > 0:
            raise ValueError(
                f"non-physical negative ZWD for all {negative_zwd_count} SINEX epochs "
                f"(ZHD={zhd_mm:.2f} mm); check height-adjusted surface pressure"
            )
        raise ValueError("no valid (non-sentinel) TROTOT epochs found in SINEX .trop file")

    pwvs = [row["pwv_mm"] for row in epochs]
    return {
        "mode": "sinex_trop",
        "method": "Saastamoinen ZHD + Askne & Nordius (1987) / Bevis et al. (1992)",
        "file": file,
        "site": site_id,
        "inputs": {
            "latitude_deg": lat,
            "elevation_m": elev_m,
            "pressure_hpa": pressure_hpa,
            "temp_k": temp_k,
        },
        "zhd_mm": round(zhd_mm, 2),
        "tm_k": round(tm_k, 2),
        "pi_factor": round(pi, 5),
        "total_rows": len(raw_rows),
        "valid_count": len(epochs),
        "missing_sentinel_count": missing_sentinel_count,
        "negative_zwd_count": negative_zwd_count,
        "summary": {
            "mean_pwv_mm": round(sum(pwvs) / len(pwvs), 2),
            "min_pwv_mm": min(pwvs),
            "max_pwv_mm": max(pwvs),
        },
        "epochs": epochs,
    }


def parse_sinex_trop_file(path, *, lat, elev_m, pressure_hpa, temp_k):
    """Read a plain or gzipped UNR IGS20 SINEX .trop file and compute PWV."""
    path = Path(path)
    raw = path.read_bytes()
    if len(raw) > MAX_TROP_BYTES:
        raise ValueError(f"SINEX .trop file exceeds the {MAX_TROP_BYTES}-byte limit")
    if raw[:2] == b"\x1f\x8b":
        try:
            raw = gzip.decompress(raw)
        except OSError as exc:
            raise ValueError(f"invalid gzipped SINEX .trop file {path}: {exc}") from exc
    if len(raw) > MAX_TROP_BYTES:
        raise ValueError(f"decompressed SINEX .trop file exceeds the {MAX_TROP_BYTES}-byte limit")
    try:
        text = raw.decode("ascii", errors="strict")
    except UnicodeDecodeError:
        try:
            text = raw.decode("utf-8", errors="strict")
        except UnicodeDecodeError as exc:
            raise ValueError("SINEX .trop file is not valid text") from exc
    return parse_sinex_trop_text(
        text, lat=lat, elev_m=elev_m, pressure_hpa=pressure_hpa, temp_k=temp_k, file=str(path)
    )
