# Boundary layer and wind-energy sources

| Producer & dataset | Levels & variables | Format & physics conventions | Access & reuse terms |
| --- | --- | --- | --- |
| **NOAA GFS `0.25°` (`s3://noaa-gfs-bdp-pds`)** | Global `HPBL` (`m`), `UGRD`/`VGRD` at `100 m`, `80 m`, `10 m` (`m s⁻¹`), `FRICV`, `SFCR`, `PRES`, `TMP` | GRIB2 + `.idx` byte ranges; compute local density `ρ = PRES / (287.05 * TMP)` before `WPD = 0.5 * ρ * V³`. | Keyless AWS S3 / NOMADS; U.S. public domain. [NOAA GFS AWS](https://registry.opendata.aws/noaa-gfs-bdp-pds/) · [NOAA NOMADS](https://nomads.ncep.noaa.gov/) |
| **NOAA HRRR `3 km` (`GCP HRRR` / `NOMADS`)** | CONUS `3 km` (`1059×1799`) `HPBL`, `UGRD`/`VGRD` at `80 m` and `10 m` | GRIB2 + `.idx` byte ranges (`Lambert Conformal`); nocturnal `HPBL` can drop `< 20 m`. | Keyless GCS & NOMADS; U.S. public domain. [GCP HRRR](https://storage.googleapis.com/high-resolution-rapid-refresh/) |
| **ECMWF IFS `0.25°` Open Data (`oper`)** | Global `100u`, `100v`, `10u`, `10v` (`m s⁻¹`) | GRIB2 + JSON-lines `.index`; standard Open Data omits `blh` boundary-layer height (use GFS/HRRR or ERA5 for `blh`). | Keyless HTTPS; **CC BY 4.0**. [ECMWF Forecasts](https://data.ecmwf.int/forecasts/) |
| **DTU Global Wind Atlas, NREL WTK, PSL & ARL HYSPLIT** | Multi-year wind climatology (`GWA`), U.S. hub-height HDF5 (`NREL WTK`), wind profilers (`PSL`), dispersion (`HYSPLIT`) | Web/COG (GWA), AWS/HSDS HDF5 (WTK), profiler portal, & Web/ARL transport runs. | CC BY 4.0 (GWA), NREL open data, & U.S. public domain. [Global Wind Atlas](https://globalwindatlas.info/en) · [NREL WIND Toolkit](https://registry.opendata.aws/nrel-pds-wtk/) · [NOAA PSL Profilers](https://psl.noaa.gov/data/obs/datadisplay/) · [NOAA ARL HYSPLIT](https://www.ready.noaa.gov/HYSPLIT.php) |

## Verified decodes (December 8, 2026)

| Source & fields | Sample bytes & SHA-256 prefix | Decoded PBL & hub-height wind metrics |
| --- | --- | --- |
| **GFS `20261208/00Z` `f000`** (`HPBL`, `100m`/`80m`/`10m` winds, `FRICV`, `SFCR`, `PRES`, `TMP`) | `hpbl` `1,449,254 B` (`4a1420cad5f5`); `u100`/`v100` `582,821`/`577,215 B`; `pres` `836,858 B` (`3dbaf43faf71`) | Global `HPBL = 8.14–3,400.46 m`, `100 m` peak wind `63.49 m/s`, `p99` `WPD = 5,929.1 W/m²`, global median `α = 0.0817` (`p10=0.0292`, `p90=0.2199`). At `(40°N, 260°E)`: `HPBL = 65.4 m`, `V_10 = 3.973`, `V_80 = 6.907`, `V_100 = 7.159 m/s`, `ρ = 1.1728 kg/m³`, `WPD_100 = 215.2 W/m²`, `VI = 468.4 m²/s`. |
| **HRRR `20261208/12Z` `f000` (`3 km`)** | `hpbl` `2,867,074 B` (`2a7033667651`); `u80`/`v80` `1,196,538`/`1,178,709 B` | `(1059, 1799)` CONUS: `HPBL = 2.0–2,175.2 m` (`median = 268.4 m`), `80 m` median speed `6.299 m/s` (`max = 32.759 m/s`) vs `10 m` median `3.668 m/s`. |
| **ECMWF IFS `20261208/00Z` `0h`** (`100u/v`, `10u/v`) | `100u`/`100v` `633,086`/`761,222 B`; `10u`/`10v` `730,685`/`727,049 B` | At `(40.0°N, -100.0°E)`: `V_100 = 7.205 m/s`, `V_10 = 2.842 m/s`, decoupled nocturnal shear `α = 0.4041`. |

### Hosted replay

HTTP `Range`-fetch `HPBL`, `80 m`/`100 m`/`10 m` winds, `PRES`, and `TMP` via `.idx`/`.index`, verify `α` with a `V_10 >= 3 m/s` floor, and compute local `ρ` before `WPD`. See also [boundary-layer and wind-energy Python recipes](boundary-layer-recipes.md) for air-density `WPD`, Hellmann `α`, Ventilation Index, and ECMWF omitted-`blh` guards.
