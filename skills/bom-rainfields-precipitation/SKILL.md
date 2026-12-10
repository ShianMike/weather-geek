---
name: bom-rainfields-precipitation
description: Retrieve and verify Australian Bureau of Meteorology Rainfields 3 radar precipitation grids from the NCI THREDDS archive. Use for gauge-adjusted rain depth (prcp-m15), corrected rain rate (prcp-crate), ground reflectivity, and site coverage. Covers the rq0/rainfields3 versus ob53 BARRA-R2 route distinction, the CC BY-NC 4.0 versus CC BY 4.0 licence boundary, and ODIM/CF rain depth (ACRR mm) versus rain rate (RATE mm/h) decoding.
metadata:
  source: self
  source_type: self
  risk: safe
---

# BoM Rainfields precipitation

## Overview

Rainfields 3 is the Australian Bureau of Meteorology's radar precipitation estimation system. The Australian Unified Radar Archive (AURA) at NCI supplies numerical Rainfields 3 grids as NetCDF4. The Bureau also publishes the national mosaic `IDR00004` and site maps as display products. AURA catalogs polar radar data separately. [NCI Rainfields products](https://opus.nci.org.au/spaces/NDP/pages/399803636/Rainfields+Products) · [AURA collections](https://opus.nci.org.au/spaces/NDP/pages/399803630/Operational+Radars+rq0) · [Bureau radar image guide](https://www.bom.gov.au/catalogue/Bureau_of_Meteorology_radar_images_user_guide.pdf)

Three similar-looking things get confused here, and they are not interchangeable:

| Thing | Route | What it is |
| --- | --- | --- |
| Rainfields 3 grids | NCI THREDDS `rq0/rainfields3/<site>/<year>/<product>/` | Radar rain rate or gauge-merged depth on a radar-centred grid |
| AURA polar radar | NCI THREDDS `rq0/<site>/<year>/` | Level 1, 1b and 2 sweeps and moments from the same radars |
| BARRA-R2 | NCI THREDDS `catalogs/ob53/`, catalog title `Bureau of Meteorology BARRA2` | A regional reanalysis (model), not an observation-derived radar product |

`rr2` is **not** Rainfields: that NCI project holds airborne geophysics and ground gravity. Routing on the
code alone returns a catalog that exists, which passes a status check and fails the task. Check the catalog
title. [Route matrix and licences](references/rainfields-archive.md#route-matrix-on-nci-thredds-checked-10-december-2026)

## When to Use

Use this skill to obtain a numeric rain rate or a gauge-adjusted rainfall depth within an Australian radar's usable coverage. For present-time delivery, verify the delay of the public archive or check the Bureau's operational product access terms. Use a different route when the request is a model forecast (ACCESS) or a reanalysis (BARRA-R2); neither is a radar observation.

## Prerequisites

Resolve the location, UTC interval, and requested quantity — depth in `mm`, rate in `mm h⁻¹`, or
reflectivity in `dBZ`. Use the Bureau's site information, the NCI THREDDS catalog, a ZIP reader, and a
CF-aware NetCDF reader (plus `h5py` for ODIM/HDF5 products).

NCI lists Rainfields 3 under **`CC BY-NC 4.0`** (non-commercial) while the AURA level 1 collection in the
same project carries a `CC BY 4.0` document. Confirm which collection a file came from and check reuse and
attribution for the intended output before publishing a derived number. [Bureau radar coverage](https://www.bom.gov.au/resources/observation-network/radar-network-coverage) · [NCI Rainfields 3 catalog](https://thredds.nci.org.au/thredds/catalog/rq0/rainfields3/catalog.html) · [Licence boundary](references/rainfields-archive.md#licensing-two-different-creative-commons-licences)

## Instructions

1. Select a site that covers the point and check site operation, terrain blockage, and availability for the requested period. Follow the NCI catalog from site to year, product, and day. Select `prcp-crate` for corrected rain rate, `prcp-m15` for merged gauge and radar 15-minute depth, or `gndrefl` for ground reflectivity. Confirm the catalog title names the product you expect (`rainfields3`, not `rr2`).
2. Use the catalog's file link. Identify the relevant NetCDF members in the daily ZIP and read their actual `start_time` and `valid_time` where available. Report the intervals present and any gaps. For a local reporting day, convert its endpoints to UTC using the site's reporting convention.
3. Decide whether the field is a **depth** or a **rate** before doing anything arithmetic. `prcp-m15` is a 15-minute depth in `mm` (`kg m⁻²`). A rate in `mm h⁻¹` becomes a depth only when multiplied by the interval it represents. ODIM/HDF5 products declare this in `what/quantity` as `ACRR` (`mm`, depth) or `RATE` (`mm h⁻¹`, instantaneous); CF NetCDF declares it in `units` (`kg m⁻²` versus `kg m⁻² s⁻¹`). [Depth versus rate](references/rainfields-archive.md#rain-depth-versus-rain-rate)
4. Locate the requested point with the file's CF grid mapping, coordinate units, and bounds. Confirm the selected field and apply its mask and packing once. Keep valid zero distinct from missing or invalid coverage: in the verified sample, packed code `0` is fill and packed code `1` decodes to `0.0 mm`.
5. Sum accumulation depths only for the intended non-overlapping intervals. In ODIM products use `what/startdate`–`what/enddate` for the real accumulation window instead of assuming a scan interval, and never add two windows that overlap. Report the source site, product and member, units, actual intervals, coverage and quality, and any partial result. Treat estimated depth as such when comparing it with a gauge.
6. State the licence with the result: `CC BY-NC 4.0` for Rainfields 3, `CC BY 4.0` for AURA level 1. A commercial or redistributed product needs a different source, and the choice should be visible in the output.

## Example

For “Read 15-minute radar rainfall near Sydney,” find the Terrey Hills `prcp-m15` archive and select the member whose time bounds match the request. The [Rainfields archive notes](references/rainfields-archive.md#observed-terrey-hills-file) give a checked cell and its packing: the `2022-02-24 12:00 UTC` member decodes row `269`, column `343` to **`15.0 mm`** and row `256`, column `256` to **`0.0 mm`** under scale `0.05`, offset `-0.05` and fill `0`.

## Limitations

Availability varies by site, date and product. Use the numeric archive for values and the Bureau's national mosaic for display.

- The Rainfields 3 archive under `rq0` is non-commercial; using it in a paid product is outside its licence even when the files are keyless.
- Rainfields depth is radar- and gauge-derived, not a gauge measurement. It carries beam-height, blockage and calibration error that a single gauge comparison will not reveal.
- NCI project codes are not product names, and the short URL form resolves for only some projects. `rq0` answers at the server root; `rr2` and `ob53` only answer under `catalogs/`.
- ACCESS and BARRA-R2 are model products with their own grids and validity rules. Quoting them as "the radar" changes the quantity; label the substitute.
- The Bureau's public pages returned `HTTP 403` to unauthenticated scripted requests on 2026-12-10, so operational status claims should be attributed to a dated human-readable page rather than to a scripted check.
