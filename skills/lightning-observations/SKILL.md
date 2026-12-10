---
name: lightning-observations
description: Discover, retrieve, and decode spaceborne and ground-based lightning observations, including NOAA GOES-16/18/19 GLM L2 LCFA NetCDF4 files, EUMETSAT MTG Lightning Imager references, 3D VHF Lightning Mapping Array source files (LYLOUT ASCII), and ground LF/VLF stroke networks (NLDN, ENTLN, WWLLN, EUCLID, Blitzortung). Use when counting lightning flashes, mapping flash structure in three dimensions, checking optical energy and quality flags, QC-ing VHF sources by station count and chi-square, clustering sources into flashes, or contrasting total lightning against cloud-to-ground stroke data.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Lightning Observations

Retrieve and decode spaceborne optical lightning files (`GLM-L2-LCFA`), 3D VHF Lightning Mapping Array source files (`LYLOUT`), and match ground-based stroke network capabilities to user requests.

## Overview

Lightning observations fall into three distinct physical regimes: geostationary optical imagers (GOES GLM and Meteosat MTG LI) that continuously observe total in-cloud and cloud-to-ground (IC+CG) optical radiance within their field of view without stroke polarity or peak current; 3D VHF Lightning Mapping Arrays (LMAs) that time-of-arrival locate individual VHF breakdown sources in latitude, longitude, and altitude (~10s ns timing errors, ~10s m in-network position errors) from which flashes must be clustered; and ground-based LF/VLF networks (WWLLN, EUCLID, NLDN/ENTLN) that geolocate lightning strokes with timing, polarity, and peak current (`kA`). This skill routes requests to open AWS GOES GLM NetCDF4 granules, decodes LMA `LYLOUT` source files with a pure-Python parser and QC contract, and documents EUMETSAT MTG LI and commercial/consortium ground networks, enforcing GLM unit and quality-flag contracts throughout.

## When to Use

- Retrieve 20-second `GLM-L2-LCFA` lightning flash, group, and event NetCDF4 granules from GOES-East (`G19` / historical `G16`) or GOES-West (`G18`).
- Decode `flash_lat`, `flash_lon`, `flash_energy` (`J`), `flash_area` (`m²`), and `flash_quality_flag` cleanly.
- Explain why an optical flash count differs from a ground-based cloud-to-ground (CG) stroke count, polarity, or peak-current report.
- Locate EUMETSAT MTG Lightning Imager (`EO:EUM:DAT:0691`) coverage over Europe, Africa, and the Atlantic.
- Decode VHF Lightning Mapping Array `LYLOUT` source files (`.dat` / `.dat.gz`): UTC seconds-of-day, latitude, longitude, altitude MSL (`m`), reduced `chi^2`, power (`dBW`), and hex station bitmask.
- QC LMA sources (`n_stations >= 6`, `chi2 <= 1.0`, `alt < 20000 m`), cluster them into flashes (`dt <= 0.15 s`, `dr <= 3 km`), and derive 3D flash rates, flash extent, or charge-layer structure.
- Route LMA archive requests to OK-LMA, NASA GHRC (`NALMA` / `DC3` / `RELAMPAGO` via Earthdata CMR), or NCAR EOL / NSSL field-campaign holdings (`PERiLS` / `VORTEX-SE` / `TELEX`).

## Prerequisites

- `netCDF4` (or `h5netcdf`/`xarray`) and `numpy` for reading packed `GLM-L2-LCFA` NetCDF4 files.
- S3 HTTP XML listing client (`urllib.request` + `xml.etree.ElementTree`) for unauthenticated AWS NODD buckets (`noaa-goes19`, `noaa-goes18`, `noaa-goes16`).
- Python standard library (`gzip`, `datetime`, `bin`) for the `LYLOUT` pure-Python parser; no external packages needed for source decoding or greedy flash clustering.
- See [lightning sources](references/lightning-sources.md), [LMA and ground networks](references/lma-and-ground-networks.md), and [EUMETSAT Meteosat imagery](../eumetsat-meteosat-imagery/SKILL.md) for MTG LI details.

