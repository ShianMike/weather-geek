# Satellite product discovery and VZA routing Python recipes

Standalone (`stdlib`) helper recipes for selecting date-aware geostationary (GEO) platforms, computing spherical viewing zenith angles (VZA), escalating high-VZA or off-disk requests to polar swaths, gating solar bands by solar zenith angle (SZA), splitting antimeridian bounding boxes, and decoding KMA GK2A 13-bit DN + quality flags. All snippets ran locally on Python 3.14 (December 10, 2026) and reproduce the verified 8-city global routing benchmark in [global GEO selector](global-mission-routing.md) and GK2A check in [mission catalogs](mission-catalogs.md).

## Spherical GEO viewing zenith angle (VZA) and 8-city benchmark check

Using equatorial Earth radius $R_e = 6378.137\text{ km}$ and geostationary radius $r_s = 42164.169\text{ km}$ ($R_e / r_s \approx 0.15127$), a point at $(\phi, \lambda)$ lies inside the visible disk of an equator-orbiting GEO satellite at sub-satellite longitude $\lambda_0$ iff $\cos\psi = \cos\phi\cos(\lambda - \lambda_0) > R_e / r_s$:

$$\mathrm{VZA} = \operatorname{atan2}\!\left(\sin\psi,\ \cos\psi - \frac{R_e}{r_s}\right)$$

Note the exact sub-satellite orbital slot matters at the `0.2°–2°` level: `GOES-18` at `137.0°W` matches Honolulu (`34.38°`), Midway (`54.95°`), and Santiago (`78.97°`), whereas nominal `137.2°W` gives `34.22°`, `54.78°`, and `79.13°`; similarly `INSAT-3D` (`82.0°E`) matches Mumbai (`24.70°`) and Nairobi (`52.04°`), whereas `INSAT-3DR/3DS` (`74.0°E`) gives `22.42°` and `43.14°`.

```python
import math

RE_KM = 6378.137
RS_KM = 42164.169


def geo_vza_deg(lat_deg, lon_deg, sat_lon_deg):
    """Return spherical viewing zenith angle (deg), or None if outside visible disk."""
    phi = math.radians(lat_deg)
    dlon = math.radians(((lon_deg - sat_lon_deg + 180.0) % 360.0) - 180.0)
    cos_psi = math.cos(phi) * math.cos(dlon)
    if cos_psi <= (RE_KM / RS_KM):
        return None
    sin_psi = math.sqrt(max(0.0, 1.0 - cos_psi * cos_psi))
    return math.degrees(math.atan2(sin_psi, cos_psi - RE_KM / RS_KM))


# Verify all 18 VZA pairs from the Dec 9, 2026 global-mission-routing.md benchmark
sats = {
    "GOES-19": -75.2,
    "GOES-18": -137.0,
    "Meteosat-0": 0.0,
    "Meteosat-IODC": 45.5,
    "INSAT-3D": 82.0,
    "INSAT-3DS": 74.0,
    "FY-4B": 105.0,
    "GK2A": 128.2,
    "Himawari-9": 140.7,
}
benchmark = [
    ("Honolulu", 21.31, -157.86, [("GOES-18", 34.38), ("Himawari-9", 71.81), ("GK2A", 83.71)]),
    ("Midway", 28.21, -177.38, [("GOES-18", 54.95), ("Himawari-9", 56.25)]),
    ("Manila", 14.60, 120.98, [("GK2A", 19.09), ("FY-4B", 25.21), ("Himawari-9", 28.50)]),
    ("Mumbai", 19.08, 72.88, [("INSAT-3D", 24.70), ("Meteosat-IODC", 38.33), ("FY-4B", 42.72)]),
    ("Nairobi", -1.29, 36.82, [("Meteosat-IODC", 10.33), ("Meteosat-0", 42.73), ("INSAT-3D", 52.04)]),
    ("London", 51.51, -0.13, [("Meteosat-0", 58.96), ("Meteosat-IODC", 72.50)]),
    ("Santiago", -33.45, -70.67, [("GOES-19", 39.21), ("GOES-18", 78.97)]),
    ("Reykjavik", 64.15, -21.94, [("Meteosat-0", 74.53), ("GOES-19", 83.53)]),
]
for city, lat, lon, checks in benchmark:
    for sat, expected in checks:
        got = round(geo_vza_deg(lat, lon, sats[sat]), 2)
        assert got == expected, f"{city}/{sat}: got {got}, expected {expected}"

assert geo_vza_deg(51.51, -0.13, sats["Himawari-9"]) is None  # London outside Himawari-9 disk
assert round(geo_vza_deg(19.08, 72.88, sats["INSAT-3DS"]), 2) == 22.42
```

Verified outputs (local Python 3.14 run, December 10, 2026; `Documented (arithmetic cross-checked)`): all 18 preserved VZA benchmark pairs match to `0.00°`, London confirms `None` (`outside-disk`) on Himawari-9, and `INSAT-3DS` (`74.0°E`) at Mumbai computes `22.42°`.

