# Convective indices and mesoscale sources

| Producer & product | Parcels, shear & rotation variables | Verified GRIB2 / portal quirks | Access & reuse terms |
| --- | --- | --- | --- |
| **NOAA HRRR `3 km` (`GCP HRRR`)** | `CAPE`/`CIN` (`surface`, `90-0 mb`, `255-0 mb`), `HLCY` (`3000-0`/`1000-0 m`), `VUCSH`/`VVCSH` (`0-6`/`0-1 km`), `MXUPHL` (`5000-2000 m`), `LFTX` | `f000` `MXUPHL` holds `0-0 day max` empty placeholders (`424 B` offsets); **`VUCSH`/`VVCSH` report `units='s**-1'`** instead of **`m s⁻¹`**; `MXUPHL` reports `unknown`. | Keyless GCS & NOMADS; U.S. public domain. [GCP HRRR](https://storage.googleapis.com/high-resolution-rapid-refresh/) |
| **NOAA GFS `0.25°` (`s3://noaa-gfs-bdp-pds`)** | Global `CAPE`/`CIN` (`surface`, `180-0 mb`, `255-0 mb`), `HLCY` (`3000-0 m`), `4LFTX` | Uses `180-0 mb` mixed-layer depth (`vs. 90-0 mb` in HRRR); `CIN` packing emits `+0.03967` rounding noise on zeros; `4LFTX` `K` means `ΔK == Δ°C`. | Keyless AWS S3 / NOMADS; U.S. public domain. [NOAA GFS AWS](https://registry.opendata.aws/noaa-gfs-bdp-pds/) |
| **NOAA SPC Mesoanalysis & Sounding Climo** | Hourly operational objective analyses (`SCP`, `STP`, `MLCAPE`, `ESRH`) & observed site climatology | Operational browser/contour verification benchmark against NWP fields. | Keyless HTTPS; U.S. public domain. [SPC Mesoanalysis](https://www.spc.noaa.gov/exper/mesoanalysis/) · [SPC Sounding Climo](https://www.spc.noaa.gov/exper/soundingclimo/) |

## Verified decodes (December 8, 2026)

| Model & message | Exact byte count & SHA-256 prefix | Decoded bounds & diagnostics |
| --- | --- | --- |
| **HRRR `20261208/12Z f001` Parcels & `LFTX`** (`(1059, 1799)` CONUS) | `SBCAPE` `214,847 B` (`307c3ae5d9af`) · `MLCAPE` `170,798 B` (`97bfc2a6b909`) · `MUCAPE` `214,981 B` (`e48c1d659e78`) · `SBCIN` `254,712 B` · `LFTX` `1,072,476 B` (`5ae51561f656`) | `SBCAPE 0–2060`, `MLCAPE 0–1570`, `MUCAPE 0–2060 J/kg`; **`4,403`** elevated cells (`MUCAPE >= 100` & `SBCAPE == 0`); `SBCIN -261..0`, `MLCIN -243..0 J/kg`; `LFTX -6.5..34.1 ΔK`. |
| **HRRR `20261208/12Z f001` Shear, `SRH` & `MXUPHL`** | `SRH3` `1,255,103 B` (`4e1f53f9e92f`) · `SRH1` `2,017,880 B` · `VUCSH6` `2,619,757 B` (`c53fef10ba98`) · `MXUPHL` `62,486 B` (`566d19cfc869`) | `BWD6` median `21.85`, max **`59.65 m/s` (`115.95 kt`)**; `BWD1` max `45.16 m/s`; `SRH3 -318..859`, `SRH1 -285.8..684.8 m²/s²`; `MXUPHL 0..16.9 m²/s²`; `EHI_SB max=2.4975`, `EHI_ML=1.89`, `SCP_nolcl=8.4005`. |
| **GFS `20261208/00Z f000` (`(721, 1440)`)** | `SBCAPE` `505,393 B` (`40981b14b874`) · `MLCAPE180` `469,844 B` · `MUCAPE` `457,997 B` · `SRH3` `671,464 B` · `4LFTX` `545,422 B` (`211c14a07f91`) | `SBCAPE 0–3511`, `MLCAPE180 0–2797`, `MUCAPE 0–3511 J/kg`; `SBCIN -1618.96..+0.03967`; `SRH3 -699.82..1858.18`; `4LFTX -8.74..46.86 ΔK`. |

### Hosted replay

HTTP `Range`-fetch HRRR `f001` `.idx` slices (noting `f000` `MXUPHL` is a placeholder), filter parcels by exact level string, convert vector `VUCSH`/`VVCSH` as `m s⁻¹` despite GRIB `s**-1` units, and verify CONUS elevated-CAPE counts. See [convective diagnostics recipes](convective-diagnostics-recipes.md) for standalone Python `.idx` selection, unit-trap overrides, and composite index implementations.
