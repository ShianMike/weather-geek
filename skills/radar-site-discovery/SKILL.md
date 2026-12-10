---
name: radar-site-discovery
description: Identify weather radar sites and verify usable coverage for a place and time. Use for antenna coordinates, nearest radar, site codes, inventory records, and cross-border coverage.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Radar site discovery

## When to Use

Use this skill when the request starts with a radar name, alias, region, or point near one or more possible antennas.

## Resolve the station or area

1. Resolve the request to a station name or code, geographic point, or area. For historical coverage, also record the date. Search adjoining countries when radar footprints cross the border.
2. Start with the radar operator's inventory. Record the operator, native site code, published label, physical antenna location, coordinates and datum, and any operating dates. Keep the network scope on IDs. Include antenna elevation and its reference when published.
3. Verify that the record is a weather radar. City labels, airports, surface stations, and wind profilers can have similar names. Check relocations, replacement dates, and current service notices before using a dated inventory.

## Rank and verify coverage

- Rank candidate antennas by geodesic or approximate great-circle distance. State the distance method and treat the ranking as a shortlist. A map showing nominal range establishes the candidate footprint.
- For the requested product and time, check availability, usable elevation, beam height above the target, terrain blockage, and documented blind sectors when possible. Keep confirmed observations and estimated visibility distinguishable.
- For a composite, identify the network footprint and gaps for the requested scan time. List participating radars only when the producer provides that lineage.

## Report

For each candidate, give the antenna location, operator and code, sourced coordinates, distance if relevant, and what confirms the coverage or leaves it uncertain. Include the source inventory date when available.

## Example

Find radars that could observe a point near Berlin. Check antenna positions, directional coverage, and whether the requested product and scan exist. [Operator directories](references/operator-directories.md) · [Radar site discovery and geometry Python recipes](references/site-discovery-recipes.md)

## Limitations

Distance and nominal range provide a shortlist. Terrain, beam height, network status, and product availability determine usable coverage.


See also [Coverage and cross-border mountainous case checks](references/coverage-and-crossborder.md).