## Date-aware multi-constellation spacecraft selector and polar escalation

Querying post-2025 spacecraft names (`GOES-19`, `Himawari-9`, `Meteosat-12`) for historical 2019–2024 dates fails archive lookups. Resolve operational handoffs by UTC date, rank visible GEO footprints by VZA, and automatically set `escalate_to_polar = True` when the best GEO VZA exceeds `70°` or the target lies outside every GEO horizon:

```python
import math
from datetime import datetime, timezone

RE_KM, RS_KM = 6378.137, 42164.169


def geo_vza_deg(lat_deg, lon_deg, sat_lon_deg):
    phi = math.radians(lat_deg)
    dlon = math.radians(((lon_deg - sat_lon_deg + 180.0) % 360.0) - 180.0)
    cos_psi = math.cos(phi) * math.cos(dlon)
    if cos_psi <= (RE_KM / RS_KM):
        return None
    return math.degrees(math.atan2(math.sqrt(max(0.0, 1.0 - cos_psi * cos_psi)), cos_psi - RE_KM / RS_KM))


def active_geo_constellation(utc_dt):
    """Return active (slot, spacecraft, sat_lon_deg, primary_archive) for a UTC datetime."""
    d = utc_dt.date()
    return [
        ("GOES-East", "GOES-19" if d >= datetime(2025, 4, 7).date() else "GOES-16", -75.2,
         "s3://noaa-goes19" if d >= datetime(2025, 4, 7).date() else "s3://noaa-goes16"),
        ("GOES-West", "GOES-18" if d >= datetime(2023, 1, 4).date() else "GOES-17", -137.0,
         "s3://noaa-goes18" if d >= datetime(2023, 1, 4).date() else "s3://noaa-goes17"),
        ("Meteosat-0", "Meteosat-12 (MTG-I1 FCI)" if d >= datetime(2024, 12, 4).date() else "Meteosat-11 (MSG SEVIRI)",
         0.0, "EO:EUM:DAT:0662" if d >= datetime(2024, 12, 4).date() else "EO:EUM:DAT:MSG:HRSEVIRI"),
        ("Meteosat-IODC", "Meteosat-9 (MSG-2 IODC)" if d >= datetime(2022, 10, 12).date() else "Meteosat-8 (IODC)",
         45.5 if d >= datetime(2022, 10, 12).date() else 41.5, "EO:EUM:DAT:MSG:HRSEVIRI-IODC"),
        ("INSAT", "INSAT-3DS" if d >= datetime(2024, 2, 17).date() else "INSAT-3D",
         74.0 if d >= datetime(2024, 2, 17).date() else 82.0, "ISRO MOSDAC"),
        ("Fengyun-4", "FY-4B" if d >= datetime(2024, 3, 5).date() else "FY-4A",
         105.0 if d >= datetime(2024, 3, 5).date() else 104.7, "CMA NSMC"),
        ("KMA-GEO", "GK2A" if d >= datetime(2019, 7, 25).date() else "COMS/MI", 128.2, "s3://noaa-gk2a-pds"),
        ("Himawari", "Himawari-9" if d >= datetime(2022, 12, 13).date() else "Himawari-8",
         140.7, "s3://noaa-himawari"),
    ]


def select_satellite_routes(lat_deg, lon_deg, utc_dt, max_vza_deg=70.0):
    candidates = []
    for slot, sc, sat_lon, route in active_geo_constellation(utc_dt):
        vza = geo_vza_deg(lat_deg, lon_deg, sat_lon)
        if vza is not None:
            candidates.append({
                "slot": slot,
                "spacecraft": sc,
                "sat_lon": sat_lon,
                "vza_deg": round(vza, 2),
                "route": route,
            })
    candidates.sort(key=lambda r: r["vza_deg"])
    escalate = (not candidates) or (candidates[0]["vza_deg"] > max_vza_deg)
    polar_fallback = ["NOAA-21/20 VIIRS (s3://noaa-nesdis-n21-pds)", "EUMETSAT Metop-B/C"] if escalate else []
    return {"candidates": candidates, "escalate_to_polar": escalate, "polar_routes": polar_fallback}


r_reyk = select_satellite_routes(64.15, -21.94, datetime(2026, 12, 9, 12, 0, tzinfo=timezone.utc))
r_arctic = select_satellite_routes(82.5, 0.0, datetime(2026, 12, 9, 12, 0, tzinfo=timezone.utc))
r_manila_hist = select_satellite_routes(14.60, 120.98, datetime(2021, 6, 15, 10, 0, tzinfo=timezone.utc))

assert r_reyk["escalate_to_polar"] and r_reyk["candidates"][0]["vza_deg"] == 74.53
assert r_arctic["candidates"] == [] and r_arctic["escalate_to_polar"]
assert any(c["spacecraft"] == "Himawari-8" and c["vza_deg"] == 28.50 for c in r_manila_hist["candidates"])
```

