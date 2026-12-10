---
name: mobile-research-radars-raxpol-dow
description: Retrieve, decode, quality-control, and display mobile and field-campaign research radar observations including OU ARRC RaXPol, PX-1000, AIR, and OU-PRIME, and FARM/CSWR Doppler on Wheels (DOW6, DOW7, DOW8, COW). Use when resolving NCAR EOL, NASA GHRC IMPACTS, OU ARRC, or open-radar-data CfRadial and DORADE archives, fixing mobile GPS sentinel rays or truck heading offsets, mitigating X-band attenuation or Nyquist aliasing, and rendering PPI, RHI, or four-panel dual-pol plots.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Mobile Research Radars (RaXPol & DOW)

## Overview

Truck-mounted and rapidly deployable research radars capture tornado cores, supercell boundaries, winter snowbands, and squall-line mesovortices at finer temporal and spatial resolution than fixed operational S-band networks. Major fleets include the University of Oklahoma Advanced Radar Research Center (**ARRC**) **RaXPol** (Rapid-Scan X-band Polarimetric), **PX-1000**, and **AIR**, alongside the **FARM** (Flexible Array of Radars and Mesonets, formerly **CSWR**) **Doppler on Wheels** (**DOW6**, **DOW7**, **DOW8/RSDOW**) and **C-band on Wheels (COW)**. Use [radar product discovery](../radar-product-discovery/SKILL.md) to compare operational fixed networks, [radar dual-pol and hydrometeor analysis](../radar-dual-pol-and-hydrometeor-analysis/SKILL.md) for dual-pol hail/TDS conventions, [storm spotter and field observations](../storm-spotter-and-field-observations/SKILL.md) for broader campaign context, and [MRRL InterRAD volumes](../mrrl-interrad-volumes/SKILL.md) for converted live relays during active deployments.

## When to Use

- Locating and fetching archived campaign datasets for **RaXPol**, **DOW6/DOW7/DOW8**, **COW**, **PX-1000**, **AIR**, **OU-PRIME**, or peer research systems (**NOXP**, **SMART-R**, **TTUKa**).
- Decoding **CfRadial 1.x / 2.x** NetCDF sweeps and converting or inspecting legacy **DORADE** (`swp.*`) binary sweep files.
- Fixing mobile-radar geometry and QC pitfalls: `-9999.0` per-ray GPS drop-outs, vehicle heading azimuth offsets, platform elevation wobble, `xradar` ray reordering/dimension renaming, unclipped `RHOHV > 1.0`, dual-PRT vs. single-Nyquist velocity dealiasing, and severe **X-band (3 cm)** path attenuation.
- Rendering verified 4-panel dual-pol/moment **PPI** maps, **RHI** vertical cross-sections, or rapid-scan vortex animations.

## Prerequisites

- Python packages tested on Python `3.13.16`/`3.13.18`: `xradar`, `netCDF4`, `arm-pyart`, `matplotlib`, `numpy`, `scipy`, `pooch`, and `open-radar-data`.
- Optional CLI tool for raw DORADE (`swp.*`) conversion or batch CfRadial/SIGMET reformatting: **LROSE** `RadxConvert`.
- See [mobile radar specs and archives](references/mobile-radar-specs-and-archives.md), [decoding, QC, and display recipes](references/decoding-qc-and-display.md), and [verified mobile radar samples](references/verified-mobile-radar-samples.md).

## Instructions

