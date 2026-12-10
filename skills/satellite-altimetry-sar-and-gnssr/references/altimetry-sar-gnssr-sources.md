# Altimetry, SAR, GNSS-R, and GRACE/GRACE-FO Sources and Recipes

Catalog of collections, discovery endpoints, physical equations, quality-control traps, and executed Python recipes for `Sentinel-1` SAR, `SWOT`, `Jason-3`, `Sentinel-6`, `CYGNSS`, and `GRACE`/`GRACE-FO`.

## Mission and Access Catalog

All external live HTTP/download routes below are **`Documented, Replay pending`** as of `2026-12-10` unless explicitly tested in a hosted environment.

| Mission / Dataset | Observable & Level | Endpoints & Collection Identifiers | Auth & Verification Status (`2026-12-10`) | Key Pitfalls |
| --- | --- | --- | --- | --- |
| **ESA `Sentinel-1` SAR (`S1A` / `S1C`)** | C-band (`5.405 GHz`) `IW_GRDH` (`10 m` pixel / `~20 m` res), `EW_GRDM` (`40 m`, sea ice/Arctic), `IW_SLC`, L2 `OCN` (`OWI` wind) | CDSE OData `https://catalogue.dataspace.copernicus.eu/odata/v1/Products` (`Collection/Name eq 'SENTINEL-1'`); NASA ASF DAAC (`asf_search`) | Keyless OData metadata; free CDSE / Earthdata Login for downloads (`Documented, Replay pending`) | `VV` saturates above `~25–30 m s⁻¹` (switch to `VH` + NESZ subtraction); wind waves brighten open water (`>-16 dB`); flooded trees/urban cause bright double-bounce; `Sentinel-1B` retired Dec 2021 (`S1C` launched Dec 2024). |
| **NASA/CNES `SWOT`** | `SWOT_L2_HR_RiverSP` (`_2.0`/`_D`, reach/node `wse`, `slope`, `width`); `SWOT_L2_LR_SSH` (`_2.0`/`_D`: `Basic`, `Expert`, `WindWave`, `Unsmoothed`) | NASA CMR (`https://cmr.earthdata.nasa.gov/search/granules.json`, `provider=POCLOUD`) | Keyless CMR search; free Earthdata Login for granules (`Documented, Replay pending`) | `wse` datum is `EGM2008` (differs from `NAVD88` / WGS84 ellipsoid); screen `reach_q <= 1`, `ice_clim_f == 0`, `dark_frac`; `LR_SSH` has a `~20 km` KaRIn nadir gap. |
| **NOAA/EUMETSAT/NASA `Jason-3` & `Sentinel-6` MF** | Along-track Ku/C-band `SSHA`, `SWH`, altimeter wind (`OGDR`/`NRT`, `IGDR`/`STC`, `GDR`/`NTC`) | PO.DAAC CMR (`JASON_CS_S6A_L2_ALT_LR_*`, `JASON_3_L2_OST_*`), NOAA NCEI / CoastWatch, TU Delft/NOAA `RADS`, EUMETSAT Data Store | Keyless CoastWatch/NCEI browse; Earthdata/EUMETSAT login for PO.DAAC/EUMETSAT (`Documented, Replay pending`) | Never subtract both `DAC` and `IB`; never double-subtract `load_tide` with geocentric `ocean_tide`; AMR radiometer fails `15–50 km` from coast. |
| **NASA `CYGNSS`** | L-band GNSS-R `10 m` ocean wind (`CYGNSS_L2_V3.2`, `CYGNSS_L2_CDR_V1.2`, `CYGNSS_L3_V3.2`, `CYGNSS_L3_MRG_V3.2`); L1 DDM inland water (`CYGNSS_L1_V3.2`) | PO.DAAC CMR (`provider=POCLOUD`, `cmr.earthdata.nasa.gov`) | Keyless CMR search; free Earthdata Login (`Documented, Replay pending`) | `~38°S–38°N` coverage only; select `YSLF` (not `FDS`) inside hurricanes; official `L2`/`L3` products are ocean-only — inland water/wetlands require `L1` DDM coherent reflectivity ($\Gamma$). |
| **NASA/DLR `GRACE` & `GRACE-FO` Mascons** | Monthly terrestrial/ocean water storage anomaly (`lwe_thickness`, `cm`) | **JPL CRI**: PO.DAAC `TELLUS_GRAC-GRFO_MASCON_CRI_GRID_RL06.3_V4`; **CSR**: `https://www2.csr.utexas.edu/grace/RL06_mascons.html` (`RL06`/`RL0603`) | Earthdata Login for PO.DAAC (`JPL`); direct HTTPS download at CSR (`Documented, Replay pending`) | Apply `scale_factor` **only** to JPL `CRI` mascons (`0.5°` grid over `3°` caps), **never** to CSR mascons; 11-month inter-mission gap (`2017-07`–`2018-05`); unreliable below `~150,000–200,000 km²`. |

