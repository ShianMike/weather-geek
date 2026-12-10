"""Read one gate from a complete NEXRAD Level II Archive II Message 31 volume."""

import math
from datetime import timezone
from pathlib import Path
from struct import error as StructError


MOMENT_UNITS = {
    "REF": "dBZ",
    "VEL": "m/s",
    "SW": "m/s",
    "ZDR": "dB",
    "PHI": "degrees",
    "RHO": "1",
}
# Preserve packed codes 0 and 1 through MetPy's scaling without using NaN.
BELOW_THRESHOLD = -1e100
RANGE_FOLDED = 1e100


def read_nexrad_gate(path, sweep, ray, moment, gate):
    try:
        from metpy.io.nexrad import END_VOLUME, START_VOLUME, Level2File, nexrad_to_datetime
    except ImportError as exc:
        raise ValueError("NEXRAD inspection requires MetPy; see requirements.txt") from exc

    class FlagPreservingLevel2File(Level2File):
        MISSING = BELOW_THRESHOLD
        RANGE_FOLD = RANGE_FOLDED

    moment = moment.upper()
    if moment not in MOMENT_UNITS:
        supported = ", ".join(MOMENT_UNITS)
        raise ValueError(f"unsupported NEXRAD moment {moment!r}; choose {supported}")
    path = Path(path)
    if not path.is_file():
        raise OSError(f"NEXRAD file not found: {path}")
    try:
        volume = FlagPreservingLevel2File(path)
    except (EOFError, IndexError, OSError, StructError, ValueError) as exc:
        raise ValueError("unreadable, truncated, or unsupported NEXRAD Archive II volume") from exc

    header = getattr(volume, "vol_hdr", None)
    if header is None or not header.version.startswith(b"AR2V"):
        raise ValueError("expected a modern NEXRAD Archive II volume header")
    first_sweep = next((s for s in volume.sweeps if s), None)
    if first_sweep is None or not first_sweep[0][0].rad_status & START_VOLUME:
        raise ValueError("incomplete NEXRAD volume: missing the start-of-volume ray")
    final_sweep = next(s for s in reversed(volume.sweeps) if s)
    if not final_sweep[-1][0].rad_status & END_VOLUME:
        raise ValueError("incomplete NEXRAD volume: missing the end-of-volume ray")

    if not 0 <= sweep < len(volume.sweeps):
        raise ValueError(f"sweep must be between 0 and {len(volume.sweeps) - 1}")
    rays = volume.sweeps[sweep]
    if not rays:
        raise ValueError(f"sweep {sweep} contains no rays")
    if not 0 <= ray < len(rays):
        raise ValueError(f"ray must be between 0 and {len(rays) - 1} in sweep {sweep}")
    radial = rays[ray]
    if not hasattr(radial, "moments") or radial.header.compression:
        raise ValueError("selected ray is not supported uncompressed Message 31")
    data = radial.moments.get(moment.encode("ascii"))
    if data is None:
        available = ", ".join(code.decode("ascii") for code in sorted(radial.moments)) or "none"
        raise ValueError(f"moment {moment} is absent on that ray; available moments: {available}")
    geometry, values = data
    if (
        geometry.num_gates != len(values)
        or not math.isfinite(geometry.scale)
        or geometry.scale <= 0
        or not math.isfinite(geometry.offset)
        or not 0 < geometry.gate_width < 32.768
        or not math.isfinite(geometry.first_gate)
    ):
        raise ValueError("NEXRAD moment has invalid gate geometry or encoding")
    if not 0 <= gate < geometry.num_gates:
        raise ValueError(f"gate must be between 0 and {geometry.num_gates - 1} for {moment}")

    value = float(values[gate])
    if value == BELOW_THRESHOLD:
        status = "below_threshold"
    elif value == RANGE_FOLDED:
        status = "range_folded"
    elif not math.isfinite(value):
        status = "invalid_value"
    else:
        status = "valid"
    ray_header = radial.header
    if ray_header.stid != volume.stid:
        raise ValueError("NEXRAD ray station does not match the volume header")
    observed_at = nexrad_to_datetime(ray_header.date, ray_header.time_ms).replace(tzinfo=timezone.utc)
    volume_at = volume.dt.replace(tzinfo=timezone.utc)

    # MetPy uses km and reads the signed Message 31 first gate as unsigned.
    first_gate_m = round(geometry.first_gate * 1000)
    if first_gate_m >= 32768:
        first_gate_m -= 65536
    gate_width_m = round(geometry.gate_width * 1000)
    return {
        "source": "NOAA NEXRAD Level II Archive II",
        "file": str(path),
        "station_id": volume.stid.decode("ascii"),
        "volume_start_utc": volume_at.isoformat().replace("+00:00", "Z"),
        "observed_at_utc": observed_at.isoformat().replace("+00:00", "Z"),
        "sweep": sweep,
        "ray": ray,
        "gate": gate,
        "elevation_number": ray_header.el_num,
        "azimuth_number": ray_header.az_num,
        "azimuth_deg": ray_header.az_angle,
        "elevation_deg": ray_header.el_angle,
        "first_gate_m": first_gate_m,
        "gate_width_m": gate_width_m,
        "slant_range_m": first_gate_m + gate * gate_width_m,
        "moment": moment,
        "units": MOMENT_UNITS[moment],
        "status": status,
        "value": value if status == "valid" else None,
    }
