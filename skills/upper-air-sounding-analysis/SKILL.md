---
name: upper-air-sounding-analysis
description: Analyze a radiosonde or model profile. Use for Skew-T plots, hodographs, CAPE, CIN, LCL and bulk shear with explicit units, parcel choices, and layer bounds.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Upper-air sounding analysis

## When to Use

Use this skill when a request needs a vertical-profile plot or a thermodynamic or wind calculation from a specific launch or model profile. For model-point **BUFKIT** `.buf` / `.cobb` forecast soundings (`GFS`, `HRRR`, `RAP`, `RRFS`, archived `NAM`), see [BUFKIT forecast soundings](../bufkit-forecast-soundings/SKILL.md).

## Prepare the profile

1. Resolve the station or model point, launch or valid time, and source type. Record the original vertical coordinate, site elevation, and height reference. Keep observed, forecast, and derived fields identifiable on plots and in tables.
2. Inspect pressure ordering, height reference, units, duplicate levels, and missing values. Retain source flags. Check how humidity is encoded, including whether the source uses dew point or dew point depression. Record any interpolation and the gaps it spans.

## Calculate and verify

- For CAPE, CIN, LCL, or a parcel trace, state the parcel choice and layer definition. Surface-based, mixed-layer, and most-unstable parcels can give different results for the same profile. Record the reader or calculation package and method. Check whether the profile extends far enough to resolve the reported level or integral.
- For a hodograph or shear layer, verify wind-component conversion, layer endpoints, and the height reference. For layers above ground, convert the height reference using a defensible surface elevation. Compute bulk shear as a vector difference across the layer.
- For GNSS-derived PWV, decode the SINEX TROPO zenith total delay and convert it with the documented Saastamoinen hydrostatic split and the Askne & Nordius (1987) wet-delay chain, pairing surface pressure and temperature at the antenna height and skipping `999.9` missing epochs. [Ceilometers, wind profilers, AMDAR & GNSS PWV](references/vertical-profilers-and-gnss.md)
- Compare several plotted levels with the raw sounding, including the lowest usable level and a known wind or humidity value. Check the chosen parcel and layer bounds for each diagnostic. Report an undefined or incomplete result when the profile lacks the required data.

Return the source and time, the inspected profile or plot, diagnostics with units and method labels, and coverage or QC caveats.

## Example

Compute 0–6 km bulk shear from a dated sounding and verify the endpoint wind vectors and height reference. [Sounding sources and validation](references/sounding-checks.md) · [Ceilometers, wind profilers, AMDAR & GNSS PWV](references/vertical-profilers-and-gnss.md)

## Limitations

A truncated sounding can leave a requested level or parcel integral unresolved. Report the sampled layer and any interpolation gaps.
