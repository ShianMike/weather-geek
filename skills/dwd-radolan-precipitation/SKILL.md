---
name: dwd-radolan-precipitation
description: Retrieve DWD RADOLAN RW and decode hourly gauge-adjusted precipitation depth from operational files or daily archives, or decode RADOLAN binary products (RY 5-minute, RW hourly, SF 24-hour, RADKLIM YW/RW reprocessed) with their flag bits and sentinels. Use for an ODIM ACRR point, cell, or area.
metadata:
  source: self
  source_type: self
  risk: safe
---

# DWD RADOLAN precipitation

## When to Use

Use this skill when a German rainfall request needs a numerical depth over a known hour or a replay of a specific RADOLAN RW grid.

## Instructions


1. Resolve the geographic request and exact UTC accumulation interval. Choose a timestamped RW object in the operational listing, or select the exact HDF5 member of the daily archive when working with a retained historical interval. Confirm the interval from metadata. For other cadences, choose the matching product family: `RY` for the 5-minute composite, `SF` for the 24-hour gauge-adjusted sum, and the CDC `RADKLIM` reprocessed `YW` (5-minute) or `RW` (hourly) grids for retained historical intervals. [DWD operational RW listing](https://opendata.dwd.de/weather/radar/radolan/rw/) · [DWD recent daily archives](https://opendata.dwd.de/climate_environment/CDC/grids_germany/hourly/radolan/recent/hdf5/)
2. Confirm file type, product and quantity. In DWD ODIM HDF5 RW, verify the `ACRR` quantity and the accumulation start and end. Legacy RADOLAN binary uses different format and grid conventions. Select a reader for the actual file version. RADOLAN binary files carry an ASCII header ending in the `\x03` byte followed by little-endian `uint16` words with a 12-bit value field and flag bits 12-15; the full layout, sentinels, and a decoder are in [RADOLAN binary decoding](references/radolan-binary-decoding.md). [ODIM HDF5 specification](https://www.eumetnet.eu/wp-content/uploads/2019/01/ODIM_H5_v23.pdf)
3. Apply the native projection and bounds. In the ODIM Cartesian grid, data begin at the upper left and rows run north to south. Locate the containing cell and retain its center and indexing convention. For aggregation, state how you handled coverage masks and selected cells. All RADOLAN grids are polar stereographic (`+proj=stere +lat_0=90 +lat_ts=60 +lon_0=10 +R=6370040`, 1 km cells): historical `900x 900`, operational national `1100x 900`, and `1200x 1100` for newer products such as `RV`; read the grid from the file (`GP` header token or ODIM metadata) rather than assuming it.
4. Check the packed code for `nodata` and `undetect` before applying gain and offset. Preserve those statuses and valid zero separately. Report a valid `ACRR` value as precipitation depth in millimeters over the stored interval. In binary files, strip the flag bits, apply the product's decimal exponent (`RW`/`SF` depths come in `0.1 mm` steps), and preserve the valid zero versus the `2500` no-data value and flag-only cells.

## Verify and report

Verify a known cell's location, raw code, decoded depth and interval, plus a missing or below-detection case. Report the source URL, archive member or timestamped object, actual interval, unit, cell geometry and status. Keep the file hash for replay when the source is mutable or ephemeral.

## Example

Check how much rain RADOLAN recorded near Frankfurt (Oder) between 08:30 and 09:30 UTC on December 8, 2026. The [RW archive check](references/radolan-rw.md) records the object, point and observed depth. The [RADOLAN binary decoding](references/radolan-binary-decoding.md) reference covers the binary products (`RY`, `RW`, `SF`, `RADKLIM`), the grid family, and the flag-bit layout for the same composites.

## Limitations

The operational feed and daily archive have separate retention. Use the grid and interval of the actual object selected.
