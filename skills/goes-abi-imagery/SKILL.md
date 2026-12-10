---
name: goes-abi-imagery
description: Retrieve and verify native GOES ABI imagery or radiance, including L1b Rad calibration to reflectance factor, BRF, or brightness temperature and exact fixed-grid navigation to geodetic coordinates. Use for bands, sectors, fixed-grid pixels, infrared brightness temperature, reflectance, and quality flags.
metadata:
  source: self
  source_type: self
  risk: safe
---

# GOES ABI imagery

## When to Use

Use this skill for a calibrated ABI pixel or an image built from a native GOES ABI file.

## Instructions


1. Resolve the platform operating on the requested date, ABI band, sector, and scan interval. Match the native collection to the requested quantity. Level 1b gives radiance, while Level 2 Cloud and Moisture Imagery (CMI) supplies calibrated imagery for the selected band. [NOAA ABI products](https://www.ncei.noaa.gov/products/goes-terrestrial-weather-abi-glm)
2. Obtain the exact NetCDF object and preserve its product identifier, scan start and end, and file version. Read the field's declared units, its grid mapping, and any applicable quality flags. Confirm whether the reader already unpacked the values or applied calibration. For Level 1b radiances, fetch the object from the active platform's anonymous bucket: GOES-19 (GOES-East, `-75.2 deg`) in `s3://noaa-goes19`, GOES-18 (GOES-West, `-137.2 deg`) in `s3://noaa-goes18`, with the GOES-16 and GOES-17 buckets for earlier dates.
3. Calibrate raw `Rad` radiance with the file's coefficients: reflective bands `C01-C06` as reflectance factor `RF = kappa0 * Rad` and bidirectional reflectance factor `BRF = RF / cos(SZA)`, emissive bands `C07-C16` as brightness temperature `Tb = (planck_fk2 / ln(planck_fk1 / Rad + 1) - planck_bc1) / planck_bc2`, masking `Rad <= 0` before the logarithm. Read the exact formulas, band resolutions, and the replayable L1b plus L2 CMI object pair in [ABI calibration and navigation](references/abi-calibration-and-navigation.md).
4. Use the file's fixed-grid navigation to locate the requested pixel. Match x and y to the declared dimensions and axis direction. GOES ABI scan angles, projection origin, satellite height, sweep axis and ellipsoid come from the file. Apply the projection's transformation convention, and mask rays that miss Earth. [NOAA ABI navigation](https://www.star.nesdis.noaa.gov/atmospheric-composition-training/satellite_data_goes_imager_projection.php) The exact scan-angle to geodetic latitude-longitude math from the `goes_imager_projection` attributes, including the off-Earth mask, is written out in [ABI calibration and navigation](references/abi-calibration-and-navigation.md).
5. Follow the product's packing rules and interpret quality flags from its metadata. Report a conditionally usable pixel with its flag, and preserve the difference between a masked scene value, absent coverage, and an off-Earth coordinate. When replacing `DQF` sentinels in L2 CMI or MCMIP files, cast the `uint8` array to float before assigning `-1` or `NaN`; a masked fill applied to the raw unsigned array silently wraps or fails.

## Verify and report

Check a calibrated value, its actual latitude and longitude, and a masked or off-disk pixel. State the expected reference, tolerance, and indexing convention. Return the requested and resolved location, product and scan interval, raw quality status where available, and calibrated value with units.

## Example

Read a Band 13 infrared pixel at a known latitude, longitude and UTC time. The [GOES archive check](references/goes-sample.md) records a fixed object, calibration and navigation checks. The [ABI calibration and navigation](references/abi-calibration-and-navigation.md) reference adds the L1b radiance retrieval, the `Rad` calibration to brightness temperature, and the matching L1b object for the archived scan.

## Limitations

Each sector covers a different area and time span. Check daylight for reflective bands and the product's quality flags before using a pixel.
