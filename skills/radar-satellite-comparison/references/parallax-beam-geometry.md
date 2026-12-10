# Standalone parallax and radar beam geometry formulas

Dependency-free (`math` only) NumPy-free formulas for the two viewing-geometry corrections this skill applies: geostationary parallax displacement of elevated cloud tops, and 4/3-Earth-radius radar beam height with ground-range projection. All numbers in the worked examples are `Documented` and arithmetic cross-checked (local Python 3.14 / numpy 2.4.2 run, December 10, 2026); they complement, and never replace, the evidence in the [2024-05-07 Oklahoma storm replay](storm-replay-case.md). Inputs are stated explicitly so each example can be re-derived by hand or on a hosted runtime.

## Geostationary satellite parallax displacement

Given a pixel at `(lat, lon)`, the sub-satellite longitude `lon_sat` (geostationary platforms sit over the equator, sub-satellite latitude 0), the geostationary orbit radius `r_sat = 42,164 km` from Earth's center, and a cloud-top height `H`, the line of sight from the satellite through the cloud top intersects the surface at an *apparent* position displaced away from the sub-satellite point. The function returns the apparent shift `dlat, dlon` in degrees.

### Sphere Earth (closed form)

Triangle between Earth center `C`, satellite `S` (distance `r_sat` from `C`), and cloud top `P` (distance `R + H` from `C`), with central angle `gamma` between the sub-satellite direction and the cloud's ground point:

- `cos(gamma) = cos(lat) * cos(lon - lon_sat)` (sub-satellite latitude is 0)
- Satellite-to-cloud distance `SP` from the law of cosines: `SP^2 = CP^2 + r_sat^2 - 2 * CP * r_sat * cos(gamma)`
- Viewing zenith angle at the cloud: `VZA = 180 deg - angle(P)` where `cos(angle(P)) = (CP^2 + SP^2 - r_sat^2) / (2 * CP * SP)`
- The apparent position `A` is the ray `S -> P -> A` intersection with the sphere `|A| = R`: solve `t^2 + 2 (S . u) t + (|S|^2 - R^2) = 0` for `u = (P - S) / |P - S|`, take the near root, and read `gamma_app = atan2(A_y, A_x)`
- Ground displacement: `d(gamma) = gamma_app - gamma`, i.e. `R * d(gamma in radians)` km, directed radially away from the sub-satellite point

```python
import math

def parallax_sphere(lat, lon, lon_sat, r_sat=42164.0, H=12.0, R=6371.0):
    """Apparent ground displacement (km, deg) of a cloud top of height H
    seen by a geostationary satellite at lon_sat (sphere Earth)."""
    lat_r, lon_r, lon_s = map(math.radians, (lat, lon, lon_sat))
    gamma = math.acos(
        math.sin(lat_r) * math.sin(0.0)
        + math.cos(lat_r) * math.cos(0.0) * math.cos(lon_r - lon_s)
    )
    CP = R + H
    SP = math.sqrt(CP**2 + r_sat**2 - 2 * CP * r_sat * math.cos(gamma))
    cosP = (CP**2 + SP**2 - r_sat**2) / (2 * CP * SP)
    vza = 180 - math.degrees(math.acos(cosP))
    Px, Py = CP * math.cos(gamma), CP * math.sin(gamma)
    ux, uy = (Px - r_sat) / SP, Py / SP
    Sdotu = r_sat * ux
    disc = Sdotu**2 - (r_sat**2 - R**2)
    t = -Sdotu - math.sqrt(disc)
    Ax, Ay = r_sat + t * ux, t * uy
    gamma_app = math.atan2(Ay, Ax)
    d_gamma = gamma_app - gamma
    return {
        "gamma_deg": math.degrees(gamma),
        "vza_deg": vza,
        "t_km": t,
        "gamma_app_deg": math.degrees(gamma_app),
        "disp_deg": math.degrees(d_gamma),
        "disp_km": abs(d_gamma) * R,
        "disp_km_flat": H * math.tan(vza * math.pi / 180),
    }
```

### WGS84 ellipsoid (ray-quadric intersection + Bowring inverse)

For GOES fixed-grid work, use the WGS84 ellipsoid (`a = 6378.137 km`, `b = 6356.7523142 km`): convert geodetic coordinates to ECEF, intersect the satellite-to-cloud-top ray with the ellipsoid quadric, and convert the intersection back to geodetic coordinates with Bowring's method. The result is the apparent `dlat, dlon` shift.

