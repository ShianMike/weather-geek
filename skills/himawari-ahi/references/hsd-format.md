# Himawari Standard Data (HSD 1.3) block structure

HSD is a little-endian binary container: **11 header blocks followed by one data block**, with no
NetCDF/GRIB wrapper. This note gives the byte layout, the calibration arithmetic and the visibility check,
each aligned with the verified objects in [the regression cases](regressions.md).

## 1. File layout

| Block | Name | Length | Notes |
| --- | --- | --- | --- |
| 1 | Basic information | `282 B` | fixed |
| 2 | Data information | `50 B` | bit depth, columns, lines, compression |
| 3 | Projection | `127 B` | CGMS normalized geostationary |
| 4 | Navigation | `139 B` | SSP, satellite distance, sun/moon vectors |
| 5 | Calibration | `147 B` | band, gain/offset, Planck or albedo coefficients |
| 6 | Inter-calibration | `259 B` | GSICS coefficients |
| 7 | Segment | `47 B` | segment `n` of `N`, first image line |
| 8 | Navigation correction | `61 + 10n B` | rotation centre plus `n` shift entries |
| 9 | Observation time | `45 + 10n B` | `n` `(line, MJD)` pairs |
| 10 | Error | `47 + 4n B` | **length field is `uint32`**, `n` `(line, pixel count)` pairs |
| 11 | Spare | `259 B` | |
| 12 | Data | `2 × columns × lines B` | `uint16` counts, uncompressed |

Header bytes therefore equal `1463 + 10·n₈ + 10·n₉ + 4·n₁₀`, and `total_header_length` (block 1, bytes
`70–73`) must equal the sum of the eleven block lengths. Both objects checked below carry `1,523 B`
(`n₈ = 2`, `n₉ = 4`, `n₁₀ = 0`).

Read block length from bytes `1–2` as `uint16` for every block except block 10, whose length is a
`uint32` at bytes `1–4`. Reading block 10 as `uint16` desynchronizes blocks 11 and the data offset.

## 2. Block 1 — basic information (`282 B`)

| Offset | Size | Field | Verified value (H09, `2026-12-08 00:00`) |
| --- | --- | --- | --- |
| `0` | `1` | header block number (`=1`) | `1` |
| `1` | `2` | block length (`=282`) | `282` |
| `3` | `2` | total number of header blocks (`=11`) | `11` |
| `5` | `1` | byte order (`0` = little, `1` = big) | `0` |
| `6` | `16` | satellite name | `Himawari-9` |
| `22` | `16` | processing centre | `MSC` |
| `38` | `4` | observation area | `FLDK` |
| `42` | `2` | other observation information | `RT` |
| `44` | `2` | observation timeline `hhmm` | `0` |
| `46` | `8` | observation start time (MJD, `float64`) | `00:00:21.041641 UTC` |
| `54` | `8` | observation end time (MJD) | `00:00:54.398291 UTC` |
| `62` | `8` | file creation time (MJD) | `2026-12-08T00:08:12 UTC` |
| `70` | `4` | total header length (`uint32`) | `1523` |
| `74` | `4` | total data length (`uint32`) | `6050000` |
| `78` | `1` | quality flag 1 | `0` |
| `79` | `3` | quality flags 2–4 | `0, 77, 1` |
| `82` | `32` | file format version | `1.3` |
| `114` | `128` | file name | `HS_H09_20261208_0000_B13_FLDK_R20_S0110.DAT` |
| `242` | `40` | spare | |

MJD is days since `1858-11-17 00:00 UTC`. Quality flag 1 is a bit field: bit 1 valid/invalid, bit 2
sun-related degradation, bit 3 moon-related, bit 4 test mode, bit 5 manoeuvre, bit 6 unloading, bit 7
solar calibration, bit 8 eclipse. `0` means "all clear".

The start and end times are per **segment**, not per slot: a 10-minute slot spans ten segments whose
intervals differ. For the `00:00` slot checked here, segment 01 runs `00:00:21.041641–00:00:54.398291 UTC`
and segment 06 runs `00:05:05.325567–00:06:03.862727 UTC`.

## 3. Block 2 — data information (`50 B`)

