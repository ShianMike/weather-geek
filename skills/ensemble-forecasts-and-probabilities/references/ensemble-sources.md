# Ensemble forecast sources and verified checks

| Producer & collection | Coverage & cadence | Statistics & index format | Access & reuse terms |
| --- | --- | --- | --- |
| **NOAA REFS (`refs/prod/` & `rrfsens/`) & AIGEFS (`aigefs/prod/`)** | CONUS 3 km (`1799×1059`), AK, HI, PR (replaces retired SREF/HREF Nov 3, 2026) + global `AIGEFS`/`HGEFS` (`SCN25-89`) | `REFS` `ensprod/` `.avrg`, `.eas`, `.ffri`, `.lpmm`, `.mean`, `.pmmn`, **`.prob`** (PDT 9 `%` neighborhood probs), `.sprd`; `rrfsens` `m001`–`m005`; `AIGEFS` `ensstat/` & `mem000+` (**Endpoint checked** Dec 9). | Keyless HTTPS NOMADS; U.S. public domain. [NOMADS REFS](https://nomads.ncep.noaa.gov/pub/data/nccf/com/refs/prod/) · [NOMADS AIGEFS](https://nomads.ncep.noaa.gov/pub/data/nccf/com/aigefs/prod/) · [SCN25-89 PDF](https://www.weather.gov/media/notification/pdf_2025/scn25-89_AIGFS_AIGEFS_and_HGEFS.pdf) · [NCO REFS Inventory](https://www.nco.ncep.noaa.gov/pmb/products/refs/) |
| **NOAA GEFS `0.25°` (`pgrb2sp25`)** | Global; 00/06/12/18Z cycles | `geavg` (mean), `gespr` (spread), `gec00` (ctrl), `gep01`–`gep30` (perturbed); `wgrib2` `.idx` byte-range files. | Keyless AWS S3; U.S. public domain. [NOAA GEFS AWS](https://registry.opendata.aws/noaa-gefs/) |
| **ECMWF IFS ENS (`ifs/0p25/enfo`) & AIFS-ENS (`aifs-ens/0p25/enfo`)** | Global `0.25°`; 4-day rolling retention | JSON-lines `.index` (`_offset`, `_length`, `type`, `number`). `ifs/enfo` puts 50 `pf` members in `-enfo-ef.index`; `aifs-ens` splits `-enfo-cf.index` and `-enfo-pf.index` (`1..50`). | Keyless HTTPS; **CC BY 4.0** (attribute ECMWF). [ECMWF Forecasts](https://data.ecmwf.int/forecasts/) · [ECMWF Open Data](https://www.ecmwf.int/en/forecasts/datasets/open-data) |
| **NOAA NBM (`noaa-nbm-grib2-pds`)** | CONUS 2.5 km (`co`), AK, HI, PR, GU | Core GRIB2 + `.idx` containing `prob <`/`prob >` exceedance and percentile fields. | Keyless AWS S3 / NOMADS; U.S. public domain. [NOAA NBM AWS](https://registry.opendata.aws/noaa-nbm/) · [NOMADS NBM](https://nomads.ncep.noaa.gov/pub/data/nccf/com/blend/prod/) |
| **Denmark DMI HARMONIE-DINI EPS (`dmi-opendata`)** | 2 km Lambert (`1906×1606`, Nordic/NW Europe) | `HARMONIE_DINI_EPS_MEANS`, `_PERCENTILES`, `_PROBABILITIES` with `wgrib2` `.grib.index` files. | Keyless AWS S3 (`eu-north-1`); **CC BY 4.0**. [DMI AWS Open Data](https://registry.opendata.aws/dmi-opendata/) |
| **MeteoSwiss ICON-CH1/CH2-EPS** | Alpine 1 km / 2 km GRIB2 | Ensemble members via STAC (`data.geo.admin.ch`). | Keyless STAC; **CC BY 4.0** ("Source: MeteoSwiss"). [MeteoSwiss NWP](https://opendatadocs.meteoswiss.ch/e-forecast-data/e2-e3-numerical-weather-forecasting-model) |

## Verified decodes (December 8, 2026)

| Source & sample | Byte range, size, & SHA-256 | Decoded checks & caveats |
| --- | --- | --- |
| **NOAA REFS `refs.20261209/06Z` `f06` `APCP prob >12.7`** (`ensprod/refs.t06z.prob.f06.conus.grib2`) | `bytes=6734562-6763601` (`29,040 B`, `40bc43a9...`) | Line 36 (`5-6 hour acc fcst:prob >12.7:prob fcst 0/14:Neighborhood Probability`). `(1059, 1799)` 3 km Lambert (`eccodes` PDT 9 `upperLimit=12.7 kg m⁻²`, `typeOfStatisticalProcessing=1`, `totalNumberOfForecastProbabilities=14`). Values **`0.0–79.5%`**; **`cfgrib` mislabels `units='kg m**-2'` (`tp`)**. |
| **NOAA GEFS `20261208/00Z` `f024` `TMP:2m`** (`geavg`, `gespr`, `gep01`) | `geavg`: `bytes=3993154-4680923` (`687,770 B`, `95225ce4...`) · `gespr`: `bytes=2748497-3275025` (`526,529 B`, `7250fc15...`) · `gep01`: `bytes=4065059-4817987` (`752,929 B`, `c94d23c5...`) | `(721, 1440)`: at `(40.0°N, 260.0°E / 100.0°W)`, `geavg = 276.77 K` (`3.62 °C`), `gespr = 0.51 K` (global spread `0.02–4.19 K`), `gep01 = 276.441 K` (`3.291 °C`). |
| **ECMWF `aifs-ens` `20261208/00Z` `24h` `2t`** (`cf` & `pf1`) | `cf`: `289,013 B` (`62a8306a...`) · `pf1`: `289,450 B` (`6e587b8d...`) | `50` `pf` members (`1..50`) in `-24h-enfo-pf.index`, separate `-cf.index`. At `(40°N, 100°W)`: `cf = 273.472 K`, `pf1 = 273.922 K` (`pf1 - cf = +0.45 K`). |
| **ECMWF `ifs` `enfo` `20261208/00Z` `24h` `2t`** (`pf1`) | `bytes=440267178-440587126` (`319,949 B`, `8798092b...`) | `50` `pf` members (`1..50`) in `-24h-enfo-ef.index` (`0` `cf` lines in `-ef.index`). `pf1` at `(40°N, 100°W)` = `272.884 K`. |
| **NOAA NBM `blend.20261208/12Z` `f024` `CWASP prob >50`** | `521,752 B` (`206`, `1118e215...`) | `61` probability lines in `.idx`. `cfgrib` labels `unknown` (`eccodes`: `probabilityType=1, scaledValueOfLowerLimit=255`). `(1597, 2345)` CONUS values `0.0–67.0%` (`313,106` nonzero cells). |
| **DMI `HARMONIE_DINI_EPS_PROBABILITIES` (`2026-12-05T21Z`)** | `bytes=0-6123000` (`6,123,001 B`, `206`, `2a0b71e7...`) | Index line 1 (`TMP:2 m above ground:anl:prob <273:prob fcst 1/1`). Grid `(1606, 1906)` Lambert 2 km: **`cfgrib` mislabels `t2m`/`K`**, while actual data values are **`0.0` to `1.0` fractional probability**. |

### Hosted replay

Read `.idx` or JSON-lines `.index` headers first, pull single GRIB2 records via HTTP `Range` (`206`), verify `prob` descriptors before unit conversion, and keep `gespr` spread distinct from raw temperatures.

See also: [ensemble Python parsing and probability recipes](ensemble-recipes.md).
