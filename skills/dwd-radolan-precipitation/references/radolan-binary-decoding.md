# RADOLAN binary QPE decoding

DWD publishes RADOLAN quantitative precipitation composites in two container families: the legacy RADOLAN binary format (ASCII header + `uint16` words) on the operational Open Data server and in CDC reprocessing archives, and ODIM H5rad 2.3 HDF5 files in the CDC recent archives. This reference decodes the binary family and contrasts it with the HDF5 route that the [RW archive check](radolan-rw.md) uses.

## Product map

| Product | Interval | Grid | Adjustment | Route |
| --- | --- | --- | --- | --- |
| `RY` | 5-minute composite | `1 km` (`1200×1100` `DE1200` on operational `opendata` HDF5) | none (instantaneous/5-minute) | `https://opendata.dwd.de/weather/radar/radolan/ry/` (**Endpoint checked `2026-12-10`**: `577` files named `raa01-ry_10000-...-dwd---bin.hdf5` `H5rad 2.3`, **not** raw `-bin`) |
| `RW` | hourly depth | `1 km` (`1200×1100` HDF5 operational; `900×900` binary CDC) | gauge-adjusted | Operational HDF5: `https://opendata.dwd.de/weather/radar/radolan/rw/` (`289` `-bin.hdf5` files); **Legacy ASCII+`uint16` `.bin.gz`**: `https://opendata.dwd.de/climate_environment/CDC/grids_germany/hourly/radolan/recent/bin/` (`101,978` `.bin.gz` files, `2025-01..2026-12`) |
| `SF` | 24-hour depth | `1 km` | gauge-adjusted | Operational HDF5: `https://opendata.dwd.de/weather/radar/radolan/sf/` (`49` `-bin.hdf5` files); **Legacy `.bin.gz`**: CDC `daily/radolan/recent/bin/` (`16,997` files) |
| `YW` (RADKLIM) | 5-minute depth, reprocessed | `1 km` | reprocessed, gauge-adjusted | CDC `grids_germany/5_minutes/radolan/reproc/2017_002/` (`Endpoint checked`; note operational CDC `5_minutes/radolan/recent/bin/` returned **`HTTP 404`** `2026-12-10`) |
| `RW` (RADKLIM) | hourly depth, reprocessed | `1 km` | reprocessed, gauge-adjusted | CDC `grids_germany/hourly/radolan/reproc/2017_002/` (`Endpoint checked`) |