1. **Resolve the campaign, radar platform, and access route first:**
   - **Open test & benchmark scans (`openradar/open-radar-data`):** Keyless GitHub corpus containing **DOW8** X-band PPI and RHI CfRadial files from **2021-10-11** (Illinois, `DoradeRadxFile`-converted from DORADE).
   - **NCAR EOL Field Data Archive (`https://data.eol.ucar.edu/`):** Primary permanent archive for major NSF campaigns, including **RaXPol** (PECAN `10.5065/D6VD6WV2` -> `dataset/485.106`; ESCAPE `10.26023/R6GB-28D4-CH01` -> `dataset/619.009`; VORTEX-SE DORADE `10.5065/D6XG9PV1` -> `dataset/541.009`) and **DOW/COW** (VORTEX2 `10.26023/XFZK-7QSA-K60M` -> `dataset/114.102`, `10.26023/58QZ-0F1G-RE0Q` -> `dataset/114.103`; PERiLS, RELAMPAGO, SNOWIE master lists). Note EOL landing pages are JavaScript SPA portals (`Order Data` / `datahelp@eol.ucar.edu`), not direct anonymous directory trees.
   - **NASA GHRC DAAC (Earthdata Login required):** Search NASA CMR (`https://cmr.earthdata.nasa.gov/search/collections.json?keyword=RaXPol`) for **IMPACTS RaXPol** (`C3181083175-GHRC_DAAC`, `raxpolimpacts` v1, `2022–2023`); granule downloads redirect (`HTTP 302`) to `urs.earthdata.nasa.gov`.
   - **OU ARRC Curated Portal & RadarHub (`https://arrc.ou.edu/data.html`):** Serves direct HTTPS ZIP/TAR archives supporting HTTP **`Accept-Ranges: bytes`** for single-scan extraction (verified for **PX-1000** Moore EF5 `2013-05-20`, **AIR** El Reno `2013-05-31`, **OU-PRIME** DORADE `2010-05-10`, and **PECAN/2017 PX-1000**). For raw/recent **RaXPol** scans not posted as open ZIPs, check **`https://radarhub.arrc.ou.edu`** or email `data@arrc.ou.edu`.
   - **FARM/CSWR & MRRL InterRAD:** Check `https://www.farmfacility.org/` (`https://www.cswr.org/` heritage fallback — note both failed automated Linux GETs on Dec 9, 2026) and MRRL `https://feeds.mrrl.net/polling/` only for live deployments when FARM/UAH streams are actively polling (`0` active research dirs observed Dec 9, 2026).

2. **Decode CfRadial1/2 or convert DORADE (`swp.*`) while guarding against reader quirks:**
   - Open CfRadial1 files with `netCDF4.Dataset`, `xradar.io.open_cfradial1_datatree(path)`, or `pyart.io.read_cfradial(path)`.
   - Expect **`xradar` ray-dimension renaming and sorting:** `open_cfradial1_datatree()` renames the native `'time'` dimension to **`'azimuth'`** on PPI sweeps and **`'elevation'`** on RHI sweeps, and sorts rays by angle. When overlapping rays revisit the same azimuth (as in `DOW8 PPI 1` sector turnarounds near `326.04°`), match `xradar` rays to native `netCDF4` rays by **`time`** rather than azimuth alone.
   - Expect **DORADE quirks:** Legacy DORADE sweep files (`VOLD`...`SWIB`) can start with a `COMM` comment block before `VOLD` and store `RADD` radar longitude/latitude/altitude at big-endian offsets `+80/+84/+88` (`lat`/`lon`/`alt_km`). Because neither `xradar 0.14.0` nor default `pyart` (without TRMM RSL) opens raw `swp.*` directly, convert DORADE sweeps to CfRadial first with **LROSE `RadxConvert`** (`RadxConvert -v -outdir <out> -f swp.*`).

3. **Apply mobile-radar geometry, QC, attenuation, and dealiasing checks:**
   - **Mobile GPS sentinel drop-outs (`-9999.0`):** `DOW8 PPI 1` stores `25/731` rays with `latitude = longitude = altitude = -9999.0`. Calling `dt.xradar.georeference()` directly fails with `pyproj` `CRSError` (`lat_0`/`lon_0` `nan`); compute clean valid medians (`arr[arr > -900]`) or interpolate good GPS rays onto the sweep before georeferencing.
   - **True-north truck heading calibration:** Verify `azimuth_correction` or rotate raw truck-relative azimuths via `az_true = (az_raw + heading_offset) % 360.0` before computing `(x, y)` or merging multi-Doppler lobes; check `elevation` jitter against `fixed_angle` on unstable soft-ground setups.
   - **Unmasked moments & dual-PRT velocity:** Exclude low-quality noise gates (`NCP < 0.3`, `RHOHV < 0.7`, or masked `DBZ`) with a `pyart.filters.GateFilter` **before** calling `pyart.correct.dealias_region_based()` — unmasked noisy `DOW8 VEL` (`1.45M` gates) stalls the solver or produces extreme outliers (`-99.4..+111.2 m/s`), and do **not** run single-Nyquist dealiasing on already dual-PRT unfolded `VEL` (`|VEL| > nyquist_velocity`, vs. folded `PX-1000` where `GateFilter` dealiasing succeeded in `0.72 s`).
   - **Dual-pol & X-band physics:** Clip or flag unphysical correlation estimates **`RHOHV > 1.0`** (`52,836` raw gates in `PX-1000` peaking at `7.571`) separately from low-`RHOHV` **Tornado Debris Signatures** (`DBZ >= 40 dBZ` with `0.2 <= RHOHV < 0.75`). Estimate 2-way **X-band (3 cm)** differential phase attenuation using `A_H ≈ alpha * ΔΦ_DP` (`alpha ≈ 0.28 dB/deg`) across `RHOHV >= 0.95` rain cores before interpreting reflectivity peaks behind heavy precipitation.

