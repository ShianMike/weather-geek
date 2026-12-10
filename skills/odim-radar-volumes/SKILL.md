---
name: odim-radar-volumes
description: Decode ODIM HDF5 polar weather radar scans and volumes. Use for PVOL and SCAN objects, moments, gate geometry, ODIM versions, nodata and undetect flags.
metadata:
  source: self
  source_type: self
  risk: safe
---

# ODIM radar volumes

## When to Use

Use this skill for a polar ODIM file when the task needs a physical gate value, measured angle or sweep geometry.

## Instructions


1. Resolve the operator, site ID, UTC window, elevation, and moment. Confirm that the file declares an ODIM convention and a polar object such as `PVOL` or `SCAN`. Check the root source and site geometry, then identify the sweep by its metadata and angles. Use the quantity metadata to select a moment. Group numbers are storage names.
2. Inspect the declared ODIM version before interpreting geometry. Confirm whether the range origin is the near edge of the first bin and which units the version uses. Use per-ray azimuths, elevations, and times where supplied. Verify any inferred azimuth order against the scan metadata, and preserve gaps or sector boundaries.
3. Decode packed data with the declared gain, offset, and quantity units. Check raw `nodata` and `undetect` codes before scaling. Check whether your reader has already applied those conversions or collapsed flags. Preserve distinctions available in the file and report any lost by the reader.
4. For a requested location, use measured ray angles, gate-center slant range, and antenna position. Document the beam refraction or Earth model used for height and geolocation. Keep slant range, ground distance, and height reference explicit.

Verify a known gate in the original sweep against the raw code, decoded value, range, and ray angle. Check the placement of a recognizable location, a flagged gate, and any valid zero needed by the request. Return the exact source, actual interval, quantity, sweep, gate geometry, units, status, and missing coverage.

## Example

Verify the first gate's range and decoded value in an ODIM sweep using the file's declared version, range attributes and quantity. [Version and reader checks](references/odim-polar.md) · [Quantitative radar processing and geometry](references/quantitative-radar-processing.md) · [ODIM and quantitative radar processing Python recipes](references/odim-recipes.md)

## Limitations

ODIM versions differ in range metadata, and readers may scale values or merge masks during loading. Check what the reader preserves.
