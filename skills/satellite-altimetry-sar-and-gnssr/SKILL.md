---
name: satellite-altimetry-sar-and-gnssr
description: Discover, mask, and analyze microwave active/bistatic radar and gravimetry missions including Sentinel-1 SAR (CDSE OData, CMOD5.N ocean winds, flood water masking, sea-ice leads), SWOT (PO.DAAC/CMR SWOT_L2_HR_RiverSP and SWOT_L2_LR_SSH elevation/slope), Jason-3 and Sentinel-6 sea-level anomaly (SSHA with DAC/IB and tide corrections), CYGNSS GNSS-R (L2/L3 tropical cyclone winds and L1 DDM inland water), and GRACE/GRACE-FO mascons (JPL CRI scale factors vs CSR basin TWS averages).
metadata:
  source: self
  source_type: self
  risk: safe
---

# Satellite Altimetry, SAR, and GNSS-R

Retrieve and apply geophysical corrections across C-band SAR (`Sentinel-1`), Ka-band wide-swath interferometry (`SWOT`), nadir Ku/C-band radar altimetry (`Jason-3`, `Sentinel-6`), L-band GNSS reflectometry (`CYGNSS`), and satellite gravimetry (`GRACE`/`GRACE-FO`).

## When to Use

Use this skill when cloud-free optical/IR imagery misses surface water under dense cloud or canopy, when you need sea-level anomalies (`SSHA`), river water surface elevation (`WSE`) and slope, SAR flood/sea-ice/ocean-wind retrievals, tropical-cyclone GNSS-R winds, or basin-scale terrestrial water storage (`TWS`) anomalies.

- For general satellite overpass/catalog discovery, see [satellite product discovery](../satellite-product-discovery/SKILL.md) and [polar-orbiting satellite swaths](../polar-orbiting-satellite-swaths/SKILL.md).
- For passive microwave/scatterometer blended winds, see [satellite microwave and RO soundings](../satellite-microwave-and-ro-soundings/SKILL.md); for TC track/intensity matching, see [tropical cyclone tracks](../tropical-cyclone-tracks/SKILL.md).
- For in-situ river gauges, sea-level/surge tide gauges, sea-ice concentration, and soil moisture, pair with [river gauges and flood forecasts](../river-gauges-and-flood-forecasts/SKILL.md), [ocean currents and marine heatwaves](../ocean-currents-and-marine-heatwaves/SKILL.md), [ocean waves and storm surge](../ocean-waves-and-storm-surge/SKILL.md), [snowpack and sea ice](../snowpack-and-sea-ice/SKILL.md), and [soil moisture and land surface](../soil-moisture-and-land-surface/SKILL.md).

## Required Inputs

- **Target domain, bounding box, and UTC interval**: Geographic polygon/bbox (`min_lon, min_lat, max_lon, max_lat`), basin mask (for `GRACE`), or river reach/ocean track window.
- **Mission & geophysical quantity**:
  - `Sentinel-1` SAR (`IW_GRDH`, `EW_GRDM`, `IW_SLC`, or L2 `OCN` OWI) for ocean wind (`CMOD5.N`), floodwater extent, or sea-ice leads.
  - `SWOT` (`SWOT_L2_HR_RiverSP` for river `WSE`/slope/width; `SWOT_L2_LR_SSH` for 2D `SSHA`).
  - `Jason-3` / `Sentinel-6` MF (`NRT`/`STC`/`NTC`, `OGDR`/`IGDR`/`GDR`) for along-track `SSHA`.
  - `CYGNSS` (`L2`/`L3` `FDS`/`YSLF` ocean winds or `L1` DDM reflectivity for inland water/wetlands).
  - `GRACE` / `GRACE-FO` (`JPL CRI` or `CSR` mascons) for basin-scale liquid water equivalent (`LWE`) thickness anomalies.
- **Credentials & discovery route**: Free Copernicus Data Space Ecosystem (`CDSE`) account for `Sentinel-1` downloads (OData discovery is keyless) and free NASA Earthdata Login (`POCLOUD` CMR discovery is keyless) for `SWOT`, `Sentinel-6`/`Jason-3`, `CYGNSS`, and `GRACE`. See [altimetry, SAR, and GNSS-R sources](references/altimetry-sar-gnssr-sources.md).

## Procedure

