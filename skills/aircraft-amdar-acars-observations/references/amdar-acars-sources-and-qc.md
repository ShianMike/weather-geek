# Aircraft AMDAR, ACARS, and Mode-S Sources, Physics, and QC

Catalog of commercial aircraft meteorological streams (`AMDAR`, `MADIS ACARS`, `WVSS-II`, `Mode-S EHS`), NetCDF/BUFR schema mappings, sensor bias diagnostics, turbulence (`EDR`) thresholds, and executed Python verification recipes.

## Data Sources and Access Tiers

| Stream / Producer | Coverage & Content | Endpoint / Sequence & Auth | Verification Status (`2026-12-10`) | Key Notes |
| --- | --- | --- | --- | --- |
| **WMO `AMDAR` (WIS2 / GTS BUFR)** | Global aircraft profiles & cruise reports (`T`, wind, pressure alt, optional humidity/turbulence) | WMO WIS2 / GTS BUFR sequences `3-11-001`, `3-11-005`, `3-11-008`, `3-11-010` (BUFR category `4`; legacy `FM 42` ASCII retiring) | `Documented, Replay pending` | Tail numbers are encrypted/anonymized (`aircraftFlightNumber` / `aircraftRegistrationNumber`); unpack with `eccodes` per [WMO SYNOP, TEMP, and BUFR codes](../../wmo-synop-temp-and-bufr-codes/SKILL.md). |
| **NOAA NCEP/GSL `MADIS ACARS` (`acars`)** | North America & international partner airlines; en-route & terminal obs | `https://madis-data.ncep.noaa.gov/madisPublic1/data/point/acars/` (NetCDF; public `WVSS-II` + `>48 h` archive; `<48 h` proprietary airline feeds gated via [MADIS Data Application](https://madis.ncep.noaa.gov/data_application.shtml)) | `Documented, Replay pending` | Check `QCD` / `QCR` quality control descriptors and `dataProvider` before mixing commercial carriers. |
| **NOAA NCEP/GSL `MADIS ACARS Profiles` (`acarsProfiles`)** | Pre-grouped ascent/descent vertical profiles at airports | `https://madis-data.ncep.noaa.gov/madisPublic1/data/point/acarsProfiles/netcdf/` (NetCDF); public display `https://madis-data.ncep.noaa.gov/MadisAircraftPublic/` | `Documented, Replay pending` | Separate `ascent` vs `descent` soundings; verify vertical coordinate (`P` Pa vs pressure altitude `HT` m vs `GPSHT` m). |
| **EUMETNET `EMADDC` `Mode-S EHS`** | Dense European boundary-layer & en-route winds and temperatures derived from ATC radar polling | `https://www.emaddc.com/` (KNMI-coordinated; operational/research access via EUMETNET / member NMS registration) | `Documented, Replay pending` | Downlinked `BDS 4,0`/`5,0`/`6,0` registers; EMADDC applies per-airframe heading-offset and airspeed calibration tables before releasing winds/temperatures. |

### Key MADIS `ACARS` / `acarsProfiles` NetCDF Variables

- **Position & vertical coordinate**: `LAT`, `LON`, `P` (static pressure, `Pa`), `HT` (pressure altitude referenced to ISA `1013.25 hPa`, `m`), `GPSHT` (geometric GPS altitude, `m`), `timeObs`.
- **Thermodynamics & `WVSS-II` moisture**: `T` (`K`), `TD` (`K`), `RH` / `RH1` / `RH2` (`%`), `WVMR` (water vapor mixing ratio), `Q` (`kg kg⁻¹`), `AH` (`g m⁻³`), `REPWVQC` (reported water-vapor QC code), `RHUNCER` / `TDUNCER`.
- **Kinematics & turbulence/icing**: `U`, `V`, `DD`, `FF`, `MEDEDR` (median Eddy Dissipation Rate, `m^(2/3) s⁻¹`), `MAXEDR` (maximum EDR), `RMEDEDR`/`RMAXEDR`, `TURBIDX` (turbulence index), icing flags.

---

## Airport Profile Extraction and Sensor Bias Physics

### 1. Airport Ascent / Descent Slant Geometry

- Commercial airliners climb at `~1,500–3,000 ft min⁻¹` and descend at `~1,000–2,000 ft min⁻¹`, covering `40–100+ km` horizontally from takeoff/touchdown to `300 hPa`.
- Extract profiles inside a **radius cylinder** (`<= 50–100 km` from airport reference coordinates) and tight time window (`±30–60 min`), **separately by flight phase** (`ascent` vs `descent`) and ordered monotonically by `P` (not `HT` alone, which shifts with surface sea-level pressure).

### 2. Thermal Lag, Dynamic Heating, and Radiation / De-icing Bias

- **Total Air Temperature (`TAT`) conversion**: Probes measure stagnation temperature $T_{\text{tot}} = T_{\text{static}}\left(1 + r \frac{\gamma - 1}{2} M^2\right)$ where $\gamma = 1.4$ and recovery factor $r \approx 0.96\text{–}1.0$. Residual errors in $r$ or $M$ couple aircraft speed changes into $T_{\text{static}}$.
- **Thermal inertia ($\tau \sim 2\text{–}8\text{ s}$)**: Probe housing lag causes measured temperatures to trail ambient air during rapid vertical motion (`ascent` reads slightly warmer than ambient in a standard lapse rate; `descent` reads slightly colder).
- **De-icing heater & solar radiation bias**: Anti-ice probe heaters at low airspeed / ground idle and fuselage solar heating before takeoff induce a warm bias (`+0.2` to `+0.8 K`) in lowest-level ascent observations relative to descent or radiosondes. Always inspect the `ascent - descent` temperature difference per pressure layer (`~50 hPa`) before trusting surface-layer lapse rates.
- **Maneuver / roll contamination**: High roll angles (`|roll| > 5°`) or steep track-angle turns disrupt Pitot-static ports and airflow angle of attack; screen out maneuvering samples prior to binning.

### 3. `WVSS-II` Humidity QC

- **Instrument**: Water Vapor Sensing System II (`WVSS-II`) uses a `1.37 µm` tunable diode laser absorption spectrometer to measure `WVMR` directly, avoiding the slow wet/dry lag and chemical drift of legacy thin-film capacitive sensors.
- **QC rules**:
  1. Require `REPWVQC == 0` (nominal reported water-vapor QC).
  2. Reject supersaturated warm artifacts (`RH > 105%` when `T > 0 °C`) and flag values immediately above/inside liquid clouds (droplet/rain ingestion in the sampling inlet causes sudden `RH` spikes).
  3. Account for the upper-tropospheric dry sensitivity floor (`~50 ppmv` / cold `T < -50 °C`), where relative humidity uncertainty rises sharply.

### 4. Icing and Eddy Dissipation Rate (`EDR`) Turbulence

- **Airframe icing**: Supercooled liquid water accretion occurs primarily between **`-20 °C <= T <= 0 °C`** (rarely down to `-40 °C` in vigorous updrafts). Any automated or sensor-derived icing flag when `T > +2 °C` should be flagged as a warm-air false positive.
- **Eddy Dissipation Rate (`EDR` = $\varepsilon^{1/3}$, units $\text{m}^{2/3}\,\text{s}^{-1}$)**: Aircraft-independent metric of atmospheric turbulent eddy energy. Perceived turbulence severity scales with aircraft weight class (`light`, `medium`, `heavy`):

| Turbulence Severity | ICAO Annex 3 Baseline (Medium Aircraft) | Refined Operational GTG / WTMD (Medium Aircraft) |
| --- | --- | --- |
| **Null / Smooth** | `< 0.10` | `< 0.15` |
| **Light** | `0.10 to < 0.20` | `0.15 to < 0.22` |
| **Moderate** | `0.20 to < 0.45` | `0.22 to < 0.34` |
| **Severe** | `>= 0.45` | `0.34 to < 0.45` |
| **Extreme** | *(grouped in `>= 0.45`)* | `>= 0.45` |

Always state which threshold table is used when converting numeric `MEDEDR`/`MAXEDR` into categorical turbulence severity.

---

## `Mode-S EHS` Wind Triangle and Temperature Derivation

European ATC radars interrogate Mode-S Enhanced Surveillance (`BDS 4,0`, `BDS 5,0`, `BDS 6,0`) registers every `~4–12 s`:

1. **Heading alignment & calibration**:
   $$\psi_{\text{true}} = (\psi_{\text{mag}} + D_{\text{mag}} + \Delta\psi_{\text{aircraft}}) \bmod 360^\circ$$
   where $\psi_{\text{mag}}$ is downlinked magnetic heading, $D_{\text{mag}}$ is local magnetic declination (e.g., WMM/IGRF), and $\Delta\psi_{\text{aircraft}}$ is an empirical per-airframe heading offset (calibrated against NWP/runway tracks by EMADDC).
2. **Vector wind triangle** (navigation angle $\alpha$ clockwise from true North -> East component $\sin\alpha$, North component $\cos\alpha$):
   $$\vec{V}_{\text{air}} = (\text{TAS}\,\sin\psi_{\text{true}},\; \text{TAS}\,\cos\psi_{\text{true}}), \qquad \vec{V}_{\text{ground}} = (\text{GS}\,\sin\chi_{\text{true}},\; \text{GS}\,\cos\chi_{\text{true}})$$
   $$\vec{V}_{\text{wind}} = (u_w, v_w) = \vec{V}_{\text{ground}} - \vec{V}_{\text{air}}, \qquad \text{dir}_{\text{from}} = \operatorname{atan2}(-u_w, -v_w) \bmod 360^\circ$$
3. **Static ambient temperature** (from speed of sound $a = \text{TAS}/M = \sqrt{\gamma R_d T}$):
   $$T\,[\text{K}] = \frac{(\text{TAS}/M)^2}{\gamma R_d}, \qquad \gamma = 1.4,\; R_d = 287.05\;\text{J kg}^{-1}\text{K}^{-1}$$
   Guard against Mach/TAS quantization error (`Mach < 0.30` in approach/climb yields coarse `2–5 K` scatter due to `BDS` transponder bit resolution).

---

## Executed Python QC, Airport Binning, and `Mode-S EHS` Recipe

Executed and verified locally on `2026-12-10` under `Python 3.14.0` / `numpy 2.4.2`.

```python
import math
import numpy as np

GAMMA = 1.4
R_D = 287.05  # J / (kg K)


def haversine_km(lat1: float, lon1: float, lat2: np.ndarray, lon2: np.ndarray) -> np.ndarray:
    """Great-circle distance in kilometers from (lat1, lon1) to arrays (lat2, lon2)."""
    r = 6371.0
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dp = p2 - p1
    dl = np.radians(lon2 - lon1)
    a = np.sin(dp / 2.0) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2.0) ** 2
    return 2.0 * r * np.arcsin(np.sqrt(a))


def derive_modes_ehs(
    tas_ms: float,
    mach: float,
    hdg_mag_deg: float,
    mag_decl_deg: float,
    hdg_offset_deg: float,
    gs_ms: float,
    track_true_deg: float,
    roll_deg: float,
    max_roll_deg: float = 5.0,
) -> dict:
    """Derive Mode-S EHS wind vector and static temperature with roll QC."""
    if abs(roll_deg) > max_roll_deg:
        return {"qc_pass": False, "reason": "excessive_roll"}

    hdg_true = (hdg_mag_deg + mag_decl_deg + hdg_offset_deg) % 360.0
    hdg_rad = math.radians(hdg_true)
    trk_rad = math.radians(track_true_deg)

    u_wind = gs_ms * math.sin(trk_rad) - tas_ms * math.sin(hdg_rad)
    v_wind = gs_ms * math.cos(trk_rad) - tas_ms * math.cos(hdg_rad)
    wspd = math.hypot(u_wind, v_wind)
    wdir_from = math.degrees(math.atan2(-u_wind, -v_wind)) % 360.0

    temp_k = ((tas_ms / mach) ** 2) / (GAMMA * R_D) if mach >= 0.30 else None
    return {
        "qc_pass": True,
        "heading_true_deg": round(hdg_true, 2),
        "u_ms": round(u_wind, 2),
        "v_ms": round(v_wind, 2),
        "wind_speed_ms": round(wspd, 2),
        "wind_dir_deg": round(wdir_from, 1),
        "temp_c": None if temp_k is None else round(temp_k - 273.15, 2),
    }


def classify_edr_medium(edr: float) -> str:
    """Classify EDR (m^(2/3) s^-1) under operational GTG/WTMD medium-aircraft thresholds."""
    if edr < 0.15:
        return "Null"
    if edr < 0.22:
        return "Light"
    if edr < 0.34:
        return "Moderate"
    if edr < 0.45:
        return "Severe"
    return "Extreme"


def qc_and_bin_airport_profile(
    records: list[dict],
    airport_lat: float,
    airport_lon: float,
    radius_km: float = 60.0,
    bin_hpa: float = 50.0,
) -> dict:
    """Filter ACARS/WVSS-II reports around an airport cylinder and compute ascent/descent bins."""
    lats = np.array([r["lat"] for r in records], dtype=float)
    lons = np.array([r["lon"] for r in records], dtype=float)
    dist = haversine_km(airport_lat, airport_lon, lats, lons)

    kept = []
    rejected = {"distance": 0, "roll": 0, "wvss_qc": 0, "icing_warm_flag": 0}
    for r, d in zip(records, dist):
        if d > radius_km:
            rejected["distance"] += 1
            continue
        if abs(r.get("roll_deg", 0.0)) > 5.0:
            rejected["roll"] += 1
            continue

        temp_c = r["temp_c"]
        rh_pct = r.get("rh_pct")
        repwvqc = r.get("repwvqc", 0)
        wv_valid = (repwvqc == 0) and (rh_pct is not None) and not (temp_c > 0.0 and rh_pct > 105.0)
        if rh_pct is not None and not wv_valid:
            rejected["wvss_qc"] += 1

        icing_flag = r.get("icing", False)
        if icing_flag and temp_c > 2.0:
            rejected["icing_warm_flag"] += 1
            icing_flag = False

        kept.append({
            "phase": r["phase"],
            "p_hpa": r["p_hpa"],
            "temp_c": temp_c,
            "rh_pct": rh_pct if wv_valid else np.nan,
            "edr_class": classify_edr_medium(r.get("mededr", 0.0)),
            "icing_valid": icing_flag,
        })

    bins = {}
    for phase in ("ascent", "descent"):
        sub = [k for k in kept if k["phase"] == phase]
        p_vals = np.array([k["p_hpa"] for k in sub], dtype=float)
        t_vals = np.array([k["temp_c"] for k in sub], dtype=float)
        rh_vals = np.array([k["rh_pct"] for k in sub], dtype=float)
        phase_bins = {}
        for center in np.arange(950.0, 250.0, -bin_hpa):
            mask = (p_vals >= center - bin_hpa / 2.0) & (p_vals < center + bin_hpa / 2.0)
            if np.any(mask):
                valid_rh = rh_vals[mask & ~np.isnan(rh_vals)]
                phase_bins[float(center)] = {
                    "n": int(np.sum(mask)),
                    "mean_t_c": round(float(np.mean(t_vals[mask])), 2),
                    "mean_rh_pct": None if valid_rh.size == 0 else round(float(np.mean(valid_rh)), 1),
                }
        bins[phase] = phase_bins

    common_p = set(bins["ascent"]).intersection(bins["descent"])
    ascent_minus_descent = {
        p: round(bins["ascent"][p]["mean_t_c"] - bins["descent"][p]["mean_t_c"], 2)
        for p in sorted(common_p, reverse=True)
    }
    return {
        "kept": len(kept),
        "rejected": rejected,
        "bins": bins,
        "ascent_minus_descent_c": ascent_minus_descent,
        "records": kept,
    }
```

### Verified Local Check Results (`2026-12-10`, Synthetic Fixtures)

- **`Mode-S EHS` wind triangle & static temperature** (`Mach = 0.72`, `T_true = -20.0 °C`, `u_w = +20.0 m s⁻¹` westerly, `hdg_mag = 355.0°`, `decl = +4.5°`, `offset = +0.5°`, `roll = 1.2°`): recovered `heading_true_deg = 0.0`, `u_ms = 20.0`, `v_ms = 0.0`, `wind_speed_ms = 20.0`, `wind_dir_deg = 270.0`, `temp_c = -20.0`; `roll = 12.0°` returned `qc_pass = False`.
- **Airport `KDEN` (`39.856°N, 104.674°W`) QC & `50 hPa` binning** (6 synthetic observations): `kept = 4`, `rejected = {'distance': 1, 'roll': 1, 'wvss_qc': 1, 'icing_warm_flag': 1}`, `edr_class = ['Null', 'Moderate', 'Light', 'Null']`, `ascent_minus_descent_c = {850.0: 0.6, 700.0: 0.5}` °C.

## Sample verification (`2026-12-10T05:37Z`)

- **`Decoded` — Live NOAA MADIS `acars` & `acarsProfiles` NetCDF (`netCDF4 1.7.5.1.post1`):**
  - `https://madis-data.ncep.noaa.gov/madisPublic1/data/point/acars/netcdf/` returned `HTTP 200` (`138` HTML links); fetched & decompressed `20261210_0500.gz` (`33,730 B` gz), decoded `recNum = 555` aircraft observations (`altitude[:5] = [7316, 7316, 6967, 6967, 6283] m`, `temperature[:5] = [242.7, 242.7, 245.5, 245.5, 251.5] K`).
  - `https://madis-data.ncep.noaa.gov/madisPublic1/data/point/acarsProfiles/netcdf/` returned `HTTP 200` (`137` HTML links); fetched & decompressed `20261210_0500.gz` (`13,371 B` gz), decoded `recNum = 6` airport profiles (`maxLevels = 200`, valid altitudes `375..7924 m` and `-23..9648 m`, unfilled levels padded with **`99999.0`** sentinel).
- **`Endpoint checked`:** DWD WIS2 GDC `wis2.dwd.de/gdc/collections/wis2-discovery-metadata/items?q=amdar&limit=3` returned `HTTP 200` (`3` AMDAR collections); `amdar.noaa.gov/` returned `HTTP 200`; `www.emaddc.com/` returned `HTTP 200`; ECCC GDC `api.weather.gc.ca/collections/wis2-discovery-metadata/items?q=amdar` returned `HTTP 404` (`2026-12-10T05:32Z`).
- **Still pending hosted:** Live WMO WIS2 MQTT `aircraft` BUFR capture (`0` messages within 12 s listen window) and authenticated EUMETNET EMADDC `Mode-S EHS` payload decoding.
