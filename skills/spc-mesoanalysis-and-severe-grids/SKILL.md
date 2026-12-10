---
name: spc-mesoanalysis-and-severe-grids
description: Find, retrieve, and verify the NOAA SPC hourly objective mesosanalysis (SFCOA) over its 12 CONUS sectors, including live and archive image routes, sector parameter keys, point-value and point-profile queries, and Iowa Environmental Mesonet RAP/HRRR/RTMA archive routes for recomputing fields. Decode severe-weather environment diagnostics with the exact SPC-operational formulas for effective-layer and fixed-layer Significant Tornado Parameter (STP), Supercell Composite (SCP), Significant Hail Parameter (SHIP), Violent Tornado Parameter (VTP), SHERBE, MOSHE, effective SRH (ESRH), effective bulk wind difference (EBWD), MLCAPE/MLCIN, 700-500 hPa lapse rate (LR75), DCAPE, 0-500 m SRH, and critical angle.
metadata:
  source: self
  source_type: self
  risk: safe
---

# SPC mesoanalysis and severe grids

## When to Use

Use this skill when a request needs the NOAA Storm Prediction Center hourly objective mesosanalysis (SFCOA): a gridded near-real-time diagnosis of severe-storm environment fields (CAPE, CIN, shear, SRH, lapse rates, composite indices) over the CONUS sectors, a point query of SFCOA values at a location, an archived hourly analysis for a past event, or the exact SPC definition and threshold behavior of a severe parameter such as `STP`, `SCP`, `SHIP`, `VTP`, `SHERBE`, `MOSHE`, `ESRH`, or the critical angle. For raw model grids (HRRR/GFS GRIB2 bulk shear, CAPE, updraft helicity) and fixed-layer composites computed from model output, use [convective indices and mesoscale diagnostics](../convective-indices-and-mesoscale-diagnostics/SKILL.md); for observed radiosonde profiles use [upper-air sounding analysis](../upper-air-sounding-analysis/SKILL.md); for the RAP/HRRR/RTMA GRIB2 recompute route use [weather model runs](../weather-model-runs/SKILL.md). Compare diagnosed environments against issued products from [weather outlooks](../weather-outlooks/SKILL.md) and observed events from [severe storm reports](../severe-storm-reports/SKILL.md).

## Required Inputs

- Location and valid time: a latitude/longitude point or a sector interest area, and the UTC hour being diagnosed. SFCOA analyses are valid at the top of each UTC hour.
- The quantity: a surface/thermodynamic/kinematic field or composite parameter (for example `mlcp`, `srh3`, `stpc`), or a point value list. Resolve the parameter key against the sector routes in [SFCOA sources and parameters](references/sfcoa-sources-and-parameters.md).
- The access route: live sector images, point-value/point-profile endpoints, the new-sector hourly archive, the classic national archive, or the IEM RAP/HRRR/RTMA GRIB2 archive for numeric recompute. See [SFCOA sources and parameters](references/sfcoa-sources-and-parameters.md).
- For derived diagnostics: the profile inputs (winds by height, parcel CAPE/CIN, LCL, lapse rates) and the formula caps. See [Mesoanalysis diagnostics](references/mesoanalysis-diagnostics.md).

## Procedure

1. Resolve the sector and valid hour. The 12 sectors (`11` NW through `22` Gulf Basin, `19` National/CONUS) and their routes are tabulated in [SFCOA sources and parameters](references/sfcoa-sources-and-parameters.md). Confirm freshness with the sector `sfctime.txt` (surface OA valid hour) and `mdltime.txt` (RAP cycle and forecast hour) before quoting values.
2. Retrieve the field: fetch the live parameter image at `/exper/mesoanalysis/s<sector>/<parm>/<parm>.gif`, the archived hourly image at `<parm>_<YYMMDDHH>.gif`, or query `getPointValues.php`/`getPointSkewT.php` at a point. Treat `-9999` as missing. For a historical hour without a sector image, fall back to the classic national archive (`/exper/ma_archive/images_s4/`) or recompute from IEM RAP/RTMA GRIB2, labeling the change in source and resolution.
3. Decode the diagnostic with the SPC-operational formula from [Mesoanalysis diagnostics](references/mesoanalysis-diagnostics.md). Respect the effective inflow layer constraints (parcel CAPE `>= 100 J/kg`, CIN `>= -250 J/kg`), the term caps (LCL, EBWD, CIN terms), and the zeroing rules (effective-layer indices are `0` when the inflow base is above the ground). State whether values are effective-layer (`STP-eff`, `ESRH`, `EBWD`) or fixed-layer (`STP-fix`, `SRH1`, `0-6 km shear`).
4. Record provenance for each value: parameter key, sector, valid UTC hour, composition (surface OA hour and RAP cycle/forecast hour, for example `03Z Surface OA, 02Z F001 RAP`), retrieval route, and the evidence level reached. The composition string is returned by the point-profile endpoint.
5. When recomputing from raw grids (IEM RAP `awp130f000`, HRRR `3kmf00`, RTMA `awp2p5f000`), label the result as a recompute, not an SFCOA value: SPC blends surface observations into the RAP first guess with a 2-pass Barnes objective analysis, which raw model fields do not replicate.