1. **Discover granules cleanly via CDSE OData or NASA CMR.**
   - For `Sentinel-1`, query `https://catalogue.dataspace.copernicus.eu/odata/v1/Products` filtering `Collection/Name eq 'SENTINEL-1'`, acquisition mode (`IW_GRDH`, `EW_GRDM`), closed `SRID=4326;POLYGON((...))`, and UTC `ContentDate/Start`.
   - For PO.DAAC missions (`SWOT`, `Sentinel-6`, `Jason-3`, `CYGNSS`, `GRACE`), query `https://cmr.earthdata.nasa.gov/search/granules.json` with `provider=POCLOUD`, exact `short_name` (`SWOT_L2_HR_RiverSP_2.0`/`_D`, `SWOT_L2_LR_SSH_2.0`/`_D`, `CYGNSS_L3_MRG_V3.2`, `TELLUS_GRAC-GRFO_MASCON_CRI_GRID_RL06.3_V4`), `bounding_box`, and `temporal`.
2. **Apply mission-specific physics and quality masks.**
   - **`Sentinel-1` SAR**: Calibrate DN to linear $\sigma^0$ or dB using product LUTs; for ocean wind (`CMOD5.N`), invert $\sigma_0(\theta, v, \varphi) = B_0(\theta, v)[1 + B_1(\theta, v)\cos\varphi + B_2(\theta, v)\cos(2\varphi)]^{1.6}$ (`~+0.7 m s⁻¹` neutral shift) using an external wind direction prior and switch to `VH` with NESZ subtraction above `~25–30 m s⁻¹` where `VV` saturates. For floods and sea-ice leads, threshold low backscatter (`VV`/`VH`) jointly with incidence-angle normalization and Height Above Nearest Drainage (`HAND`) terrain-shadow masking, remembering double-bounce bright targets in flooded vegetation/urban zones.
   - **`SWOT`**: Screen `SWOT_L2_HR_RiverSP` on `reach_q <= 1`, `ice_clim_f == 0`, and `dark_frac <= 0.5`; preserve the `EGM2008` geoid datum on `wse`. On `SWOT_L2_LR_SSH`, apply `ssh_karin_2_qual == 0`, add `height_cor_xover` where unapplied, and respect the `~20 km` nadir gap between swaths.
   - **`Jason-3` / `Sentinel-6`**: Compute `SSHA = orbit - range - (dry_tropo + wet_tropo + iono + SSB) - (DAC or IB) - (ocean_tide + solid_earth_tide + pole_tide) - MSS`. Never subtract both `DAC` and `IB`, never double-subtract `load_tide` when `ocean_tide` is already geocentric (`FES2014`/`GOT`), and mask coastal radiometer land contamination (`< 15–50 km`), rain flags, and sea ice.
   - **`CYGNSS`**: Select `YSLF` (Young Seas Limited Fetch) rather than `FDS` (Fully Developed Seas) inside tropical cyclone cores, enforce `quality_flags` bitmasks, and use `L1` coherent reflectivity ($\Gamma$ / `ddm_snr`) rather than ocean wind files for under-canopy inland water mapping.
3. **Compute basin TWS averages with `GRACE`/`GRACE-FO` mascons properly.**
   - Multiply `JPL CRI` mascon `lwe_thickness` (and `uncertainty`) by the gridded **`scale_factor`** to restore `3°` spherical-cap leakage attenuation over river basins; do **not** apply an external scale factor to `CSR` mascons (`RL06`/`RL0603`).
   - Weight every grid cell by $\cos(\text{lat})$ (or spherical band area), propagate uncertainty conservatively (accounting for `~300 km` spatial error correlation), respect the 11-month gap (`2017-07` to `2018-05`) between `GRACE` and `GRACE-FO`, and verify the basin area exceeds `~150,000–200,000 km²`.

## Output and Verification

- Record exact collection `short_name` / OData `$filter`, mission/stream (`OGDR`/`IGDR`/`GDR`, `JPL CRI` vs `CSR`, `FDS` vs `YSLF`), applied corrections (`DAC` vs `IB`, `scale_factor`), datum (`EGM2008` / `WGS84` / `TOPEX` ellipsoid), quality flag counts, and units (`m`, `dB`, `m s⁻¹`, `cm LWE`).
- Verify CDSE OData and NASA CMR query builders, SAR dB/HAND flood masking, `SWOT` reach screening, `SSHA` correction balance, and `GRACE` `cos(lat)` + `scale_factor` basin averaging against known analytical values.
- See [altimetry, SAR, and GNSS-R sources](references/altimetry-sar-gnssr-sources.md) for the complete mission catalog, equations, pitfalls, and executed Python recipes.

