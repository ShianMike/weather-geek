# Weather Geek

A collection of Agent Skills for finding, fetching, decoding, and verifying weather data worldwide.

The collection includes 92 skills covering radar sites and products, weather stations and soundings, satellite imagery, forecasts, and reanalysis. Start with a location, time, and variable to choose a source, read its native data, and check the values, units, and quality flags.

## Quick start

Run this from your project with Node.js 22.20 or later. Replace the `--agent` value with the one for your client. [Skills CLI](https://github.com/vercel-labs/skills) · [All install targets](https://github.com/vercel-labs/skills/blob/main/docs/agents.md) · [Manual installation](#manual-installation)

```bash
npx skills add ShianMike/weather-geek@radar-satellite-comparison --agent codex --project --copy --yes
```

| Client | `--agent` value | Project skills directory |
| --- | --- | --- |
| Codex | `codex` | `.agents/skills/` |
| Claude Code | `claude-code` | `.claude/skills/` |
| Google Antigravity | `antigravity` for the app or IDE, `antigravity-cli` for the CLI | `.agents/skills/` |
| Cursor | `cursor` | `.agents/skills/` |
| Gemini CLI | `gemini-cli` | `.agents/skills/` |
| GitHub Copilot CLI | `github-copilot` | `.agents/skills/` |
| OpenCode | `opencode` | `.agents/skills/` |

Open the project in your client and ask for `radar-satellite-comparison` by name. To select it directly, type `$radar-satellite-comparison` in Codex or `/radar-satellite-comparison` in Claude Code and the Antigravity app or CLI. [Claude Code skills](https://code.claude.com/docs/en/skills) · [Antigravity skills](https://antigravity.google/docs/skills/)

> Use the radar-satellite-comparison skill to compare KTLX reflectivity and GOES-16 infrared imagery over central Oklahoma around 02:11 UTC on May 7, 2024. Check the scan times and estimate the parallax shift for a 12 km cloud top at 35.60° N, 97.10° W.

## Oklahoma storm replay

![Central Oklahoma on May 7, 2024. KTLX radar reflectivity on the left and GOES-16 infrared brightness temperature on the right, with matching map scales and an arrow pointing northwest.](assets/oklahoma-storm-replay.png)

The lowest KTLX radar sweep falls within the GOES-16 infrared scan window. At the circled reference point, a cloud top assumed to be 12 km high would appear about **13 km northwest** of its ground position in the satellite image. [Exact source files and replay notes](skills/radar-satellite-comparison/references/storm-replay-case.md) · [Parallax and beam geometry](skills/radar-satellite-comparison/references/parallax-beam-geometry.md)

## Agent Skills

| Skill | Use it for |
| --- | --- |
| [Radar site discovery](skills/radar-site-discovery/SKILL.md) | Identify a radar by code or name, find candidate radars near a point, and check coverage. |
| [Radar product discovery](skills/radar-product-discovery/SKILL.md) | Find the right radar product and determine what the provider actually delivers. |
| [ODIM radar volumes](skills/odim-radar-volumes/SKILL.md) | Decode polar sweeps from ODIM HDF5 with the correct geometry, units, and flags. |
| [Radar mosaics](skills/radar-mosaics/SKILL.md) | Read or build multi-radar composites with explicit time, coverage, and overlap rules. |
| [MRRL InterRAD volumes](skills/mrrl-interrad-volumes/SKILL.md) | Find and check Level II-compatible scans from participating radar sites in Europe, Australia, and other regions. |
| [Mobile research radars (RaXPol & DOW)](skills/mobile-research-radars-raxpol-dow/SKILL.md) | Retrieve, decode, QC, and display mobile research radar CfRadial and DORADE data (`RaXPol`, `DOW6–8`, `COW`, `PX-1000`, `OU-PRIME`). |
| [EUMETNET OPERA composites](skills/eumetnet-opera-composites/SKILL.md) | Retrieve pan-European reflectivity, rain rate, and one-hour precipitation grids through MeteoGate. |
| [BoM Rainfields precipitation](skills/bom-rainfields-precipitation/SKILL.md) | Retrieve numerical Australian radar rainfall estimates and gauge-adjusted accumulations from NCI's Rainfields 3 archive. |
| [DWD radar products](skills/dwd-radar-products/SKILL.md) | Find German site sweeps, HX reflectivity, RADOLAN analyses, RADVOR nowcasts, and RADKLIM data. |
| [Weather station discovery](skills/weather-station-discovery/SKILL.md) | Find stations and verify identifiers, locations, operating dates, and measured variables. |
| [Weather observation fetching](skills/weather-observation-fetching/SKILL.md) | Retrieve time-bounded surface, gauge, or sounding observations from a known feed. |
| [Regional mesonets and PWS QC](skills/regional-mesonets-and-pws-qc/SKILL.md) | Retrieve IEM ASOS/AWOS archives, NCEI GHCN-Hourly (`noaa-ghcnh-pds`), state mesonets, and PWS/CWOP QC flags. |
| [Airport METAR observations](skills/airport-metar-observations/SKILL.md) | Retrieve and interpret airport METAR and SPECI reports. |
| [Upper-air sounding analysis](skills/upper-air-sounding-analysis/SKILL.md) | Check a vertical profile, plot a Skew-T or hodograph, and calculate parcel or wind diagnostics. |
| [ARM and field campaign profilers](skills/arm-and-field-campaign-profilers/SKILL.md) | Retrieve and decode DOE ARM (`qc_<var>` bitmasks) & NCAR EOL profilers, disdrometers, mobile mesonets, and AERI retrievals. |
| [BUFKIT forecast soundings](skills/bufkit-forecast-soundings/SKILL.md) | Retrieve, decode, diagnose (CAPE/SRH, DGZ, Bourgouin, Cobb, gusts), and plot BUFKIT `.buf`/`.cobb` model soundings. |
| [WMO SYNOP, TEMP, and BUFR codes](skills/wmo-synop-temp-and-bufr-codes/SKILL.md) | Decode WMO `FM 12` SYNOP, `FM 13` SHIP, `FM 18` BUOY, `FM 35` TEMP, and `FM 94` BUFR tables (`eccodes` / WIS2). |
| [Aircraft AMDAR, ACARS, and Mode-S observations](skills/aircraft-amdar-acars-observations/SKILL.md) | Retrieve and QC NOAA MADIS ACARS/profiles, WMO AMDAR BUFR, WVSS-II, EDR turbulence, and `Mode-S EHS` wind/temperature soundings. |
| [Weather model runs](skills/weather-model-runs/SKILL.md) | Resolve complete forecast runs, select GRIB fields, and check validity and accumulation intervals. |
| [WRF, MPAS, WoFS, and URMA output](skills/wrf-mpas-and-wofs-output/SKILL.md) | Decode staggered `wrfout_d0*`, MPAS-A Voronoi meshes, NSSL WoFS ensembles, and NOAA URMA `2.5 km` analyses + `2dvarerr`. |
| [AI weather prediction models](skills/ai-weather-prediction-models/SKILL.md) | Retrieve and verify NOAA AIGFS/AIGEFS/HGEFS, ECMWF AIFS, WeatherBench 2, NOAA OAR MLWP, and open-weight rollouts. |
| [STRATA and SCREAM data](skills/strata-scream-data/SKILL.md) | Fetch bounded chunks of the storm-resolving SCREAM archive and verify STRATA research cases. |
| [Ensemble forecasts and probabilities](skills/ensemble-forecasts-and-probabilities/SKILL.md) | Retrieve and verify GEFS, ECMWF IFS/AIFS ENS, NBM, and DMI EPS members, spread, and probabilities. |
| [Upper-air charts and jet streams](skills/upper-air-charts-and-jet-streams/SKILL.md) | Retrieve 500 hPa heights/vorticity, 1000–500 hPa thickness, 250 hPa jets, and SPC/WPC upper-air charts. |
| [Extratropical cyclones and frontogenesis](skills/extratropical-cyclones-and-frontogenesis/SKILL.md) | Track Bergeron deepening (`GFS`/`ECMWF`), compute spherical `850 hPa` `F_2D`, and check NOAA OPC bulletins. |
| [Forecast verification and skill scores](skills/forecast-verification-and-skill-scores/SKILL.md) | Compute `cos(lat)`-weighted NWP RMSE/ACC and 2×2 categorical scores, and read NHC errors and WeatherBench 2. |
| [Statistical postprocessing and extreme values](skills/statistical-postprocessing-and-extreme-values/SKILL.md) | Fit GEV/GPD declustered return levels, additive/multiplicative `QDM` bias correction, and EMOS/NGR CRPS calibration. |
| [Meteorological cartography and cross-sections](skills/meteorological-cartography-and-cross-sections/SKILL.md) | Build `Cartopy` map projections, `MetPy` station/upper-air plots, vertical $\theta_e$/PV cross-sections, and masked radar panels. |
| [Boundary layer and wind energy](skills/boundary-layer-and-wind-energy/SKILL.md) | Retrieve `HPBL`, `80 m`/`100 m` winds, air-density-adjusted `WPD`, shear exponent `α`, and ventilation index. |
| [Convective indices and mesoscale diagnostics](skills/convective-indices-and-mesoscale-diagnostics/SKILL.md) | Retrieve HRRR/GFS `SBCAPE`/`MLCAPE`/`MUCAPE`, `CIN`, `0–6 km` shear, `SRH`, `EHI`, `SCP`, `LFTX`, and `MXUPHL`. |
| [Stratospheric dynamics and polar vortex](skills/stratospheric-dynamics-and-polar-vortex/SKILL.md) | Compute `10–100 hPa` `[u](60°N)`, `cos(lat)` polar-cap `T`/`Z`, Wave-1/Wave-2 amplitudes, QBO, and `AO`/`AAO`/`PNA`. |
| [Atmospheric rivers and moisture transport](skills/atmospheric-rivers-and-moisture-transport/SKILL.md) | Integrate multi-level GFS `IVT` (`kg m⁻¹ s⁻¹` in `Pa`), compare `PWAT`/`tcwv`, and assess CW3E AR tiers. |
| [Satellite product discovery](skills/satellite-product-discovery/SKILL.md) | Find the mission, product, scan or overpass, and data route for a place and time. |
| [Himawari AHI](skills/himawari-ahi/SKILL.md) | Retrieve and verify native JMA imagery across the Himawari full disk, and select another mission when needed. |
| [Asia-Pacific geostationary satellites](skills/asia-pacific-geo-satellites/SKILL.md) | Decode KMA `GK-2A` AMI (13-bit DN/2-bit QF/GSICS), route `FY-4B` AGRI/GIIRS and `INSAT-3DS`, and rank regional GEO VZAs. |
| [GOES ABI imagery](skills/goes-abi-imagery/SKILL.md) | Check values, locations, and quality flags in NOAA GOES ABI imagery. |
| [Satellite RGB and derived imagery](skills/satellite-rgb-and-derived-imagery/SKILL.md) | Build Air Mass, Nighttime Microphysics, Day Cloud Phase, and True Color RGBs from GOES-19 `MCMIPC`/`TPWC`/`DMWC`. |
| [Satellite fire, LST, and AOD](skills/satellite-fire-lst-and-aod/SKILL.md) | Decode GOES-19 `ABI-L2-FDCC` fire `Mask`/`Power`, `LSTC` skin temp, `AODC` `DQF` tiers, and NASA AERONET v3. |
| [EUMETSAT Meteosat imagery](skills/eumetsat-meteosat-imagery/SKILL.md) | Retrieve and verify Meteosat MTG FCI, Lightning Imager, and MSG SEVIRI products across Europe and Africa. |
| [Radar and satellite comparison](skills/radar-satellite-comparison/SKILL.md) | Align observations in time and space and account for parallax and radar beam height. |
| [IMERG precipitation](skills/imerg-precipitation/SKILL.md) | Retrieve NASA rainfall estimates and convert rates to interval depths when appropriate. |
| [NEXRAD Level I](skills/nexrad-level-i/SKILL.md) | Find archived raw receiver time series for radar signal and algorithm research. |
| [NEXRAD Level II](skills/nexrad-level-ii/SKILL.md) | Retrieve native radar sweeps and verify decoded gates and status codes. |
| [NEXRAD Level III](skills/nexrad-level-iii/SKILL.md) | Retrieve and verify generated radar products and their product-specific encoding. |
| [NOAA MRMS products](skills/noaa-mrms-products/SKILL.md) | Retrieve and verify NOAA MRMS GRIB2 radar mosaics and multisensor rainfall estimates across U.S. domains. |
| [Radar dual-pol and hydrometeor analysis](skills/radar-dual-pol-and-hydrometeor-analysis/SKILL.md) | Decode MRMS `MESH`/`AzShear` (`0.005°`)/`RhoHV`/`Zdr`/`PrecipFlag` and CHMI ODIM `ZDR`/`RHOHV` dual-pol sweeps. |
| [DWD RADOLAN precipitation](skills/dwd-radolan-precipitation/SKILL.md) | Retrieve and decode hourly precipitation depth from DWD RADOLAN RW. |
| [Severe storm reports](skills/severe-storm-reports/SKILL.md) | Retrieve and verify SPC daily CSVs, NWS LSRs, IEM GeoJSON, NCEI Storm Events, ESWD, and international storm reports. |
| [Weather outlooks](skills/weather-outlooks/SKILL.md) | Retrieve and interpret SPC convective/fire outlooks, WPC Excessive Rainfall Outlooks, and ESTOFEX forecasts. |
| [SPC mesoanalysis and severe grids](skills/spc-mesoanalysis-and-severe-grids/SKILL.md) | Retrieve SPC hourly objective mesoanalysis (`SFCOA`) sectors/points and compute `STP`/`SCP`/`SHIP`/`VTP`/`SHERBE`/`ESRH`. |
| [Subseasonal and seasonal outlooks](skills/subseasonal-and-seasonal-outlooks/SKILL.md) | Retrieve CPC multi-week/seasonal GIS terciles (`EC` vs `Normal`), MJO `OMI`/`RMM` indices, CFSv2, and SEAS5. |
| [Storm spotter and field observations](skills/storm-spotter-and-field-observations/SKILL.md) | Discover SKYWARN, mPING, Spotter Network, CoCoRaHS, EWOB, and NCAR EOL / NSSL / DOW field archives. |
| [Surface analysis and isobars](skills/surface-analysis-and-isobars/SKILL.md) | Retrieve official synoptic surface charts and WPC CODSUS bulletins, and verify gridded MSLP isobars. |
| [Tornado tracks and surveys](skills/tornado-tracks-and-surveys/SKILL.md) | Retrieve and compare NWS DAT surveys, SPC WCM/SVRGIS paths, Canada NTP, ESWD IF, and JMA JEF tornado tracks. |
| [Weather data archives](skills/weather-data-archives/SKILL.md) | Locate historical observations, radar volumes, satellite granules, and model archives across rolling and permanent repositories. |
| [Tropical cyclone tracks](skills/tropical-cyclone-tracks/SKILL.md) | Match storm IDs across agencies and verify forecast, advisory, and best-track records. |
| [Tropical cyclone aircraft recon](skills/tropical-cyclone-aircraft-recon/SKILL.md) | Decode NOAA/USAF Hurricane Hunter `HDOB`, `VDM`, `RECCO`, and `TEMP DROP` messages with Franklin wind reductions. |
| [Weather alerts and warnings](skills/weather-alerts-and-warnings/SKILL.md) | Retrieve and decode CAP 1.2 and VTEC warnings across NWS, MeteoAlarm, DWD, ECCC, and WMO SWIC. |
| [NWS text products and discussions](skills/nws-text-products-and-discussions/SKILL.md) | Retrieve and parse NWS warnings, watches (`SAW`/`SEL`/`WWP`/`WOU`/`WCN`), discussions (`AFD`/`SWOMCD`/`FFGMPD`/`PMD`/`TCD`), CAP/VTEC/UGC/Hazard Simplification, `RVF`/`FFG`/`RR*` SHEF, `CLI`/`PFM`/`FWF`/`CWF`, NWEM/WEA/SAME, aviation/tsunami, and `FTM`/`PNS`/`ADA` messages. |
| [NWS point forecasts and NDFD API](skills/nws-point-forecasts-and-ndfd-api/SKILL.md) | Resolve `/points`, quantitative NDFD `forecastGridData` (`ISO-8601` durations), `/zones` GeoJSON boundaries, `/stations` obs, `/offices` headlines, NBM/GFS MOS guidance (`NBH`/`NBS`/`NBE`/`MAV`/`MEX`), and IEM `bufkit` soundings. |
| [International weather bulletins and discussions](skills/international-weather-bulletins-and-discussions/SKILL.md) | Retrieve and decode non-U.S. official forecast narratives, synoptic discussions, and warning feeds across ECCC, JMA, DWD (`cp1252`), HKO, NZ MetService, UK Met Office, and PAGASA. |
| [Lightning observations](skills/lightning-observations/SKILL.md) | Retrieve and decode GOES GLM NetCDF4 flashes (`J`, `m²`, `flash_quality_flag`) and route MTG LI and ground networks. |
| [Marine buoy and tide observations](skills/marine-buoy-and-tide-observations/SKILL.md) | Retrieve NDBC buoys, CO-OPS tide/surge levels (`MLLW`/`NAVD`), and Argo GDAC ocean profiles with sentinel and QC checks. |
| [Wildfire smoke and air quality](skills/wildfire-smoke-and-air-quality/SKILL.md) | Retrieve OSPO HMS smoke polygons, HRRR-Smoke GRIB2 (`MASSDEN`/`COLMD`) via HTTP Range, NASA FIRMS, AirNow, and CAMS. |
| [Air quality forecasts and dust](skills/air-quality-forecasts-and-dust/SKILL.md) | Decode NOAA UFS-AQM (`ecCodes`), GEFS-Aerosols `AOD`/dust, ECCC AQHI, FMI AQ WFS, and 2024 EPA `PM₂.₅` AQI (`<= 9.0`). |
| [Fire weather and danger indices](skills/fire-weather-and-danger-indices/SKILL.md) | Retrieve SPC Fire Weather outlooks, CWFIS station FWI components (`NULL`/`CALCSTATUS`), NIFC WFIGS perimeters, and EFFIS. |
| [Tsunami and volcanic hazards](skills/tsunami-and-volcanic-hazards/SKILL.md) | Retrieve NOAA NTWC/PTWC CAP alerts, NDBC DART tsunameters, USGS HANS volcano tiers, FDSN tsunami flags, and NCEI Hazel. |
| [River gauges and flood forecasts](skills/river-gauges-and-flood-forecasts/SKILL.md) | Cross-walk NWPS gauges, USGS NWIS/OGC, NWM `channel_rt` NetCDF, ECCC hydrometric, UK EA floods, and GloFAS. |
| [Flash flood and QPF/QPE analysis](skills/flash-flood-and-qpf-qpe-analysis/SKILL.md) | Decode MRMS `FLASH` CREST/ARI/FFG (`-999.0`), paired `MultiSensor` vs. `RadarOnly` QPE, Stage IV `4 km`, and WPC QPF. |
| [Climate normals and drought indices](skills/climate-normals-and-drought-indices/SKILL.md) | Retrieve NCEI 1991–2020 station normals, USDM drought polygons, Copernicus EDO, and NOAA CPC `ONI`/`NAO` tables. |
| [Space weather and aurora](skills/space-weather-and-aurora/SKILL.md) | Retrieve NOAA SWPC Kp/scales, L1 solar wind RTSW, GOES X-rays, OVATION aurora, GFZ Kp, and Kyoto Dst. |
| [Snowpack and sea ice](skills/snowpack-and-sea-ice/SKILL.md) | Retrieve NSIDC Sea Ice Index v4.0, decode NOHRSC SNODAS big-endian grids, and query SNOTEL / IMS snow cover. |
| [Mountain meteorology and avalanche weather](skills/mountain-meteorology-and-avalanche-weather/SKILL.md) | Combine NAC/AvCan avalanche bulletins, HRRR `0 °C` isotherm & `700 hPa` winds, and multi-elevation SNOTEL inversions. |
| [Winter weather and icing](skills/winter-weather-and-icing/SKILL.md) | Retrieve WPC WSSI outlooks, NOHRSC `sfav2` snowfall, NBM `ASNOW`/`FICEAC`/`SNOWLVL`, and GFS precip types. |
| [Aviation weather hazards](skills/aviation-weather-hazards/SKILL.md) | Retrieve NOAA AWC TAFs, domestic/international SIGMETs, G-AIRMETs, PIREPs, IEM archives, and VAAC advisories. |
| [Cloud cover, fog, and visibility](skills/cloud-cover-fog-and-visibility/SKILL.md) | Retrieve HRRR/NBM ceiling & visibility FAA flight categories (`LIFR`–`VFR`), overlap `TCDC`, and GOES-19 L2 clouds. |
| [Polar-orbiting satellite swaths](skills/polar-orbiting-satellite-swaths/SKILL.md) | Pair NOAA-20/21 VIIRS SDR and GITCO HDF5 granules, mask bow-tie fill codes, and route ASCAT winds and NASA GIBS. |
| [Satellite microwave and RO soundings](skills/satellite-microwave-and-ro-soundings/SKILL.md) | Decode NOAA-21 `ATMS-SDR` + `NUCAPS-EDR` (`2D` Pressure), COSMIC-2 `wetPf2`, and Blended Seawinds v2.0. |
| [Satellite altimetry, SAR, and GNSS-R](skills/satellite-altimetry-sar-and-gnssr/SKILL.md) | Route `Sentinel-1` SAR (CDSE), `SWOT` RiverSP/SSH, `Jason-3`/`Sentinel-6` SLA, `CYGNSS` winds, and `GRACE-FO` mascon TWS. |
| [Ocean waves and storm surge](skills/ocean-waves-and-storm-surge/SKILL.md) | Retrieve GFS-Wave spectra, STOFS-2D ADCIRC surge/water levels, OISST v2.1 CDR, and NHC storm surge guidance. |
| [Ocean currents and marine heatwaves](skills/ocean-currents-and-marine-heatwaves/SKILL.md) | Decode NOAA RTOFS tripolar currents, Coral Reef Watch v3.1 `DHW`/`BAA`, PSMSL RLR trends, and UHSLC tides. |
| [ENSO and tropical ocean diagnostics](skills/enso-and-tropical-ocean-diagnostics/SKILL.md) | Pair CPC/PSL Niño/`SOI`/`MEIv2`/`DMI`/`PDO` indices with RTOFS `diag` MLD/SSH and Argo tropical `D20` barrier layers. |
| [Solar radiation and evapotranspiration](skills/solar-radiation-and-evapotranspiration/SKILL.md) | Retrieve NASA POWER solar/agro series (`-999.0` CERES lag checks), SURFRAD radiation, and CPC UV bulletins. |
| [Agrometeorology, GDD, and crop drought](skills/agrometeorology-gdd-and-crop-drought/SKILL.md) | Compute Modified 86/50 GDD, FAO-56 Penman-Monteith `ET₀`, frost counts, PSL `EDDI` ASCII grids, and USDM disjoint stats. |
| [ERA5 and ERA5-Land reanalysis data](skills/era5-reanalysis-data/SKILL.md) | Fetch, decode, verify, and plot ERA5 (`0.25°`, `37` levels) & `ERA5-Land` (`0.1°`) via CDS API v2, keyless `ARCO-ERA5` Zarr v3, and `NSF NCAR` AWS NetCDF4. |
| [Reanalysis and gridded climate datasets](skills/reanalysis-and-gridded-climate-datasets/SKILL.md) | Decode NOAA nClimGrid-Daily, CHIRPS v3.0 GeoTIFF (`-9999`), PSL precip, PRISM, and regional/historical reanalyses (`BARRA2`/`JRA-3Q`/`CERRA`). |
| [Climate projections and CMIP6](skills/climate-projections-and-cmip6/SKILL.md) | Retrieve NASA NEX-GDDP-CMIP6 `_v2.0.nc`, AWS `cmip6-pds` Zarr, and NOAA Atlas 14 PDS/AMS extreme rainfall tables. |
| [Heat stress and biometeorology](skills/heat-stress-and-biometeorology/SKILL.md) | Retrieve NBM Apparent Temperature (`APTMP`), compare Wind Chill/Heat Index/WBGT/HeatRisk, and route ERA5-HEAT UTCI. |
| [Urban heat island and energy weather](skills/urban-heat-island-and-energy-weather/SKILL.md) | Quantify nocturnal UHI (`RTMA` ± `2dvarerr`, paired ASOS), CPC fuel-weighted HDD/CDD, and NCEI multi-base normals. |
| [Soil moisture and land surface](skills/soil-moisture-and-land-surface/SKILL.md) | Retrieve USCRN and USDA SCAN probes, GFS `SOILW`/`TSOIL`, and SMAP/NLDAS/ISMN soil moisture with freeze checks. |
| [Atmospheric composition and ozone](skills/atmospheric-composition-and-ozone/SKILL.md) | Retrieve NOAA GML CO₂/CH₄/N₂O baselines, NASA Ozone Watch metrics, WDCGG/WOUDC, and Copernicus CAMS ADS. |
| [Atmospheric transport and trace-gas satellites](skills/atmospheric-transport-and-trace-gas-satellites/SKILL.md) | Run ARL HYSPLIT `tdump`/ensemble trajectories and pair with TEMPO, TROPOMI, IASI/CrIS/AIRS, and EarthCARE/CloudSat. |

## Use and contribute

- Look up producers, geographic coverage, access conditions, and the latest documented checks. [Weather data catalog](references/weather-sources.md) · [Product verification status](references/product-verification-status.md)
- Use the optional Python toolkit to look up sites and products, fetch observations, or inspect supported files. [CLI quick start](references/cli.md)
- Follow the contribution guide when updating a skill, catalog entry, or toolkit command. [Contributing](CONTRIBUTING.md) · [Code of conduct](CODE_OF_CONDUCT.md)

Weather Geek's original documentation and code are available under the MIT License. Weather datasets and third-party resources follow their providers' access and reuse terms. [MIT License](LICENSE)

### Manual installation

Choose a workflow from the index and copy its entire folder, including `SKILL.md` and any bundled references, into your client's project skills directory listed above. These examples install ERA5 into `.agents/skills/` from a local copy of Weather Geek. For Claude Code, use `.claude/skills/` in the same commands.

```powershell
New-Item -ItemType Directory -Force .agents/skills | Out-Null
Copy-Item -Recurse skills/era5-reanalysis-data .agents/skills/
Copy-Item LICENSE .agents/skills/era5-reanalysis-data/LICENSE
```

```bash
mkdir -p .agents/skills
cp -R skills/era5-reanalysis-data .agents/skills/
cp LICENSE .agents/skills/era5-reanalysis-data/LICENSE
```

For Claude in the browser, enable code execution and upload a ZIP of the individual skill folder. Keep its `SKILL.md`, bundled references, and a copy of the MIT license inside that folder. [Claude skill upload guide](https://support.claude.com/en/articles/12512180-use-skills-in-claude)

For other tools that support Agent Skills, follow their installation instructions and keep the folder name intact. Install any related workflows you want to use. [Agent Skills overview](https://agentskills.io/home)
