---
name: noaa-mrms-products
description: Retrieve and verify NOAA MRMS gridded radar mosaics and multisensor precipitation estimates in GRIB2. Use for CONUS, Alaska, Hawaii, Caribbean, or Guam reflectivity, QPE Pass 1/Pass 2, and coverage masks.
metadata:
  source: self
  source_type: self
  risk: safe
---

# NOAA MRMS products

## Overview

The NOAA Multi-Radar Multi-Sensor (MRMS) system produced by NSSL and NCEP distributes high-resolution gridded radar reflectivity mosaics, derived severe-weather fields, categorical precipitation flags, and multisensor quantitative precipitation estimates (QPE) across U.S. radar domains. Public operational rolling files are served over HTTPS by NCEP, and a historical archive from October 2020 onward is hosted without authentication on AWS under the NOAA Open Data Dissemination (NODD) program as U.S. public-domain data. [NOAA MRMS data access](https://www.nssl.noaa.gov/projects/mrms/MRMS_data.php) · [NOAA MRMS product tables](https://www.nssl.noaa.gov/projects/mrms/operational/tables.php) · [NOAA MRMS AWS registry](https://registry.opendata.aws/noaa-mrms-pds/)

## When to Use

Use this skill for a gridded U.S. radar reflectivity composite, precipitation-type grid, or gauge-adjusted multisensor QPE depth across `CONUS`, `ALASKA`, `HAWAII`, `CARIB`, or `GUAM`. For single-radar polar moments or velocity, use [NEXRAD Level II](../nexrad-level-ii/SKILL.md) or [Level III](../nexrad-level-iii/SKILL.md).

## Prerequisites

Resolve the target domain, UTC time or accumulation window, and required physical quantity. Use an S3 or HTTPS client, gzip decompression, and a GRIB2 decoder such as ecCodes or `cfgrib`. Confirm product identifiers, missing/no-coverage codes, and units in the operational MRMS tables before decoding. [NOAA MRMS product tables](https://www.nssl.noaa.gov/projects/mrms/operational/tables.php)

## Instructions

1. Choose the domain and product matching the measurement:
   - Use `MergedBaseReflectivityQC_00.50` or `SeamlessHSR` for quality-controlled reflectivity in dBZ.
   - Use `RadarOnly_QPE_01H` for radar-only hourly rainfall depth, `MultiSensor_QPE_01H_Pass1` for lower-latency (~20–60 min) gauge-adjusted depth, or `MultiSensor_QPE_01H_Pass2` for fuller (~60–120 min latency) QC gauge bias correction.
   - Use `PrecipFlag` for categorical precipitation type and apply categorical resampling if reprojecting.
2. Select the delivery route for the date. Use NCEP's rolling operational directory (for example, [NCEP operational MultiSensor_QPE_01H_Pass2](https://mrms.ncep.noaa.gov/data/2D/MultiSensor_QPE_01H_Pass2/)) for immediate recent files, or list the keyless S3 bucket `s3://noaa-mrms-pds` (`us-east-1`, October 2020–present) under `<DOMAIN>/<PRODUCT>/<YYYYMMDD>/`. Check the filename timestamp, which marks the valid time or interval end for hourly QPE.
3. Decompress the `.grib2.gz` object before passing it to a GRIB2 decoder. Because MRMS uses local NSSL GRIB2 table entries, verify the field identity and units against the product table (`cfgrib` commonly labels the variable `unknown`). Handle `0–360°` longitudes explicitly when indexing or aligning with `-180°` to `180°` grids.
4. Mask product-specific negative control codes (such as `-3` for no coverage in QPE grids and `-99` or `-999` missing/no-coverage flags defined in the MRMS tables) before summing or averaging. Keep valid `0` mm accumulations and valid negative dBZ reflectivity distinct from masked cells.
5. Report the producer, domain, exact product name and pass, S3 key or URL, valid time or accumulation window, units, spatial handling, and any masked or missing coverage.

## Example

List and verify an hourly `MultiSensor_QPE_01H_Pass2` object and a `MergedBaseReflectivityQC_00.50` object from `s3://noaa-mrms-pds` for `CONUS` on December 8, 2026. The [MRMS access and verification notes](references/mrms-access.md) record the checked S3 keys, GRIB2 parameter numbers, and decoded masks, and [NOAA MRMS Python recipes](references/mrms-recipes.md) cover S3 XML listing, gzip decompression, sentinel masking, and `0–360°` domain indexing.

## Limitations

The `noaa-mrms-pds` archive begins in October 2020; earlier MRMS historical cases require NCEI or external research archives. Pass 1 and Pass 2 QPE have different latencies and gauge densities, and local GRIB2 parameter tables may require explicit variable mapping when using generic decoders.
