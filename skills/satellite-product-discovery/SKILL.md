---
name: satellite-product-discovery
description: Identify weather satellite products by area and UTC time. Use to find a mission, band, sector, scan or overpass, and its native data or imagery route.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Satellite product discovery

## When to Use

Use this skill when the mission, instrument, or collection for the requested measurement and footprint still needs to be chosen.

## Instructions


1. Resolve the location or geographic area, UTC time or window, and intended measurement. Choose the needed quantity, such as visible reflectance, thermal brightness temperature, lightning detections, or estimated precipitation depth. Consider daylight requirements for solar bands.
2. Check the platform operating on that date and the sensor that produces the quantity. Confirm a geostationary sector footprint or a polar orbit swath intersecting the area during the window. Use file-supplied scan times or granule intervals and check whether the point falls within the coverage.
3. Identify the collection, processing level, band, resolution, and product version where documented. Determine whether you need native data, a derived retrieval, or a rendered image. For swaths, confirm the matching geolocation and quality files when they are separate.
4. Locate the exact object or collection entry. Check live and archive access, bounds, latency and continuity, and terms. If proposing the closest scan or different mission, state its actual time, footprint, and differences relevant to the request.

Return the platform, product and data route, identifiers and interval, intended units, and any coverage or availability limit.

## Example

Find calibrated infrared imagery covering a named point at night. Check the active full-disk footprint, date-aware spacecraft handoff, and viewing zenith angle via [global GEO mission selector](references/global-mission-routing.md) (or escalate to polar swaths above `~70°` VZA), compute routing and bitmask checks with [discovery and VZA routing Python recipes](references/discovery-routing-recipes.md), and resolve an exact object in [Mission and provider routes](references/mission-catalogs.md).

## Limitations

Geostationary disks have finite footprints and polar swaths have gaps between overpasses. Verify coverage and actual scan time before selecting an image.