4. **Display PPI, RHI, and 4-panel dual-pol fields with standard conventions:**
   - Transform `(range_km, az_rad, el_rad)` using the 4/3 effective Earth radius (`Re = 6371.0 * 4/3`) for `z` and horizontal ground range `s = r * cos(el)` on RHIs.
   - In **`Py-ART 2.3.0`**, colormaps register directly in Matplotlib **without** a `pyart_` prefix (`"NWSRef"`, `"NWSVel"`, `"RefDiff"`, `"HomeyerRainbow"`, `"ChaseSpectral"`, `"NWS_CC"`, `"NWS_SPW"`); do not import `pyart.graph.cm` directly (`ModuleNotFoundError` in `2.3.0`).
   - Always label panel titles with exact variable name, native units, scan mode, elevation/azimuth, and exact UTC `start_time..end_time`, overlay range rings (km) on PPIs, and mark mobile truck origin `(0, 0)`.

5. **Preserve provenance and research-only safety boundaries:**
   - Record dataset DOI/archive URL, vehicle/radar name, native file SHA-256, `platform_is_mobile`, GPS coordinate handling, Nyquist/PRT parameters, and any Earthdata/EOL order gate without bypassing authentication.
   - Keep this workflow strictly to post-event scientific analysis, verification, and visualization — never output live storm-chasing routing or road-intercept guidance.

## Example

**Request:** Verify DOW8 PPI/RHI and OU ARRC PX-1000 / OU-PRIME decoding, mobile QC, and rendered PNG plots (`2026-12-09T16:14–16:30 UTC`).

- **`DOW8 PPI 1` (`cfrad.20211011_201557.188_to_20211011_201617.720_DOW8_PPI.nc`, `17,966,517 B`, `9.45 GHz`, `nyquist=15.862 m/s`):** `731 × 1984` (`20.532 s` scan at `17.55°/s`), `25/731` `-9999.0` GPS rays cleaned to `40.0148°N, -88.3318°E, 212 m`. Cross-reader peak `DBZHC` (`53.350 dBZ`, `r=62.92 km`, `z=1089.47 m`) agreed within `0.00e+00` across `netCDF4`, `xradar`, and `Py-ART`; `NCP >= 0.3` retained `554,565 / 1,236,873` (`44.8%`) gates; PPI 4-panel (`1800×1500` PNG, `3,253,477 B`) and RHI 2-panel (`1650×1200` PNG, `666,779 B`) rendered cleanly.
- **`OU ARRC PX-1000` (`cfrad.20130520_195745_PX1000_v145_s1.nc`, `8,706,404 B` via HTTP Range from `558 MB` Moore EF5 ZIP):** `360 × 2010` (`30 m` gates, `v_nyq=15.7068 m/s`), peak `DBZ=61.630 dBZ` agreed within `0.00e+00`, `GateFilter` dealiasing unfolded `1,724` velocity jumps into `[-36.09, +45.87] m/s` in `0.72 s`, `ΔΦ_DP = 74.13°` implied `~20.76 dB` 2-way X-band attenuation, `573` TDS candidates (`Z>=40, 0.2<=RHOHV<0.75`) flagged, and 4-panel dual-pol PNG (`1800×1500`, `1,018,921 B`) verified. See [verified samples](references/verified-mobile-radar-samples.md).

## Limitations

- Automated HTTP downloads of **RaXPol** datasets at **NCAR EOL** require submitting interactive SPA order forms (`Order Data`) and at **NASA GHRC DAAC** require **NASA Earthdata Login** credentials (`HTTP 302` redirect observed); anonymous automated Linux GETs to `farmfacility.org` and `cswr.org` also failed connection checks (`ERR`).
- Converted archive snapshots (such as the `2021-10-11 DOW8` files) can set `platform_is_mobile="false"` and freeze GPS arrays or omit vehicle heading metadata; never assume CfRadial global flags guarantee static coordinates without inspecting all `1D` ray arrays.
- High-attenuation X-band measurements through hail or intense tornado debris can suffer complete signal extinction that `Φ_DP` linear scaling alone cannot recover without dual-radar comparison.
