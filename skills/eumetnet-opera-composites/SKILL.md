---
name: eumetnet-opera-composites
description: Retrieve and verify EUMETNET OPERA weather radar mosaics via MeteoGate. Use for CIRRUS reflectivity, NIMBUS rain rate or hourly depth, and the historical ODYSSEY archive.
metadata:
  source: self
  source_type: self
  risk: safe
---

# EUMETNET OPERA composites

## Overview

OPERA publishes numerical radar composites across participating European networks. Select CIRRUS `DBZH` for maximum reflectivity in dBZ, NIMBUS `RATE` for surface rain rate in mm/h, or NIMBUS `ACRR` for one-hour precipitation depth in mm. Historical requests use the ODYSSEY-era composite archive (2012–present, request-based access), whose product geometry and methods differ from the live CIRRUS/NIMBUS products. [EUMETNET Open Radar Data overview](https://eumetnet.github.io/openradardata-documentation/1-ORD-API-overview/)

## When to Use

Use this skill for a European cross-border weather radar map or a quantitative value on an OPERA composite. For radial velocity or an individual tilt, check the source operator's polar scans or the authorized single-site coverage in Open Radar Data (ORD).

## Prerequisites

Identify the requested area or point, UTC observation time or accumulation bounds, and the desired quantity. Use access to the ORD API or the published archive and an ODIM HDF5 or GeoTIFF reader. MeteoGate allows limited anonymous queries and documents API keys for higher limits. [ORD access guide](https://eumetnet.github.io/openradardata-documentation/2-ORD-API-discovering-and-accessing-data/)

## Instructions

1. Query OPERA's ORD location `0-20010-0-OPERA` with the product quantity and a bounded UTC range. Use the current rolling cache for recent data (24 hours on MeteoGate and the `openradar-24h` store; older queries return `HTTP 204`) and the request-based composite archive for older dates. Select and verify the downloadable ODIM or GeoTIFF object linked by the service.
2. For hourly `ACRR`, query by the **start** of the requested hour. The object name carries the **end** time. Confirm both bounds from the file before reporting the depth. For an instantaneous frame, confirm the exact product and observation time.
3. Read the file's projection, grid orientation, scale, offset, masks, and available quality layers. In ODIM, test `nodata` and `undetect` before scaling. Check the requested point or area for coverage. Preserve units and cite EUMETNET under the composite's CC BY 4.0 terms.
4. Report the producer, processing stream, requested and actual time or interval, quantity, units, source object, and coverage status. For comparisons, use compatible physical quantities and account for differences in composite methods, gauge adjustment, and grid geometry.

## Example

For “Get the precipitation depth over the Alps from 01:00 to 02:00 UTC,” query `ACRR` at 01:00 UTC and match the returned object and its metadata to the requested hour. The [OPERA access and validation notes](references/opera-access.md) show a checked hourly lookup and its two timestamps, and [OPERA composite Python recipes](references/opera-recipes.md) provide executed ORD query, HDF5, and LAEA workflows.

## Limitations

Verify actual coverage for the requested location and date. Historical archive access is request-based through EUMETNET OPERA, and ODYSSEY-era composites differ from live products in cadence, coverage cap, and quality layers — never difference the eras without noting the production change. Single-site volumes and nationally published products have their own availability and terms.
