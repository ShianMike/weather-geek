---
name: imerg-precipitation
description: Retrieve NASA GPM IMERG rainfall estimates and verify rates, accumulation intervals, or area coverage. Use for Early, Late and Final runs or radar and gauge comparisons.
metadata:
  source: self
  source_type: self
  risk: safe
---

# IMERG precipitation

## When to Use

Use this skill for a time-bounded satellite precipitation estimate at a point or over an area.

## Instructions


1. Resolve the requested location, time zone and UTC bounds, and whether the output is a rate, an interval depth, or an area total. Select the temporal product, run and version. Use Early or Late for low-latency work when appropriate and Final for retrospective analysis where available. Keep runs identifiable if the request spans different availability windows. [NASA IMERG data](https://gpm.nasa.gov/data/imerg)
2. Obtain the provider's granules or documented subset. Preserve collection, run, variable, exact granule identifiers, bounds and version. Verify time bounds, units, grid orientation, packing and invalid values from the file. Distinguish a data product from a quicklook or map layer.
3. If a half-hour product provides rate in mm/h, multiply by its duration in hours to estimate interval depth in mm. Sum matching non-overlapping depths for a longer period. A granule missing from the interval remains a gap. Apply the variable's actual units to other products before integrating them.
4. For a point, report the selected pixel or interpolation and its spatial support. For an area, state how you weighted cells and treated masked coverage. Use matching time intervals and spatial footprints in a comparison with radar or gauges, and retain each product's uncertainty and measurement type.

Verify granule completeness, the interval calculation, and the treatment of a missing cell or granule. Report run and version, source objects, actual coverage and UTC bounds, units, and any estimates derived from rates.

## Example

Estimate rainfall depth for one half-hour from an IMERG rate granule. Check the granule bounds and preserve masked cells. [IMERG source routes and checks](references/imerg-checks.md) · [IMERG and regional precipitation Python recipes](references/imerg-recipes.md)

## Limitations

Early, Late and Final runs have different availability and processing. Report any missing interval and retain their run identities when combining results.