## Output and Verification

- Report each field with parameter key, sector or point coordinates, valid UTC hour, units, and the OA/forecast composition. Note that SPC publishes SFCOA as images and point HTML/JSON only; there is no SFCOA GRIB2 product (a documented gap).
- Verify one value end to end: read the `sfctime.txt`/`mdltime.txt` pair, confirm the image header (`GIF89a`) and byte size, and cross-check one point value against the contoured image for the same hour. The fixed-sample checks in [Mesoanalysis diagnostics](references/mesoanalysis-diagnostics.md) verify the shipped formula implementations on synthetic profiles.
- When quoting thresholds, keep them attached to their definition (for example `STP > 1` for significant-tornado overlap, `SHIP > 1` for significant hail) and record the threshold source.
- Label every network route honestly: `Endpoint checked` only for what was actually retrieved with a recorded time and response, otherwise `Documented / Replay pending` per the project verification conventions.

## Realistic Example

A user asks about the near-storm environment over central Oklahoma at 03Z on 2026-12-10. Query the live point values at 35.2 N, 97.4 W: `getPointValues.php` returns the `20261210/0300 SfcOA Point Values` table with SBCAPE 0 J/kg, MLCAPE 0 J/kg, MLLCL 1,943 m, 0-6 km shear 53 kt, 0-1 km SRH 79 m2/s2, 0-3 km SRH 152 m2/s2, STP (fixed layer) 0.0, STP (effective layer) `-9999` (no effective inflow layer at the point), Bunkers right motion 321 deg / 46 kt, and the profile endpoint confirms the composition `03Z Surface OA, 02Z F001 RAP`. Report a stable, sheared but non-buoyant environment: fixed-layer shear is large but effective-layer indices are missing or zero because no lifted parcel meets the `CAPE >= 100` / `CIN >= -250` inflow constraints. [SFCOA sources and parameters](references/sfcoa-sources-and-parameters.md) · [Mesoanalysis diagnostics](references/mesoanalysis-diagnostics.md)

## Material Limitations

- SFCOA covers the CONUS and coastal waters only (sectors `11`-`22`); it is not a global product, and the archive depth differs by route (new-sector hourly images back to at least 2021, classic national archive from May 2005; see the reference for exact coverage checks).
- Fields are hourly snapshots on a roughly 40-km grid: the surface analysis is observation-blended but the upper-air background comes from a short-term RAP forecast, so parameter bullseyes can reflect RAP analysis errors or bad surface observations rather than real structure. SPC documents that most parameters are untested as prognostic tools.
- Effective-layer diagnostics are undefined (sentinel `-9999` or `0`) when no effective inflow layer exists; fixed-layer versions exist precisely because RAP moisture errors can contaminate the effective layer. Quote both with their definitions.
- `MOSHE` and similar ascent-weighted terms are sensitive to the model vertical velocity magnitude and may not translate between RAP and convection-allowing models.
- SPC serves images and point HTML/JSON, not GRIB2; quantitative grid work requires recomputing from IEM-archived RAP/HRRR/RTMA GRIB2, which changes the product from observation-blended analysis to raw model fields. Live-route checks recorded in this bundle were made 2026-12-10 (about 03:05-03:30 UTC) with a desktop User-Agent; re-verify and re-date before operational reuse.