```python
import math

W_A, W_B = 6378.137, 6356.7523142  # km
E2 = (W_A**2 - W_B**2) / W_A**2
EP2 = (W_A**2 - W_B**2) / W_B**2

def geodetic_to_ecef(phi_deg, lam_deg, h_km):
    phi, lam = math.radians(phi_deg), math.radians(lam_deg)
    N = W_A / math.sqrt(1 - E2 * math.sin(phi) ** 2)
    return (
        (N + h_km) * math.cos(phi) * math.cos(lam),
        (N + h_km) * math.cos(phi) * math.sin(lam),
        (N * (1 - E2) + h_km) * math.sin(phi),
    )

def ecef_to_geodetic(x, y, z):
    p = math.hypot(x, y)
    th = math.atan2(z * W_A, p * W_B)
    lon = math.atan2(y, x)
    lat = math.atan2(z + EP2 * W_B * math.sin(th) ** 3, p - E2 * W_A * math.cos(th) ** 3)
    N = W_A / math.sqrt(1 - E2 * math.sin(lat) ** 2)
    h = p / math.cos(lat) - N
    return math.degrees(lat), math.degrees(lon), h

def parallax_wgs84(lat, lon, lon_sat, r_sat_km=42164.0, H_km=12.0):
    """Exact WGS84 ray-quadric intersection of the satellite line of sight."""
    p = geodetic_to_ecef(lat, lon, H_km)
    s = geodetic_to_ecef(0.0, lon_sat, r_sat_km - W_A)  # sat altitude above ellipsoid
    dx, dy, dz = p[0] - s[0], p[1] - s[1], p[2] - s[2]
    sp = math.sqrt(dx * dx + dy * dy + dz * dz)
    ux, uy, uz = dx / sp, dy / sp, dz / sp
    a2 = (ux**2 + uy**2) / W_A**2 + uz**2 / W_B**2
    a1 = (s[0] * ux + s[1] * uy) / W_A**2 + s[2] * uz / W_B**2
    a0 = (s[0] ** 2 + s[1] ** 2) / W_A**2 + s[2] ** 2 / W_B**2 - 1.0
    disc = a1 * a1 - a2 * a0
    t = (-a1 - math.sqrt(disc)) / a2
    ax, ay, az = s[0] + t * ux, s[1] + t * uy, s[2] + t * uz
    lat_a, lon_a, h_a = ecef_to_geodetic(ax, ay, az)
    true_ecef = geodetic_to_ecef(lat, lon, 0.0)
    dlat = lat_a - lat
    dlon = lon_a - lon
    if dlon > 180:
        dlon -= 360
    if dlon < -180:
        dlon += 360
    mid = 0.5 * (lat + lat_a)
    disp = math.sqrt((dlat * 111.195) ** 2 + (dlon * 111.195 * math.cos(math.radians(mid))) ** 2)
    chord = math.sqrt(
        (ax - true_ecef[0]) ** 2 + (ay - true_ecef[1]) ** 2 + (az - true_ecef[2]) ** 2
    )
    return {
        "lat_app_deg": lat_a,
        "lon_app_deg": lon_a,
        "h_app_km": h_a,
        "dlat_deg": dlat,
        "dlon_deg": dlon,
        "disp_km": disp,
        "disp_chord_km": chord,
        "t_km": t,
        "SP_km": sp,
    }
```

### Worked example (Documented, arithmetic cross-checked locally, December 10, 2026)

Inputs: pixel `(35.6 N, 97.1 W)`, `lon_sat = -75.2`, `r_sat = 42,164 km`, `H = 12 km`, sphere `R = 6371 km` / WGS84 ellipsoid.

| Quantity | Sphere | WGS84 |
| --- | --- | --- |
| Central angle `gamma` to pixel | `41.0249 deg` | (same input) |
| Viewing zenith angle at cloud top | `47.4255 deg` | (geometry equivalent; see replay note) |
| Apparent position | `gamma_app = 41.1425 deg` | `(35.6969 N, 97.1821 W)` |
| Apparent shift | `d(gamma) = 0.1176 deg` | `dlat = +0.0969 deg`, `dlon = -0.0821 deg` |
| Ground displacement | `13.08 km` (flat approx `H * tan(VZA) = 13.06 km`) | `13.08 km` (ECEF chord `13.07 km`) |

