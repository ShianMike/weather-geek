# Stratosphere, polar vortex, and teleconnection sources

| Producer & product | Levels, variables & indices | Documented format & parsing traps | Access & reuse terms |
| --- | --- | --- | --- |
| **NOAA GFS `0.25°` (`s3://noaa-gfs-bdp-pds`)** | `10, 30, 50, 100 hPa` (`UGRD`, `TMP`, `HGT`), `tropopause` (`PRES`, `TMP`), `PV=±2e-06 (Km^2/kg/s)` | Unweighted `60°–90°N` averages miss polar convergence by **`-2.92 K`**; use `PV=+2e-06` NH vs. `PV=-2e-06` SH dynamic tropopause. | Keyless AWS S3 / NOMADS; U.S. public domain. [NOAA GFS AWS](https://registry.opendata.aws/noaa-gfs-bdp-pds/) |
| **NOAA CPC Daily `AO` / `AAO` / `PNA`** | Daily hemispheric & Pacific-North American loading indices (`1950`/`1979`–present) | Whitespace `YYYY MM DD val` ASCII; check trailing valid date (multi-day publication lag). | Keyless FTP/HTTPS; U.S. public domain. [CPC AO Daily](https://ftp.cpc.ncep.noaa.gov/cwlinks/norm.daily.ao.index.b500101.current.ascii) · [CPC AAO Daily](https://ftp.cpc.ncep.noaa.gov/cwlinks/norm.daily.aao.index.b790101.current.ascii) · [CPC PNA Daily](https://ftp.cpc.ncep.noaa.gov/cwlinks/norm.daily.pna.index.b500101.current.ascii) |
| **NOAA CPC QBO (`u30`/`u50`) & PSL QBO** | Monthly equatorial zonal wind indices (`30` & `50 hPa`) | **`qbo.u30`/`u50.index`** hold **two stacked blocks** (`ORIGINAL` + `STANDARDIZED`) AND merge `-999.90` without spaces (`"18.43-999.90"`); **`PSL qbo.data`** lags months and uses `-999.00`. | Keyless HTTPS; U.S. public domain. [CPC QBO 30 hPa](https://www.cpc.ncep.noaa.gov/data/indices/qbo.u30.index) · [CPC QBO 50 hPa](https://www.cpc.ncep.noaa.gov/data/indices/qbo.u50.index) · [PSL QBO Data](https://psl.noaa.gov/data/correlation/qbo.data) |

## Verified decodes (December 8, 2026)

| Source & fields | Bytes & SHA-256 prefix | Decoded stratospheric & index metrics |
| --- | --- | --- |
| **GFS `20261208/00Z f000` (`10–100 hPa` + Tropopause)** | `u10` `890,732 B` (`5485e39ea78e`) · `t10` `732,417 B` (`8e6bfb59cd93`) · `z10` `712,500 B` · `pv2_pres` `1,120,577 B` (`343a30c20436`) | `[u](60°N)`: `10 hPa = +34.419`, `30 hPa = +24.032`, `50 hPa = +18.175`, `100 hPa = +13.177 m/s`. `60°–90°N` `10 hPa`: `cos(lat)` `T = 205.361 K` vs. unweighted `202.440 K` (`-2.92 K`); **Wave-1 = `842.53 m`** vs. **Wave-2 = `187.28 m`**; eq QBO `u30 = +8.923`, `u50 = +10.082 m/s`; tropopause `96.27 hPa` (`191.65 K`) vs. `282.43 hPa`. |
| **CPC `AO` / `AAO` / `PNA` & `QBO` (`PSL`/`CPC`)** | `AO` `505,674 B` (`deaab2f8ad13`) · `AAO` `315,018 B` (`f2b1315e9fba`) · `PNA` `505,674 B` · `PSL QBO` `8,152 B` · `CPC u30`/`u50` `14,322 B` | `2026-11-30`: `AO = +0.085` (`28,093` rows), `AAO = -0.871` (`17,501`), `PNA = +0.641`. `CPC qbo` `Nov 2026`: `u30 = +18.43`, `u50 = +12.87` (`18.43-999.90` fixed-width merge); `PSL qbo.data` (`1948–2026`) latest valid `2026-02 = -23.13`. |

### Hosted replay

HTTP `Range`-fetch GFS `10–100 hPa` + tropopause/`PV=2e-06` slices, compute `cos(deg2rad(lat))`-weighted polar-cap means and `np.fft.rfft` wave numbers at `60°N`, and parse CPC fixed-width `qbo.u30.index`. See also [stratosphere and polar vortex Python recipes](stratosphere-vortex-recipes.md) for SSW detectors, Wave-1/Wave-2 FFT, and `"18.43-999.90"` QBO unmerging helpers.
