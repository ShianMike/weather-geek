# ENSO and tropical ocean sources

| Producer & product | Variables, resolution & units | Format, lag & sentinel traps | Access & reuse terms |
| --- | --- | --- | --- |
| **NOAA CPC ERSST.v5 & Weekly SST** (`91-20` base) | Monthly & weekly `Niño 1+2`, `3`, `4`, `3.4` SST & SSTA (`°C`) | Uses `1991–2020` base climatology; parse `wksst9120.for` fixed numeric tokens via regex. | Keyless HTTPS; U.S. public domain. [CPC Monthly Niño (`91-20`)](https://www.cpc.ncep.noaa.gov/data/indices/ersst5.nino.mth.91-20.ascii) · [CPC Weekly `wksst9120.for`](https://www.cpc.ncep.noaa.gov/data/indices/wksst9120.for) |
| **NOAA CPC `soi`** | Monthly Southern Oscillation Index (Tahiti − Darwin SLP) | **Two blocks** (`ANOMALY` + `STANDARDIZED`); negative `SOI` = El Niño; merges `-999.9` (`"-1.1-999.9"`). | Keyless HTTPS; U.S. public domain. [CPC SOI](https://www.cpc.ncep.noaa.gov/data/indices/soi) |
| **NOAA PSL `MEIv2`, `DMI`, `PDO`, `AMO`** | Multivariate ENSO (`MEIv2`), IOD `DMI`, `PDO`, `AMO` | Varying lags (`AMO` `2023-01`, `PDO` `2025-08`, `DMI` `2026-05`) and fills (`-999.00`/`-9999.000`/`-9.99`/`-99.990`). | Keyless HTTPS; U.S. public domain. [PSL MEIv2](https://psl.noaa.gov/enso/mei/data/meiv2.data) · [PSL DMI](https://psl.noaa.gov/gcos_wgsp/Timeseries/Data/dmi.had.long.data) · [PSL PDO](https://psl.noaa.gov/data/correlation/pdo.data) · [PSL AMO](https://psl.noaa.gov/data/correlation/amon.us.long.data) |
| **NOAA RTOFS Global `1/12°` `diag`** | `mixed_layer_thickness` (`m`), `ssh` (`m`), barotropic currents (`3298×4500`) | Tripolar curvilinear `(Y, X)` NetCDF4 (`~195 MB`), `_FillValue=1.2676506e+30` over land. | Keyless NOMADS HTTPS; U.S. public domain. [NOMADS RTOFS Prod](https://nomads.ncep.noaa.gov/pub/data/nccf/com/rtofs/prod/) |
| **Argo GDAC Pacific Ocean Profiles** | Daily NetCDF4 `TEMP` (`°C`), `PSAL` (`PSU`), `PRES` (`dbar`), QC `'1'` | Compute `D20`, `ILD` (`ΔT=0.2 °C`), and EOS-80 `MLD` (`Δσ₀=0.03 kg/m³`) for barrier layer `ILD - MLD`. | Keyless Ifremer/USGODAE HTTPS; open scientific data. [Argo GDAC](https://argo.ucsd.edu/data/data-from-gdacs/) |

## Verified decodes (December 8, 2026)

| Source / file | Size & SHA-256 prefix | Verified values & diagnostics |
| --- | --- | --- |
| **`CPC ersst5.nino.mth.91-20` & `wksst9120.for`** | `67,087 B` (`bedcd0683c07`) · `148,983 B` (`068dfa7ba027`) | Monthly `2026-06`: `Niño 3.4 = 29.17 °C (+1.44)`, `Niño 1+2 = 25.94 (+2.82)`; weekly `02DEC2026`: `30.2 (+3.5)` in `Niño 3.4` & `28.7 (+6.4)` in `Niño 1+2`. |
| **`CPC soi` & `PSL meiv2` / `dmi` / `pdo` / `amo`** | `SOI` `12,968 B` (`e0357875a481`) · `MEIv2` `5,599 B` · `DMI` `19,861 B` | `SOI Nov 2026 = -1.1` (fixed-width `"-1.1-999.9"` merge); `MEIv2 2026 #11 = +2.63`; `DMI 2026-05 = +0.146`; `PDO 2025-08 = -2.71`; `AMO 2023-01 = +0.192`. |
| **RTOFS `rtofs.20261208/rtofs_glo_2ds_n000_diag.nc`** | `194,662,710 B` · `d6dbb114061f` | `(3298, 4500)` (`8,956,636` valid ocean cells): `mixed_layer_thickness = 0.51–721.66 m` (p50 `37.10`, p95 `111.45`), `ssh = -1.935..+1.642 m`. |
| **Argo Pacific `20261208_prof.nc` (Prof `0`)** | `8,107,552 B` · `20ebb0c2aa94` (`93` profs) | `(-5.828°N, -90.414°E)`: `SST(10 db) = 28.203 °C`, `SSS = 34.934`, **`D20 = 131.07 dbar`**, `ILD = 35.13 dbar`, `MLD = 28.29 dbar`, **barrier layer = `6.84 dbar`**. |

### Hosted replay

Parse `CPC soi` with regex after splitting its `STANDARDIZED` section, mask `RTOFS` `_FillValue` on `(Y, X)`, and compute `D20`/`ILD`/`MLD` on `20261208_prof.nc`.
