# Dual-pol radar and hydrometeor analysis sources

| Producer & product | Grid, units & moment | Verified sentinels & pitfalls | Access & reuse terms |
| --- | --- | --- | --- |
| **NOAA MRMS `MESH` / `EchoTop_18` / `VIL_Density`** | CONUS `0.01°` (`3500×7000`): hail (`mm`), echo top (`km`), VIL density (`g m⁻³`) | **`-3.0`** = no coverage (`8.27M` cells); **`-1.0`** = valid-radar background fill; ecCodes labels `unknown`. | Keyless AWS S3; U.S. public domain. [NOAA MRMS AWS](https://registry.opendata.aws/noaa-mrms-pds/) · [MRMS GRIB2 Tables](https://www.nssl.noaa.gov/projects/mrms/operational/tables.php) |
| **NOAA MRMS `MergedAzShear` (`0-2`/`3-6 km`)** | CONUS **`0.005°` (`7000×14000`, `98M` cells)**! Rotation in **`10⁻³ s⁻¹`** | Uses `-3.0` edge mask; numeric values (`-25..+57`) are already scaled by `10³` relative to `s⁻¹`. | Keyless AWS S3; U.S. public domain. [NOAA MRMS AWS](https://registry.opendata.aws/noaa-mrms-pds/) |
| **NOAA MRMS `MergedRhoHV` & `MergedZdr`** | CONUS `0.01°` (`3500×7000`): `CC` (`0–1.05`) & `ZDR` (`dB`) | Writes **BOTH `-999.0` & `-99.0`** missing/clear codes; **`ZDR < 0 dB` is valid** (do not mask `< 0`). | Keyless AWS S3; U.S. public domain. [NOAA MRMS AWS](https://registry.opendata.aws/noaa-mrms-pds/) |
| **NOAA MRMS `PrecipFlag_00.00`** | CONUS `0.01°` (`3500×7000`) categorical precip type | Integer flags (`-3` no-cov, `0` none, `1` warm strat, `3` snow, `6` conv, `10` cool strat, `91`); nearest-neighbor only. | Keyless AWS S3; U.S. public domain. [NOAA MRMS AWS](https://registry.opendata.aws/noaa-mrms-pds/) |
| **Czechia CHMI CZRAD `vol_zdr` / `vol_rhohv`** | Single-site `brd`/`ska` `ODIM 2.4` `uint8` `(360, 650)` polar sweeps | Read `dataset1/data1/what` `gain`/`offset`/`nodata=255`/`undetect=0`; preserves valid `ZDR <= 0 dB`. | Keyless HTTPS; **CC BY 4.0**. [CHMI Site Volumes](https://opendata.chmi.cz/meteorology/weather/radar/sites/) · [CHMI `brd` `vol_zdr`](https://opendata.chmi.cz/meteorology/weather/radar/sites/brd/vol_zdr/hdf5/) · [CHMI `brd` `vol_rhohv`](https://opendata.chmi.cz/meteorology/weather/radar/sites/brd/vol_rhohv/hdf5/) |

## Verified decodes (December 8, 2026)

| Source / file | Size & SHA-256 prefix | Decoded counts, stats & masks |
| --- | --- | --- |
| **`MRMS MESH` / `MESH_Max_60min` / `EchoTop_18` / `VIL_Density`** | `33,191` / `38,610` / `434,391` / `131,595 B` (`a0fbc3f5b893`...) | All share `8,274,490` `-3.0` + `-1.0` clear fill: peaks **`4.0 mm`** (`MESH`), **`18.5 mm`** (`MESH_60m`), **`19.0 km`** (`EchoTop_18`), **`2.6 g m⁻³`** (`VIL_Density`). |
| **`MRMS MergedAzShear` (`0-2`/`3-6 km`, `03:18Z`)** | `264,068 B` (`4f0fff3c90ea`) · `169,146 B` (`5ee4ac9f3827`) | **`(7000, 14000)`** grid: `0–2 km` `-25.0..+57.0` (`×10⁻³ s⁻¹`); `3–6 km` `-22.0..+21.0`. |
| **`MRMS MergedRhoHV` & `MergedZdr` (`08:15Z`)** | `188,406 B` (`07a8789f8d16`) · `178,161 B` (`fcfa9f0178c9`) | `22,695,001` `-999.0` & `1,754,421` `-99.0`; `RhoHV` (`50,578` valid): `0.18–1.05` (`p50=0.98`, `974 < 0.80`); `Zdr` (`50,571`): `-5.5..+6.1 dB` (`17,374 < 0`). |
| **`MRMS PrecipFlag_00.00` (`03:18Z`)** | `135,619 B` · `867629542f17` | `-3`: `8,357,311`, `0`: `15,589,844`, `1`: `174,927`, `3`: `227,153`, `6`: `1,323`, `10`: `149,441`, `91`: `1`. |
| **CHMI `brd` `vol_zdr` & `vol_rhohv` (`15:54:11Z`)** | `831,889 B` (`4a656b9e1975`) · `834,194 B` (`6064b6e9ea90`) | `(360, 650)` `uint8`: `vol_zdr` `98,100` valid (`-7.9375..+7.875 dB`, `37,020 <= 0`); `vol_rhohv` `100,102` valid (`0.0–1.0`, `p50=0.8261`, `28,238 >= 0.95`). |

### Hosted replay

Download and `gunzip` `MRMS` `MESH`/`AzShear`/`RhoHV`/`Zdr`/`PrecipFlag` alongside matched `CHMI` `vol_zdr`/`vol_rhohv` HDF5 sweeps, verify distinct sentinel values (`-999.0`/`-99.0` vs. `-3.0`/`-1.0`), and check `gain`/`offset` negative `ZDR` preservation.

See also [Dual-pol and hydrometeor Python recipes](dual-pol-recipes.md).
