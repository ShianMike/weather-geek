---
name: wildfire-smoke-and-air-quality
description: Discover, retrieve, and interpret NOAA OSPO HMS wildfire smoke polygons, NOAA HRRR-Smoke GRIB2 concentration fields (MASSDEN and COLMD via HTTP Range), NASA FIRMS thermal hotspots, EPA AirNow surface PM2.5/AQI, and Copernicus CAMS atmospheric composition archives. Use when separating surface PM2.5 concentrations from column smoke, thermal fire detections, or categorical satellite smoke plumes.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Wildfire Smoke and Air Quality

Retrieve and verify satellite smoke plumes, HRRR-Smoke surface (`MASSDEN`) and column (`COLMD`) GRIB2 fields, active thermal fire detections, and surface PM2.5 observations without conflating column plumes, fire hotspots, and breathing-height air quality.

## Overview

Wildfire smoke and air-quality products measure fundamentally different quantities: NOAA HMS polygons classify qualitative human-drawn visible plume density (`Light`/`Medium`/`Heavy`), NOAA HRRR-Smoke models numerical near-surface smoke mass (`MASSDEN` at `8 m` above ground in `kg/m³`) separately from column-integrated smoke (`COLMD` in `kg/m²`), NASA FIRMS detects surface thermal radiance anomalies (active fires/heat sources, not smoke), and EPA AirNow reports regulatory surface `PM2.5` or AQI indices. Mixing these quantities causes severe misinterpretation (for instance, elevated aloft smoke with clean surface air).

## When to Use

- Download NOAA OSPO HMS daily smoke Shapefiles (`hms_smokeYYYYMMDD.zip`) and inspect categorical density tiers (`Light`, `Medium`, `Heavy`) and analyst timestamps.
- Subset NOAA HRRR-Smoke GRIB2 variables (`MASSDEN` at `8 m`, `COLMD`, and `AOTK` over `entire atmosphere (considered as a single layer)`) via `.idx` byte-range requests without downloading entire ~150 MB files.
- Resolve NASA FIRMS thermal hotspots, EPA AirNow surface monitor AQI/concentration feeds, or Copernicus CAMS aerosol/PM2.5 forecasts and reanalyses.

## Prerequisites