| Offset | Size | Field | Verified value |
| --- | --- | --- | --- |
| `3` | `2` | number of bits per pixel (storage) | `16` (`=16` fixed) |
| `5` | `2` | number of columns | `5500` (`R20`) / `11000` (`R10`) |
| `7` | `2` | number of lines (this segment) | `550` / `1100` |
| `9` | `1` | compression of block 12 (`0` none, `1` gzip, `2` bzip2) | `0` |
| `10` | `40` | spare | |

Storage is always `uint16`; the meaningful range is block 5's *valid bits per pixel* (`11`, `12` or `14`).
A full-disk image is always `columns × 10` lines, so segment `n` holds `lines` rows starting at block 7's
first line number.

## 4. Block 3 — projection (`127 B`)

| Offset | Size | Field | Value |
| --- | --- | --- | --- |
| `3` | `8` | `sub_lon` (`float64`) | `140.7°` |
| `11` | `4` | `CFAC` (`uint32`) | `40932549` (`R10`) / `20466275` (`R20`) |
| `15` | `4` | `LFAC` (`uint32`) | same as `CFAC` |
| `19` | `4` | `COFF` (`float32`) | `5500.5` (`R10`) / `2750.5` (`R20`) |
| `23` | `4` | `LOFF` (`float32`) | same as `COFF` |
| `27` | `8` | distance Earth centre to virtual satellite (`km`) | `42164.0` |
| `35` | `8` | Earth equatorial radius (`km`) | `6378.137` |
| `43` | `8` | Earth polar radius (`km`) | `6356.7523` |
| `51` | `40` | derived WGS84 coefficients (4 × `float64`) | `0.00669438444`, `0.993305616`, `1.006739501`, `1,737,122,264` |
| `83` | `4` | resampling type and size (processing centre only) | |
| `87` | `40` | spare | |

`CFAC`/`LFAC` are the scan-angle scaling factors: `CFAC / 65536` is **pixels per degree** of scan angle
(`624.586` for `R10`, `312.293` for `R20`), and `COFF`/`LOFF` are the scan centre in **pixel** coordinates.
The forward mapping used by the [point workflow](workflow.md) is:

```text
column = floor(COFF - 0.5 + degrees(x / h) * CFAC / 65536)
row    = floor(LOFF - 0.5 - degrees(y / h) * LFAC / 65536)
column = COFF - 0.5 + (scan angle east, degrees) * CFAC / 65536   [inverse]
```

with `(x, y)` the geostationary scan-plane offsets in metres and `h = (Rs - req) * 1000 = 35,785,863 m`.
The implied ground sampling is `h * (65536 / CFAC) * π / 180`: `1.000 km` for `CFAC = 40932549` and
`2.000 km` for `20466275`, which matches the `R10`/`R20` resolution codes.

## 5. Block 4 — navigation (`139 B`)

| Offset | Size | Field | Verified value (H09, `2026-12-08`) |
| --- | --- | --- | --- |
| `3` | `8` | navigation information time (MJD) | `61382.003447` (`00:05 UTC`) |
| `11` | `8` | SSP longitude | `140.7449°` |
| `19` | `8` | SSP latitude | `-0.0144°` |
| `27` | `8` | distance Earth centre to satellite (`km`) | `42,160.984` |
| `35` | `8` | nadir longitude | `140.6883°` |
| `43` | `8` | nadir latitude | `-0.2448°` |
| `51` | `24` | sun position (`3 × float64`, J2000, `km`) | `(-36,834,471; -130,932,037; -56,755,799)` |
| `75` | `24` | moon position (`3 × float64`, J2000, `km`) | `(-175,007.5; -317,669.3; -175,417.9)` |
| `99` | `40` | spare | |

Undefined numeric fields carry `-1010`. Note that the real satellite distance here (`42,160.98 km`) is
about `3 km` shorter than the fixed `42,164 km` virtual satellite in block 3: navigation uses block 3, while
block 4 describes where the spacecraft actually was. Mixing the two shifts a point lookup by a fraction of
a pixel, which matters for limb checks but not for a nadir sample.

Block 8 in the same objects holds `2` correction entries with `0.0 µrad` rotational correction and a
rotation centre of column/line `1.0/1.0`, so no resampling correction is applied to these scans.

