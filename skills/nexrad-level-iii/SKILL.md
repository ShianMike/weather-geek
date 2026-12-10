---
name: nexrad-level-iii
description: Locate and decode NEXRAD Level III products by site, time or code. Use for digital reflectivity, velocity, rainfall, hydrometeor classes, and storm attributes.
metadata:
  source: self
  source_type: self
  risk: safe
---

# NEXRAD Level III

## When to Use

Use this skill for a generated NEXRAD message identified by site and product code or WMO header.

## Instructions


1. Resolve the site, UTC window, and product. Level III includes packaged base fields such as digital reflectivity and derived products such as precipitation estimates. Confirm the product code, tilt or layer, processing version, units, and accumulation window where applicable.
2. Find the archive or operational route that carries the product. Match the data feed's site naming convention and actual file prefix against its listing. Keep the volume start time, product generation time, and data interval in separate fields. [NOAA Level III product catalog](https://www.ncei.noaa.gov/access/metadata/landing-page/bin/iso?id=gov.noaa.ncdc%3AC00708) · [NWS operational distribution](https://www.weather.gov/tg/rpccds)
3. Use a Level III decoder that supports the product's packet layout. Inspect the product-description and symbology blocks, then select the relevant radial array, grid, or feature packet. Use the corresponding RPG-to-Class-1-User specification for resolution, coordinate conventions, scale, classes, and special codes. Check whether the reader already mapped digital codes to values. [Radar Operations Center interface documents](https://www.roc.noaa.gov/interface-control-documents.php)
4. Preserve the product's missing, below-threshold, and range-folded codes when distinguishable. Check whether a rendered image, a digital sample, and a feature packet answer different questions. Preserve the original product and confidence fields for derived detections.

## Verify and report

Confirm the decoded product and station against the header and archive. Verify at least one scaled value or class and the product time and coverage, then report the exact object, units, geometry, and limitations.

## Example

Resolve a Level III digital reflectivity product, then compare a decoded value and product time with its message metadata. [Level III archive check](references/level-iii-sample.md) · [NEXRAD Level III Python recipes](references/level-iii-recipes.md)

## Limitations

Packet layouts, units and special codes vary by product. Select a decoder that supports the actual message.
