# MLWP Sources and Catalog

Route catalog for AI/ML weather prediction (MLWP) data. Endpoint checks were run on `2026-12-10` (`02:07–03:00 UTC`), followed by GRIB2 byte-range decodes (`04:14–04:20 UTC`, `eccodes 2.50.0`, `s3fs 2026.9.0`) upgrading `AIGFS v1.1`, `AIGEFS v1.0 ensstat`, `HGEFS v1.0 ensstat`, and `ECMWF AIFS-Single` to **`Decoded`**.

## Route Selection Matrix

| Source | Auth | Protocol / Format | Grid | Retention (checked `2026-12-10`) | Evidence |
| --- | --- | --- | --- | --- | --- |
| NOMADS **AIGFS** (`pub/data/nccf/com/aigfs/prod/`) | Keyless | GRIB2 + `.idx` | `0.25°` | `aigfs.20261130..20261210` (~`10` days) | **Decoded** (`t00z.sfc`/`pres.f006` Dec 10) |
| NOMADS **AIGEFS** (`pub/data/nccf/com/aigefs/prod/`) | Keyless | GRIB2 + `.idx` | `0.25°` | `aigefs.20261209..20261210` (~`2` days) | **Decoded** (`20261209/12` `sfc.avg.f024`) |
| NOMADS **HGEFS** (`pub/data/nccf/com/hgefs/prod/`) | Keyless | GRIB2 + `.idx` | `0.25°` | `hgefs.20261208..20261209` (~`2` days) | **Decoded** (`20261209/12` `sfc.avg`/`spr.f024`) |
| AWS `s3://noaa-nws-graphcastgfs-pds` (NOAA EAGLE) | Keyless | GRIB2 + `.idx` (S3) | `0.25°` | `1,068` prefixes + `792` in `EAGLE_ensemble/` | Endpoint checked |
| ECMWF Open Data **AIFS** (`data.ecmwf.int/forecasts/`) | Keyless (`CC BY 4.0` per ECMWF docs) | GRIB2 + JSON `.index` | `0.25°` | ~`3–4` days rolling (`20261209/12z` decoded) | **Decoded** (`20261209120000-24h` `2t`) |
| Google **WeatherBench 2** (`gs://weatherbench2/datasets/`) | Keyless | Zarr (GCS) | `1440x721` + regridded | Frozen research periods (e.g., GraphCast `2018`, `2020` rollouts) | Endpoint checked |
| NOAA OAR **MLWP** (`s3://noaa-oar-mlwp-data`) | Keyless | NetCDF (S3) | `0.25°`-family | `2020..2026` per-cycle archive | Endpoint checked |
| Open weights (Hugging Face / GitHub) | Keyless | Checkpoints + code | per model | Repo-hosted | Endpoint checked |

## 1. NOAA AI NWP (operational per `SCN25-89` — Documented)

### 1.1 AIGFS (deterministic)

- Path (verified): `https://nomads.ncep.noaa.gov/pub/data/nccf/com/aigfs/prod/aigfs.<YYYYMMDD>/<HH>/model/atmos/grib2/` with `<HH> ∈ {00, 06, 12, 18}`. The server's own listing titles reveal the canonical versioned path `.../com/aigfs/v1.1/...` (AIGFS `v1.1` on the check date).
- Files per cycle: `aigfs.t<HH>z.pres.f<NNN>.grib2` and `aigfs.t<HH>z.sfc.f<NNN>.grib2`, each with a wgrib2-style `.idx`; **`65` leads, `f000..f384` at `6 h`** steps; `260` files per cycle directory; `pres.f000 = 79.1 MB` (posted `03:38 UTC` on the run day for the `00Z` cycle).
- `pres` inventory (`Sample checked`, `t00z.f000.idx`): `HGT` at `50/100/150/200/250/300/400/500/600/700/850/925/1000 mb` (the GFS 13-level stack), then `SPFH`, ... (full inventory from the `.idx` on use).
- `sfc` inventory (`Sample checked`): `UGRD:10 m`, `VGRD:10 m`, `TMP:2 m`, `PRMSL:mean sea level` at `f000` (`anl`); from `f006` onward also **`APCP:surface:0-6 hour acc fcst`** (two `APCP` messages per lead — resolve their identities from GRIB2 parameter numbers on decode before quoting a split).
- AWS mirror: probed `noaa-aigfs-pds`, `noaa-aigefs-pds`, `noaa-ncep-aigfs` → **`NoSuchBucket`** (checked `2026-12-10`). Use NOMADS; re-resolve any AWS route before documenting it as live.

