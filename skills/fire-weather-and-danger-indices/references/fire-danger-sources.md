# Fire Weather and Danger Sources

Verified NOAA SPC Fire Weather GeoJSON/Shapefiles, Canadian CWFIS FWI station CSVs, NIFC WFIGS perimeters, USFS WFAS, and EFFIS/GWIS portals.

## Provider Catalog

| Producer & Product | Coverage & Observable | Access, Archive & Reuse Terms | Verification (Dec 8, 2026) | Key Pitfalls |
| --- | --- | --- | --- | --- |
| **NOAA SPC Fire Weather Outlooks** ([Fire Wx Portal](https://www.spc.noaa.gov/products/fire_wx/) · [Day 1 Wind/RH GeoJSON](https://www.spc.noaa.gov/products/fire_wx/day1fw_windrh.lyr.geojson) · [Day 1 Dry Tstorm GeoJSON](https://www.spc.noaa.gov/products/fire_wx/day1fw_dryt.lyr.geojson)) | CONUS Day 1–8 `Wind/RH` (`DN=5/8/10`) & `Dry Thunderstorm` polygons (`GeoJSON` + `-shp.zip`) | Keyless HTTPS GeoJSON/Shapefile ZIPs; U.S. public domain | **Decoded** (`day1fw_windrh`, `day1fw_dryt`, `261208_1200_day1firewx-shp.zip`) | Legacy `day1otlk_fire.lyr.geojson` returns `404`, and `SPC_firewx/MapServer` returned `502` on Dec 8, 2026 |
| **Canadian CWFIS FWI Datamart** ([CWFIS Home](https://cwfis.cfs.nrcan.gc.ca/home) · [Datamart](https://cwfis.cfs.nrcan.gc.ca/datamart) · [FWI Obs Dir](https://cwfis.cfs.nrcan.gc.ca/downloads/fwi_obs/) · [2026 Stations CSV](https://cwfis.cfs.nrcan.gc.ca/downloads/fwi_obs/cwfis_allstn2026.csv) · [Current FWI Dir](https://cwfis.cfs.nrcan.gc.ca/downloads/fwi_obs/current/)) | Canada & North America stations (`FFMC`, `DMC`, `DC`, `ISI`, `BUI`, `FWI`, `DSR`, `SOG`, `CALCSTATUS`) | Keyless HTTPS CSVs & archives; NRCan CWFIS Open Data (`licence.txt` in `downloads/`) | **Decoded** (`cwfis_allstn2026.csv` `2,839` sites, `cwfis_fwi_20250709.csv`, & historical `cwfis_fwi2010sopEC.csv`) | `current/*.csv` duplicates header line twice and emits literal `NULL` when `SOG`/overwintering suspends `BUI`/`ISI`/`FWI`/`DSR` |
| **NIFC WFIGS Wildfire Perimeters** ([NIFC Open Data](https://data-nifc.opendata.arcgis.com/) · [WFIGS Current FeatureServer](https://services3.arcgis.com/T4QMspbfLg3qTGWY/arcgis/rest/services/WFIGS_Interagency_Perimeters_Current/FeatureServer/0?f=json)) | U.S. interagency mapped fire perimeters (`poly_GISAcres`, `attr_PercentContained`, `attr_FireDiscoveryDateTime`) | Keyless ArcGIS REST JSON/GeoJSON; U.S. public domain | **Decoded** (`10` sampled incidents) | `Current` layer retains already-contained (`100%`) seasonal incidents until archived |
| **USFS WFAS & Copernicus EFFIS / GWIS** ([USFS WFAS](https://www.wfas.net/) · [EFFIS](https://effis.jrc.ec.europa.eu/) · [Copernicus Forest Fire](https://forest-fire.emergency.copernicus.eu/) · [GWIS](https://gwis.jrc.ec.europa.eu/)) | U.S. NFDRS (`ERC`, `BI`, `KBDI`) and European/global FWI viewers & Copernicus EMS feeds | Public portals / EWDS datasets; EU Copernicus Open License | **Documented / HTTP 200** | `predictiveservices.nifc.gov` returned `URLError` and `cems-fire-historical-v1` returned `404` on Dec 8, 2026 |

## Verified Samples (December 8, 2026)

| Sample | Exact Size & SHA-256 | Decoded Checks & Metadata |
| --- | --- | --- |
| **SPC `day1fw_windrh.lyr.geojson` & `day1fw_dryt.lyr.geojson`** | `448 B` each · `887bacfe6d7afedbbe30ff3ff7493fd7b6b80bd43114200e8998143fdbcc9430` | `DN=0`, `LABEL="No Areas"`, `VALID_ISO="2026-12-08T12:00:00+00:00"`, `FORECASTER="Elizalde-Garcia"` |
| **SPC `261208_1200_day1firewx-shp.zip`** | `2,560 B` · `fbd735747d24d2db6cf3320e0cbf99940c2cd2b82087ad00f996279855a378f1` | `9` archive files bundling `firewx_day1_20261208_1200.shp` & `_dryltg.shp` |
| **CWFIS `cwfis_allstn2026.csv` & `cwfis_fwi_20250709.csv`** | `559,546 B` (`8b9f5afb...`) & `373,715 B` (`6df22326...`) | `2,839` stations; `1,928` daily obs (`ARGENTIA (AUT)` `FFMC=36.0, DMC=2.3, DC=26.5, BUI/ISI/FWI=NULL, CALCSTATUS=0`) |
| **NIFC WFIGS Query (`resultRecordCount=10`)** | `2,798 B` · `ae4ff8703a2579651d526111c2eb5bd06cb14ce60e4c3ec1b9b814c867476ea4` | `Willow` (`7,258.59 ac`, `100%`), `Aspen Acres` (`102,003.46 ac`, `96%`), `Crosswhite` (`355,064.56 ac`, `100%`) |

## Hosted replay

- Replay after `python -m pip install -q pyshp`.
- Deduplicate CWFIS CSV repeated header lines and convert literal `NULL` strings before casting FWI components to floats.
- For standalone Python CWFIS `NULL`/`CALCSTATUS` guards, Van Wagner FWI, Fosberg FFWI, Haines Index, and SPC Fire Weather GeoJSON lookup recipes, see [fire index recipes](fire-index-recipes.md).