## 6. Block 5 — calibration (`147 B`)

| Offset | Size | Field | Verified value (B13 / B01) |
| --- | --- | --- | --- |
| `3` | `2` | band number | `13` / `1` |
| `5` | `8` | central wavelength (`µm`) | `10.4074` / `0.47059` |
| `13` | `2` | valid bits per pixel | `12` / `11` |
| `15` | `2` | count value of error pixels | `65535` |
| `17` | `2` | count value of pixels outside the scan area | `65534` |
| `19` | `8` | slope, count → radiance (`gain`) | `-0.0037525074318633814` / `0.37735152941176475` |
| `27` | `8` | intercept, count → radiance (`offset`) | `15.197657722429469` / `-7.547030588235295` |
| `35` | `8` | IR `c0` (`K`) / VIS `c'` | `-0.118260812197365` / `0.00155885228565158` |
| `43` | `8` | IR `c1` / VIS `c'` update time (MJD) | `1.00101143081895` / `61305.8611` |
| `51` | `8` | IR `c2` (`K⁻¹`) / VIS calibrated gain | `-1.80800453227613e-06` / `0.38820647` |
| `59` | `8` | IR `C0` (TB → radiance) / VIS calibrated offset | `0.118211645089097` / `-7.76412946` |
| `67` | `8` | IR `C1` / VIS spare | `0.998989021775474` |
| `75` | `8` | IR `C2` / VIS spare | `1.80702978762378e-06` |
| `83` | `8` | speed of light (`m s⁻¹`) | `299792458.0` |
| `91` | `8` | Planck constant (`J s`) | `6.62606957e-34` |
| `99` | `8` | Boltzmann constant (`J K⁻¹`) | `1.3806488e-23` |
| `107` | `40` | spare | |

The IR band numbers here are the pre-launch (`c0`, `c1`, `c2`); the `C0`, `C1`, `C2` triple inverts a
brightness temperature back to radiance and is not needed for the forward decode. VIS/NIR bands carry
`c'` plus *calibrated* slope/intercept, which satpy uses when `calib_mode="update"`; the nominal path uses
the `19`/`27` pair. Record which pair was applied, because the two differ in the fifth significant figure
(`0.37735` vs `0.38821` for B01).

## 7. Blocks 6–11

- **Block 6 (`259 B`)**: GSICS intercept, slope, quadratic term, standard-scene bias and uncertainty,
  standard-scene radiance, validity start/end (MJD), validity range as two `float32`, a `128`-byte GSICS
  file name, then `56 B` spare. Undefined entries are `-1010`.
- **Block 7 (`47 B`)**: total segments (`10`), segment sequence (`1`), first image line (`1` for segment
  01, `2751` for segment 06), `40 B` spare. The first line number is **1-based**, so a segment's local row
  is `full_disk_row - first_line + 1`.
- **Block 8 (`61 + 10n`)**: rotation centre column/line (`float32`), rotational correction (`float64`,
  `µrad`), entry count, then `(line uint16, shift column float32, shift line float32)` per entry, then
  `40 B` spare.
- **Block 9 (`45 + 10n`)**: observation-time count and `(line uint16, MJD float64)` pairs. Segment 01 of the
  checked file reports `4` entries: line `1`, `201`, `442`, `550`.
- **Block 10 (`47 + 4n`)**: `uint32` length, entry count, then `(line uint16, error pixels per line uint16)`
  per entry, then `40 B` spare. Both checked objects carried `0` entries.
- **Block 11 (`259 B`)**: `uint16` length, `256 B` spare.
- **Block 12 (data)**: `lines × columns` `uint16` counts in row-major order starting at
  `total_header_length`. There is no legend block and no run-length layer in version 1.3 (the compressed
  HSD `R` variants predate it).

## 8. Calibration arithmetic

```text
IR:   L  = gain * DN + offset                                  [W m-2 sr-1 um-1]
      a  = h * c / (k * lambda)                                [K]
      b  = 2 * h * c^2 / (L * 1e6 * lambda^5) + 1
      Te = a / ln(b)                                           [K, effective]
      Tb = c0 + c1 * Te + c2 * Te^2                            [K]

VIS:  A  = 100 * c' * (gain * DN + offset)                     [% reflectance]
```