### 1.2 AIGEFS (AI ensemble)

- Path (verified): `.../com/aigefs/prod/aigefs.<YYYYMMDD>/<HH>/` with `mem000..mem030` (**`31` members**, `mem000` = control) plus `ensstat/`.
- Per member: `memNNN/model/atmos/grib2/aigefs.t<HH>z.{pres,sfc}.f<NNN>.grib2` + `.idx`, **`65` leads `f000..f384`**.
- `ensstat/products/atmos/grib2/`: `aigefs.t<HH>z.{pres,sfc}.{avg,spr}.f<NNN>.grib2` — ensemble mean and spread products (product tokens `avg`/`spr`, `Endpoint checked`).

### 1.3 HGEFS (hybrid ensemble statistics)

- Path (verified): `.../com/hgefs/prod/hgefs.<YYYYMMDD>/<HH>/ensstat/products/atmos/grib2/`.
- Products: `hgefs.t<HH>z.{pres,sfc}.{avg,spr}.f<NNN>.grib2` + `.idx`; lead range verified `f000..f240` (`10` days, `6 h` steps). The `pres.avg` index carries the same `HGT 50..1000 mb` stack with a trailing `ens mean` marker (`Sample checked`).
- AWS `s3://noaa-hgefs-pds`: bucket exists but a top-level listing returned **zero keys** on `2026-12-10` (`Endpoint checked`) — not yet a usable archive route.

### 1.4 SCN25-89

The Service Change Notice governs the operational implementation of the NOAA AI NWP suite (AIGFS, AIGEFS, HGEFS; `0.25°` GRIB2 dissemination) — **`Documented`**. The notice PDF at `https://www.weather.gov/media/scn/scn25-89.pdf` returned `404` on `2026-12-10`; do not cite its internal details (cycle timing tables, member composition) until the notice is retrieved and read.

## 2. ECMWF AIFS (open data)

- Root (verified `HTTP 200`): `https://data.ecmwf.int/forecasts/<YYYYMMDD>/<HH>z/`; the `12z 20261209` page lists `aifs-single/` and `aifs-ens/` directories. License `CC BY 4.0` per ECMWF open-data documentation (`Documented`).
- **AIFS single**: `aifs-single/0p25/oper/<init>HHMMSS-<step>h-oper-fc.grib2` + `.index`. Byte-range probes returned `HTTP 206` for steps `0, 6, 24, 72, 120, 180, 240, 360 h` (`Endpoint checked`). Index lines are JSON: `"class": "ai"`, `"stream": "oper"`, `"type": "fc"`, `"expver": "0001"`, `"levtype": "pl"|"sol"|"sfc"`, `"levelist"` (observed values include `1000`, `150`, `10` — confirm the full level list from the index before subsetting), `"param"` codes (`q`, `w`, `gh`, `z`, `t`, `u`, soil `vsw`/`sot`).
- **AIFS ensemble**: `aifs-ens/0p25/enfo/<init>HHMMSS-<step>h-enfo-cf.grib2` (control) and `...-enfo-pf.grib2` (perturbed); both verified `206` for steps `0..360 h`. The `pf` index carries the perturbed members stacked per file with `"number": "1".."50"` (observed `1, 10, 14, 15, 24, 41, ...`) and `"type": "pf"` (`Sample checked`). Note: the `-ef` file naming used by IFS ENS returned **`404`** for AIFS — select `cf`/`pf`, not `ef`.
- Client: `ecmwf-opendata` on PyPI (`HTTP 200`, `Endpoint checked`) provides request-key selection (date, time, type, stream, step, levtype, param) against the same index fields. ECMWF open-data documentation: `https://www.ecmwf.int/en/forecasts/datasets/open-data` (`200`). For IFS ENS member-file conventions see [ensemble forecasts and probabilities](../../ensemble-forecasts-and-probabilities/SKILL.md).

## 3. Research and cloud archives

### 3.1 WeatherBench 2 (`gs://weatherbench2/datasets/`)

Verified top-level stores (`Endpoint checked`, listing `2026-12-10`):

