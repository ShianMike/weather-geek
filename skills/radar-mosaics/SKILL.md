---
name: radar-mosaics
description: Interpret or build a weather radar mosaic. Use for reflectivity or precipitation composites, overlap selection, projection, beam height, and missing coverage.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Radar mosaics

## When to Use

Use this skill to interpret a producer's compositing rule or combine contributions from several radars on a common grid.

## Define the composite

1. State the intended quantity and vertical or temporal selection rule. Examples include maximum reflectivity in a column, reflectivity from the lowest usable beam, surface rain rate, or accumulated depth. Choose a published composite if it provides the requested definition and coverage.
2. For a published mosaic, verify the producer's method, grid, time window, coverage and quality fields, and available source lineage. Record the exact product and interval before drawing conclusions from a displayed layer.

## Build and check a composite

1. Select source scans with a stated time window and maximum age. Apply the relevant quantity, quality, and geometry rules to each input. Retain per-radar scan times, blockage, beam-height estimates, and missing areas, where available.
2. Define a target CRS, extent, resolution and grid alignment. Pick a reprojection or resampling method appropriate to the quantity. For an area-mean reflectivity factor, convert to linear reflectivity before averaging and convert back to dBZ for display. For a maximum, a direct maximum in dBZ preserves the ordering. Use a suitable area-aware method when conserving precipitation depth integrated over an area.
3. Define one overlap rule consistent with the requested product. Filter unusable coverage before comparing overlapping contributors. A lowest-usable-beam product ranks usable beam heights. A column-maximum product selects a maximum over its declared vertical and time bounds. Preserve the selected radar for winner-based mosaics or the contribution rule for blends.
4. Compare a pixel supplied by one radar, an overlap pixel, and a gap. Check placement against known geography, and test that absent or stale inputs show up in coverage or status. Keep valid zeros distinguishable from no coverage.

Report the quantity and units, time window, projection and resolution, source radars when known, overlap rule, and the remaining gaps.

## Example

Compare a maximum-reflectivity mosaic with a lowest-usable-beam mosaic at a shared cell, then verify a coverage gap. [Composite examples and checks](references/composite-methods.md) · [Radar mosaic Python recipes](references/mosaic-recipes.md)

## Limitations

Published mosaics may omit per-radar scan times or contributor lineage. Report the metadata needed to interpret overlap or stale inputs.
