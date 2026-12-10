"""Resolve points on the ERA5 0.25-degree grid and its analysis-ready routes."""

from datetime import datetime, timezone
from math import cos, floor, radians

from geo import checked_point


GRID_SPACING_DEG = 0.25
LONGITUDE_RANGE_DEG_EAST = (0.0, 359.75)
LATITUDE_RANGE_DEG = (90.0, -90.0)
ARCO_ERA5_ZARR_V3 = "gs://gcp-public-data-arco-era5/ar/full_37-1h-0p25deg-chunk-1.zarr-v3"
NSF_NCAR_ERA5_PREFIXES = (
    "s3://nsf-ncar-era5/e5.oper.an.sfc",
    "s3://nsf-ncar-era5/e5.oper.an.pl",
    "s3://nsf-ncar-era5/e5.oper.fc.sfc.accumu",
    "s3://nsf-ncar-era5/e5.oper.invariant",
)


def snap_to_grid(value):
    node = floor(value / GRID_SPACING_DEG + 0.5) * GRID_SPACING_DEG
    return round(node, 10)


def normalize_longitude_deg_east(longitude):
    if longitude < 0:
        longitude += 360.0
    node = snap_to_grid(longitude)
    if node > LONGITUDE_RANGE_DEG_EAST[1]:
        node -= 360.0
    return round(longitude, 10), round(node, 10)


def parse_utc(text):
    value = text.strip()
    if value.endswith(("Z", "z")):
        value = value[:-1] + "+00:00"
    try:
        moment = datetime.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(
            "time must be an ISO 8601 timestamp, such as 2026-12-10T14:00Z"
        ) from exc
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc)


def utc_text(moment):
    return moment.isoformat().replace("+00:00", "Z")


def era5_info(latitude, longitude, time=None):
    latitude, longitude = checked_point(latitude, longitude)
    longitude_east, longitude_node = normalize_longitude_deg_east(longitude)
    latitude_node = snap_to_grid(latitude)
    if latitude_node > 90.0:
        latitude_node = 90.0
    elif latitude_node < -90.0:
        latitude_node = -90.0

    result = {
        "source": "ERA5 hourly global reanalysis, 0.25-degree grid from 1940 onward",
        "point": {"latitude": latitude, "longitude": longitude},
        "normalized_longitude_deg_east": longitude_east,
        "nearest_node": {"latitude": latitude_node, "longitude": longitude_node},
        "grid": {
            "spacing_deg": GRID_SPACING_DEG,
            "longitude_deg_east": list(LONGITUDE_RANGE_DEG_EAST),
            "latitude_deg": list(LATITUDE_RANGE_DEG),
        },
        "cos_latitude_weight": round(cos(radians(latitude_node)), 6),
        "latitude_axis": {
            "order": "descending (north to south, 90 to -90)",
            "example_selection": "ds.sel(latitude=slice(90, -90))",
        },
        "analysis_ready_copies": {
            "arco_era5_zarr_v3": ARCO_ERA5_ZARR_V3,
            "nsf_ncar_era5_prefixes": list(NSF_NCAR_ERA5_PREFIXES),
        },
        "time": None,
    }
    if time is not None:
        moment = parse_utc(time)
        hour = moment.replace(minute=0, second=0, microsecond=0)
        result["time"] = {
            "requested_utc": utc_text(moment),
            "era5_hour_utc": utc_text(hour),
            "note": "ERA5 steps are hourly; a sub-hourly time resolves to the containing hour",
        }
    return result