## Instructions

1. **Resolve platform, field of view, and physical quantity.**
   - Determine whether the area lies in GOES-East (`75.2°W`, operational `G19`, earlier archive `G16`), GOES-West (`137.2°W`, `G18`), or Meteosat `0°` (`MTG-I1` LI).
   - Check whether the user wants **total lightning density/flash energy** (optical GLM/LI) or **CG stroke polarity and peak current (`kA`)** (ground RF/VLF networks). Disclose this physical boundary explicitly.
2. **List 20-second `GLM-L2-LCFA` NetCDF4 granules by UTC day-of-year.**
   - Convert the target UTC timestamp to `YYYY/DDD/HH` (3-digit day of year `001`–`366`).
   - Query `https://noaa-goes19.s3.amazonaws.com/?list-type=2&prefix=GLM-L2-LCFA/YYYY/DDD/HH/` (or `noaa-goes18` / `noaa-goes16`). Note that GOES-19 replaced GOES-16 operationally in 2025.
   - Select granules covering `[time_coverage_start, time_coverage_end]` (`OR_GLM-L2-LCFA_G19_sYYYYDDDHHMMSSd_...nc`).
3. **Decode variables, scale/offset packing, units, and quality flags.**
   - Inspect global attributes (`platform_ID`, `time_coverage_start`, `time_coverage_end`, `spatial_resolution='8km at nadir'`) and event/group/flash dimensions (`number_of_events`, `number_of_groups`, `number_of_flashes`). Note that quiet 20-second periods may legitimately have `number_of_flashes=0`.
   - Read variable attributes carefully: `flash_area` has **`units='m2'`** (divide by `1e6` for `km²`; packed as unsigned 16-bit integer with `scale_factor` and `_Unsigned='true'`), and `flash_energy` has **`units='J'`**. Ensure your NetCDF reader applies `scale_factor`, `add_offset`, and unsigned decoding rather than reading raw integers.
   - Inspect `flash_quality_flag`: only `0` (`good_quality_qf`) represents unflagged flashes, while `1`, `3`, and `5` indicate timing order, event-count threshold, or duration threshold degradation (`flag_meanings` attribute). Never discard or silently treat flagged flashes as nominal without reporting counts.
