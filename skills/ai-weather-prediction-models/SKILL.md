---
name: ai-weather-prediction-models
description: Retrieve and verify AI/ML weather prediction (MLWP) forecasts across operational NOAA AI NWP (AIGFS, AIGEFS, HGEFS 0.25 GRIB2 on NOMADS/AWS), ECMWF AIFS single and ensemble open data (0.25 GRIB2 with ecmwf-opendata selection), and research archives with open weights (WeatherBench 2 Zarr, NOAA OAR MLWP NetCDF, GraphCast, GenCast, FourCastNet, Aurora, Pangu-Weather). Use for AI-model GRIB2 byte-range subsetting, Zarr rollout decoding, or physically sound verification that catches double-penalty smoothing, spectral tail decay, CRPS/quantile skill, and mass/moisture non-conservation.
metadata:
  source: self
  source_type: self
  risk: safe
---

# AI Weather Prediction Models (MLWP)

Retrieve, decode, and verify machine-learning weather forecasts from the operational AI NWP suites (**NOAA AIGFS / AIGEFS / HGEFS** under `SCN25-89`, **ECMWF AIFS** single and ensemble) and the research/open-weights ecosystem (**GraphCast**, **GenCast**, **FourCastNet v2**, **Aurora**, **Pangu-Weather**, **WeatherNext**, archived in **WeatherBench 2** and the **NOAA OAR MLWP** bucket). AI models trade grid physics for autoregressive steps, so the verification step is part of the retrieval: smooth spectra and under-predicted gradients can hide inside excellent RMSE/ACC headlines. For physics-model GRIB2 cycles use [weather model runs](../weather-model-runs/SKILL.md); for ensemble member and probability conventions use [ensemble forecasts and probabilities](../ensemble-forecasts-and-probabilities/SKILL.md); for benchmark scorecards and score definitions use [forecast verification and skill scores](../forecast-verification-and-skill-scores/SKILL.md).

## When to Use

- Retrieve **operational AI NWP** from NOAA: **AIGFS** deterministic `0.25°` GRIB2 (`nomads.ncep.noaa.gov/pub/data/nccf/com/aigfs/prod/`), **AIGEFS** `31`-member AI ensemble (`mem000..mem030` + `ensstat`), and **HGEFS** hybrid ensemble statistics (`avg`/`spr` to `f240`) — including `.idx` HTTP-Range variable filtering.
- Retrieve **ECMWF AIFS** open data (`0.25°` GRIB2): `aifs-single` (`oper`, steps to `360 h`) and `aifs-ens` (`enfo`, control `cf` + `50` perturbed `pf` members) via `https://data.ecmwf.int/forecasts/` and the `ecmwf-opendata` client's selection rules.
- Access **research/cloud archives**: `gs://weatherbench2/datasets/` Zarr stores (GraphCast, GenCast, Pangu, Aurora, Fuxi, NeuralGCM rollouts plus HRES/ERA5 references) and `s3://noaa-oar-mlwp-data` per-cycle NetCDF (Aurora, FourCastNet v1/v2, GraphCast, Pangu-Weather, each from GFS and IFS initial conditions).
- Run or evaluate **open weights**: Hugging Face (`microsoft/aurora`, `weathernext-community/weathernext2`), `google-deepmind/WeatherNext`, `NVIDIA/earth2studio`, `198808xc/Pangu-Weather` — honoring initial-condition sources (GFS vs ERA5), `6 h` autoregressive steps, and hydrostatic pressure-level inputs.
- Verify with physics-aware checks: **double-penalty** evasion and effective-resolution decay at medium-to-long leads, **power-spectrum** tail comparisons (AI forecast vs `IFS HRES`/ERA5), **CRPS and quantile** verification for ensembles and extremes, and **moisture/mass non-conservation** caveats in long rollouts.

## Required Inputs

1. **Model and route**: operational system (AIGFS/AIGEFS/HGEFS cycle, AIFS cycle and stream) or research model + archive (WeatherBench 2 store, OAR MLWP cycle, or open weights + an initial-condition source).
2. **Temporal scope**: initialization UTC cycle, leads (AIGFS/AIGEFS `f000..f384` at `6 h`; HGEFS statistics to `f240`; AIFS to `360 h`), and the valid window for verification.
3. **Variables, levels, and statistics**: pressure-level (`pres`) versus surface (`sfc`) GRIB2 files, AIFS index fields (`class: ai`, `type: fc/pf`, `levtype: pl/sol/sfc`), ensemble statistic (`avg`, `spr`, member, probability, quantile).
4. **Verification target**: analysis or observation source (ERA5, URMA, station data), score set (RMSE/ACC plus spectra/CRPS/quantiles), and the accumulation semantics for precipitation.

## Procedure

