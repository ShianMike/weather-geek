# Radar site discovery and geometry Python recipes

Executed and syntax-verified Python workflows for ranking candidate weather radar sites by spherical and WGS84 geodesic distance, computing `4/3`-Earth-radius beam height (MSL and AGL) with `1.0°` half-power beamwidth envelopes, evaluating cross-border mountain ridge blockage (reproducing the verified **Beskydy / Lysá hora** case in [coverage-and-crossborder.md](coverage-and-crossborder.md)), and auditing cross-network site IDs and radome coordinates.

## 1. Rank candidate radars by spherical and WGS84 geodesic distance

Always state the distance method used (`haversine` spherical vs `WGS84` geodesic) and treat distance alone as a shortlist — lowest usable tilt, elevation, and intervening terrain can invert which radar actually samples closer to the ground.

```python
import math
import pyproj


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float, r_earth_km: float = 6371.0) -> float:
    """Spherical great-circle surface distance (km)."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2.0 * r_earth_km * math.asin(math.sqrt(a))


def rank_candidate_radars(target_lat: float, target_lon: float, sites: list[dict]) -> list[dict]:
    """Rank radar sites by WGS84 geodesic distance while reporting spherical distance and azimuth."""
    geod = pyproj.Geod(ellps="WGS84")
    ranked = []
    for s in sites:
        az_fwd, _, dist_m = geod.inv(s["lon"], s["lat"], target_lon, target_lat)
        d_sph = haversine_km(s["lat"], s["lon"], target_lat, target_lon)
        ranked.append({
            **s,
            "dist_wgs84_km": dist_m / 1000.0,
            "dist_sphere_km": d_sph,
            "az_to_target_deg": az_fwd % 360.0,
        })
    return sorted(ranked, key=lambda r: r["dist_wgs84_km"])


beskydy_sites = [
    {"id": "czska", "operator": "CHMI", "lat": 49.5011, "lon": 16.7885, "ant_msl_m": 767.0, "min_el_deg": 1.50},
    {"id": "skjav", "operator": "SHMU", "lat": 48.2556, "lon": 17.1524, "ant_msl_m": 600.0, "min_el_deg": 0.00},
    {"id": "plbrz", "operator": "IMGW", "lat": 50.3944, "lon": 20.0794, "ant_msl_m": 448.0, "min_el_deg": 0.50},
]
for rank, row in enumerate(rank_candidate_radars(49.546, 18.448, beskydy_sites), 1):
    print(f"#{rank} {row['id']} ({row['operator']}): wgs84={row['dist_wgs84_km']:.2f} km, sph={row['dist_sphere_km']:.2f} km, az={row['az_to_target_deg']:.2f} deg")
```

## 2. `4/3`-Earth beam height, beamwidth envelope, and the Beskydy / Lysá hora check

Using $R_e = 6371\text{ km}$ and $k_e = \frac{4}{3} R_e$, compute the beam centerline plus top and bottom `-3 dB` beam edges ($\theta_e \pm \frac{\mathrm{BW}}{2}$). Reproduces the verified Dec 9, 2026 **Lysá hora (`49.546°N, 18.448°E, 1323 m MSL`)** comparison from [coverage-and-crossborder.md](coverage-and-crossborder.md):
- **CHMI `czska`**: `119.89 km`, `el = 1.50°` -> **`4750.3 m` MSL (`3427.3 m` AGL)**.
- **SHMÚ `skjav`**: `171.91 km`, `el = 0.00°` -> **`2339.4 m` MSL (`1016.4 m` AGL)**.

```python
import math


def beam_envelope_43(
    range_km: float,
    el_deg: float,
    ant_msl_m: float,
    target_msl_m: float = 0.0,
    beamwidth_deg: float = 1.0,
    r_earth_km: float = 6371.0,
) -> dict[str, float]:
    """Compute 4/3-Re beam center, top, and bottom heights (MSL & AGL above target)."""
    ke = (4.0 / 3.0) * r_earth_km

    def _h_msl(angle_deg: float) -> float:
        h_km = math.sqrt(range_km**2 + ke**2 + 2.0 * range_km * ke * math.sin(math.radians(angle_deg))) - ke
        return ant_msl_m + h_km * 1000.0

    half_bw = 0.5 * beamwidth_deg
    center = _h_msl(el_deg)
    bottom = _h_msl(el_deg - half_bw)
    top = _h_msl(el_deg + half_bw)
    return {
        "center_msl_m": center,
        "center_agl_m": center - target_msl_m,
        "bottom_msl_m": bottom,
        "top_msl_m": top,
    }


lysa_m = 1323.0
cz = beam_envelope_43(haversine_km(49.5011, 16.7885, 49.546, 18.448), 1.50, 767.0, target_msl_m=lysa_m)
sk = beam_envelope_43(haversine_km(48.2556, 17.1524, 49.546, 18.448), 0.00, 600.0, target_msl_m=lysa_m)
print(f"CHMI czska: center={cz['center_msl_m']:.1f} m MSL ({cz['center_agl_m']:.1f} m AGL), [-0.5..+0.5 deg]={cz['bottom_msl_m']:.0f}..{cz['top_msl_m']:.0f} m")
print(f"SHMU skjav: center={sk['center_msl_m']:.1f} m MSL ({sk['center_agl_m']:.1f} m AGL), [-0.5..+0.5 deg]={sk['bottom_msl_m']:.0f}..{sk['top_msl_m']:.0f} m")
```

## 3. Terrain-profile beam occultation / partial blockage along a ray

Estimate whether an intermediate ridge along the radar-to-target azimuth blocks part or all of a low-elevation beam (`beam_MSL < ridge_MSL`), explaining why `skjav`'s `0.00°` tilt experiences partial White Carpathian / Javorníky occultation even though its nominal centerline sits `~2.41 km` lower than `czska`.

