---
name: polar-orbiting-satellite-swaths
description: Discover, retrieve, and calibrate polar-orbiting satellite swath granules and ocean/visual products, including NOAA-20 and NOAA-21 VIIRS I-band and DNB HDF5 SDR+GITCO pairs on AWS Open Data, NOAA ASCAT ocean vector winds, EUMETSAT Metop swaths, and NASA GIBS WMTS tiles. Use when pairing SDR radiometry with geolocation files, masking VIIRS bow-tie deletion fill values, or handling polar antimeridian crossings.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Polar-Orbiting Satellite Swaths

Discover and decode polar-orbiting swath granules (`VIIRS` I-band & Day/Night Band), match separate SDR radiometry and terrain-corrected geolocation files, mask bow-tie fill codes, and route ocean scatterometer and tiled visual products.

## Overview

Unlike geostationary fixed-grid imagery (`GOES ABI`, `Himawari AHI`, `Meteosat FCI`), Low Earth Orbit (LEO) polar-orbiting swaths offer sub-kilometer spatial resolution (`375 m` VIIRS I-bands, `750 m` M-bands/DNB) at specific sun-synchronous overpass windows rather than continuous full-disk cadences. NOAA NODD JPSS archives store sensor radiances/brightness temperatures (`SVI01`–`SVI05`, `SVDNB`) and terrain-corrected coordinates (`GITCO`, `GDNBO`) in **separate HDF5 files** whose creation timestamps (`_c...`) differ even for the exact same overpass granule (`dYYYYMMDD_tHHMMSSd_eHHMMSSd_bNNNNN`), and contain edge bow-tie deletion pixels (`uint16 >= 65528`) plus frequent ±180° antimeridian crossings.

## When to Use

- Retrieve NOAA-20 (`j01`) or NOAA-21 (`j02`) VIIRS I-band (`I1`–`I5`) or Day/Night Band (`DNB`) SDR + matched geolocation (`GITCO`/`GDNBO`) granules for high-latitude storms, thermal IR cloud tops, fires, or nocturnal lights.
- Decode HDF5 `BrightnessTemperature` (`uint16`), apply `BrightnessTemperatureFactors` (`scale * raw + offset`), and mask bow-tie deletion & fill codes cleanly.
- Route visual polar/global mosaic inspection to **NASA GIBS / Worldview**, ocean surface wind vectors to **NOAA NESDIS ASCAT**, or European polar soundings/imagery to **EUMETSAT Metop**.

## Prerequisites