- `pyshp` (`shapefile`) + `zipfile` for NOAA HMS Shapefiles; `eccodes` or `cfgrib` + `numpy` for HRRR-Smoke GRIB2 messages.
- API registration keys when querying authenticated APIs (`NASA FIRMS` `MAP_KEY`, `EPA AirNow` API key, or `Copernicus ADS` token).
- Reference [smoke and air-quality sources](references/smoke-aq-sources.md), [smoke and air-quality Python recipes](references/smoke-aq-recipes.md), [fire weather and danger indices](../fire-weather-and-danger-indices/SKILL.md) (for SPC Fire Weather outlooks, CWFIS FWI fuel codes, and NIFC WFIGS fire perimeters), and [NOAA OSPO HMS product docs](https://www.ospo.noaa.gov/products/land/hms.html).

## Instructions

1. **Resolve physical quantity and altitude before choosing a product.**
   - **Breathing-height / surface smoke exposure:** Use surface monitors (**EPA AirNow**) or HRRR-Smoke **`:MASSDEN:8 m above ground:`** (`kg/m³`, multiply by `1e9` for `µg/m³`).
   - **Column / lofted smoke plume:** Use **NOAA OSPO HMS** visible polygons (qualitative plume outline across daylight geostationary imagery) or HRRR-Smoke **`:COLMD:entire atmosphere (considered as a single layer):`** (`kg/m²`) and **`AOTK`**. Never equate HMS `Light`/`Medium`/`Heavy` labels or `COLMD` directly to surface regulatory PM2.5.
   - **Active burning heat sources:** Use **NASA FIRMS** (VIIRS/MODIS hotspots & FRP in MW); absence of a FIRMS pixel under thick cloud or dense canopy does not prove absence of smoke.
2. **Fetch NOAA OSPO HMS Smoke Polygons cleanly.**
   - List ``https://satepsanone.nesdis.noaa.gov/pub/FIRE/web/HMS/Smoke_Polygons/Shapefile/<YYYY>/<MM>/`` (for example, the verified [December 2026 HMS Shapefile directory](https://satepsanone.nesdis.noaa.gov/pub/FIRE/web/HMS/Smoke_Polygons/Shapefile/2026/12/)) and download `hms_smoke<YYYYMMDD>.zip`.
   - Check feature count before assuming an empty day: same-day archives queried early in UTC often contain a valid zero-feature shapefile (`927 bytes` verified on Dec 8, 2026 at 13:53Z) before daytime analyst updates arrive; inspect previous day (`YYYYMMDD - 1d`) to distinguish no-smoke days from incomplete analyst cycles.
   - Read `.prj` (`GCS_WGS_1984`) and DBF fields (`Satellite`, `Start` `YYYYDDD HHMM`, `End`, `Density`). Remember overlapping polygons from multiple satellites/hours are common and should be dissolved or prioritized carefully rather than summed naively.
3. **Subset HRRR-Smoke GRIB2 via `.idx` HTTP Range requests.**
   - Verify active mirror availability before fetching: on Dec 8, 2026, **Google Cloud Storage** (`https://storage.googleapis.com/high-resolution-rapid-refresh/`) and **NOAA NOMADS** (`https://nomads.ncep.noaa.gov/pub/data/nccf/com/hrrr/prod/`) both served live `hrrr.YYYYMMDD/conus/hrrr.tHHz.wrfsfcfFF.grib2.idx` and byte ranges (`206`), whereas anonymous S3 listing on `https://noaa-hrrr-pds.s3.amazonaws.com/` returned zero keys.
   - Match exact `.idx` entries `:MASSDEN:8 m above ground:` and `:COLMD:entire atmosphere (considered as a single layer):`, read byte offsets `[start, next_start - 1]`, and issue `Range: bytes=start-end`.
   - **Check GRIB2 Section 4 triplets when decoding with ecCodes/cfgrib:** Standard ecCodes tables report `shortName='unknown'`, `name='unknown'`, `units='unknown'`, `paramId=0` for HRRR `MASSDEN` (`centre='kwbc'`, `discipline=0`, `parameterCategory=20`, `parameterNumber=0`, `tablesVersion=2`, `localTablesVersion=1`, `scaledValueOfFirstFixedSurface=8`). Rely on `.idx` metadata plus verified Section 4 IDs and convert `MASSDEN` from `kg/m³` to `µg/m³` (`× 1e9`).
4. **Route surface monitor, fire hotspot, and global CAMS requests.**
   - Use [EPA AirNow API docs](https://docs.airnowapi.org/) for surface PM2.5 / Ozone AQI (distinguish concentration `µg/m³` from AQI score and raw vs. NowCast), [NASA FIRMS API](https://firms.modaps.eosdis.nasa.gov/api/) (`MAP_KEY`) for active thermal detections, and [Copernicus ADS](https://ads.atmosphere.copernicus.eu/) for global CAMS smoke/aerosol fields outside the HRRR CONUS/Alaska domain.

## Example

**Request:** Compare NOAA HMS smoke polygons (`Dec 7–8, 2026`) with NOAA HRRR-Smoke surface `MASSDEN` on December 8, 2026 (`13Z` run, `f01` valid `14Z`).

1. **OSPO HMS Shapefiles:**
   - `hms_smoke20261208.zip` (`927 bytes` at `13:53Z`) had `features=0` (`Satellite/Start/End/Density` schema ready prior to daytime analyst updates).
   - `hms_smoke20261207.zip` (`50,153 bytes`, `SHA-256 9748ba0d...`) decoded **`105` polygons** (`Light: 64`, `Medium: 37`, `Heavy: 4`), `bbox=(-126.524, 9.348, -78.076, 46.902)`, `sample[0]={'Satellite': 'GOES-WEST', 'Start': '2026341 1300', 'End': '2026341 1600', 'Density': 'Light'}`.
2. **HRRR-Smoke (GCP + NOMADS verified identical `978,327`-byte subset):**
   - Parsed `.idx` line `76:50295071:d=2026120813:MASSDEN:8 m above ground:1 hour fcst:` (plus lines `108` `AOTK` and `109` `COLMD` over `entire atmosphere (considered as a single layer)`).
   - Fetched `Range: bytes=50295071-51273397` (`206`, `SHA-256 f4f1f471adfd6a2220b0f858658c8f500797abca42cc8b2736b44bb0d7391d77`).
   - Decoded via `eccodes`: Lambert grid `(1059, 1799)` (`1,905,141` cells), `discipline=0, category=20, number=0`, `min=1.039e-25`, **`max=2.098e-07 kg/m³` (`209.812 µg/m³`)**, `valid_time=2026-12-08T14:00:00Z`.

See [smoke and air-quality Python recipes](references/smoke-aq-recipes.md) for runnable HMS GeoJSON intersection, HRRR-Smoke `.idx` / `MASSDEN` scaling, and AirNow auth-guard helpers.

## Limitations

- NOAA OSPO HMS polygons reflect human visual interpretation of sunlit visible satellite imagery only (nighttime/cloud-obscured smoke is missing, and tier midpoints `5/16/27 µg/m³` are approximations, not regulatory surface `PM2.5`).
- `noaa-hrrr-pds.s3.amazonaws.com` returned an empty listing on Dec 8, 2026; check GCP (`storage.googleapis.com/high-resolution-rapid-refresh`) or NOMADS before scripting AWS S3 paths.
- NASA FIRMS, EPA AirNow, and Copernicus CAMS ADS APIs require user API keys/accounts for automated retrieval.