| Store | Contents |
| --- | --- |
| `graphcast/2018/`, `graphcast/2020/` | Rollout stores e.g. `date_range_2019-11-16_2021-02-01_12_hours.zarr` (+ `_derived`, and regridded `240x121`/`64x32` variants), plus `LICENSE` |
| `graphcast_v2/`, `graphcast_hres_init/`, `graphcast_hres_init_v2/` | HRES-initialized GraphCast rollouts |
| `gencast/` | `2020-1440x721.zarr` (+ `_mean`, `_raw`) |
| `pangu/` | `2018-2022_0012_0p25.zarr` (+ regridded, `_combined`) |
| `pangu_hres_init/`, `aurora/` (`2022-1440x721` + regridded), `fgn/` (`2022-1440x721` + `_mean`/`_tmp`), `fuxi/` (`2020`), `neuralgcm_deterministic/`, `neuralgcm_ens/`, `sphericalcnn/`, `keisler/` | Model rollout stores |
| `hres/`, `hres_t0/`, `ifs_ens/`, `ifs_extended_range/`, `era5*`, `metar/`, `ens/` | Reference analyses and observations for verification |

`fgn/2022-1440x721.zarr` variable listing (`Endpoint checked`, from store directory names): `2m_temperature`, `geopotential`, `mean_sea_level_pressure`, `sea_surface_temperature`, `specific_humidity`, `temperature`, `u/v_component_of_wind`, `vertical_velocity`, `wind_speed`, `10m_u/v_component_of_wind`, `10m_wind_speed`, `total_precipitation_6hr`, `total_precipitation_24hr`, with `sample`/`prediction_timedelta`/`time`/`level`/`lat`/`lon` coordinates — the standard WeatherBench 2 rollout layout. Scorecard datasets (`.nc` verification reports such as `hres_vs_era5`, `graphcast_vs_era5`) are documented in [forecast verification and skill scores](../../forecast-verification-and-skill-scores/SKILL.md).

### 3.2 NOAA OAR MLWP archive (`s3://noaa-oar-mlwp-data`)

- Model/initial-condition folders (verified): `AURO_v100_GFS/`, `AURO_v100_IFS/`, `FOUR_v100_GFS/`, `FOUR_v200_GFS/`, `FOUR_v200_IFS/`, `GRAP_v100_GFS/`, `GRAP_v100_IFS/`, `PANG_v100_GFS/`, `PANG_v100_IFS/`, plus `Derived/` and `colab_resources/` (`AURO` = Aurora, `FOUR` = FourCastNet, `GRAP` = GraphCast, `PANG` = Pangu-Weather; each from GFS or IFS initial conditions — `Documented` model identities).
- Layout (verified): `<MODEL>_<ver>_<IC>/<YYYY>/<MMDD>/<MODEL>_<ver>_<IC>_<YYYYMMDDHH>_f000_f240_06.nc`, e.g. `FOUR_v200_GFS/2026/1209/FOUR_v200_GFS_2026120900_f000_f240_06.nc` (`00` and `12` UTC cycles; leads `0..240 h` at `6 h`). Coverage listed `2020..2026`.

### 3.3 Open weights and code (Endpoint checked `2026-12-10`)

| Resource | Status |
| --- | --- |
| Hugging Face `microsoft/aurora` | `HTTP 200` |
| Hugging Face `weathernext-community/weathernext2` (+ `weathernext2-mini`, `weathernext-cyclones`, and `model2/3/4` variants; tagged `CC-BY-4.0`) | `HTTP 200` |
| GitHub `google-deepmind/WeatherNext` | `HTTP 200` |
| GitHub `NVIDIA/earth2studio` | `HTTP 200` |
| GitHub `198808xc/Pangu-Weather` | `HTTP 200` |
| GitHub `NVIDIA/FourCastNet` | **`HTTP 404`** — legacy repo gone; use `earth2studio` for FourCastNet-family inference |

## 4. Initial conditions and step conventions (Documented)

- **Operational AI models initialize from operational analyses** (AIGFS from the GFS analysis stream; AIFS from ECMWF's own analysis; AIGEFS/HGEFS paired with the GEFS/GFS streams per `SCN25-89`). Research weights differ: GraphCast and GenCast are ERA5-trained (with GFS/IFS-initialized operational variants), FourCastNet v2 is ERA5-based, Pangu-Weather is ERA5-trained, Aurora accepts GFS or IFS analysis inputs (the OAR archive stores both `*_GFS` and `*_IFS` cycles). Match the verification target to the initialization family before scoring.
- **Autoregressive steps**: the GraphCast/Pangu/AIFS/FourCastNet families advance in **`6 h`** steps (AIGFS/AIGEFS publish `6 h` lead increments; OAR MLWP files carry `_f000_f240_06` step spacing). GenCast samples longer ensemble steps — confirm each model's step cadence from its repo before rollout. All are **hydrostatic-era pressure-level architectures** on their input stacks (Pangu-Weather's 13 pressure levels `1000..50 hPa` and GraphCast's 37-level input are the documented examples), so diagnose with that constraint in mind (no nonhydrostatic convection).
