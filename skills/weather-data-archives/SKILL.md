---
name: weather-data-archives
description: Locate historical weather observations, radar volumes, satellite granules, and model/reanalysis records across major national and global repositories (NOAA NCEI, NOAA CLASS, NOAA NODD, IEM MTArchive, NCAR Data/EOL, UK CEDA, ECMWF/Copernicus CDS, DWD CDC, NASA GES DISC, NCI THREDDS, EUMETSAT Data Store). Use when matching a date and data type to rolling buffers vs permanent archives and recording provenance.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Weather data archives

## Overview

Operational weather feeds usually retain only hours to months of data before rotating off public servers, whereas permanent meteorological archives preserve decades of observations under distinct versioning, reprocessing tiers, and delivery mechanisms (direct cloud/HTTP object stores, THREDDS/OPeNDAP subsets, or asynchronous order-staging queues). Choosing the wrong tier leads to 404 failures on expired operational links or unflagged mixes of preliminary and reprocessed records. [NOAA NCEI Access](https://www.ncei.noaa.gov/access) · [NOAA NODD on AWS](https://registry.opendata.aws/collab/noaa/)

## When to Use

Use this skill when searching for historical weather data older than an operational rolling window (more than ~2–180 days old), comparing bulk institutional archives for a multi-year period, or verifying whether a specific dataset requires direct download versus asynchronous order staging or free portal registration. For real-time operational routing, use the domain-specific discovery skills ([radar product discovery](../radar-product-discovery/SKILL.md), [satellite product discovery](../satellite-product-discovery/SKILL.md), [weather observation fetching](../weather-observation-fetching/SKILL.md), or [weather model runs](../weather-model-runs/SKILL.md)).

## Prerequisites

Resolve the measurement family (radar, station, sounding, satellite, NWP forecast, or reanalysis), geographic footprint, exact UTC time span, and required latency/QC tier (real-time rolling vs permanent curated archive). See [archive retrieval recipes](references/archive-retrieval-recipes.md) for Python directory crawlers, `cp1252` CDC catalog decoders, and TAR/CSV.GZ integrity checks.

## Instructions

1. **Distinguish rolling operational buffers from permanent archives:**
   - **Short rolling buffers** (hours to days/months): NOAA NOMADS (days), NCEP MRMS operational HTTPS (~24–48 h), CHMI CZRAD (~3.5 days), DMI Open Data (180 days), ECCC GeoMet radar layers (3 hours), UK Met Office AWS Global Deterministic (2 years).
   - **Permanent / multi-year public cloud & HTTP archives:** [NOAA NODD on AWS](https://registry.opendata.aws/collab/noaa/) (NEXRAD Level II/III, GOES-R, JPSS, MRMS from Oct 2020, GFS/GEFS/HRRR), [IEM Archive](https://mesonet.agron.iastate.edu/archive/) & [IEM MTArchive](https://mtarchive.geol.iastate.edu/) (historical MRMS, NCEP/NWS products, radar mosaics), [NOAA NCEI `pub/data/`](https://www.ncei.noaa.gov/pub/data/) (GHCNh, GHCNd, ISD, IGRA, Storm Events), [DWD Climate Data Center (CDC)](https://opendata.dwd.de/climate_environment/CDC/) (station records, RADOLAN/RADKLIM), and [Australia NCI THREDDS](https://thredds.nci.org.au/thredds/catalog.html) (`rq0` AURA/Rainfields, `ob53` BARRA2).
   - **Registered / order-staged archives:** [NOAA CLASS](https://www.class.noaa.gov/) (satellite/model tape & staging orders), [NCAR Data (`data.ucar.edu`)](https://data.ucar.edu/) & [NCAR EOL Archive](https://data.eol.ucar.edu/), [UK CEDA Archive](https://archive.ceda.ac.uk/) (MIDAS, NIMROD), [ECMWF Archive](https://www.ecmwf.int/en/forecasts/datasets/archive-datasets) & [Copernicus CDS](https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels) (ERA5, CERRA), [NASA GES DISC](https://disc.gsfc.nasa.gov/) (IMERG, MERRA-2, GPM DPR), and [EUMETSAT Data Store](https://data.eumetsat.int/) (MTG, MSG, Metop).
2. **Verify dataset start dates, schema breaks, and processing versions:**
   - Check archive epoch boundaries before batching multi-year queries (for example, AWS `noaa-mrms-pds` starts Oct 2020 while IEM MTArchive holds earlier NCEP MRMS files; `StormEvents` covers 1950+ for tornadoes, 1955+ for wind/hail, and 1996+ for all event types; `GHCNh` supersedes legacy ISD while preserving station crosswalks).
   - Distinguish **preliminary/near-real-time** releases (such as ERA5T or IMERG Early/Late) from **final/reprocessed** versions (`BARRA2`, `JRA-3Q`, ERA5 final, IMERG Final).
3. **Preserve download provenance and check reuse terms:**
   - Record the repository name, collection/dataset identifier, exact URL or S3 key, retrieval timestamp, byte size, SHA-256 checksum, and license/attribution (for example, U.S. public domain vs CC BY 4.0 vs CC BY-NC 4.0 vs non-commercial `JRA-3Q`).
   - Use bounded retries and verify completeness (decompression, tar/zip integrity, or NetCDF/HDF5 headers) before caching.
4. **Report archive boundaries and gaps:** Clearly state when a requested historical date falls outside a cloud mirror's retention window and specify the institutional order-based archive fallback.

## Example

Verify historical archive availability across IEM MTArchive (`2024/05/21/mrms/ncep/`), DWD CDC daily historical climate station directories (`1,285` station zips), and NOAA NCEI Storm Events CSV archives (`327` `.csv.gz` files spanning `1950–2026`). See [archive directories and verified checks](references/archive-directories.md) for catalog matrix and checks, and [archive retrieval recipes](references/archive-retrieval-recipes.md) for Python crawlers and manifest decoders.

## Limitations

Order-based archives (NOAA CLASS, ECMWF MARS, Copernicus CDS queues) do not return instantaneous HTTP payloads and require asynchronous job polling with registered credentials. Cloud mirrors do not guarantee identical historical start dates across every variable or domain, and legacy directory schemas or file formats (such as pre-2007 vs post-2007 datasets) frequently change across multi-decade runs.