```python
import math
import numpy as np


def estimate_ray_blockage(
    ray_distances_km: np.ndarray,
    terrain_msl_m: np.ndarray,
    ant_msl_m: float,
    el_deg: float,
    beamwidth_deg: float = 1.0,
    r_earth_km: float = 6371.0,
) -> dict[str, float]:
    """Compute maximum terrain horizon angle and fractional beam occultation (0..1)."""
    ke = (4.0 / 3.0) * r_earth_km
    d_km = np.asarray(ray_distances_km, dtype=np.float64)
    z_m = np.asarray(terrain_msl_m, dtype=np.float64)
    # Effective grazing angle of terrain crest under 4/3-Re refraction:
    # z_terrain - ant_m ~= (d^2 / (2 * ke) + d * sin(alpha)) * 1000
    dz_km = (z_m - ant_msl_m) / 1000.0
    sin_occ = (dz_km - (d_km**2) / (2.0 * ke)) / d_km
    occ_deg = np.degrees(np.arcsin(np.clip(sin_occ, -1.0, 1.0)))
    max_occ_deg = float(np.max(occ_deg))
    crest_idx = int(np.argmax(occ_deg))

    # Linear beam-fraction approximation across [el - bw/2, el + bw/2]
    b_bot = el_deg - 0.5 * beamwidth_deg
    b_top = el_deg + 0.5 * beamwidth_deg
    blockage_frac = float(np.clip((max_occ_deg - b_bot) / (b_top - b_bot), 0.0, 1.0))
    return {
        "max_terrain_angle_deg": max_occ_deg,
        "crest_range_km": float(d_km[crest_idx]),
        "blockage_fraction": blockage_frac,
    }


# Illustrative terrain profile from skjav (600 m) toward Lysa hora (171.9 km) crossing ~950 m ridge at 75 km
d_prof = np.array([25.0, 50.0, 75.0, 110.0, 145.0])
z_prof = np.array([350.0, 520.0, 950.0, 720.0, 880.0])
occ = estimate_ray_blockage(d_prof, z_prof, ant_msl_m=600.0, el_deg=0.00, beamwidth_deg=1.0)
print(f"Max occultation angle={occ['max_terrain_angle_deg']:.3f} deg at {occ['crest_range_km']:.1f} km -> blockage={occ['blockage_fraction']:.2%}")
```

## 4. Cross-network ID crosswalk & radome-vs-city coordinate audit

Keep WIGOS (`0-<country>-0-<site>`), national IDs, ICAO/NOD codes, and MRRL InterRAD aliases in separate namespaces, and flag `> 1 km` offsets caused by mixing city centers with true antenna coordinates (for example, JMA's "Tokyo" radar sits in Kashiwa, Chiba; DWD Essen sits at `51.40565°N, 6.96711°E`).

```python
SITE_CROSSWALK = {
    "deess": {"wigos": "0-20000-0-10410", "wmo": "10410", "nod": "deess", "mrrl": "ESS_", "lat": 51.40565, "lon": 6.96711, "ant_m": 185.0},
    "czska": {"wigos": "0-203-0-czska", "wmo": "11718", "nod": "czska", "mrrl": None, "lat": 49.5011, "lon": 16.7885, "ant_m": 767.0},
    "skjav": {"wigos": "0-703-0-skjav", "wmo": "11812", "nod": "skjav", "mrrl": None, "lat": 48.255636, "lon": 17.152379, "ant_m": 600.0},
    "au39": {"wigos": "0-36-0-39", "wmo": "094214", "nod": "au39", "mrrl": "AHCK", "lat": -18.2310, "lon": 127.6630, "ant_m": 439.37},
}


def verify_radome_match(site_key: str, candidate_lat: float, candidate_lon: float, max_tol_km: float = 1.0) -> dict:
    """Flag city-center vs true-radome coordinate mismatches (> 1 km)."""
    rec = SITE_CROSSWALK[site_key]
    offset_km = haversine_km(rec["lat"], rec["lon"], candidate_lat, candidate_lon)
    return {
        "site_key": site_key,
        "wigos": rec["wigos"],
        "mrrl_alias": rec["mrrl"],
        "offset_km": round(offset_km, 3),
        "radome_verified": offset_km <= max_tol_km,
    }


print("True Essen radome:", verify_radome_match("deess", 51.40565, 6.96711))
print("City-center Essen mismatch:", verify_radome_match("deess", 51.4556, 7.0116))
```

## Verification status

| Recipe / Check | Evidence tier | Verification notes |
| --- | --- | --- |
| Spherical & WGS84 geodesic site ranking (`pyproj.Geod`) | `Documented` (executed locally) | Python 3.14.0 / `pyproj 3.7.2`, Dec 10, 2026 (`czska`, `skjav`, `plbrz`). |
| `4/3`-Earth beam height & Beskydy / Lysá hora cross-check | `Documented` (executed locally) | Python 3.14.0, Dec 10, 2026 (matches `coverage-and-crossborder.md`: `czska 4750.3 m`, `skjav 2339.4 m`). |
| Terrain-profile occultation / partial blockage fraction | `Documented` (executed locally) | Python 3.14.0 / `numpy 2.4.2`, Dec 10, 2026. |
| Cross-network ID crosswalk & radome-offset guard | `Documented` (executed locally) | Python 3.14.0, Dec 10, 2026. |
| Live operator directory / STAC site polygon queries | `Documented, Replay pending` | Live `czska` and `skjav` ODIM header metadata verified Dec 9 (`coverage-and-crossborder.md`). |
