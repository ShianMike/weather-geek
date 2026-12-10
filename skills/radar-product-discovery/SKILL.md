---
name: radar-product-discovery
description: Find and verify a weather radar product for a place and time. Use for native sweeps, reflectivity or velocity, composite grids, rainfall rates or depths, and map imagery.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Radar product discovery

## When to Use

Use this skill when the provider or product is still unknown, or when you need to verify that a radar data route serves the required quantity and interval.

## Choose the measurement

1. Resolve the area, UTC time or interval, and intended use. For a single-radar request, include the network and native site code if known. For mobile or field-campaign radars (`RaXPol`, `DOW6–8`, `COW`, `PX-1000`), use [mobile research radars](../mobile-research-radars-raxpol-dow/SKILL.md).
2. Identify the actual quantity. Pick a sweep and moment for native reflectivity or velocity. For a composite, check how the producer combines observations, such as column maximum or lowest usable scan. For rain, choose between instantaneous rate and accumulated depth, and check whether gauges are used for adjustment.
3. Use the producer's product code, processing level, and format for the requested version. Keep the tilt, height or vertical selection rule, units, coverage masks, and observation or accumulation interval where supplied.

## Verify access

- Check the operator's catalog and archive for the requested date. Record whether the route yields a viewer or image, numeric grid, or native sweep or volume. A rendered layer may meet a visualization request. Quantitative work needs a documented numeric representation.
- Confirm the requested product is present in that route. A site inventory, API listing, or archive landing page establishes discovery. A verified item or representative response establishes access for that product and time. For a mosaic, identify cross-border contributions and known gaps if documented.
- Record the conditions for live and historical access, authentication or requests, and reuse. If only an image is accessible, share its time and source as a display and explain what evidence a numeric answer still needs.

## Report

Give the producer, product ID, quantity and units, observation interval, access type, and exact object or layer where available. Indicate whether retrieval was verified and where coverage or availability is uncertain.

## Example

Find a one-hour radar rain total from a provider's map and data catalog. Select a numerical depth product for the hour and verify object access. [Radar product routes](references/product-routes.md) · [Radar product discovery Python recipes](references/discovery-recipes.md)

## Limitations

An inventory can list a product outside its retention or coverage window. Confirm the requested place and time using the actual product route.