- `h5py` and `numpy` for reading VIIRS SDR & GITCO HDF5 granules, plus `xml.etree.ElementTree` for S3 XML listings (`noaa-nesdis-n21-pds`, `noaa-nesdis-n20-pds`).
- See [polar swath sources](references/polar-swath-sources.md), [polar swath Python recipes](references/polar-swath-recipes.md), and [NOAA JPSS AWS registry](https://registry.opendata.aws/noaa-jpss/).

## Instructions

1. **Verify polar swath geometry, overpass time, and product tier.**
   - Check orbit timing carefully: sun-synchronous satellites capture ~1.5-minute granules (`~85 s` along-track segments); mid-latitude coverage typically yields ~2–4 passes per satellite per day, while polar regions see overlapping consecutive orbits.
   - Distinguish **numerical HDF5 SDR radiometry** (`noaa-nesdis-n21-pds`, `noaa-nesdis-n20-pds`) from **rendered visual tile layers** ([NASA GIBS API](https://nasa-gibs.github.io/gibs-api-docs/) / [NASA Worldview](https://worldview.earthdata.nasa.gov/)).
2. **Pair SDR radiometry and geolocation HDF5 granules by granule stem.**
   - List `https://noaa-nesdis-n21-pds.s3.amazonaws.com/?list-type=2&prefix=VIIRS-I5-SDR/YYYY/MM/DD/` (or `VIIRS-DNB-SDR/`, `noaa-nesdis-n20-pds`).
   - Match each SDR granule (`SVI05_j02_dYYYYMMDD_tHHMMSSd_eHHMMSSd_bNNNNN_c..._ops.h5`) to its companion terrain-corrected geolocation file (`VIIRS-IMG-GEO-TC/YYYY/MM/DD/GITCO_j02_dYYYYMMDD_tHHMMSSd_eHHMMSSd_bNNNNN_c..._ops.h5` — or `VIIRS-DNB-GEO/` `GDNBO` for DNB). **Match on `dYYYYMMDD_t..._e..._bNNNNN`**, never on the creation tag `_c...`.
3. **Decode VIIRS `uint16` calibration, bow-tie deletion flags, and ±180° bounds.**
   - Read `/All_Data/VIIRS-I5-SDR_All/BrightnessTemperature` (`uint16`) and `/All_Data/VIIRS-I5-SDR_All/BrightnessTemperatureFactors` (`[scale, offset]`), plus `/All_Data/VIIRS-I5-SDR_All/QF1_VIIRSIBANDSDR`.
   - **Mask before calibrating:** Exclude all special VIIRS `uint16` fill/bow-tie deletion flags (`raw >= 65528`, covering `65532` bow-tie deletion and `65533`–`65535` missing/error codes). For unmasked pixels, compute `BT_K = raw * scale + offset`.
   - From paired `GITCO` (`/All_Data/VIIRS-IMG-GEO-TC_All/Latitude` and `Longitude`), inspect `Longitude` for antimeridian jumps (`[-180.000, 180.000]`) and filter geolocation fill (`<= -900`) before clipping or reprojecting.
4. **Route ASCAT ocean winds, Metop, and NASA GIBS visuals.**
   - Use [NOAA ASCAT Data](https://manati.star.nesdis.noaa.gov/datasets/ASCATData.php) for polar-orbiting scatterometer ocean surface wind vectors, [EUMETSAT Metop](https://www.eumetsat.int/metop-instruments) for AVHRR/IASI/ASCAT Level-1/2 collections, and [NASA GIBS API](https://nasa-gibs.github.io/gibs-api-docs/) for fast global WMTS visual backdrops.

## Example

**Request:** Verify NOAA-21 (`j02`) VIIRS I5 (`11.45 µm` 375 m IR) and matched `GITCO` calibration, bow-tie masking, and bounds for orbit `b21121` (`2026-12-08 00:01:11–00:02:36 UTC`).

1. **Matched AWS NODD Pairs (`noaa-nesdis-n21-pds`):**
   - `SVI05_j02_d20261208_t0001119_e0002366_b21121_c20261208002402274000_oebc_ops.h5` (`25,041,871 bytes`, `SHA-256 1a239858...`).
   - `GITCO_j02_d20261208_t0001119_e0002366_b21121_c20261208002144545000_oebc_ops.h5` (`93,591,623 bytes`, `SHA-256 c6d26c33...`) — notice `_c` timestamps differ by ~2.3 min despite sharing exact `d20261208_t0001119_e0002366_b21121`.
2. **Decoded Arrays & Bow-Tie Fill Check:**
   - Grid shape `(1536, 6400)` `uint16`; `BrightnessTemperatureFactors = [scale=0.0035100034438073635, offset=150.0]`.
   - `1,265,664 / 9,830,400` (**`12.88%`**) pixels were masked as bow-tie deletion / fill (`raw >= 65528`).
   - Remaining calibrated `BT`: **`216.51` to `277.32 K`** (`-56.64` to `+4.17 °C`) across `lat=[48.851°, 60.661°]`, crossing the ±180° antimeridian (`lon=[-180.000°, 180.000°]`).

## Limitations

- Single polar-orbiting granules give brief snapshots (`~85 s` swath) with multi-hour revisit gaps at low/mid latitudes; pair with geostationary imagers ([GOES ABI](../goes-abi-imagery/SKILL.md), [Himawari AHI](../himawari-ahi/SKILL.md), [Meteosat FCI](../eumetsat-meteosat-imagery/SKILL.md)) for temporal continuity.
- Unmasked VIIRS bow-tie deletion pixels (`65532`+) decode to nonsensical values (`~380 K`) if `BrightnessTemperatureFactors` is applied blindly without `>= 65528` filtering.
- `GITCO` terrain-corrected geolocation granules are ~3–4× larger (`~93.6 MB`) than a single I-band SDR file (`~25.0 MB`), and swaths straddling `180°E/W` require antimeridian-aware bounding boxes.