`lambda` enters in metres (`wavelength_um * 1e-6`), and the `1e6` converts `W m⁻² sr⁻¹ µm⁻¹` to
`W m⁻³ sr⁻¹`, because `c2` is defined per metre. Readers such as Satpy treat `DN = 0` as "no radiance" and
return `NaN`, and clip `Tb` at `>= 0`; state which convention was applied if a value is near either bound.

Checked decodes for `2026-12-08 00:00 UTC` (`Himawari-9`, `B13`, segment 06, full-disk row `2751`,
column `2750`, local row `0`):

| Quantity | Value |
| --- | --- |
| Count | `1800` |
| Radiance | `8.44314 W m⁻² sr⁻¹ µm⁻¹` |
| Effective temperature `Te` | `290.5425 K` |
| Brightness temperature `Tb` | `290.5655 K` |

The same segment's valid counts spread `129.47–297.44 K` with a median of `278.44 K` over a 200,000-pixel
sample. For `B01` segment 01 (full-disk row `1`, column `3114`, local row `0`, the first valid pixel),
`DN = 21` gives `L = 0.377352`, `c' = 0.00155885` and `A = 0.05882 %`.

## 9. Visibility (outside-scan) mask check

Counts equal to block 5's *outside scan* value (`65534`) are space, not data. Counts equal to *error*
(`65535`) are instrument errors. Counts at or above `2^valid_bits` are invalid for the stated depth
(`4096` for `12` valid bits, `2048` for `11`). All three must be masked **before** calibration, because
`65534` would otherwise decode to a finite radiance.

Verified counts for the `2026-12-08 00:00 UTC` slot:

| Object | Pixels | Outside (`65534`) | Error | Invalid (`>= 2^bits`) | Valid | Max valid count |
| --- | --- | --- | --- | --- | --- | --- |
| `B13 R20 S01` | `3,025,000` | `1,333,835` (`44.09%`) | `0` | `0` | `1,691,165` | `4054` (`< 4096`) |
| `B13 R20 S06` | `3,025,000` | `11,000` (`0.36%`) | `0` | `0` | `3,014,000` | `4052` |
| `B01 R10 S01` | `12,100,000` | `5,338,213` (`44.12%`) | `0` | `0` | `6,761,787` | `1045` (`< 2048`) |

Segment 01 is the northern rim of the disk, so roughly `44%` of it is space and the first valid pixel sits
`1558` columns in. Its first valid count (`4050`) decodes to `69.99834 K`, which is not a physical scene
temperature — exactly the case the mask exists to catch. A segment whose outside fraction is `0%` on the
disk's northern rim is a stronger signal of a wrong segment than of clear air.

## 10. Standalone header reader

