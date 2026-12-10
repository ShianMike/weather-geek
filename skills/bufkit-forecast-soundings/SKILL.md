---
name: bufkit-forecast-soundings
description: Retrieve, decode, diagnose, and visualize BUFKIT ASCII forecast soundings (.buf), precomputed Cobb snowfall tables (.cobb), and hourly surface meteograms across NOAA/ISU MTArchive, IEM bufkit.json API, Penn State FTP, and upstream NOMADS bufrsnd feeds. Use when resolving post-Nov-3-2026 GFS/HRRR/RAP/RRFS vs historical NAM profiles, parsing wrapped GEMPAK SNPARM/STNPRM blocks with -9999.00 sentinels, computing MetPy CAPE/SRH, winter Dendritic Growth Zone / Bourgouin / Cobb ratios, or momentum-transfer gusts, and plotting Skew-T/hodographs or time-height overview panels.
metadata:
  source: self
  source_type: self
  risk: safe
---

# BUFKIT Forecast Soundings

## Overview

**BUFKIT** files (`*.buf`) package column-extracted model vertical soundings and hourly surface meteograms in GEMPAK ASCII format for point severe-weather, winter-precipitation, aviation, and boundary-layer forecasting. Upstream NOAA/NCEP operational runs emit raw WMO binary `bufrsnd` files on **NOMADS** (`GFS`, `HRRR`, `RAP`, `RRFS`), which **Iowa State MTArchive** and **Penn State Meteorology** convert into ASCII `.buf` profiles (and PSU `.cobb` snowfall summaries) served over HTTPS, FTP, and the **IEM `/api/1/nws/bufkit.json`** web API. Pair live coordinates and NBM/MOS guidance with [NWS point forecasts and NDFD API](../nws-point-forecasts-and-ndfd-api/SKILL.md), observed radiosondes with [upper-air sounding analysis](../upper-air-sounding-analysis/SKILL.md), gridded NWP diagnostics with [convective indices and mesoscale diagnostics](../convective-indices-and-mesoscale-diagnostics/SKILL.md), winter hazards with [winter weather and icing](../winter-weather-and-icing/SKILL.md), and raw GRIB2 model volumes with [weather model runs](../weather-model-runs/SKILL.md).

## When to Use

- Resolving live or archived **BUFKIT** station profiles (`KDSM`, `KOKC`, `KTUL`, `KBUF`, `KMQT`, `KMSP`, or nearest coordinates) across **`GFS`**, **`HRRR`**, **`RAP`**, **`RRFS`**, or pre-retirement **`NAM`** / **`NAM4KM`**.
- Deciding between IEM JSON (`/api/1/nws/bufkit.json`), raw MTArchive `.buf` files (`2000s–present`), Penn State FTP (`/pub/bufkit/*.buf` & `*.cobb`), and upstream NOMADS binary `bufrsnd`.
- Parsing raw `.buf` multi-line wrapped GEMPAK headers (`SNPARM`, `STNPRM`, `KEY = VALUE` indices, level rows, and `STN YYMMDD/HHMM` surface meteograms) with `-9999.00` missing sentinels.
- Computing MetPy convective indices (`SBCAPE`/`MLCAPE`/`MUCAPE`, `0–1/0–3 km SRH`, `0–6 km` shear), winter **Dendritic Growth Zone (`-12..-18 °C`)**, **Bourgouin** melting/freezing energies, **Cobb** snow-to-liquid ratios, and dry-adiabatic **momentum-transfer** wind gusts.
- Rendering publication-ready **MetPy Skew-T + Hodograph** soundings and **BUFKIT Time-Height Overview + Surface Meteogram** panels.

## Prerequisites

- Python packages verified on Python `3.13.18`: `metpy`, `matplotlib`, `numpy`, `scipy`, `pandas`, `requests` (optional community loader `sounderpy` also installs cleanly on Python `3.13.18`).
- Inspect full schema rules, distribution paths, and Python recipes in [BUFKIT sources and format](references/bufkit-sources-and-format.md), [BUFKIT diagnostics and display](references/bufkit-diagnostics-and-display.md), and [verified BUFKIT samples](references/verified-bufkit-samples.md).

## Instructions

