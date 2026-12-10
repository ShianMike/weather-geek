---
name: himawari-ahi
description: Retrieve and verify JMA Himawari-8 or -9 AHI full-disk imagery. Use for Pacific and Asian coverage, HSD segments, the 11-block little-endian HSD header, infrared brightness temperatures, visible reflectance, outside-scan visibility masks, and s3://noaa-himawari9 replay.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Himawari AHI

## When to Use

Use this skill for native Himawari imagery across the Earth disk visible from its 140.7° E orbit, including East and Southeast Asia, Australia, and Pacific islands. Start with the point or area, UTC time, and desired quantity. Use the native single-band file for a calibrated value. [JMA spacecraft overview](https://ds.data.jma.go.jp/mscweb/en/general/himawari.html) · [JMA full-disk and regional imagery](https://www.data.jma.go.jp/mscweb/data/himawari/)

## Locate the scene

1. Find the JMA platform and sector available for that date. For full-disk Himawari Standard Data, start with the `AHI-L1b-FLDK` collection. Resolve the exact ten-minute scan slot, band, and resolution from the archive. List the provider's objects before choosing a download. [JMA data guides](https://www.data.jma.go.jp/mscweb/en/support/support.html) · [Public cloud archive](https://registry.opendata.aws/noaa-himawari/)
2. Treat the object name as a search key. Confirm platform, band, segment sequence, and observing interval in the product metadata. Convert user-supplied local time to UTC and report any difference between requested and selected times.
3. For a point, use the file's fixed-grid navigation and the segment's first image line to locate the cell. Prefer a reader that exposes the grid or a verified index. Select additional segments only when the request spans their rows and verify that the segments agree on the scene metadata.

## Decode and check

- Use an established HSD reader, such as Satpy's `ahi_hsd` reader. Request the calibration you need explicitly. Record the reader, version, and output units. Infrared brightness temperature is in kelvin. For solar bands, record whether the result is reflectance as a fraction or as a percent. [Satpy HSD reader documentation](https://satpy.readthedocs.io/en/stable/api/satpy.readers.ahi_hsd.html)
- Read navigation and calibration metadata from the selected product. Account for the difference between full-disk row numbering and segment-local indexing. Keep the cell's actual location and the indexing convention in the evidence. [JMA HSD format guide](https://www.data.jma.go.jp/mscweb/en/himawari89/space_segment/hsd_sample/HS_D_users_guide_en_v13.pdf)
- Honor the format's separate error and outside-scan count codes before converting counts to physical values. Keep off-Earth locations, absent segments, and invalid samples distinct. Report a missing value with its reason. The count codes are `65535` (error) and `65534` (outside scan), and any count at or above `2^valid_bits` is invalid; mask all three before calibration. [HSD block structure and masks](references/hsd-format.md#9-visibility-outside-scan-mask-check)
- Test a real sample against a JMA example or an independent reader configured for the same calibration. Check both the quantity and its location, and verify one masked or off-disk pixel. Use the same band and time when comparing two displays. [JMA sample files](https://www.data.jma.go.jp/mscweb/en/himawari89/space_segment/sample_hisd.html)

## Report the result

Give the requested point and time, resolved platform, collection, band and segment, object key or URL, and observation interval. For a pixel, include the actual location, value and units, and data status. Record the checks run and flag a substituted scan, area outside the footprint, missing segment, or unverified calibration where relevant.

Use the [archive notes](references/archive.md) for object lookup and the [full-disk point workflow](references/workflow.md) to replay a B01 or B13 point sample.

## Read the container directly

HSD version 1.3 is eleven little-endian header blocks followed by an uncompressed `uint16` data block; a
reader that needs no Satpy can be written in standard-library Python. [HSD block structure](references/hsd-format.md)
gives every field offset with values read from real `2026-12-08 00:00 UTC` objects.

| Block | Length | What it holds for a decode |
| --- | --- | --- |
| 1 Basic | `282 B` | satellite, area, timeline `hhmm`, segment start/end (MJD), total header and data length, quality flag 1 |
| 2 Data | `50 B` | `uint16` storage, columns, lines, compression flag (`0`) |
| 3 Projection | `127 B` | `sub_lon = 140.7°`, `CFAC`/`LFAC`, `COFF`/`LOFF`, `Rs = 42,164 km`, WGS84 radii |
| 5 Calibration | `147 B` | band, wavelength, valid bits, error/outside counts, `gain`/`offset`, IR `c0`/`c1`/`c2` or VIS `c'` |
| 7 Segment | `47 B` | segment `n` of `10` and the 1-based first image line |
| 8–11 | variable | navigation-correction, per-line observation times, error pixels, spare |

The header is `1463 B` plus `10·n₈ + 10·n₉ + 4·n₁₀`; both checked objects carry `1,523 B` and
`data_length = 2 × columns × lines`. [Reader and replay](references/hsd-format.md#10-standalone-header-reader)

## Example

Find the B13 infrared brightness temperature above Sydney in the Himawari-9 full-disk scan nominally starting at 04:00 UTC on June 9, 2025. Native navigation selects segment 09 of 10. The calibrated pixel was 271.40406 K. See the [full-disk regression cases](references/regressions.md) for the actual segment interval, center coordinates, and checks across Japan, the Philippines, Australia, and Samoa.

## Limitations

The full disk covers Earth's visible face from Himawari, with poorer spatial sampling near the limb. For a point outside the disk, use the requested date and a suitable mission such as GOES or Meteosat with coverage of that location. Check the native navigation before retrieving target segments. [JMA AHI scanning areas](https://www.data.jma.go.jp/mscweb/en/himawari89/space_segment/spsg_ahi.html) · [WMO OSCAR/Space](https://space.oscar.wmo.int/)

- HSD `1.0–1.2` use different block 4 and block 5 lengths, so validate a file through `total_header_length` instead of hard-coding offsets read from a `1.3` object.
- Block 5 carries two calibration pairs for solar bands (`gain`/`offset` at bytes `19`/`27`, and calibrated values at `51`/`59`). State which pair produced a reflectance; they differ in the fifth significant figure.
- A limb or rim pixel can decode to a physically impossible brightness temperature (the checked segment 01 yields `69.99834 K` at its first valid count). Treat that as a mask/geometry flag, not as a scene value.