## Realistic Example

**Request:** Build validated CDSE `Sentinel-1` and NASA CMR `SWOT`/`CYGNSS` discovery queries, mask SAR flood/lead pixels with a `HAND` guard, verify a `Sentinel-6`/`Jason-3` `SSHA` anomaly calculation, and compare `JPL CRI` vs `CSR` basin TWS averages.

1. Generate closed-polygon `CDSE OData` query (`IW_GRDH` over `[-1.5, 51.0, 0.5, 52.0]`) and `POCLOUD` CMR queries (`SWOT_L2_HR_RiverSP_2.0`, `CYGNSS_L3_MRG_V3.2`).
2. Mask 4 synthetic SAR pixels (`vv_db <= -16.0`, `vh_db <= -23.0`, `18° <= inc <= 48°`, `HAND <= 15 m`) -> keeps `2` valid water pixels and rejects `1` high-`HAND` terrain-shadow false positive (`42 m`) and `1` rough/land pixel (`-9 dB`).
3. Compute `SSHA` for 3 along-track altimetry records (`orbit - range = 50.0 m`, `media_ssb = -2.52 m`, `dac = -0.05 m`, `tides = +0.51 m`, `mss = 51.90 m`) -> yields `0.160 m` on the valid open-ocean record and masks rain-flagged (`rain_flag=1`) and bad-quality (`qual_flag=1`) records to `NaN`.
4. Average 4 synthetic `GRACE` cells across `10°N` (`10.0 cm`, `scale_factor=1.2`) and `60°N` (`2.0 cm`, `scale_factor=1.0`) with `cos(lat)` weights -> `JPL_CRI = 8.633 ± 1.705 cm` vs unscaled `CSR = 7.306 ± 1.500 cm`.

*Verification level:* Query-URL builders, SAR water/HAND masking, `CMOD5.N` forward structure, `SWOT` reach screening, `SSHA` correction calculation, and `GRACE` `cos(lat)`/`scale_factor` basin averaging executed locally on `2026-12-10` under `Python 3.14.0` / `numpy 2.4.2`; live `CDSE`, `POCLOUD`/`CMR`, `NCEI`/`RADS`, and `CSR` downloads are `Documented, Replay pending`.

## Material Limitations

- **SAR ambiguity & double-bounce**: Wind roughening creates false-negative bright water (`sigma0 > -16 dB`) over open lakes/floodplains, while flooded urban buildings and emergent trees cause bright corner-reflector double-bounce rather than dark specular signatures; `CMOD5.N` requires an external wind direction prior and saturates in `VV` above `~25–30 m s⁻¹`.
- **SWOT gaps & datum shifts**: `SWOT_L2_LR_SSH` has a `~20 km` KaRIn nadir blind zone between swaths (filled only by 1D nadir Poseidon-3C), and `SWOT_L2_HR_RiverSP` `wse` is referenced to `EGM2008` — convert vertical datums (`NAVD88`/`WGS84`) before comparing against local stream gauges.
- **Altimetry coastal & double-subtraction traps**: Onboard microwave radiometers (`AMR`) contaminate `wet_tropo` within `15–50 km` of coastlines, requiring GPD/model wet troposphere fallback; subtracting both `DAC` and `IB` or double-subtracting `load_tide` silently biases sea-level trends.
- **CYGNSS inclination & L1 vs L2**: `CYGNSS` orbit inclination (`~35°`) limits coverage strictly to `~38°S–38°N`; official `L2`/`L3` PO.DAAC files mask out land/inland water, requiring `L1` DDM coherent reflectivity processing for floods/wetlands.
- **GRACE resolution floor & scale-factor assumptions**: Mascons smooth mass over `~300 km` (`~150,000–200,000 km²` minimum reliable basin size), leave an 11-month data gap (`2017-07` to `2018-05`) between `GRACE` and `GRACE-FO`, and JPL `CLM`-derived `scale_factor` grids can mis-scale strong non-climatic aquifer depletion or glacier melt.