1. **Select the live or archive BUFKIT route (accounting for `SCN26-47`):**
   - **Live Dec 2026 models (`MTArchive` & `IEM`):** Following NOAA's **November 3, 2026** retirement (`SCN26-47`) of `NAM`, `SREF`, and most `HiResW` domains, MTArchive live cycles (`.../YYYY/MM/DD/bufkit/HH/`) actively host **4 model folders: `gfs/`, `hrrr/`, `rap/`, and `rrfs/`** (whereas `nam/` and `nam4km/` exist only in pre-retirement historical directories such as `2024/05/07/bufkit/00/`).
   - **IEM JSON API vs. raw MTArchive `.buf`:** Query `https://mesonet.agron.iastate.edu/api/1/nws/bufkit.json?station={ICAO}&model={GFS|HRRR|RAP|RRFS}&fall=1` (or `lon=&lat=`) for the latest single run (`source.url` identifies the backing MTArchive `.buf` file). **Never rely on `bufkit.json` for archived historical dates (`HTTP 422` `Failed to find forecast hour`) or post-retirement `NAM` (`HTTP 422` `Could not find any profile.`)** — fetch historical `.buf` files directly from MTArchive (`https://mtarchive.geol.iastate.edu/{YYYY}/{MM}/{DD}/bufkit/{HH}/{model}/`).
   - **Penn State (`meteo.psu.edu`) & NOMADS upstream:** From Linux/cloud hosts, `https://www.meteo.psu.edu/bufkit/data/...` and `/CONUS/` can time out or return `HTTP 403`; use anonymous **FTP `ftp.meteo.psu.edu/pub/bufkit/{GFS,HRRR,RAP,RRFS}/`** for both `.buf` profiles and precomputed **`.cobb` (`CobbSnowTool`)** snowfall tables. Upstream NOAA NOMADS directories (`gfs/prod/.../bufr.tHHz/`, `hrrr/prod/.../conus/bufrsnd.tHHz/`, `rap/prod/`, `rrfs/prod/.../bufrsnd.tHHz/`) deliver **binary WMO BUFR** (`b"BUFR..."`), not ASCII `.buf` text.

2. **Expect station-list differences and run-length variations:**
   - Not every airport station appears in every model (`KMQT` was `HTTP 200` in `HRRR`, `RAP`, and `RRFS` on Dec 9, 2026, while `gfs3_kmqt.buf` returned `HTTP 404` because `GFS` lists ~`1,123–1,306` sites vs. `1,687–1,907` in `HRRR`/`RRFS`/`RAP`). Always check directory availability or query IEM spatial fallback (`lon=&lat=`).
   - Forecast length depends on model and cycle hour: **`GFS`** holds `141` steps × `62` levels (`9` `SNPARM` cols omitting `CFRL`, `23` surface cols); **`RRFS`** holds `85` steps × `65` levels; **`HRRR`** holds **`49` steps (`00/06/12/18Z`) vs. `19` steps (`01–05/14Z` hourly runs)** × `50` levels; **`RAP`** holds `22` steps × `50` levels.

3. **Parse wrapped GEMPAK ASCII blocks safely (`SNPARM`, `STNPRM`, levels, surface table):**
   - `SNPARM` and `STNPRM` declarations, `PRES  TMPC ...` profile rows (`8` columns per line, wrapping remaining columns onto the next line), and `STN YYMMDD/HHMM` surface rows all wrap across multiple physical lines. Tokenize numeric runs per block using the exact counts `len(SNPARM)`, `len(STNPRM)`, and `len(surface_cols)`.
   - Notice `STNPRM` values appear as **`KEY = VALUE`** pairs (`SHOW = -3.42  LIFT = -5.37 ...`) above `PRES TMPC...`, not bare columns! Convert all `-9999.00` sentinels (`1,187–10,814` occurrences per file; e.g., `CFRL`, `EQLV`, `LFCT`, `P01M`, `PMSL` at f00) to `NaN` immediately.
   - Verify column differences across models before downstream math: `HRRR`/`RAP`/`RRFS` include `CFRL` (`SNPARM=10`) and `33` surface columns (`SNFL`, `WTNS`, `SNRA`, `BFGR`, `R01M`), whereas `GFS` omits `CFRL` (`SNPARM=9`) and uses `23` surface columns (`EVAP`, `SWEM`, `S01M`). Note **`OMEG` is stored in microbars/second (`dPa/s = 10⁻¹ Pa/s`, negative = upward ascent, peaking near `-27.9` in severe convection)**.