```python
import bz2
import struct
from datetime import datetime, timedelta, timezone

MJD_EPOCH = datetime(1858, 11, 17, tzinfo=timezone.utc)
BLOCK_WIDTH = {10: 4}                       # block 10 length is uint32
BLOCK_SIZES = {1: 282, 2: 50, 3: 127, 4: 139, 5: 147, 6: 259, 7: 47, 11: 259}


def inflate(compressed, limit=64 << 20):
    """Concatenated bzip2 members -> HSD bytes, rejecting trailing or truncated data."""
    raw, rest = bytearray(), compressed
    while rest:
        if not rest.startswith(b"BZh"):
            raise ValueError("invalid bzip2 member or trailing bytes")
        decoder = bz2.BZ2Decompressor()
        raw.extend(decoder.decompress(rest, max_length=limit + 1))
        if len(raw) > limit or not decoder.eof:
            raise ValueError("truncated or oversized HSD stream")
        rest = decoder.unused_data
    return bytes(raw)


def parse_header(raw):
    header, offset = {}, 0
    for number in range(1, 12):
        width = BLOCK_WIDTH.get(number, 2)
        length = int.from_bytes(raw[offset + 1:offset + 1 + width], "little")
        if raw[offset] != number or length < 1 + width:
            raise ValueError("invalid HSD header block %d" % number)
        header[number] = raw[offset:offset + length]
        offset += length
    return header, offset


def describe(raw):
    h, header_len = parse_header(raw)
    text = lambda b: b.rstrip(b"\x00 ").decode("ascii", "replace")
    b1 = h[1]
    satellite, area, version = text(b1[6:22]), text(b1[38:42]), text(b1[82:114])
    start, end = (MJD_EPOCH + timedelta(days=d) for d in struct.unpack_from("<dd", b1, 46))
    declared_header, declared_data = struct.unpack_from("<II", b1, 70)
    bits, cols, rows, compression = struct.unpack_from("<HHHB", h[2], 3)
    sub_lon, cfac, lfac, coff, loff, rs, req, rpol = struct.unpack_from("<dIIffddd", h[3], 3)
    band, wavelength = struct.unpack_from("<Hd", h[5], 3)
    valid_bits, err_count, outside_count = struct.unpack_from("<HHH", h[5], 13)
    gain, offset = struct.unpack_from("<dd", h[5], 19)
    segments, sequence, first_line = struct.unpack_from("<BBH", h[7], 3)
    observations = struct.unpack_from("<H", h[9], 3)[0]
    errors = struct.unpack_from("<H", h[10], 5)[0]
    baseline = sum(BLOCK_SIZES.values()) + 61 + 45 + 47
    expected = baseline + 10 * struct.unpack_from("<H", h[8], 19)[0] + 10 * observations + 4 * errors
    if (declared_header != header_len or expected != header_len
            or declared_header + declared_data != len(raw)
            or declared_data != 2 * rows * cols or bits != 16 or compression != 0):
        raise ValueError("HSD byte lengths disagree with the header")
    calibration = {"band": band, "wavelength_um": wavelength, "valid_bits": valid_bits,
                   "error_count": err_count, "outside_scan_count": outside_count,
                   "gain": gain, "offset": offset}
    if band >= 7:
        calibration["c0"], calibration["c1"], calibration["c2"] = struct.unpack_from("<3d", h[5], 35)
    else:
        calibration["c_prime"] = struct.unpack_from("<d", h[5], 35)[0]
    return {"satellite": satellite, "observation_area": area, "format_version": version,
            "start_utc": start, "end_utc": end, "quality_flag_1": b1[78],
            "header_bytes": header_len, "data_bytes": declared_data,
            "block_lengths": {k: len(v) for k, v in h.items()},
            "columns": cols, "lines": rows,
            "projection": {"sub_lon": sub_lon, "CFAC": cfac, "LFAC": lfac, "COFF": coff,
                           "LOFF": loff, "Rs_km": rs, "req_km": req, "rpol_km": rpol},
            "calibration": calibration,
            "segments": {"total": segments, "sequence": sequence, "first_line": first_line},
            "observation_times": [
                {"line": struct.unpack_from("<H", h[9], 5 + 10 * i)[0],
                 "utc": MJD_EPOCH + timedelta(days=struct.unpack_from("<d", h[9], 7 + 10 * i)[0])}
                for i in range(observations)
            ],
            "error_blocks": errors}


def decode_brightness_temperature(count, calibration):
    """Count -> radiance -> effective temperature -> brightness temperature (kelvin)."""
    import math
    radiance = calibration["gain"] * count + calibration["offset"]
    lam = calibration["wavelength_um"] * 1e-6
    a = (6.62606957e-34 * 299792458.0) / (1.3806488e-23 * lam)
    b = (2 * 6.62606957e-34 * 299792458.0 ** 2) / (radiance * 1e6 * lam ** 5) + 1
    te = a / math.log(b)
    return radiance, te, max(0.0, calibration["c0"] + calibration["c1"] * te
                            + calibration["c2"] * te ** 2)
```

The length check is the useful part: `declared_header != header_len` catches a mis-walked block, and
`declared_data != 2 * rows * cols` catches a truncated object before any pixel is read. Tested on the three
objects in section 12, it raises nothing; on a truncated or re-compressed file it raises before calibration.

## 11. `s3://noaa-himawari9` replay

Anonymous S3, keyless. Both the HTTPS endpoint and boto3 work:

