# Cloud cover, fog, and visibility sources

| Producer & product | Variables & grid | Clear-sky sentinels, overlap, & quality flags | Access & reuse terms |
| --- | --- | --- | --- |
| **NOAA HRRR `3 km` (`GCP HRRR` / `NOMADS`)** | `VIS` (`m`), `HGT:cloud ceiling` (`gpm`), `HGT:cloud base` (`gpm`), `LCDC`/`MCDC`/`HCDC`/`TCDC` (`%`) | Clear-sky ceiling writes **`NaN`** (`1,480,439` cells); `TCDC` applies overlap (`0–100%`) while naive `LCDC+MCDC+HCDC` exceeds `100%`. | Keyless GCS & NOMADS; U.S. public domain. [GCP HRRR](https://storage.googleapis.com/high-resolution-rapid-refresh/) |
| **NOAA NBM `2.5 km` (`noaa-nbm-grib2-pds`)** | CONUS `1597×2345` `CEIL:cloud ceiling`, `CEIL:cloud base`, `prob <152.4`/`<304.8`/`<914.5`, `VIS` | Clear skies encode **`88,886`** (`ceiling`) and **`88,888`** (`cloud base`); read `.idx` line for probability limits (`cfgrib` names all `ceil`). | Keyless AWS S3 / NOMADS; U.S. public domain. [NOAA NBM AWS](https://registry.opendata.aws/noaa-nbm/) |
| **NOAA GOES-19 L2 Clouds (`s3://noaa-goes19`)** | `ABI-L2-ACHAC` (`HT`, `10 km`), `ABI-L2-ACTPC` (`Phase` `0..5`, `2 km`), `ABI-L2-ACMC` (`BCM` `0/1`, `2 km`) | Filter `DQF == 0` on `ACHAC` (`HT` MSL/ellipsoid `m`); check latest completed UTC hour before S3 listing. | Keyless AWS S3; U.S. public domain. [NOAA GOES AWS](https://registry.opendata.aws/noaa-goes/) |

## Verified decodes (December 8, 2026)

| Source & product | File size & SHA-256 | Decoded counts, bounds, & sentinels |
| --- | --- | --- |
| **HRRR `20261208/12Z f000`** (`VIS`, `ceiling`, `base`, `LCDC`/`MCDC`/`HCDC`/`TCDC`) | `vis` `1,453,945 B`; `ceil` `864,752 B`; `tcdc` `939,573 B` | `VIS = 0.0–90,000.0 m`; ceiling `32.32–11,983.19 gpm` (`1,480,439` `NaN`); `LCDC+MCDC+HCDC > 100%` in `186,312` cells (`TCDC`: `0`). FAA categories: `88,626` `LIFR`, `86,983` `IFR`, `152,643` `MVFR`, `1,576,889` `VFR`. |
| **NBM `blend.20261208/12Z f006`** (`CEIL` det & probs) | `ceil` `1,467,347 B`; `LIFR` `521,036 B`; `IFR` `859,222 B`; `MVFR` `1,231,847 B` | Det ceiling `30.0–88,886.0` (`base` `0.0–88,888.0`); nonzero (`>0%`) cells: `prob <152.4 m` `1,216,742` (`max 90%`), `prob <304.8 m` `2,034,968` (`100%`), `prob <914.5 m` `2,758,260` (`100%`). |
| **GOES-19 `ACHAC` / `ACTPC` / `ACMC` (`2026/341/18Z`)** | `ACHAC` `291,521 B` (`50972e16...`); `ACTPC` `635,531 B` (`326e75db...`); `ACMC` `4,445,743 B` (`fddc7fc8...`) | `ACHAC` `(300, 500)`: `HT = 0.31–18,852.13 m` (`90,317` `DQF=0`); `ACTPC` `(1500, 2500)` `Phase` `{0: 1.80M, 1: 678k, 2: 297k, 3: 98k, 4: 808k, 5: 21k}`; `ACMC` `BCM` `{0: 1,996,165, 1: 1,706,672}`. |

### Hosted replay

Mask `NaN` in HRRR ceilings and `88,886`/`88,888` in NBM before averaging, apply the stricter of ceiling vs. visibility for FAA categories, and filter `DQF == 0` on GOES-19 L2 NetCDF4 files. See also [cloud cover, fog, and visibility Python recipes](cloud-fog-vis-recipes.md) for runnable FAA classifiers, NBM `.idx` disambiguation, and maximum-random cloud overlap formulas.