4. **Compute MetPy severe, winter, and boundary-layer diagnostics with explicit QC:**
   - Before calling MetPy (`cape_cin`, `storm_relative_helicity`, `bulk_shear`), drop rows with `NaN` and enforce strictly decreasing pressure (`p[k] < p[k-1]`). Cross-check derived MetPy `SBCAPE`/`LCL`/`LFC` against the `.buf` native `STNPRM` `CAPE`/`LCLP`/`LFCT`.
   - For winter events, screen `-12..-18 °C` **Dendritic Growth Zone (`DGZ`)** overlap with ascent (`OMEG < 0`) and moisture (`RH >= 75%`), compute **Bourgouin** positive/negative thermal buoyancy areas (`E_warm`, `E_cold` in `J/kg`) alongside native `WXTS`/`WXTP`/`WXTZ`/`WXTR`, calculate omega-weighted **Cobb** snow-to-liquid ratios, and estimate dry-adiabatic **momentum-transfer** wind gusts from surface `PRES` and `T2MS`.

5. **Render verified Skew-T/hodograph and time-height displays:**
   - Plot severe/convective hours with `metpy.plots.SkewT` + inset `Hodograph` (using `z_agl = HGHT - HGHT[0]` and `p >= 100 hPa`).
   - Plot storm evolution with a 2-panel **BUFKIT Overview**: `time × pressure` (`1000–200 hPa`) `RH` + `TMPC` contours + shaded `-12..-18 °C` DGZ + wind barbs above a `T2MS` / momentum-transfer gust / `P01M` meteogram. Label exact station, model, initialization `TIME`, valid UTC hour, and units.

## Example

Verified end-to-end (**December 9, 2026, `16:37–16:42 UTC`**):

- **1:1 `.buf` vs IEM `bufkit.json` cross-checks:** `gfs3_kdsm.buf` (`631,472 B`, `141×62`) and `hrrr_kmqt.buf` (`77,208 B`, `19×50` on `14Z`) matched `bufkit.json` `source.url` level-0 values identically (`diff = 0.0` across `PRES`, `TMPC`, `DWPC`, `DRCT`, `SKNT`, `HGHT`). Decoded live `rap_kmqt.buf` (`89,124 B`, `22×50`) and **`rrfs_kmqt.buf`** (`439,784 B`, `85×65`, `6,513` `-9999.00` sentinels).
- **Barnsdall EF4 Convective Case (`hrrr_ktul.buf` `2024-05-07 00Z`, peak `f=03` `03:00 UTC`):** Native `STNPRM` (`CAPE=2681.3 J/kg, LCLP=952.7 hPa, LFCT=854.3`) closely matched MetPy (`SBCAPE=2853.7 J/kg, MLCAPE=2789.5, MUCAPE=2865.6, LCL=952.6 hPa, LFC=857.6 hPa, 0–1 km SRH=414.0 m²/s², 0–6 km shear=65.0 kt`); rendered Skew-T+Hodograph PNG (`1301×1235`, `357,352 B`, `0.63 s`). Also decoded pre-retirement `nam_kokc.buf` (`389,008 B`, `85×60`, `CAPE=4163.92 J/kg`).
- **Winter & Momentum Transfer Case (`hrrr_kmqt.buf` `2026-12-09 12Z`, `f=12` `261210/0200`):** DGZ (`-12..-18 °C`) spanned `645.2..602.8 hPa` (`3530..4045 m`, `max_RH=89.5%`, `min_OMEG=-0.100`, `cross_hair=True`), Bourgouin `E_warm=16.14 J/kg` vs surface `WXTR=1.0`, conditional Cobb SLR `8.50:1` (`P01M=0.96 mm`), stable BL momentum gust `7.6 kt`; rendered Overview+Meteogram PNG (`1800×1200`, `313,592 B`, `0.75 s`). See [verified samples](references/verified-bufkit-samples.md).

## Limitations

- NOAA retired operational `NAM`, `NAM4KM`, `SREF`, and `NAM MOS` on **November 3, 2026** (`SCN26-47`); `MTArchive` live runs and `NOMADS` only serve `GFS`, `HRRR`, `RAP`, and `RRFS`, while IEM `bufkit.json` returns `HTTP 422` for `model=NAM` and archived historical `runtime=` dates.
- Single-column BUFKIT profiles represent a single nearest model grid column (e.g., `KMQT` vs `SELV` `427 m` in `HRRR`, `337 m` in `RAP`, `416 m` in `RRFS`) and omit lateral advection gradients; check neighboring stations or full 3D GRIB2 grids when sharp fronts or lake-effect bands sit near a site.
- PSU FTP `.cobb` files (`ftp.meteo.psu.edu/pub/bufkit/`) apply PSU's heuristic `CobbSnowTool v5.84` parameters (`85% RH` cloud threshold); inspect underlying `.buf` temperatures and `WXTS`/`WXTP`/`WXTZ` fields rather than treating `.cobb` accumulations as deterministic ground truth.
