---
name: eumetsat-meteosat-imagery
description: Retrieve and verify EUMETSAT Meteosat geostationary imagery and lightning products over Europe, Africa, and the Indian Ocean. Use for MTG FCI chunked NetCDF4, MTG LI flashes, MSG SEVIRI, calibration, and fixed-grid navigation.
metadata:
  source: self
  source_type: self
  risk: safe
---

# EUMETSAT Meteosat imagery

## Overview

EUMETSAT distributes geostationary imagery and lightning observations from Meteosat Third Generation (MTG-I at 0°) and Meteosat Second Generation (MSG at 0° and Indian Ocean Data Coverage) through the EUMETSAT Data Store and EUMDAC client. MTG Flexible Combined Imager (FCI) Level 1c scenes are packaged as chunked NetCDF4 files (~40 geographic body chunks plus a trailer), MTG Lightning Imager (LI) Level 2 supplies optical lightning flashes, and MSG SEVIRI Level 1.5 provides historical continuity and Indian Ocean coverage. [EUMETSAT Data Store](https://data.eumetsat.int/) · [MTG FCI Level 1c guide](https://user.eumetsat.int/resources/user-guides/mtg-fci-level-1c-data-guide) · [EUMETSAT Data Store FAQ](https://user.eumetsat.int/resources/user-guides/frequently-asked-questions-for-data-store)

## When to Use

Use this skill for calibrated geostationary radiances, visible reflectance, infrared brightness temperatures, or space-based lightning flashes over Europe, Africa, the Atlantic, or the Indian Ocean. For the Asia-Pacific or Americas disks, use [Himawari AHI](../himawari-ahi/SKILL.md) or [GOES ABI imagery](../goes-abi-imagery/SKILL.md).

## Prerequisites

Resolve the target point or area, UTC time window, platform period (MTG versus MSG), and physical quantity. Use a free EUMETSAT Earth Observation Portal account with EUMDAC or Data Store credentials (never log tokens or credentials), plus a Meteosat-capable reader such as Satpy (`fci_l1c_nc` or `seviri_l1b_native`) or a CF/geostationary-aware NetCDF4 tool. [EUMDAC guide](https://user.eumetsat.int/resources/user-guides/eumetsat-data-access-client-eumdac-guide) · [MTG LI Level 2 guide](https://user.eumetsat.int/resources/user-guides/mtg-li-level-2-data-guide)

## Instructions

1. Select the platform, receiving position, and collection ID for the requested date and quantity:
   - Use `EO:EUM:DAT:0662` (MTG FCI Level 1c FDHSI, 16 channels `0.4–13.3 µm` at 1 km VIS/NIR and 2 km IR, 10-minute full-disc cycle `[-79, 79]` to `[79, -79]`) for full-spectrum MTG-I imagery, or `EO:EUM:DAT:0665` (HRFI) for 0.5–1 km high-resolution channels (`VIS 0.6 µm`, `NIR 2.2 µm` at 0.5 km; `IR 3.8 µm`, `IR 10.5 µm` at 1 km; same `[-79, 79]` to `[79, -79]` footprint).
   - Use `EO:EUM:DAT:0691` (MTG LI Level 2 Lightning Flashes, 0° disc) for optical lightning detections over Europe, Africa, and adjacent oceans.
   - Use `EO:EUM:DAT:MSG:HRSEVIRI` (MSG SEVIRI Level 1.5, 0° disc `[-79, 81]` to `[79, -81]`, 15-minute cycle) for pre-MTG historical requests, or `EO:EUM:DAT:MSG:HRSEVIRI-IODC` (`[-22, 67.5]` to `[113, -67.5]`) for Indian Ocean coverage.
2. Query the EUMETSAT Data Store via EUMDAC for the bounded UTC sensing interval. For FCI Level 1c, avoid fetching all ~40 chunks when only a single site or region is needed: identify the south-to-north body chunks covering the target latitude band or use Data Store / Data Tailor subsetting.
3. Preserve the collection ID, product sensing start/end times, platform, channel name, and chunk identifiers. Apply calibration once: distinguish raw counts, radiance, solar reflectance (check solar zenith angle and daylight), and infrared brightness temperature in kelvin.
4. Use the product's native geostationary fixed-grid projection (`geos`) to map latitude and longitude to pixel indices. Inspect quality and validity masks, and keep off-disc coordinates and missing chunks distinct from valid observations. Attribute EUMETSAT under the collection's Data Policy terms.
5. Report the platform, collection ID, channel or product level, exact sensing bounds, selected chunk(s) or format, target coordinates, calibrated value with units, and data quality status.

## Example

Plan a nighttime MTG FCI thermal infrared brightness-temperature check over Central Europe or West Africa using `EO:EUM:DAT:0662`, identifying the UTC slot, target chunk subset, calibration units, and off-disc masking check. See [Meteosat access and collection notes](references/meteosat-access.md) and [Meteosat decode and metadata recipes](references/meteosat-recipes.md).

## Limitations

Data Store downloads require registered EUMETSAT credentials, and authenticated rolling retention versus archive restoration depends on collection and service status. Full-disc MTG FCI products are large (~40 body chunks per slot); select only the needed chunks or subsets and verify geolocation near the limb.