4. **Handle Europe/Africa and ground-network requests.**
   - For Europe/Africa spaceborne optical lightning, route to MTG LI (`EO:EUM:DAT:0691`) documented in [EUMETSAT Meteosat imagery](../eumetsat-meteosat-imagery/SKILL.md) (requires EUMETSAT Data Store / EUMDAC credentials).
   - For stroke polarity, peak current (`kA`), or verified global VLF/LF archives, state the access terms for [WWLLN](https://wwlln.net/), [EUCLID](https://www.euclid.org/), or commercial U.S./global networks (NLDN, ENTLN); do not substitute GLM optical counts as CG stroke currents.
5. **Map 3D flash structure and rates with VHF Lightning Mapping Arrays.**
   - Choose the network by time and place: OK-LMA ([apps.nssl.noaa.gov/oklma/](https://apps.nssl.noaa.gov/oklma/)), NASA GHRC collections via Earthdata CMR (`NALMA`, `DCLMA`, RELAMPAGO LMA), or NCAR EOL / NSSL campaign holdings (`PERiLS`, `VORTEX-SE`, `TELEX`) — access terms are itemized in [LMA and ground networks](references/lma-and-ground-networks.md).
   - Decode `LYLOUT` files with the pure-Python parser in that reference: a dynamic header block ends with `*** data ***`, then one source per line (UTC seconds-of-day, lat, lon, altitude MSL `m`, reduced `chi^2`, power `dBW`, hex station bitmask). Decode contributing stations with `bin(int(mask, 16)).count('1')` and cross-check the header's station table.
   - Apply mandatory QC before any science: `n_stations >= 6` (Fuchs et al. 2016 default; some campaign processing uses `>= 7`), `chi2 <= 1.0`, `alt < 20000 m`; report how many sources each filter removed.
   - Cluster surviving sources into flashes with the xlma contract (`dt <= 0.15 s`, `dr <= 3 km`, plus a minimum points-per-flash threshold) before computing flash rates or flash extent. A VHF *source* is not a *flash*, and neither is a *CG stroke* — disclose which object the user's number counts.

## Example

**Request:** Verify GOES-19 `GLM-L2-LCFA` flash counts, units, and quality flags around `2026-12-08 12:02Z`.

1. Listed `GLM-L2-LCFA/2026/342/12/` on `noaa-goes19.s3.amazonaws.com` (day of year `342`) and fetched `OR_GLM-L2-LCFA_G19_s20263421202000_e20263421202200_c20263421202216.nc` (`230,836 bytes`, `SHA-256 c3c81f261f3f1dbc9424364b5be8e2e6c2cf53d612f3ddd3356ceeb2e025e714`).
2. Decoded:
   - Window: `2026-12-08T12:02:00.0Z` to `2026-12-08T12:02:20.0Z` (`platform_ID='G19'`, `spatial_resolution='8km at nadir'`).
   - Counts: `6,320` events, `3,288` groups, `122` flashes (`105` with `flash_quality_flag=0`, `17` flagged `qf in {1,3,5}`).
   - Flash bounds: `flash_lat` `-32.5163°` to `41.3337°`, `flash_lon` `-91.8355°` to `-22.2879°`, `flash_energy` `3.285e-15` to `9.318e-12 J`.
   - Sample `[0]`: `lat=-3.4869°`, `lon=-22.2985°`, `energy=8.054e-12 J`, `flash_area=223,561,728.0 m²` (`223.56 km²`), `flash_quality_flag=3` (`degraded_due_to_flash_constituent_event_count_exceeds_threshold_qf`).

**Request:** Map 3D flash structure and flash rates for one storm hour from a VHF Lightning Mapping Array.

1. Identify the operating network and archive (OK-LMA, GHRC `NALMA`/`DCLMA`/RELAMPAGO, or NCAR EOL campaign holdings such as `PERiLS` or `VORTEX-SE`) and record the access terms and file identity (collection ID, file name, SHA-256).
2. Decode the hour's `LYLOUT_YYMMDD_HHMMSS_SSSS.dat` / `.dat.gz` files with the bundled pure-Python parser; parse the header's start date and locate the `*** data ***` marker before reading rows.
3. Apply QC (`n_stations >= 6`, `chi2 <= 1.0`, `alt < 20000 m`), then cluster sources into flashes (`dt <= 0.15 s`, `dr <= 3 km`) and report the source count, flash count, flash-rate time series, and charge-layer altitude distribution.
4. Record the station-mask decode check (e.g., `bin(int('0x0003', 16)).count('1') == 2`).

*Verification level: `Documented` — the format and QC contract follow the published LMA documentation and the xlma-python / radarx reader behavior; no LMA file has yet been retrieved or decoded on a hosted run (`Replay pending`), so exact source and flash counts are pending.*

## Limitations

- Optical sensors detect cloud-top light scattering (~8 km GLM nadir footprint); bright clouds without ground contact can register as optical flashes, while optically thick cores can attenuate weak low-level strokes.
- Public anonymous AWS buckets (`noaa-goes19`, `noaa-goes18`, `noaa-goes16`) do not include ground-based CG/IC classifications or peak currents (`kA`).
- MTG Lightning Imager (`EO:EUM:DAT:0691`) requires registered EUMETSAT Data Store / EUMDAC credentials, and WWLLN, EUCLID, and NLDN/ENTLN historical stroke tables are non-public/commercial or institutional-agreement datasets.
- LMA networks have a limited effective range (roughly `100–200 km`): beyond it, position errors grow and station counts fall, so QC thresholds bite hardest near the network edge. VHF sources carry no stroke polarity or peak current.
- LMA archives are registration-gated (OK-LMA/NCAR EOL) or field-campaign-scoped (GHRC `DC3`, `RELAMPAGO`, GOES-R PLT; NCAR EOL `PERiLS`/`VORTEX-SE`), and no LMA route in this skill has yet been sample-decoded (`Replay pending`).
