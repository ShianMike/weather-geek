"""Coordinate checks and approximate distances for site discovery."""

from math import acos, asin, cos, degrees, isfinite, radians, sin, sqrt


EARTH_RADIUS_KM = 6371.0088
GEOSTATIONARY_RADIUS_KM = 42164.0
HIGH_VIEWING_ANGLE_DEG = 70.0

# Active geostationary imagers and their subsatellite longitudes (2026).
GEOSTATIONARY_SATELLITES = (
    ("GOES-19", -75.2, "GOES-East"),
    ("GOES-18", -137.2, "GOES-West"),
    ("Meteosat-12", 0.0, "Europe and Africa"),
    ("Meteosat-9", 45.5, "Indian Ocean data coverage"),
    ("INSAT-3DS", 82.0, "India"),
    ("FY-4B", 105.0, "China"),
    ("GK2A", 128.2, "Korea"),
    ("Himawari-9", 140.7, "Japan and the western Pacific"),
)


def checked_point(latitude, longitude):
    if not (
        isfinite(latitude) and isfinite(longitude)
        and -90 <= latitude <= 90 and -180 <= longitude <= 180
    ):
        raise ValueError("latitude must be between -90 and 90, and longitude between -180 and 180")
    return latitude, longitude


def distance_km(point, latitude, longitude):
    origin_lat, origin_lon = map(radians, point)
    latitude, longitude = radians(latitude), radians(longitude)
    a = sin((latitude - origin_lat) / 2) ** 2
    a += cos(origin_lat) * cos(latitude) * sin((longitude - origin_lon) / 2) ** 2
    return 2 * EARTH_RADIUS_KM * asin(sqrt(max(0.0, min(a, 1.0))))


def central_angle_deg(latitude, longitude, subsatellite_longitude_deg):
    """Great-circle angle between the point and the subsatellite point."""
    cos_theta = cos(radians(latitude)) * cos(radians(longitude - subsatellite_longitude_deg))
    return degrees(acos(max(-1.0, min(1.0, cos_theta))))


def viewing_geometry(latitude, longitude, subsatellite_longitude_deg):
    """Exact spherical geostationary geometry for one satellite.

    Returns the viewing zenith angle (0 at the subsatellite point, 90 degrees
    at the horizon), the Earth central angle, and the slant range.
    """
    theta = radians(central_angle_deg(latitude, longitude, subsatellite_longitude_deg))
    slant_range_km = sqrt(
        EARTH_RADIUS_KM ** 2
        + GEOSTATIONARY_RADIUS_KM ** 2
        - 2 * EARTH_RADIUS_KM * GEOSTATIONARY_RADIUS_KM * cos(theta)
    )
    cos_vza = (GEOSTATIONARY_RADIUS_KM * cos(theta) - EARTH_RADIUS_KM) / slant_range_km
    viewing_zenith_angle_deg = degrees(acos(max(-1.0, min(1.0, cos_vza))))
    return viewing_zenith_angle_deg, degrees(theta), slant_range_km


def off_disk_central_angle_deg():
    """Central angle of the disk edge: beyond it the satellite is below the horizon."""
    return degrees(acos(EARTH_RADIUS_KM / GEOSTATIONARY_RADIUS_KM))


def geostationary_viewing(latitude, longitude):
    latitude, longitude = checked_point(latitude, longitude)
    limb = off_disk_central_angle_deg()
    satellites = []
    for name, subsatellite_longitude, role in GEOSTATIONARY_SATELLITES:
        vza, theta, slant_range = viewing_geometry(latitude, longitude, subsatellite_longitude)
        if theta > limb:
            status = "off_disk"
        elif vza > HIGH_VIEWING_ANGLE_DEG:
            status = "high_viewing_angle"
        else:
            status = "nominal"
        satellites.append(
            {
                "satellite": name,
                "role": role,
                "subsatellite_longitude_deg": subsatellite_longitude,
                "central_angle_deg": round(theta, 3),
                "viewing_zenith_angle_deg": round(vza, 3),
                "elevation_deg": round(90.0 - vza, 3),
                "slant_range_km": round(slant_range, 1),
                "status": status,
                "visible": vza <= 90.0,
            }
        )
    satellites.sort(key=lambda entry: entry["viewing_zenith_angle_deg"])
    return {
        "point": {"latitude": latitude, "longitude": longitude},
        "geometry": {
            "earth_radius_km": EARTH_RADIUS_KM,
            "geostationary_radius_km": GEOSTATIONARY_RADIUS_KM,
            "high_viewing_angle_threshold_deg": HIGH_VIEWING_ANGLE_DEG,
            "off_disk_central_angle_deg": round(limb, 3),
        },
        "satellites": satellites,
        "best_satellite": satellites[0]["satellite"],
        "ranking": [entry["satellite"] for entry in satellites],
    }