RADKLIM and other CDC collections package composites as per-period TAR bundles (`.tar.gz`, `.tar.bz2`, `_hd5`-suffixed variants appear by collection); confirm the bundle naming from the collection listing before bulk requests. Operational retention covers recent weeks to months only; use CDC for retained history. [DWD radar RADOLAN directories](https://opendata.dwd.de/weather/radar/radolan/) · [DWD CDC grids](https://opendata.dwd.de/climate_environment/CDC/grids_germany/)

## Binary layout

- The header is readable ASCII tokens ended by the byte `\x03` (ETX), roughly 128 characters for `RW`. Tokens carry the product ID and timestamp (`RW` + `YYMMDDHHMM`), then size and provenance tokens, for example `BY` (bytes), `VS` (format version), `SW` (generating software), `INT` (interval), and `GP` (grid dimensions, spelled like `GP 1100x 900`), plus product-specific tokens. Do not assume a fixed token order or a fixed header size: the block between the ETX and the data can be padded with junk bytes, so locate the ETX and take the data block as the final `nrows * ncols * 2` bytes of the file (cross-check against `BY`).
- Each cell is one `uint16` little-endian word:

| Bits | Mask | Meaning |
| --- | --- | --- |
| `0..11` | `0x0FFF` | 12-bit mantissa. Value = mantissa `* 10**E`, with the decimal exponent `E` from the product's scaling (`RW`/`SF`/`YW` depth in `0.1 mm` steps, `E = -1`). |
| `12` | `0x1000` | Interpolated cell. |
| `13` | `0x2000` | Error / no-data fill. |
| `14` | `0x4000` | Negative value / secondary clutter. |
| `15` | `0x8000` | Clutter / radar flag. |

- Value-field sentinels: `0` is a valid zero (no precipitation), and `2500` marks no data (a fill value outside the physical scaling). Preserve both: a valid zero is an observation, `2500` is missing coverage.
- Reader conventions differ downstream: `wradlib` maps flagged cells to negative sentinels, while the decoder below returns `NaN` for the no-data fill and keeps the decoded value plus separate flag masks for the other bits (Documented, DWD RADOLAN composite format description and wradlib RADOLAN reader).

## Grid and projection

- Grids (columns x rows, 1 km cells, rows north to south from the upper left): historical `900x 900` (`DE`), operational national `1100x 900`, and `1200x 1100` (`DE1200`) for newer products such as `RV`. Read `GP` from the binary header instead of inferring the grid. The operational `1100x 900` grid is consistent with the [RW archive check](radolan-rw.md) sample, whose Frankfurt (Oder) point fell in column `866`.
- Projection: `+proj=stere +lat_0=90 +lat_ts=60 +lon_0=10 +R=6370040` (polar stereographic, 60 N true scale, sphere radius `6370040 m`, central meridian `10 E`). The grid is not centered on the projection origin; use an established georeferencing helper such as `wradlib`'s RADOLAN grid functions or the DWD grid description for the exact anchor, and verify one known point after projecting.

## Contrast with ODIM H5rad 2.3 HDF5

The CDC recent archives also publish `RW` (and related products) as ODIM `H5rad 2.3` HDF5 bundles (for example the `RW-hdf5-YYMM.tar.gz` monthly bundles in the [RW archive check](radolan-rw.md)). Differences that matter when switching containers:

| Aspect | RADOLAN binary | ODIM H5rad 2.3 HDF5 |
| --- | --- | --- |
| Encoding | `uint16` word per cell: 12-bit mantissa + 4 flag bits, scaled by `10**E` | `ACRR` dataset with `gain`/`offset` applied to packed integers |
| Missing/below detection | `2500` and the `0x2000` fill bit vs valid `0`; flags for clutter/interpolation | `nodata` and `undetect` attributes, distinct from valid zero |
| Geometry | same polar stereographic grids; `GP` header token | same grids; `where` group and `projdef` |
| Provenance | ASCII header tokens (`BY`, `VS`, `SW`, `INT`, `GP`, ...) | `what`/`where`/`how` groups, quantity and units per dataset |

[ODIM HDF5 specification](https://www.eumetnet.eu/wp-content/uploads/2019/01/ODIM_H5_v23.pdf) · [DWD ODIM radar volumes](../../odim-radar-volumes/SKILL.md) · [DWD radar products](../../dwd-radar-products/SKILL.md)

## Decoder

```python
import re

import numpy as np

def read_radolan_bin(buf, exp=-1):
    """Decode a DWD RADOLAN binary composite (uint16 LE, 12-bit value + 4 flag bits).

    exp: decimal scaling exponent from the product description/header (RW/SF: -1
    gives depth in 0.1 mm steps). Data block = final nrows*ncols*2 bytes of the
    file; the header block may be padded with junk after the ETX (0x03) byte.
    """
    etx = buf.index(b"\x03")
    header = buf[:etx].decode("ascii", "replace")
    prod = header[:2]                       # RW, RY, SF, YW, ...
    stamp = header[2:12]                    # YYMMDDHHMM
    m = re.search(r"GP\s*(\d+)x\s*(\d+)", header)
    ncols, nrows = (int(m.group(1)), int(m.group(2))) if m else (900, 900)
    m = re.search(r"BY\s*(\d+)", header)
    by = int(m.group(1)) if m else None     # total file size in bytes (incl. header)

    data = buf[-(nrows * ncols * 2):]        # robust to junk padding after ETX
    raw = np.frombuffer(data, dtype="<u2").reshape(nrows, ncols)

    val = raw & 0x0FFF                       # bits 0..11: 12-bit mantissa
    flags = raw & 0xF000                     # bits 12..15: flags
    out = val.astype("f4") * (10.0 ** exp)   # e.g. exp=-1 -> 0.1 mm steps
    out[val == 2500] = np.nan                # 2500: no data / fill value
    out[(flags & 0x2000) != 0] = np.nan      # bit 13: error / no-data fill
    is_interp = (flags & 0x1000) != 0        # bit 12: interpolated cell
    is_neg_sec = (flags & 0x4000) != 0       # bit 14: negative / secondary clutter
    is_clutter = (flags & 0x8000) != 0       # bit 15: clutter / radar flag
    return {"product": prod, "stamp": stamp, "by": by, "shape": (nrows, ncols),
            "values_mm": out, "interpolated": is_interp,
            "negative_secondary": is_neg_sec, "clutter": is_clutter}
```

Deterministic local check (`2026-12-10`, NumPy, no external data): a synthetic 3x4 record with junk padding after the ETX decodes `37` -> `3.7 mm`, keeps a valid zero as `0.0`, maps the `2500` sentinel and a `0x2000`-flagged cell to `NaN`, and returns the decoded value plus the correct flag mask for cells carrying `0x1000` (interpolated), `0x4000` (negative/secondary), and `0x8000` (clutter). Rows decode north to south as stored (the first `ncols` words are row 0).

## Evidence

| Item | Level |
| --- | --- |
| Operational `ry/`, `rw/`, `sf/` directories list current timestamped binary objects; CDC `daily/radolan/recent/bin/` lists `raa01-sf` | Endpoint checked `2026-12-10` |
| CDC RADKLIM reprocessing directories exist under `5_minutes/radolan/reproc/` and `hourly/radolan/reproc/` (both listing `2017_002`) | Endpoint checked `2026-12-10` |
| Binary bit layout, header tokens, `2500`/zero sentinels, grid sizes, proj string | Documented (DWD RADOLAN composite format description; wradlib RADOLAN reader) |
| Decoder on synthetic records covering every flag bit, both sentinels, valid zero, and junk padding | Local deterministic check `2026-12-10` |
| **Decoded (`2026-12-10T04:18–04:20Z`)**: Operational HDF5 `RW` vs CDC Legacy Binary `.bin.gz` (`2026-12-10T03:50Z`) | **`Decoded`**: Operational `opendata` `raa01-rw_10000-latest-dwd---bin.hdf5` (`99,873 B`, `H5rad 2.3`, `shape=(1200, 1100)`, `ACRR`, `gain=0.1, offset=0.0, nodata=65535, undetect=0`, `910,880` valid px, **`max=5.60 mm`**). Matched CDC legacy binary `hourly/radolan/recent/bin/raa01-rw_10000-2612100350-dwd---bin.gz` (`54,560 B` gz -> `1,620,149 B` = exact `BY=1620149`, `etx=148`, **`junk=0`**, `shape=(900, 900)`, `PR E-01`, `INT 60`, `nodata=137,377`, `zero=579,871`, `wet=92,752`, **`max=5.60 mm`**). Note: `opendata` `rw/`/`ry/`/`sf/` serve only `-bin.hdf5`, not raw `-bin` (`404`), and `CDC 5_minutes/radolan/recent/bin/` returned `404`; `RY` unit/RADKLIM TAR decode remain pending. |