Verified outputs (local run, December 10, 2026): Reykjavik (`74.53°` best GEO VZA) and `82.5°N` (`outside-disk`) both trigger `escalate_to_polar = True` toward VIIRS/Metop, while a June 15, 2021 Manila query selects `Himawari-8` (`28.50°`) alongside `GK2A` (`19.09°`).

## Daylight SZA gate, antimeridian bbox split, and GK2A 13-bit DN/QF check

Before requesting visible reflectance bands (`0.47–0.86 µm`), verify solar illumination (`SZA < 85°`). When querying Pacific sectors straddling `±180°`, split bounding boxes (`west > east`) cleanly. For KMA GK2A AMI Level 1B `uint16` arrays, mask the top quality/space bits `(raw >> 14) & 0x03` (`32768 = 0x8000` is the out-of-scan corner in the Dec 9 GK2A `ir096` decode) separately from the 13-bit radiance DN (`raw & 0x1FFF`, e.g., nadir count `6156`):

```python
import math
from datetime import datetime, timezone


def approx_solar_zenith_deg(lat_deg, lon_deg, utc_dt):
    """Approximate solar zenith angle (deg) for daylight vs thermal-IR band routing."""
    doy = utc_dt.timetuple().tm_yday
    hour_utc = utc_dt.hour + utc_dt.minute / 60.0 + utc_dt.second / 3600.0
    gamma = 2.0 * math.pi * (doy - 1 + (hour_utc - 12.0) / 24.0) / 365.0
    decl = (
        0.006918 - 0.399912 * math.cos(gamma) + 0.070257 * math.sin(gamma)
        - 0.006758 * math.cos(2 * gamma) + 0.000907 * math.sin(2 * gamma)
    )
    eqtime = 229.18 * (
        0.000075 + 0.001868 * math.cos(gamma) - 0.032077 * math.sin(gamma)
        - 0.014615 * math.cos(2 * gamma) - 0.040849 * math.sin(2 * gamma)
    )
    tst_min = (hour_utc * 60.0 + eqtime + 4.0 * lon_deg) % 1440.0
    ha = math.radians(tst_min / 4.0 - 180.0)
    phi = math.radians(lat_deg)
    cos_sza = max(-1.0, min(1.0, math.sin(phi) * math.sin(decl) + math.cos(phi) * math.cos(decl) * math.cos(ha)))
    return math.degrees(math.acos(cos_sza))


def split_antimeridian_bbox(west, south, east, north):
    if west <= east:
        return [(west, south, east, north)]
    return [(west, south, 180.0, north), (-180.0, south, east, north)]


def decode_gk2a_uint16(raw_u16):
    """Split GK2A AMI 16-bit word into 13-bit radiance DN and 2-bit quality/space flag."""
    return {"dn_13bit": raw_u16 & 0x1FFF, "qf_2bit": (raw_u16 >> 14) & 0x03}


sza_noon = approx_solar_zenith_deg(14.60, 120.98, datetime(2026, 12, 9, 4, 0, tzinfo=timezone.utc))
sza_night = approx_solar_zenith_deg(14.60, 120.98, datetime(2026, 12, 9, 10, 0, tzinfo=timezone.utc))  # 18:00 PHT
assert sza_noon < 40.0 and sza_night > 85.0  # 18:00 local time in December requires thermal IR!
assert split_antimeridian_bbox(170.0, 20.0, -170.0, 35.0) == [(170.0, 20.0, 180.0, 35.0), (-180.0, 20.0, -170.0, 35.0)]
assert decode_gk2a_uint16(32768) == {"dn_13bit": 0, "qf_2bit": 2}
assert decode_gk2a_uint16(6156) == {"dn_13bit": 6156, "qf_2bit": 0}
```

Verified outputs (local run, December 10, 2026): Manila at `18:00` local (`10:00Z` Dec 9) exceeds `SZA > 85°` (requiring thermal IR rather than solar VIS), Midway bbox `[170°E..-170°W]` splits cleanly at `±180°`, and GK2A `32768` isolates `qf_2bit = 2` (out-of-scan corner) vs `6156` (`dn_13bit = 6156, qf_2bit = 0`).

## Verification status of this file

| Item | Label | Check |
| --- | --- | --- |
| `geo_vza_deg` across all 18 benchmark entries | Documented (arithmetic cross-checked) | local Python 3.14 matches [global-mission-routing.md](global-mission-routing.md), December 10, 2026 |
| `select_satellite_routes` date handoffs & polar escalation | Documented (arithmetic cross-checked) | local Python 3.14, December 10, 2026 |
| `approx_solar_zenith_deg`, bbox split, & GK2A bitmask | Documented (arithmetic cross-checked) | local Python 3.14 matches Dec 9 GK2A decode in [mission-catalogs.md](mission-catalogs.md), December 10, 2026 |