---

## Mission Physics, Corrections, and Quality Contracts

### 1. `Sentinel-1` SAR (`CMOD5.N`, Flood Water Masking, Sea-Ice Leads)

- **Ocean surface winds (`CMOD5.N`, Hersbach 2010)**: Maps C-band `VV` normalized radar cross section $\sigma_0$ to equivalent neutral `10 m` wind speed $v$ using incidence angle $\theta$ and relative wind-to-antenna azimuth $\varphi$:
  $$\sigma_0(\theta, v, \varphi) = B_0(\theta, v)\left[1 + B_1(\theta, v)\cos\varphi + B_2(\theta, v)\cos(2\varphi)\right]^{1.6}$$
  `CMOD5.N` adds `~+0.7 m s⁻¹` relative to `CMOD5` (`~0.2 m s⁻¹` neutral-stability correction + `~0.5 m s⁻¹` buoy bias removal) using 28 empirical coefficients distributed by [KNMI Scatterometer NWP SAF](https://scatterometer.knmi.nl/cmod5/). Because one radar look cannot solve both speed and direction, supply an a priori wind direction (e.g., GFS/ERA5 or wind streaks). Above `~25–30 m s⁻¹`, `VV` saturates and requires `VH` cross-pol GMFs after Noise-Equivalent Sigma Zero (`NESZ`) subtraction.
- **Flood & open-water masking**: Calm open water acts as a specular reflector yielding low backscatter ($\sigma^0_{VV} \lesssim -16\text{ dB}$, $\sigma^0_{VH} \lesssim -23\text{ dB}$, dependent on incidence angle). Always mask steep terrain shadows (`HAND > 15 m` or DEM layover/shadow mask) that mimic dark water, and remember flooded forests/cities return *bright* double-bounce backscatter rather than dark water.
- **Sea-ice leads**: Narrow open-water and thin-nilas leads appear dark across `HH`/`HV` `EW_GRDM` scenes relative to deformed multi-year or rough first-year pack ice. Normalize $\sigma^0_{HH}$ across `EW` wide-swath incidence angles (`18.9°–47°`) before thresholding leads.

### 2. `SWOT` KaRIn Interferometry (`RiverSP` & `LR_SSH`)

- **River hydrology (`SWOT_L2_HR_RiverSP`)**: Shapefile/GeoPackage vectors (`Reach` and `Node`) reporting Water Surface Elevation (`wse` in meters above `EGM2008` geoid), water surface `slope` (`m m⁻¹`), `width` (`m`), and discharge (`dschg_*`). Filter on `reach_q <= 1` (`0`=good, `1`=suspect, `2`=degraded, `3`=bad), `ice_clim_f == 0` (ice-free), and low `dark_frac` (`<= 0.5`).
- **Ocean topography (`SWOT_L2_LR_SSH`)**: 2D `2 km × 2 km` swaths (`~120 km` total across two `50 km` strips separated by a `~20 km` nadir gap observed only by Poseidon-3C). Use `Expert` for full correction terms (`ssha_karin_2`, `height_cor_xover`, `internal_tide_hret`, `dac`), screen strictly on `ssh_karin_2_qual == 0`, and check whether `height_cor_xover` is already included or must be added in the release version.

### 3. `Jason-3` and `Sentinel-6` MF Along-Track `SSHA`

Standard Sea Surface Height Anomaly equation (all terms in meters):

$$\text{SSHA} = \text{orbit} - \text{range} - (\text{dry\_tropo} + \text{wet\_tropo} + \text{iono} + \text{SSB}) - (\text{DAC} \text{ or } \text{IB}) - (\text{ocean\_tide} + \text{solid\_earth\_tide} + \text{pole\_tide}) - \text{MSS}$$

- **Mutually exclusive `DAC` vs `IB`**: Dynamic Atmospheric Correction (`DAC` = high-frequency 2D barotropic MOG2D + low-frequency `IB`) supersedes static Inverse Barometer (`IB`). Never subtract both.
- **Geocentric `ocean_tide` vs `load_tide`**: Standard tide models (`FES2014`/`GOT4.10`) publish geocentric ocean tide (`elastic ocean tide + ocean tide loading`). Only add `load_tide` when subtracting pure elastic ocean tide; adding `load_tide` to geocentric `ocean_tide` double-counts crustal loading.
- **Quality & coastal masking**: Keep `surface_type == 0` (open ocean), `qual_flag == 0`, `rain_flag == 0`, and check sea-ice concentration and radiometer land-contamination distance (`< 15–50 km`).

### 4. `CYGNSS` GNSS-R Ocean Winds and Inland Water

- **Ocean winds (`L2`/`L3`)**: Two empirical geophysical model functions coexist in PO.DAAC files: `FDS` (Fully Developed Seas, general ocean) and `YSLF` (Young Seas Limited Fetch, calibrated for hurricane inner cores where wave age lags wind). Always filter `quality_flags`/`sample_flags` bitmasks (roll/pitch limits, low DDM SNR, PRN/blackbody calibration flags).
- **Inland water & wetlands**: Official `L2`/`L3` products target ocean wind and mask land. To detect flood inundation and vegetated wetlands under clouds and tree canopy, pull `CYGNSS_L1_V3.2` and compute calibrated coherent specular reflectivity $\Gamma$ from DDM peak power (`ddm_snr`, `ddm_nbrcs`) after accounting for incidence angle and antenna gain.

### 5. `GRACE` and `GRACE-FO` Mascons (`JPL CRI` vs `CSR`)

- **JPL `CRI` (`TELLUS_GRAC-GRFO_MASCON_CRI_GRID_RL06.3_V4`)**: Solved on `3°` equal-area spherical-cap mascons, then sampled onto a `0.5°` grid with Coastline Resolution Improvement (`CRI`) separation of land vs ocean mass. For river-basin terrestrial water storage (`TWS`) averages, multiply `lwe_thickness` and `uncertainty` by the gridded **`scale_factor`** (derived from CLM hydrology) to restore leakage damping, then average using $\cos(\text{lat})$ area weights. Note: CLM-based `scale_factor` can misrepresent non-climatic human groundwater extraction or glacier mass loss.
- **CSR (`RL06` / `RL0603`)**: Solved natively on `1°` geodesic hexagonal mascons sampled at `0.25°` (`No external scale factor required`).
- **Temporal & spatial limits**: Account for the **11-month gap** (`2017-07` through `2018-05`) between `GRACE` end-of-mission and `GRACE-FO` science start, plus ~monthly gaps in late `GRACE`. Avoid quantitative basin trends below `~150,000–200,000 km²`.

---

## Executed Python Recipes

All four recipes below were executed and verified locally on `2026-12-10` under `Python 3.14.0` / `numpy 2.4.2`.

```python
from urllib.parse import urlencode
import numpy as np


# 1. CDSE SENTINEL-1 OData Query Builder + SAR Water/Lead Masking + CMOD5.N Structure
def build_cdse_s1_odata_url(
    bbox: tuple[float, float, float, float],
    start_iso: str,
    end_iso: str,
    product_token: str = "IW_GRDH",
    top: int = 10,
) -> str:
    """Build a Copernicus Data Space Ecosystem OData v1 query URL for SENTINEL-1."""
    min_lon, min_lat, max_lon, max_lat = bbox
    if not (-180.0 <= min_lon < max_lon <= 180.0 and -90.0 <= min_lat < max_lat <= 90.0):
        raise ValueError(f"Invalid bbox: {bbox}")
    ring = (
        f"{min_lon} {min_lat},{max_lon} {min_lat},"
        f"{max_lon} {max_lat},{min_lon} {max_lat},{min_lon} {min_lat}"
    )
    odata_filter = (
        f"Collection/Name eq 'SENTINEL-1' "
        f"and contains(Name,'{product_token}') "
        f"and OData.CSC.Intersects(area=geography'SRID=4326;POLYGON(({ring}))') "
        f"and ContentDate/Start ge {start_iso} "
        f"and ContentDate/Start le {end_iso}"
    )
    params = urlencode({
        "$filter": odata_filter,
        "$select": "Id,Name,ContentDate,Footprint",
        "$orderby": "ContentDate/Start desc",
        "$top": str(top),
    })
    return f"https://catalogue.dataspace.copernicus.eu/odata/v1/Products?{params}"


def mask_sar_water_and_leads(
    sigma0_vv_db: np.ndarray,
    sigma0_vh_db: np.ndarray,
    inc_deg: np.ndarray,
    hand_m: np.ndarray | None = None,
    vv_thresh_db: float = -16.0,
    vh_thresh_db: float = -23.0,
    max_hand_m: float = 15.0,
) -> dict:
    """Mask open-water / flood / sea-ice lead pixels with incidence-angle and HAND guards."""
    valid = np.isfinite(sigma0_vv_db) & np.isfinite(sigma0_vh_db) & (inc_deg >= 18.0) & (inc_deg <= 48.0)
    dark_water = valid & (sigma0_vv_db <= vv_thresh_db) & (sigma0_vh_db <= vh_thresh_db)
    if hand_m is not None:
        dark_water = dark_water & (hand_m <= max_hand_m)
    return {"valid_count": int(np.sum(valid)), "water_count": int(np.sum(dark_water)), "mask": dark_water}


def cmod5n_forward_structure(b0: float, b1: float, b2: float, rel_az_deg: float) -> float:
    """Evaluate CMOD5.N harmonic form sigma0 = B0 * (1 + B1*cos(phi) + B2*cos(2*phi))^1.6."""
    phi = np.radians(rel_az_deg)
    inner = 1.0 + b1 * np.cos(phi) + b2 * np.cos(2.0 * phi)
    return float(b0 * (max(inner, 0.0) ** 1.6))


# 2. NASA CMR Query Builder for SWOT & CYGNSS + SWOT Reach Screening
def build_cmr_granules_url(
    short_name: str,
    bbox: tuple[float, float, float, float],
    start_iso: str,
    end_iso: str,
    provider: str = "POCLOUD",
    page_size: int = 25,
) -> str:
    """Build a NASA CMR granule search URL for PO.DAAC cloud collections."""
    min_lon, min_lat, max_lon, max_lat = bbox
    if not (-180.0 <= min_lon < max_lon <= 180.0 and -90.0 <= min_lat < max_lat <= 90.0):
        raise ValueError(f"Invalid bbox: {bbox}")
    params = urlencode({
        "provider": provider,
        "short_name": short_name,
        "temporal": f"{start_iso},{end_iso}",
        "bounding_box": f"{min_lon},{min_lat},{max_lon},{max_lat}",
        "page_size": str(page_size),
    })
    return f"https://cmr.earthdata.nasa.gov/search/granules.json?{params}"


def screen_swot_river_reaches(reaches: list[dict], max_dark_frac: float = 0.5) -> list[dict]:
    """Keep SWOT_L2_HR_RiverSP reaches with reach_q <= 1, ice-free flag, and valid dark_frac."""
    return [
        r for r in reaches
        if r["reach_q"] <= 1 and r["ice_clim_f"] == 0 and r["dark_frac"] <= max_dark_frac and np.isfinite(r["wse"])
    ]


# 3. Jason-3 / Sentinel-6 SSHA Computation & Anomaly Masking
def compute_altimetry_ssha(
    orbit_m: np.ndarray,
    range_m: np.ndarray,
    dry_tropo_m: np.ndarray,
    wet_tropo_m: np.ndarray,
    iono_m: np.ndarray,
    ssb_m: np.ndarray,
    ocean_tide_geocentric_m: np.ndarray,
    solid_earth_tide_m: np.ndarray,
    pole_tide_m: np.ndarray,
    mss_m: np.ndarray,
    qual_flag: np.ndarray,
    rain_flag: np.ndarray,
    surface_type: np.ndarray,
    dac_m: np.ndarray | None = None,
    ib_m: np.ndarray | None = None,
) -> np.ndarray:
    """Compute SSHA with mutually exclusive DAC/IB and open-ocean/rain/quality masking."""
    if (dac_m is None) == (ib_m is None):
        raise ValueError("Provide exactly one of dac_m or ib_m (mutually exclusive atmospheric loading).")
    atm_loading = dac_m if dac_m is not None else ib_m
    media_ssb = dry_tropo_m + wet_tropo_m + iono_m + ssb_m
    tides = ocean_tide_geocentric_m + solid_earth_tide_m + pole_tide_m
    ssha = orbit_m - range_m - media_ssb - atm_loading - tides - mss_m
    valid = (surface_type == 0) & (qual_flag == 0) & (rain_flag == 0) & np.isfinite(ssha)
    return np.where(valid, ssha, np.nan)


# 4. GRACE / GRACE-FO Mascon Area-Weighted Basin TWS Average
def basin_average_grace_tws(
    lwe_cm: np.ndarray,
    lats_deg: np.ndarray,
    basin_mask: np.ndarray,
    uncertainty_cm: np.ndarray,
    scale_factor: np.ndarray | None = None,
    provider: str = "JPL_CRI",
) -> dict:
    """Compute cos(lat)-weighted basin TWS anomaly (cm LWE), enforcing JPL vs CSR scale rules."""
    lwe = np.asarray(lwe_cm, dtype=float)
    unc = np.asarray(uncertainty_cm, dtype=float)
    mask = np.asarray(basin_mask, dtype=bool)
    if provider == "JPL_CRI":
        if scale_factor is None:
            raise ValueError("JPL_CRI mascon basin hydrology requires gridded scale_factor array.")
        lwe = lwe * np.asarray(scale_factor, dtype=float)
        unc = unc * np.asarray(scale_factor, dtype=float)
    elif provider == "CSR" and scale_factor is not None:
        raise ValueError("CSR mascons must NOT be multiplied by an external scale factor.")

    w_lat = np.cos(np.radians(np.asarray(lats_deg, dtype=float)))[:, None]
    w_2d = np.broadcast_to(w_lat, lwe.shape)
    valid = mask & np.isfinite(lwe) & np.isfinite(unc)
    if not np.any(valid):
        raise ValueError("No valid basin grid cells.")
    w_sel = w_2d[valid]
    w_norm = w_sel / np.sum(w_sel)
    mean_tws = float(np.sum(w_norm * lwe[valid]))
    rms_unc = float(np.sqrt(np.sum(w_norm * (unc[valid] ** 2))))
    return {
        "provider": provider,
        "cells": int(np.sum(valid)),
        "mean_lwe_cm": round(mean_tws, 3),
        "basin_uncertainty_cm": round(rms_unc, 3),
    }
```

### Verified Local Check Results (`2026-12-10`, Synthetic Fixtures)

- **CDSE OData & NASA CMR URLs**: Constructed valid encoded URLs for `SENTINEL-1` `IW_GRDH`, `SWOT_L2_HR_RiverSP_2.0`, and `CYGNSS_L3_MRG_V3.2` (`POCLOUD`).
- **SAR water/HAND masking & `CMOD5.N` structure**: 4 synthetic pixels (`HAND = [1.2, 42.0, 2.0, 0.5] m`) -> `water_count = 2` (`[True, False, False, True]`); `cmod5n_forward_structure(0.02, 0.25, 0.30, 0.0)` matched `0.02 * (1.55 ** 1.6)`.
- **`SWOT` river reach screening**: Retained `1` of `3` synthetic reaches after screening `reach_q <= 1` and `dark_frac <= 0.5`.
- **Altimetry `SSHA` masking**: Valid open-ocean record returned `0.160 m` while `rain_flag=1` and `qual_flag=1` records returned `NaN`.
- **`GRACE`/`GRACE-FO` `cos(lat)` basin TWS**: 4-cell synthetic basin (`10°N` `10.0 cm`, `scale_factor=1.2`; `60°N` `2.0 cm`, `scale_factor=1.0`) yielded `JPL_CRI = 8.633 cm` (`uncertainty = 1.705 cm`) and `CSR = 7.306 cm` (`uncertainty = 1.500 cm`).

## Sample verification (`2026-12-10T05:32–05:38Z`)

- **`Decoded` — NOAA CoastWatch ERDDAP `nesdisSSH1day` (`netCDF4 1.7.5.1.post1`):** Queried `https://coastwatch.pfeg.noaa.gov/erddap/griddap/nesdisSSH1day.nc?...`, downloaded `34,080 B` NetCDF4 slice, and decoded `sla` (`units = 'm'`, `shape = (1, 41, 81)`, `3,321 / 3,321` valid pixels, **`min = -0.3757 m`**, **`max = +0.0724 m`**).
- **`Endpoint checked` — CDSE `SENTINEL-1` OData & NASA CMR:**
  - `catalogue.dataspace.copernicus.eu/odata/v1/Products?$filter=Collection/Name eq 'SENTINEL-1'` returned `HTTP 200` with live Sentinel-1D products (`S1D_IW_RAW__0SDV_20261210T043856...`, `1,984,749,226 B`).
  - NASA CMR collection search returned `HTTP 200` for `SWOT` **Version `D`** short names (`SWOT_L2_LR_SSH_D`, `SWOT_L2_HR_PIXC_D`, `SWOT_L2_HR_Raster_D`, `SWOT_L2_HR_LakeSP_D`, `SWOT_L2_HR_RiverSP_D` — note `"2.0"` returned `0` entries), `CYGNSS` (`CYGNSS_L3_SOIL_MOISTURE_V3.2`, `CYGNSS_L2_V3.2` + live `2026-12-06` granules), and `GRACE`/`GRACE-FO` (`TELLUS_GRAC_L3_GFZ_RL06_LND_v04`, `TELLUS_GRAC_L3_CSR_RL06_LND_v04`, `TELLUS_GRAC_L3_JPL_RL06_LND_v04`, Antarctic/Greenland `RL06.3Mv04`).
- **Still pending hosted:** Authenticated `Sentinel-1` SAFE archive download (CDSE token) and PO.DAAC Earthdata Login granule downloads for `SWOT`, `CYGNSS`, and `GRACE-FO`.
