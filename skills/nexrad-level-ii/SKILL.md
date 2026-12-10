---
name: nexrad-level-ii
description: Retrieve NOAA NEXRAD Archive II volumes and inspect native sweeps and gates. Use for reflectivity, radial velocity, dual-polarization moments, and sweep geometry.
metadata:
  source: self
  source_type: self
  risk: safe
---

# NEXRAD Level II

## When to Use

Use this skill for a measured radar moment from a NOAA WSR-88D Archive II sweep.

## Instructions


Use Archive II for measured radar moments along native sweeps. Raw receiver time series are Archive I. Generated products such as digital reflectivity arrays or accumulation grids are Level III and use their product format. [NOAA NEXRAD data levels](https://www.ncei.noaa.gov/products/radar/next-generation-weather-radar)

1. Resolve the NEXRAD site, requested UTC time, and radar moment. Check NOAA's Level II archive for the matching volume or requested interval. Record the object key, nominal volume time, and which scans were supplied. [NOAA NEXRAD archive](https://www.ncei.noaa.gov/products/radar/next-generation-weather-radar) · [Public cloud distribution](https://registry.opendata.aws/noaa-nexrad/)
2. Use an Archive II reader that supports the file's message version and compression. Confirm it found a complete volume when the request requires one. Select the desired elevation cut and measured ray. Keep the actual ray time, azimuth and elevation, and native elevation and azimuth numbers with any zero-based reader indices.
3. Use the moment's own first gate and spacing. Report gate distance as slant range and apply the reader's radar beam geometry for geographic overlays. Keep units, the velocity sign convention, and native quality status.
4. Check whether the reader gives you distinct below-threshold and range-folded states. Some readers collapse both into missing values. Preserve the distinction from packed values or a reader that exposes it when the request depends on it, and report any lost flag information. [NOAA Archive II format](https://www.roc.noaa.gov/public-documents/icds/2620075A_ICD_for_SPG_to_Archive_II_User_Bld_11.pdf#page=32)
5. For near-real-time needs, assemble volumes from the live chunks bucket `s3://unidata-nexrad-level2-chunks` (`<SITE>/<VOLUME_ID>/<YYYYMMDD-HHMMSS>-<SEQ>-<TYPE>` with `S` start, `I` intermediate, `E` end markers): require both the start and end markers and zero missing sequence numbers before assembling, and report any radial gaps or in-progress truncation. Prefer the complete archived volume in `s3://unidata-nexrad-level2` once it exists; the original `noaa-nexrad-level2` bucket is deprecated and unavailable since September 1, 2025. [Live-chunk completeness check](references/nexrad-sample.md)
6. For the dual-polarization moments (`ZDR`, `RHOHV`/`CC`, `PHI_DP`), unpack each moment with its own message-31 block `Scale`/`Offset`, preserve the reserved `0` (below threshold) and `1` (range folded) codes, and resolve `PHI_DP` system phase and wraps before deriving `KDP`. A tornado debris signature screen is a documented `CC < 0.80` collocated with high `REF` and a velocity couplet — report it as a screen with its inputs, not a detection. [Message 31 dual-polarization moments](references/nexrad-sample.md)

## Verify and report

Check one gate's position and value and compare one flagged gate with a valid zero. Report the volume and ray times, selected moment, gate geometry, value and units, flag state, and anything affecting coverage.

## Example

Read a reflectivity gate from a fixed Archive II volume and confirm its slant range, ray time and quality state. Or assemble the newest volume for a site from live chunks, verify completeness, then screen one low tilt for the debris signature. [NEXRAD archive check](references/nexrad-sample.md)

## Limitations

Some readers collapse below-threshold and range-folded codes to missing. Retain the relevant raw codes when the request depends on that distinction. Live chunk assembly can miss in-progress end markers and yield truncated tilts, and debris-signature thresholds vary (`0.80`-`0.85` in the literature) with degrading skill at range.
