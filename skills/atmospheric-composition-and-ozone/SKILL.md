---
name: atmospheric-composition-and-ozone
description: Retrieve and verify greenhouse-gas baselines (CO2, CH4, N2O), ozone profiles, and Antarctic ozone-hole metrics across NOAA GML, NASA Ozone Watch, WMO WDCGG, WOUDC, and Copernicus CAMS ADS. Use when parsing # header blocks, separating mole-fraction units (ppm vs ppb), and checking interpolated/missing flags.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Atmospheric composition and ozone

## Overview

Atmospheric composition archives track long-lived greenhouse gases (**CO₂** in dry-air mole fraction `ppm`, **CH₄** and **N₂O** in `ppb`), stratospheric total column **ozone** (Dobson Units, `DU`), and global reactive gas reanalyses. Because operational gas records distinguish raw site averages, deseasonalized/trend series, preliminary monthly updates (`-9.99` uncertainty codes), and gridded chemical fields, analysts must verify comment headers, dry-air mole-fraction units (`ppm` vs `ppb`), and release status. [NOAA GML CO₂ Trends](https://gml.noaa.gov/webdata/ccgg/trends/co2/co2_mm_mlo.csv) · [NASA Ozone Watch](https://ozonewatch.gsfc.nasa.gov/)

## When to Use

Use this skill to retrieve Mauna Loa CO₂ or global CH₄/N₂O monthly baselines, Antarctic ozone-hole area and minimum total column ozone series, ozonesonde inventories, or chemical reanalysis routes. For surface particulate smoke (`PM2.5`, HRRR-Smoke `MASSDEN`), use [wildfire smoke and air quality](../wildfire-smoke-and-air-quality/SKILL.md).

## Prerequisites

Resolve the trace gas or aerosol quantity (`CO2`, `CH4`, `N2O`, `O3`), whether you need a **reference background station** (e.g., Mauna Loa), **global marine-boundary-layer average**, **vertical ozonesonde**, or **3D chemical grid**, and target years. Review [composition and ozone sources](references/composition-sources.md) and [composition and ozone Python recipes](references/composition-recipes.md) for NOAA GML sentinel parsing, OMI `180×360` grids, and ozonesonde `DU` column integration.

## Instructions

1. **Select the authoritative composition route:**
   - **NOAA Global Monitoring Laboratory (GML, keyless CSV, U.S. public domain):**
     - Mauna Loa CO₂ monthly (`ppm`): [co2_mm_mlo.csv](https://gml.noaa.gov/webdata/ccgg/trends/co2/co2_mm_mlo.csv)
     - Global marine surface CH₄ monthly (`ppb`): [ch4_mm_gl.csv](https://gml.noaa.gov/webdata/ccgg/trends/ch4/ch4_mm_gl.csv)
     - Global marine surface N₂O monthly (`ppb`): [n2o_mm_gl.csv](https://gml.noaa.gov/webdata/ccgg/trends/n2o/n2o_mm_gl.csv)
   - **NOAA GML & NASA Ozone Watch (Stratospheric Ozone):** Check [NOAA GML Ozone & Water Vapor](https://gml.noaa.gov/ozwv/) for ozonesondes and Dobson/Brewer column records, and [NASA Ozone Watch](https://ozonewatch.gsfc.nasa.gov/) ([annual_data.txt](https://ozonewatch.gsfc.nasa.gov/meteorology/annual_data.txt)) for Southern Hemisphere annual ozone-hole area (`10⁶ km²`) and minimum ozone (`DU`) from `1979` onward.
   - **Global WMO & Copernicus Archives:** Discover global flask/in-situ greenhouse gases via [WMO WDCGG](https://gaw.kishou.go.jp/) (hosted by JMA), global ozonesondes/UV via [WOUDC](https://woudc.org/), and global `CAMS` forecasts/reanalyses (`EAC4`) via [Copernicus ADS](https://ads.atmosphere.copernicus.eu/) (free ADS account & token).
2. **Parse `#` comment metadata and flag preliminary entries:**
   - NOAA GML CSVs begin with `40–45` `#` metadata lines defining exact units (`ppm` vs `ppb`), site elevation, and preliminary status; skip lines starting with `#` before passing to `csv.DictReader`.
   - Check uncertainty columns (`unc`, `average_unc`, `trend_unc`): recent preliminary CH₄/N₂O rows mark provisional uncertainty with **`-9.99`** (or `-0.99` / `-99.99` for missing values in historical tables)—never treat `-9.99` as numeric uncertainty.
   - Keep `average` (observed monthly mean) distinct from `deseasonalized` or `trend` (smoothed curve removing seasonal biospheric cycle).
3. **Preserve ozone averaging windows:** Note that NASA `annual_data.txt` reports Antarctic ozone-hole area averaged over **September 7 – October 13** separately from minimum total column ozone over **September 21 – October 16**.
4. **Report complete provenance:** Cite provider, exact file URL, SHA-256, observation vs. trend column, dry-air mole fraction (`ppm`/`ppb`) or `DU`/`10⁶ km²` units, and preliminary uncertainty flags.

## Example

Download and parse NOAA GML `co2_mm_mlo.csv`, `ch4_mm_gl.csv`, and `n2o_mm_gl.csv`, plus NASA Ozone Watch `annual_data.txt` (`1979–2025`). See [composition and ozone sources](references/composition-sources.md) for SHA-256 digests, comment counts, and latest decoded values, and [composition and ozone Python recipes](references/composition-recipes.md) for runnable parsers, OMI `180×360` hole-area calculation, and ozonesonde `DU` integration.

## Limitations

Mauna Loa (`3,397 m` ASL) and global marine-surface averages measure well-mixed background air rather than urban emissions or local plume spikes. Preliminary recent monthly means may be revised when flask calibrations finalize (`-9.99` uncertainty sentinel), and Copernicus CAMS gridded chemical fields require free ADS API registration.
