---
name: radar-satellite-comparison
description: Align radar and satellite observations for a verified overlay or rainfall comparison. Use for actual scan times, shared coverage, parallax, and radar beam height.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Radar and satellite comparison

## When to Use

Use this skill to compare a storm feature, align imagery, or compare compatible radar and satellite rainfall estimates.

## Instructions


1. Define the comparison. Decide whether the goal is a feature overlay, a time sequence, or a quantitative comparison of matching precipitation estimates. Record each product's quantity, units, footprint, vertical sense, and retrieval version.
2. Match actual observation times. Use satellite scan or row times and radar ray, sweep, or mosaic times when available. For accumulation products, match interval bounds. State the allowed offset, report the actual offset, and flag stale or unmatched periods.
3. Align locations on a documented common grid or compare in a common geographic coordinate system. Match the supported spatial scale. Carry the source masks and resample flag fields with a categorical method.
4. Assess viewing geometry before interpreting displacement. Geostationary imagery of tall clouds can have parallax that depends on viewing angle and height. Radar samples along a beam whose altitude varies with range and elevation. If applying parallax correction, report the cloud height source and uncertainty. If uncorrected, describe the effect where it matters. [NOAA-hosted study on GOES ABI parallax](https://repository.library.noaa.gov/view/noaa/52613)
5. Keep each measurement identifiable. Infrared brightness temperature and radar reflectivity describe different parts of a storm and use different units. For quantitative rainfall comparisons, select compatible depths or rates, match their windows and footprints, and use only cells meeting both products' coverage and quality criteria.

Verify one common landmark or projected pixel, one time pair, and one coverage edge. Report the two source objects, interval or time offset, alignment and parallax settings, valid overlap, and what the comparison supports.

## Example

Overlay a radar mosaic with time-matched infrared imagery. Verify a geographic landmark and report the scan offset and the treatment of parallax. [Storm overlay checks](references/alignment-checks.md) · [2024-05-07 Oklahoma multi-sensor storm replay](references/storm-replay-case.md) · [Standalone parallax and 4/3 beam-height formulas](references/parallax-beam-geometry.md)

## Limitations

Tall cloud tops can be displaced by satellite viewing geometry, and radar beam altitude varies with range. Quantitative rainfall comparisons require compatible accumulation windows and valid overlap.
