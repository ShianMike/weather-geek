---
name: ensemble-forecasts-and-probabilities
description: Retrieve and verify multi-member ensemble forecasts, ensemble mean/spread fields, percentiles, and exceedance probabilities across NOAA GEFS, ECMWF IFS ENS and AIFS-ENS, NOAA NBM, DMI HARMONIE-DINI EPS, and MeteoSwiss ICON-EPS. Use when checking member indexing, perturbation vs control runs, fractional vs percent probability units, and GRIB2 metadata gotchas.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Ensemble forecasts and probabilities

## Overview

Ensemble prediction systems (EPS) quantify forecast uncertainty across perturbed initial-condition and physics members, summarized through **ensemble means**, **ensemble spread** (standard deviation across members), **exceedance probabilities**, and **quantiles**. Unlike deterministic models, ensemble archives split control (`cf`) and perturbed (`pf`) members across distinct directories or `.index` files, and probability fields frequently carry raw `0–1` fractions versus `0–100%` percentages—sometimes under generic or misleading GRIB2 parameter labels. [NOAA GEFS AWS archive](https://registry.opendata.aws/noaa-gefs/) · [ECMWF Open Data](https://www.ecmwf.int/en/forecasts/datasets/open-data)

## When to Use

Use this skill when retrieving individual ensemble members (`gep01`–`gep30`, `pf` `1..50`), comparing ensemble mean vs. spread (`geavg` vs. `gespr`), or subsetting calibrated/raw exceedance probabilities from NOAA NBM (`noaa-nbm-grib2-pds`) or DMI `HARMONIE_DINI_EPS` (`dmi-opendata`). For deterministic single-run cycles, use [weather model runs](../weather-model-runs/SKILL.md).

## Prerequisites

Resolve the model initialization UTC time, valid forecast hour (`f024`, `24h`), variable and level, required statistic (single member, control, mean, spread, or exceedance threshold), and geographic domain.

## Instructions

1. **Select the ensemble system and locate its member/probability index:**
   - **NOAA GEFS `0.25°` (Global, U.S. public domain):** List `s3://noaa-gefs-pds/gefs.<YYYYMMDD>/<HH>/atmos/pgrb2sp25/` (or `pgrb2ap5/` at `0.5°`). Retrieve `geavg` (ensemble mean), `gespr` (ensemble spread/std dev), `gec00` (control), or `gep01`–`gep30` (perturbed members) via `.idx` HTTP `Range` requests. [NOAA GEFS AWS archive](https://registry.opendata.aws/noaa-gefs/)
   - **ECMWF IFS ENS & AIFS-ENS `0.25°` (Global, CC BY 4.0):** Inspect `https://data.ecmwf.int/forecasts/<YYYYMMDD>/<HH>z/`:
     - `ifs/0p25/enfo/` publishes the 50 perturbed members (`type: "pf"`, `number: "1".."50"`) in `*-<step>h-enfo-ef.index` (control sits in `oper` or `enfo-cf` streams—check `type` in the `.index`).
     - `aifs-ens/0p25/enfo/` splits control (`*-<step>h-enfo-cf.index`) and 50 perturbed members (`*-<step>h-enfo-pf.index`) into separate GRIB2 files. [ECMWF Forecasts](https://data.ecmwf.int/forecasts/) · [ECMWF Open Data](https://www.ecmwf.int/en/forecasts/datasets/open-data)
   - **NOAA National Blend of Models (NBM, CONUS/regional, U.S. public domain):** Query `noaa-nbm-grib2-pds` (`blend.<YYYYMMDD>/<HH>/core/`) or NOMADS `.idx` files for `prob <` / `prob >` exceedance and percentile fields. Always inspect `eccodes` Section 4 probability keys (`probabilityType`, `scaledValueOfLowerLimit`), as generic decoders such as `cfgrib` label some NBM fields (`CWASP` exceedance) `unknown`. [NOAA NBM AWS](https://registry.opendata.aws/noaa-nbm/) · [NOMADS NBM](https://nomads.ncep.noaa.gov/pub/data/nccf/com/blend/prod/)
   - **DMI HARMONIE-DINI EPS (Nordic/NW Europe, CC BY 4.0):** Query `s3://dmi-opendata/forecastdata/` (`HARMONIE_DINI_EPS_MEANS/`, `HARMONIE_DINI_EPS_PERCENTILES/`, `HARMONIE_DINI_EPS_PROBABILITIES/`). Use the accompanying `wgrib2`-style `.grib.index` for HTTP `Range` subsetting. [DMI AWS Open Data](https://registry.opendata.aws/dmi-opendata/)
   - **MeteoSwiss ICON-CH1/CH2-EPS (Alpine 1 km/2 km, CC BY 4.0):** Access via STAC (`data.geo.admin.ch`). [MeteoSwiss NWP documentation](https://opendatadocs.meteoswiss.ch/e-forecast-data/e2-e3-numerical-weather-forecasting-model)
2. **Verify ensemble semantics and probability units before aggregation:**
   - **Never treat `gespr` (spread) as an ordinary temperature or wind value:** `gespr` is standard deviation (`0.51 K` vs `276.77 K` mean). Never subtract `273.15` from spread fields when converting temperatures to `°C`.
   - **Check probability scale (`0–1` vs `0–100%`) and `cfgrib` label mismatches:** DMI `HARMONIE_DINI_EPS_PROBABILITIES` (`prob <273` for `TMP:2 m`) stores `0.0–1.0` fractional probability even though `cfgrib` labels the message `t2m` (`units="K"`), NOAA `REFS` `APCP prob >12.7` PDT-9 stores `0.0–79.5%` even though `cfgrib` labels `tp` (`units="kg m**-2"`), and NBM `CWASP prob >50` stores `0–67%` under `unknown`. Always read the `.idx` threshold descriptor and raw `eccodes` keys.
3. **Report complete ensemble provenance:** Cite producer, model and resolution, initialization cycle and valid lead, member ID or summary statistic (`cf`, `pf`, `geavg`, `gespr`, threshold), exact `.idx`/`.index` byte range and SHA-256, and probability unit convention (`%` vs `0–1`).

## Example

Subset 2 m temperature across NOAA GEFS (`geavg`, `gespr`, `gep01`), ECMWF `aifs-ens` (`cf` vs `pf1`) and `ifs` (`pf1`), NBM `CWASP prob >50`, and DMI `HARMONIE_DINI_EPS_PROBABILITIES` via HTTP `Range` requests. See [ensemble sources and verified samples](references/ensemble-sources.md) for exact byte ranges, SHA-256 hashes, decoded numbers, and replay notes, and [ensemble Python parsing and probability recipes](references/ensemble-recipes.md) for `.idx`/`.index` parsers and unit-trap sanitizers.

## Limitations

Averaging across ensemble members smooths sharp convective/frontal gradients, so an ensemble mean cannot verify localized extremes; use percentiles, exceedance probabilities, or individual member trajectories instead. `cfgrib` can mislabel ensemble probability messages (`t2m`/`K` on DMI EPS or `unknown` on NBM), requiring `.idx` / `eccodes` Section 4 verification.
