# MRMS access and verification notes

| Product family | AWS key prefix pattern (`s3://noaa-mrms-pds`) | Cadence & latency | Units & what to verify |
| --- | --- | --- | --- |
| Reflectivity (`MergedBaseReflectivityQC_00.50`, `SeamlessHSR`) | `<DOMAIN>/<PRODUCT>/<YYYYMMDD>/` | ~2 min | dBZ; keep negative reflectivity distinct from `-99` / `-999` missing or no-coverage codes in [MRMS product tables](https://www.nssl.noaa.gov/projects/mrms/operational/tables.php). |
| Multisensor QPE Pass 1 (`MultiSensor_QPE_01H_Pass1_00.00`) | `<DOMAIN>/MultiSensor_QPE_01H_Pass1_00.00/<YYYYMMDD>/` | Hourly (~20–60 min latency) | mm; filename timestamp is interval end; mask `-3` (no coverage) and missing codes separately from `0` mm. |
| Multisensor QPE Pass 2 (`MultiSensor_QPE_01H_Pass2_00.00`) | `<DOMAIN>/MultiSensor_QPE_01H_Pass2_00.00/<YYYYMMDD>/` | Hourly (~60–120 min latency) | mm; fuller QC gauge adjustment than Pass 1; confirm non-overlapping hours before summing. |
| Radar-only QPE (`RadarOnly_QPE_01H_00.00`) | `<DOMAIN>/RadarOnly_QPE_01H_00.00/<YYYYMMDD>/` | ~2 min / hourly window | mm; unadjusted radar estimate useful when Pass 1/2 gauges are delayed or for gauge-impact comparisons. |
| Precipitation flag (`PrecipFlag_00.00`) | `<DOMAIN>/PrecipFlag_00.00/<YYYYMMDD>/` | ~2 min | Categorical integer codes (`-3`, `0`, `1` warm strat, `3` snow, `6` conv, `10` cool strat, `91`); resample nearest-neighbor only. |
| **Severe / Dual-Pol (`MESH`, `MergedAzShear`, `MergedRhoHV`, `MergedZdr`, `EchoTop_18`, `VIL_Density`)** | `CONUS/<PRODUCT>/<YYYYMMDD>/` | ~2 min | `MESH`/`EchoTop`/`VIL` use `-3.0` + `-1.0`; **`AzShear` (`0.005°` `7000×14000`)** uses `×10⁻³ s⁻¹`; **`RhoHV`/`Zdr`** use `-999.0` & `-99.0` (`Zdr < 0 dB` is valid). |
| **FLASH Hydrologic Products (`FLASH_CREST_*`, `FLASH_QPE_ARI*`, `FLASH_QPE_FFG*`)** | `CONUS/FLASH_<PRODUCT>_00.00/<YYYYMMDD>/` | ~2–10 min | CREST streamflow (`m³/s/km²`), soil sat (`%`), ARI (`yr`), FFG (`%`); uses **`-999.0`** no-coverage sentinel (`vs. -3.0` on QPE) and reports `shortName='unknown'` / `units='unknown'` with `bitmapPresent=0`. |

## Access routes and terms

- **AWS Open Data (`noaa-mrms-pds`, `us-east-1`)**: Keyless S3 and HTTPS access to `.grib2.gz` objects from October 2020 onward across `CONUS`, `ALASKA`, `HAWAII`, `CARIB`, and `GUAM` (plus `CONUS_5KM`, `ANC`, `ConvectProb`, and `ProbSevere`). [NOAA MRMS AWS registry](https://registry.opendata.aws/noaa-mrms-pds/)
- **NCEP Operational 2D HTTPS**: Rolling real-time directory of current `.grib2.gz` files organized by 2D product (for example, [MultiSensor_QPE_01H_Pass2](https://mrms.ncep.noaa.gov/data/2D/MultiSensor_QPE_01H_Pass2/)). [NOAA MRMS data access](https://www.nssl.noaa.gov/projects/mrms/MRMS_data.php)
- **Reuse terms**: NOAA/NSSL/NCEP public-domain meteorological data distributed under NOAA Open Data Dissemination (NODD); cite NOAA NSSL/NCEP MRMS and preserve product version and pass identity.

## Endpoint-checked listings (December 8, 2026)

Live keyless queries against `https://noaa-mrms-pds.s3.amazonaws.com/` and NCEP HTTPS on **December 8, 2026** verified the following routes (**Endpoint checked**):

- **Top-level S3 prefixes**: `ALASKA/`, `ANC/`, `CARIB/`, `CONUS/`, `CONUS_5KM/`, `ConvectProb/`, `GUAM/`, `HAWAII/`, `ProbSevere/`, `unsupported/`.
- **CONUS Pass 2 QPE object**: `CONUS/MultiSensor_QPE_01H_Pass2_00.00/20261208/MRMS_MultiSensor_QPE_01H_Pass2_00.00_20261208-000000.grib2.gz` (664,814 bytes).
- **CONUS QC reflectivity object**: `CONUS/MergedBaseReflectivityQC_00.50/20261208/MRMS_MergedBaseReflectivityQC_00.50_20261208-000200.grib2.gz` (953,916 bytes).
- **NCEP operational directory**: `https://mrms.ncep.noaa.gov/data/2D/MultiSensor_QPE_01H_Pass2/` returned HTTP 200.

## Hosted decoder check

Both exact objects above were downloaded, decompressed, and decoded on December 8, 2026. `cfgrib 0.9.15.1` labeled both arrays `unknown`. Use GRIB2 discipline/category/parameter `209/6/37` for hourly Pass 2 QPE (mm) and `209/11/0` for QC base reflectivity (dBZ). Both objects used the 0–360° longitude convention. The QPE had 1,512,918 `-3` no-coverage cells and 20,894,271 valid zero cells (peaking at `37.3 mm` at row 2445, col 4810). For reflectivity, `-99` marked missing data (`15,318,875` cells) and `-999` marked no coverage (`8,262,486` cells); row 848, column 4260 retained −31.5 dBZ after masking and peak reflectivity reached `52.5 dBZ` at row 2345, col 5090. In Wave 10 follow-up checks, `FLASH_CREST_MAXUNITSTREAMFLOW` (`2,446,630 B`, `24.3 m³/s/km²` max), `FLASH_CREST_MAXSOILSAT` (`p50=49%`, `max=100%`), `FLASH_QPE_FFG01H`, and paired `03:00Z` `MultiSensor_QPE_01H_Pass2` (`max=43.6 mm`) vs. `RadarOnly_QPE_01H` (`max=38.6 mm`, `+0.909 mm` wet mean diff) verified **`-999.0`** masking on FLASH (`~15.7M` cells) vs. **`-3.0`** on QPE (`8.36M` radar-only vs. `1.51M` Pass 2). In Wave 11 dual-pol checks, `MESH_Max_60min` (`18.5 mm`), `MergedAzShear_0-2kmAGL` (`(7000, 14000)` `0.005°`, `-25..+57 ×10⁻³ s⁻¹`), `MergedRhoHV` (`-999.0` & `-99.0`, `974 < 0.80`, `max 1.05`), `MergedZdr` (`-5.5..+6.1 dB`, `17,374 < 0 dB`), `VIL_Density` (`2.6 g m⁻³`), and `PrecipFlag` (`0/1/3/6/10/91`) verified mixed sentinel rules. See [flash flood and QPF/QPE analysis](../../flash-flood-and-qpf-qpe-analysis/SKILL.md), [radar dual-pol and hydrometeor analysis](../../radar-dual-pol-and-hydrometeor-analysis/SKILL.md), and [NOAA operational GRIB2 table](https://www.nssl.noaa.gov/projects/mrms/operational/tables.php).


## Non-CONUS MRMS domains (`GUAM` & `CARIB`, Dec 9, 2026)

Non-CONUS regional MRMS domains under AWS `s3://noaa-mrms-pds` follow distinct grid extents, resolutions (`0.005°` Guam vs `0.01°` Caribbean/CONUS), and radar-only/satellite-blended product subsets ([MRMS v12.2 supplemental domain notes](https://www.weather.gov/idp/MRMS_v12.2_Supplemental)). Both domains were **Decoded** with `eccodes` on December 9, 2026:

| Domain | Sample GRIB2.gz key verified | Size & SHA-256 | Grid & bounding box (`0..360°` lon) | Masks & decoded range |
| --- | --- | --- | --- | --- |
| **`GUAM`** | `GUAM/MergedBaseReflectivityQC_00.50/20261209/MRMS_MergedBaseReflectivityQC_00.50_20261209-000058.grib2.gz` | `11,987 B` · `d7fa5cfb7f140cfa68404b80d5ffdba20e78053b0ff352f5f00d659e66c25a55` | `(1800, 2000)` (`Ni=2000, Nj=1800`, `0.005°`), `17.9975°N..9.0025°N`, `140.0025°E..149.9975°E` | `-99.0` (no-coverage/`2,212,294`), `-999.0` (missing/`1,387,706`), `0` valid echo cells at `00:00:58Z` (confirming clear/mask-only scan distinction). |
| **`CARIB`** | `CARIB/MergedBaseReflectivityQC_00.50/20261209/MRMS_MergedBaseReflectivityQC_00.50_20261209-000058.grib2.gz` | `13,499 B` · `20993726a744ca0338a64f1ce655830d461b303333f3297b529f91ad88d0c34b` | `(1500, 3000)` (`Ni=3000, Nj=1500`, `0.01°`), `24.995°N..10.005°N`, `270.005°..299.995°` (`-89.995°..-60.005°E`) | `-99.0` (`918,716`), `-999.0` (`3,580,263`), **`1,021` valid echo cells spanning `6.0` to `52.5 dBZ`**. |

See also [NOAA MRMS Python recipes](mrms-recipes.md).