1. **Select the delivery route before fetching.** NOMADS for NOAA AI NWP (AIGFS ~`10`-day retention; HGEFS/AIGEFS ~`2` days), `data.ecmwf.int` for AIFS (~`3–4`-day rolling window), WeatherBench 2 Zarr for research rollouts, `noaa-oar-mlwp-data` for per-cycle NetCDF archives. Record retention and route evidence per [MLWP sources and catalog](references/mlwp-sources-and-catalog.md).
2. **Subset GRIB2 with `.idx`/`.index` metadata, never whole files blindly.** Read the NCEP wgrib2-style `.idx` (AIGFS: `HGT` at `50..1000 mb` in `pres`, `UGRD/VGRD/TMP/PRMSL` + `APCP` in `sfc`) or the ECMWF JSON `.index` (`model: aifs-single` / `aifs-ens`), compute byte spans, and issue `Range` requests only for the requested variables and levels.
3. **Decode with the right semantics.** cfgrib/eccodes for GRIB2; `zarr >= 3` + `gcsfs` for WeatherBench 2 stores (dimension `prediction_timedelta` for rollouts); `s3fs` + `h5netcdf` for OAR MLWP NetCDF; `ecmwf-opendata` for AIFS selection. [MLWP decoding and verification](references/mlwp-decoding-and-verification.md)
4. **Preserve the ensemble identity.** AIGEFS members are `mem000` (control) .. `mem030`; AIFS ENS splits `cf` (control) and `pf` (all `50` perturbed members stacked per step file, distinguished by `number` in the index); HGEFS ships only `ensstat` `avg`/`spr` products. Never mix member, mean, and probability fields without labels.
5. **Verify against physics, not just headline scores.** Pair any deterministic RMSE/ACC with a spectral/gradient check at the same lead, use CRPS/quantiles for ensembles, flag under-predicted extremes, and test moisture/mass conservation for long rollouts before quoting AI skill claims.
6. **Record evidence levels for every claim** (`Documented` / `Endpoint checked` / `Sample checked` / `Decoded`), and replay fixed-input decodes. Endpoint checks in this skill were run `2026-12-10`; no AI-model field has been decoded to a checked value in this repo yet (`Replay pending`).

## Output and Verification

Report:

- The exact object (NOMADS path, ECMWF file name, Zarr store, S3 key), cycle, member/statistic, leads, and retrieval time, with the evidence level reached.
- Decoded units and grid (`0.25°` lat-lon for operational GRIB2; store-native grids such as `1440x721` for WeatherBench 2) and any regridding applied for comparison.
- Verification set: target analysis, valid-time matching, score formulas, and the physical checks (spectra, CRPS, quantile biases, conservation drift) run alongside RMSE/ACC.
- Initial-condition provenance (GFS vs ERA5/IFS) when research weights are evaluated — it changes what the verification target should be.
- Remaining gaps (retention windows, AWS bucket availability, unverified documented parameters such as the exact AIFS pressure-level list).

## Realistic Example

Documented walkthrough, **not** a hosted-verified decode (endpoint checks run `2026-12-10`):

- **AIGFS**: from `https://nomads.ncep.noaa.gov/pub/data/nccf/com/aigfs/prod/aigfs.20261209/00/model/atmos/grib2/`, take `aigfs.t00z.pres.f000.grib2` (`79.1 MB`, posted `03:38 UTC` that day) with its `.idx`; byte-range fetch the `500 mb HGT` and `TMP:2 m` messages, decode with cfgrib, and compare the `f000` field against the GFS analysis for continuity. `pres` files carry the `50..1000 mb` stack; `sfc` files carry `UGRD/VGRD:10 m`, `TMP:2 m`, `PRMSL`, and from `f006` onward `APCP:0-6 hour acc fcst`.
- **AIFS**: at `https://data.ecmwf.int/forecasts/20261209/12z/aifs-single/0p25/oper/`, `20261209120000-0h-oper-fc.grib2` and its `.index` answer byte-range requests (`HTTP 206`, verified); the index lines carry `"class": "ai"`, `"stream": "oper"`, `"type": "fc"`, `"levtype": "pl"`, and parameter codes. For the ensemble, `aifs-ens/0p25/enfo/` splits `...-enfo-cf.grib2` (control) from `...-enfo-pf.grib2` (perturbed members, `"number": "1".."50"` in the index — note the `-ef` file naming used by IFS ENS returns `404` for AIFS).
- **Research archive**: open `gs://weatherbench2/datasets/graphcast/2020/date_range_2019-11-16_2021-02-01_12_hours.zarr` (or the `pangu`, `aurora`, `gencast`, `fgn`, `fuxi`, `neuralgcm_*` stores) with anonymous `gcsfs`, select `prediction_timedelta` leads for one init, and compare the spectral tail against the archived `hres` reference rather than RMSE alone.
- **Verification**: for a claimed "AIFS beats HRES at day 5" style statement, compute RMSE/ACC **and** the power-spectrum ratio and a 99th-percentile wind threshold contingency at the same lead; report all three, with the [MLWP decoding and verification](references/mlwp-decoding-and-verification.md) pitfalls applied.

## Material Limitations

- **SCN25-89 is Documented only**: the notice governs NOAA AI NWP implementation (AIGFS/AIGEFS/HGEFS operational status, `0.25°` resolution); the notice document itself was not retrieved (`weather.gov/media/scn/scn25-89.pdf` returned `404` on `2026-12-10`) — re-resolve before citing its cycle-timing or composition details.
- **Retention windows are short**: AIGFS lists ~`10` days on NOMADS; HGEFS/AIGEFS ~`2` days; AIFS open data ~`3–4` days (`20261206` gone, `20261207` present on `2026-12-10`). Archive long studies in the research buckets instead.
- **AWS availability is partial**: `s3://noaa-hgefs-pds` exists but returned zero keys on the check date; `noaa-aigfs-pds`/`noaa-aigefs-pds` name variants return `NoSuchBucket`. Use NOMADS until an AWS route is re-resolved and recorded.
- **Open-weights ecosystems move**: the legacy `NVIDIA/FourCastNet` repository returned `404` (`2026-12-10`); FourCastNet-family inference lives on via `NVIDIA/earth2studio` (HTTP `200`). Confirm weight-format compatibility per model on the hosted run.
- **Verification numbers in this skill are not fabricated**: published qualitative findings (spectral smoothing of AI forecasts, effective-resolution decay with lead, ensemble under-dispersion at small scales) are `Documented` from the literature; every quantitative check must be computed and recorded on the hosted runtime.
- **No AI-model field has been decoded to a checked value in this repo** — all decode recipes here are `Documented`/`Endpoint checked` with binary decoding `Replay pending`.