Direction check: the apparent position moves *away* from the sub-satellite point — north and west for a GOES-East pixel west of `-75.2` in the Northern Hemisphere, i.e. northwest here.

Cross-check against verified evidence: the replay in [storm-replay-case.md](storm-replay-case.md) documents `VZA = 47.52 deg` and a `13.11 km` northwest displacement for a `12 km` anvil top on the GOES-16 ABI fixed grid. This standalone geometry reproduces both to within `~0.1 deg` VZA and `~0.4 %` displacement; the residual is consistent with sphere-vs-ellipsoid differences and exact sub-satellite longitude rounding. When reproducing that replay, keep the fixed-grid projection and its satellite position; use these standalone functions for quick estimates and sanity checks. `Replay pending`: replaying this exact function against the fixed-grid value.

## 4/3 Earth-radius radar beam height and ground range

Standard Doviak & Zrnić (1993) formulation with effective Earth radius `Rp = (4/3) * R`. For slant range `r` and elevation angle `theta_e`:

- Beam height above the radar: `h = sqrt(r^2 + Rp^2 + 2 * r * Rp * sin(theta_e)) - Rp` (add the radar site altitude for MSL)
- Ground (great-circle) range: `s = Rp * arcsin( r * cos(theta_e) / (Rp + h) )` — for shallow elevations `s ~ r * cos(theta_e)`

```python
import math

def beam_height_43(r_km, elev_deg, R_earth_km=6371.0, radar_alt_m=0.0):
    Rp = (4.0 / 3.0) * R_earth_km
    h = math.sqrt(r_km**2 + Rp**2 + 2 * r_km * Rp * math.sin(math.radians(elev_deg))) - Rp
    s = Rp * math.asin(r_km * math.cos(math.radians(elev_deg)) / (Rp + h))
    return {"h_above_radar_m": 1000 * h, "h_msl_m": radar_alt_m + 1000 * h, "ground_range_km": s}

def beam_height_43_wgs(r_km, elev_deg, radar_alt_m=0.0):
    Rp = (4.0 / 3.0) * ((2 * 6378.137 + 6356.7523142) / 3)
    h = math.sqrt(r_km**2 + Rp**2 + 2 * r_km * Rp * math.sin(math.radians(elev_deg))) - Rp
    s = Rp * math.asin(r_km * math.cos(math.radians(elev_deg)) / (Rp + h))
    return {"h_above_radar_m": 1000 * h, "h_msl_m": radar_alt_m + 1000 * h, "ground_range_km": s, "Rp_km": Rp}
```

### Worked example (Documented, arithmetic cross-checked locally, December 10, 2026)

Inputs: `r = 33.79 km`, `theta_e = 0.48 deg`, sphere `R = 6371 km` and WGS84 mean radius variant, site altitude `384.3 m` MSL (illustrative; substitute the radar's actual antenna elevation).

| Quantity | Sphere (`Rp = 8494.67 km`) | WGS84-based (`Rp = 8494.68 km`) |
| --- | --- | --- |
| Beam height above radar | `350.3 m` | `350.3 m` |
| Beam height MSL (site 384.3 m) | `734.6 m` | `734.6 m` |
| Ground range | `33.79 km` | `33.79 km` |

Cross-check against verified evidence: the replay in [storm-replay-case.md](storm-replay-case.md) documents `736.3 m MSL` (`~352 m AGL`) for the KTLX `0.48 deg` sweep at `33.79 km` range. The standalone formula returns `350.3 m AGL` — consistent within the rounding of the documented slant range, elevation, and site-altitude inputs. Note both beam height and ground range depend on the *actual* antenna elevation and site altitude; see the radar-location metadata rules before asserting them for a specific site. `Replay pending`: replaying these exact functions against the Level II volume geometry.

## Verification status of this file

| Item | Label | Check |
| --- | --- | --- |
| Parallax sphere + WGS84 worked example | Documented (arithmetic cross-checked) | local Python 3.14 / numpy 2.4.2, December 10, 2026 |
| Parallax vs verified replay (47.52 deg, 13.11 km) | Documented | consistency stated; hosted re-replay pending |
| Beam height sphere + WGS84 worked example | Documented (arithmetic cross-checked) | local Python 3.14 / numpy 2.4.2, December 10, 2026 |
| Beam height vs verified replay (736.3 m MSL) | Documented | consistency stated; hosted re-replay pending |
