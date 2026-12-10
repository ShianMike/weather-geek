---
name: dwd-radar-products
description: Choose and verify German weather radar data from DWD Open Data. Use for site sweeps, the HX reflectivity mosaic, RADOLAN observations, RADVOR nowcasts, or RADKLIM archives.
metadata:
  source: self
  source_type: self
  risk: safe
---

# DWD radar products

## Overview

Deutscher Wetterdienst (DWD) publishes German radar data through its public Open Data directories. Individual polar sweeps, national reflectivity composites, precipitation analyses, and forecasts each have their own product identifiers and time conventions. [DWD radar directories](https://opendata.dwd.de/weather/radar/)

## When to Use

Use this skill to pick a German radar product, verify that an object is public for the requested time, and identify its encoding. For hourly gauge-adjusted precipitation depth, select RADOLAN RW and use its accumulation metadata.

## Prerequisites

Resolve the location, UTC time or interval, and physical quantity. For a single-site request, identify the DWD site and desired elevation or scan type. Use the reader for the file's declared format and version.

## Instructions

1. Select the DWD route by quantity. Use `sites/` for polar moments, `composite/hx/` for the German reflectivity composite, `radolan/` for quantitative precipitation analyses, and the matching RADVOR product route for a radar nowcast. Use the Climate Data Center for historical or reprocessed precipitation products.
2. Pick a dated object and verify the site or composite ID, observing interval, and product type inside the file. DWD may deliver a moment and elevation in separate single-sweep files. When reconstructing a volume, match the site, volume reference time, scan mode, and sweeps, and report any missing moments.
3. Decode fields and masks according to the declared ODIM version or DWD binary specification. Check gain, offset, native CRS and cell orientation. For nowcasts, keep the issued time, forecast lead, and valid interval separate. For analyses, confirm that the reported depth matches the intended window.
4. Report the quantity, product ID, actual time bounds, source URL or archive member, units and coverage status. Record the terms for the selected collection and cite DWD.

## Example

For “Get a numeric German radar reflectivity map,” retrieve an HX object for the requested time and verify its `DBZH` grid and units. The [DWD product routes and checks](references/dwd-open-radar.md) provide a checked HX sample and the links to the other product families, and [DWD radar Python recipes](references/dwd-radar-recipes.md) provide executed HDF5/TAR decoding and sweep-sorting workflows.

## Limitations

The operational directories and climate archives have distinct coverage and retention. Confirm what period is available for the selected product.
