---
name: soil-moisture-and-land-surface
description: Retrieve and verify in-situ and gridded soil moisture and soil temperature across NOAA USCRN, USDA NRCS SCAN, NOAA GFS SOILW/TSOIL, NASA SMAP, NASA NLDAS-2, and ISMN. Use when checking probe depths, volumetric units (m3/m3 vs percent), missing sentinels (-99/-9999), ocean/land masking, and frozen-soil flags.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Soil moisture and land surface

## Overview

In-situ soil networks, land-surface models, and L-band microwave satellites measure fundamentally different vertical depths and physical quantities. Dielectric probes in **NOAA USCRN** and **USDA SCAN** report point volumetric water content (`m³/m³` or `%`) at discrete depths (`5–100 cm` or `2–40 in`), **NOAA GFS** models `0–10 cm` top-layer soil moisture (`SOILW`) and temperature (`TSOIL`), and **NASA SMAP** observes top `~5 cm` radar/radiometer brightness temperatures—where **frozen ground invalidates dielectric soil-moisture retrievals** unless explicitly flagged. [NOAA USCRN](https://www.ncei.noaa.gov/access/crn/) · [NSIDC SMAP L3](https://nsidc.org/data/spl3smp_e)

## When to Use

Use this skill to discover or check soil moisture (`VWC`), soil temperature, land-surface model layers, or frozen-ground conditions for agricultural, flood-antecedent, or drought assessments. For snow water equivalent (`SWE`) and snowpack depth, pair with [snowpack and sea ice](../snowpack-and-sea-ice/SKILL.md).

## Prerequisites

Resolve the region, UTC date range, sensor depth (`5 cm`, `10 cm`, `20 cm`, `50 cm`, `100 cm`, or `-2`/`-8 in`), and whether you need point probe time series (`m³/m³` or `%`) or gridded spatial coverage (`SMAP`, `NLDAS-2`, or `GFS`). Review [soil and land-surface sources](references/soil-land-sources.md) and standalone Python helpers in [soil and land-surface recipes](references/soil-land-recipes.md).

## Instructions

1. **Select the soil moisture or land-surface route:**
   - **NOAA USCRN (U.S. climate reference stations, keyless HTTPS):** Fetch [USCRN hourly headers (`HEADERS.txt`)](https://www.ncei.noaa.gov/pub/data/uscrn/products/hourly02/HEADERS.txt) and station `.txt` files under [USCRN hourly02/2026/](https://www.ncei.noaa.gov/pub/data/uscrn/products/hourly02/2026/) or [daily01/2026/](https://www.ncei.noaa.gov/pub/data/uscrn/products/daily01/2026/). Parse fixed whitespace columns for `SOIL_MOISTURE_5/10/20/50/100` (`m³/m³`) and `SOIL_TEMP_5/10/20/50/100` (`°C`), filtering `-99.000` / `-9999.0` sentinels. [NOAA USCRN](https://www.ncei.noaa.gov/access/crn/)
   - **USDA NRCS SCAN (U.S. agricultural stations, AWDB REST API):** Query `/stations?stationTriplets=*:<STATE>:SCAN` and `/data?elements=SMS:-2,SMS:-8,STO:-2` via the AWDB REST API. Note `SMS` returns volumetric percentage (`%`, divide by `100` for `m³/m³`) and `STO` returns `°F`, and note that `wcc.sc.egov.usda.gov` timed out from some Windows networks while succeeding on the tested Linux host. [USDA AWDB REST Swagger](https://wcc.sc.egov.usda.gov/awdbRestApi/swagger-ui/index.html)
   - **NOAA GFS `0.25°` Land-Surface (`SOILW` & `TSOIL`):** Subset `:SOILW:0-0.1 m below ground:` (`Proportion`, `0–1 m³/m³`) and `:TSOIL:0-0.1 m below ground:` (`K`) from GFS `.idx` via HTTP `Range` requests. Ocean points decode as `NaN` in `cfgrib`. [NOAA GFS AWS archive](https://registry.opendata.aws/noaa-gfs-bdp-pds/)
   - **Satellite & Land Assimilation Archives (Registered Earthdata / ISMN):** Use [NSIDC SMAP L3 (`SPL3SMP_E`, 9 km)](https://nsidc.org/data/spl3smp_e), [NSIDC SMAP L4 (`SPL4SMGP`, 9 km root-zone)](https://nsidc.org/data/spl4smgp), [NASA NLDAS-2 (`0.125°` CONUS)](https://ldas.gsfc.nasa.gov/nldas) (NASA Earthdata Login required), and [ISMN](https://ismn.earth/en/) for harmonized global in-situ soil networks (free registration).
2. **Enforce frozen-soil and probe-depth checks:**
   - Check soil temperature (`SOIL_TEMP_5`, `STO:-2`, or `TSOIL <= 273.15 K` / `0.0 °C`) beside every dielectric soil-moisture reading: when pore water freezes, dielectric sensors drop sharply and report liquid-equivalent water rather than total soil water/ice.
   - Never average `5 cm` surface probes with `50 cm` or `100 cm` root-zone probes without preserving each layer depth explicitly.
3. **Report complete provenance:** State network/dataset, sensor depth or layer bounds, units (`m³/m³` vs `%`), missing-sentinel counts, soil temperature frozen-mask state, and any network reachability differences.

## Example

Decode NOAA USCRN `CRNH0203-2026-CO_Boulder_14_W.txt` (`2,000,068 bytes`), query USDA SCAN `2111:NE:SCAN` via AWDB REST API on the tested Linux host, and subset GFS `0.25°` `SOILW` and `TSOIL` (`0–0.1 m`). See [soil and land-surface sources](references/soil-land-sources.md) for exact SHA-256 digests, sentinel counts, and frozen-land percentages, and [soil and land-surface recipes](references/soil-land-recipes.md) for executable Python USCRN/SCAN QC, GFS frozen-soil masking, and SMAP/NLDAS-2 depth guards.

## Limitations

In-situ probes represent point measurements sensitive to local soil texture and rock fractures, whereas `9–25 km` satellite/model footprints smooth over hills and irrigation boundaries. Dielectric sensors and microwave SMAP retrievals lose quantitative accuracy in frozen, snow-covered, or dense-forest terrain. `wcc.sc.egov.usda.gov` can time out on restricted client networks even when responding normally from cloud hosts.
