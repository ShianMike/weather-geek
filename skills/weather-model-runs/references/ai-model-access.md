# AIGFS, AIGEFS, and HGEFS access (post-SCN 25-89)

NWS Service Change Notice [SCN 25-89](https://www.weather.gov/media/notification/pdf_2025/scn25-89_AIGFS_AIGEFS_and_HGEFS.pdf) implemented three operational AI forecast streams on **December 17, 2025 at the 1200 UTC cycle**: deterministic `AIGFS` v1.0 (Google DeepMind GraphCast family), the 31-member `AIGEFS` v1.0 ensemble (`mem000`-`mem030`), and the 62-member hybrid `HGEFS` v1.0 (AIGEFS combined with GEFSv12). `AIGFS` was upgraded to **v1.1 on July 27, 2026** ([SCN 26-68](https://www.weather.gov/notification/)); record the operational version in provenance like any collection release. `AIGFS` and `AIGEFS` are documented at `0.25°` global resolution, four cycles per day (`00/06/12/18`), 6-hour forecast steps out to `f384`; `HGEFS` is documented out to `f240`. For the model-family background see [AI weather prediction models](../../ai-weather-prediction-models/SKILL.md); for limited-area NWP output conventions see [WRF/MPAS/WoFS output](../../wrf-mpas-and-wofs-output/SKILL.md).

## Routes

| Stream | Primary route | Notes |
| --- | --- | --- |
| `AIGFS` deterministic | NOMADS `https://nomads.ncep.noaa.gov/pub/data/nccf/com/aigfs/prod/aigfs.<YYYYMMDD>/<HH>/model/atmos/grib2/aigfs.t<HH>z.{pres,sfc}.f<FFF>.grib2` | Also in the AWS "NOAA EAGLE" bucket `s3://noaa-nws-graphcastgfs-pds/aigfs.<YYYYMMDD>/<HH>/model/atmos/grib2/...` with index objects alongside the GRIB2 |
| `AIGEFS` members | NOMADS `.../com/aigefs/prod/aigefs.<YYYYMMDD>/<HH>/mem<NNN>/model/atmos/grib2/aigefs.t<HH>z.{pres,sfc}.f<FFF>.grib2` (`mem000`-`mem030`) | AWS: `s3://noaa-nws-graphcastgfs-pds/EAGLE_ensemble/aigefs.<YYYYMMDD>/<HH>/mem<NNN>/model/atmos/grib2/...` |
| `AIGEFS` statistics | NOMADS `.../aigefs/prod/aigefs.<YYYYMMDD>/<HH>/ensstat/...` | Resolve exact `ensstat` file names by listing the cycle |
| `HGEFS` hybrid | NOMADS `.../com/hgefs/prod/hgefs.<YYYYMMDD>/<HH>/ensstat/products/atmos/grib2/...` | Statistics only; no member directories, and no confirmed S3 prefix |

- The AWS registry page for `noaa-nws-graphcastgfs-pds` now labels the dataset **NOAA EAGLE** and states that EAGLE SOLO v1 ended `18Z December 18, 2025` and EAGLE Ensemble v1 ended `18Z December 17, 2025`; current `AIGFS` deterministic and `AIGEFS` member forecasts continue in the same bucket alongside historical and development GraphCastGFS/EAGLE content (`Documented`; dated third-party keyless S3 checks from May 7-8, 2026). [NOAA EAGLE registry page](https://registry.opendata.aws/noaa-nws-graphcastgfs-pds/) · [EAGLE bucket browser](https://noaa-nws-graphcastgfs-pds.s3.amazonaws.com/index.html)
- `HGEFS` on NOMADS is documented as an operational product with roughly a **48-hour rolling retention** (only the last two daily directories were visible on a dated check), a single `ensstat/` subtree, and **no member directories**: probes for `mem<NNN>/` return the same response as an invented path, and there is no NOAA-operated public archive of operational HGEFS output. Reconstruct the 62-member hybrid pool from the separately distributed GEFS and AIGEFS member sets, keeping member provenance distinct. Treat a `403` on a NOMADS probe as an absent path, not an authorization problem.
- File naming follows the NCEP product inventories (`CC` cycle hour, `FFF` forecast hour), which link per-file contents and point to SCN 25-89. The `.pres` objects carry pressure-level fields and `.sfc` the surface set, and the AI suites publish a narrower field list than physics-based GFS/GEFS, so confirm the variable exists before promising it. [AIGFS inventory](https://www.nco.ncep.noaa.gov/pmb/products/aigfs/) · [AIGEFS inventory](https://www.nco.ncep.noaa.gov/pmb/products/aigefs/) · [HGEFS inventory](https://www.nco.ncep.noaa.gov/pmb/products/hgefs/)

## `.idx` HTTP Range retrieval

Use the same byte-range pattern as the GFS `.idx` recipe: read the `.grib2.idx` sidecar (`<filename>.grib2.idx` confirmed live on `AIGFS`, `AIGEFS`, and `HGEFS` on NOMADS; e.g. `aigfs.t00z.sfc.f006.grib2.idx`), pick inventory lines by variable, level, and statistic suffix (`ens mean` vs `ens std dev`), request `Range: bytes=<start>-<end>`, and verify each partial response against the selected line. Because NOMADS retention is ~`2–10` days, archive samples needed for long replay promptly or check `s3://noaa-nws-graphcastgfs-pds` (`1,068` prefixes at root + `792` under `EAGLE_ensemble/` verified `2026-12-10`).

## cfgrib / eccodes selection

```python
import xarray as xr

# Deterministic AIGFS: surface and pressure fields are separate objects
sfc = xr.open_dataset(
    "aigfs.t00z.sfc.f000.grib2", engine="cfgrib",
    filter_by_keys={"typeOfLevel": "surface"})
pres = xr.open_dataset(
    "aigfs.t00z.pres.f000.grib2", engine="cfgrib",
    filter_by_keys={"typeOfLevel": "isobaricInhPa"})
# Confirm each shortName against the .idx inventory before use.

# AIGEFS member: identify the member with the ensemble keys
mem0 = xr.open_dataset(
    "aigefs.t00z.sfc.f000.grib2", engine="cfgrib",
    filter_by_keys={"productDefinitionTemplateNumber": 1, "perturbationNumber": 0})
```

Ensemble statistics from `ensstat/` files use GRIB2 `productDefinitionTemplateNumber = 2` (derived forecasts from all members). **Caveat observed on live `AIGEFS` & `HGEFS` (`20261209/12Z`) via `eccodes 2.50.0`:** the key `typeOfDerivedField` is NOT defined on those messages (returns `None`), whereas `.idx` inventory labels distinguish `ens mean` vs `ens std dev` directly (`derivedForecast` in `eccodes`). Parse the `.idx` line or inspect `derivedForecast` alongside `productDefinitionTemplateNumber=2` instead of filtering blindly on `typeOfDerivedField`:

```python
# Safe selection from ensstat/ files (use file avg/spr naming + pdt=2 / .idx suffix):
mean_ds = xr.open_dataset(
    avg_path, engine="cfgrib",
    filter_by_keys={"productDefinitionTemplateNumber": 2})
```

Verify exact GRIB2 section-4 keys on the target cycle before automating across `ensstat` products.

## Comparison discipline

- Keep `AIGFS` separate from physics-based `GFS` in any comparison: same cycle and valid times, both `0.25°`, but different field sets and a different model family. Label the source on every number.
- Label statistics computed from members as distinct from the published `ensstat` mean/spread, and state the member pool: AIGEFS statistics pool 31 AI members; HGEFS statistics pool the 62-member hybrid (31 AIGEFS + 31 GEFSv12).
- Treat the NOMADS ~48-hour window as the availability boundary for live checks; use the EAGLE bucket for AIGFS/AIGEFS replay older than that.

## Evidence (`Decoded` `2026-12-10`)

- **`Decoded` (`2026-12-10T04:14–04:20Z`, `eccodes 2.50.0`, `s3fs 2026.9.0`):**
  - **`AIGFS v1.1` (`20261210/00Z`, NOMADS):** `aigfs.t00z.sfc.f006.grib2.idx` (`6` lines) Range-fetched `:TMP:2 m above ground:` (`506,952 B`, `(721, 1440)` `0.25°`, `225.100..316.700 K`); `aigfs.t00z.pres.f006.grib2.idx` (`78` lines) Range-fetched `:HGT:500 mb:` (`834,125 B`, `(721, 1440)`, `4908.710..5933.270 gpm`).
  - **`AIGEFS v1.0` `ensstat` (`20261209/12Z`, NOMADS `/com/aigefs/v1.0/`):** `aigefs.t12z.sfc.avg.f024.grib2.idx` (`5` lines, trailing `ens mean`) Range-fetched `TMP:2m` (`pdt=2`, `typeOfDerivedField` undefined, `226.500..312.900 K`).
  - **`HGEFS v1.0` `ensstat` (`20261209/12Z`, NOMADS `/com/hgefs/v1.0/`):** `hgefs.t12z.sfc.avg.f024.grib2.idx` (`5` lines, `ens mean`, `pdt=2`, `TMP:2m` `229.000..314.200 K`) and `...spr.f024.grib2.idx` (`5` lines, `ens std dev`, `pdt=2`, `TMP:2m` spread `0.100..5.300 K`).
  - **NOAA EAGLE S3 (`s3://noaa-nws-graphcastgfs-pds`):** Listed `1,068` top-level prefixes (`aigfs.20260416+`, `EAGLE_ensemble/` `792` prefixes `aigefs.20250601..pmlgefs.20251218`).
- `Endpoint checked` Dec 9–10: NOMADS `aigfs/`, `aigefs/`, `hgefs/` prod directories (`200`), SCN 25-89 docs, and NOMADS server HTML headers revealing canonical `/com/aigfs/prod/`, `/com/aigefs/v1.0/`, and `/com/hgefs/v1.0/`.