```python
import boto3
from botocore import UNSIGNED
from botocore.config import Config

s3 = boto3.client("s3", region_name="us-east-1", config=Config(signature_version=UNSIGNED))
bucket, prefix = "noaa-himawari9", "AHI-L1b-FLDK/2026/12/08/0000/HS_H09_20261208_0000_B13_FLDK_R20_"
listing = s3.list_objects_v2(Bucket=bucket, Prefix=prefix)
for entry in listing["Contents"]:
    print(entry["Key"], entry["Size"], entry["ETag"])
object_key = prefix + "S0610.DAT.bz2"
packed = s3.get_object(Bucket=bucket, Key=object_key)["Body"].read()
info = describe(inflate(packed))
```

The HTTPS equivalent of the listing is
`https://noaa-himawari9.s3.amazonaws.com/?list-type=2&prefix=<prefix>&max-keys=<n>`; the same key also
serves as `https://noaa-himawari9.s3.amazonaws.com/<key>`. Bucket names are `noaa-himawari8` and
`noaa-himawari9`, and the key pattern is
`AHI-L1b-FLDK/YYYY/MM/DD/HHmm/HS_H09_YYYYMMDD_HHmm_Bbb_FLDK_Rjj_Skkll.DAT.bz2`.

## 12. Verified objects (`2026-12-08 00:00 UTC`)

| Object | Compressed | SHA-256 | Blocks | Header / data | Band | Decoded |
| --- | --- | --- | --- | --- | --- | --- |
| `HS_H09_20261208_0000_B13_FLDK_R20_S0110.DAT.bz2` | `1,212,902 B` (`7` bzip2 members, ETag `eeeedb53b5c1cf4cc2fda56f4fe282db`) | `e2c7a48e19da9c52dbc633a32d13d8eb128903fc645b201c1853f5b427365b27` | `282/50/127/139/147/259/47/81/85/47/259` | `1,523 / 6,050,000` | `13` | `5500 × 550`, `44.09%` outside, `1,691,165` valid |
| `HS_H09_20261208_0000_B13_FLDK_R20_S0610.DAT.bz2` | `3,161,808 B` | `b0b21b8b15ec73c765ec8dc5bc5e242eb15cd8e72e38251d322d51d1828cdfb1` | same | `1,523 / 6,050,000` | `13` | row `2751`, col `2750`, `DN 1800`, `Tb 290.5655 K` |
| `HS_H09_20261208_0000_B01_FLDK_R10_S0110.DAT.bz2` | `2,912,365 B` (`27` members) | `0f9e5667372273e36304e71d691a85c6deb17a57c4e844e833a68953b9111ac9` | same | `1,523 / 24,200,000` | `1` | `11000 × 1100`, `44.12%` outside, `A = 0.05882 %` |

Reading these headers also confirms `sub_lon = 140.7°`, `Rs = 42,164 km`, `req = 6,378.137 km`,
`rpol = 6,356.7523 km` on every object, and `CFAC = 40932549` (`R10`) or `20466275` (`R20`).

## 13. Checks and limits

- Compare a decoded pixel against an independent reader for the same band, calibration mode and cell; the
  [regression cases](regressions.md) hold those values (`288.55476 K`, `32.70588%`, …) at stated
  tolerances.
- Always state whether a value came from the nominal (block 5 items 8/9) or updated (items 12/13)
  coefficients; they differ and both are "the file's calibration".
- `1.3` is the version in the checked objects. HSD `1.0–1.2` used different block 4/5 lengths, so validate
  through `total_header_length` rather than hard-coding offsets from another version.
- The `R` in `R20`/`R10` is the resolution code, not a revision; the `Skkll` suffix is segment `kk` of
  `ll`.

| Item | Evidence level |
| --- | --- |
| Block layout, offsets and byte-length checks | Decoded 2026-12-10 from the three objects in section 12 |
| Calibration arithmetic | Executed 2026-12-10; reproduces `290.5655 K` at `DN 1800` and matches Satpy's published formula |
| Outside-scan and valid-bit masks | Counted 2026-12-10 over two segments; `0` error and `0` invalid counts at the stated depths |
| `s3://noaa-himawari9` listing | Endpoint checked 2026-12-10 (keys, sizes, ETags); the boto3 form is Documented |
| Pixel-level agreement with Satpy | Replay pending — the regression table is the reference for that comparison |
