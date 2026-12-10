# Satellite RGB and derived imagery sources

| Producer & product | Channels, resolution, & outputs | DQF & calibration caveats | Access & reuse terms |
| --- | --- | --- | --- |
| **NOAA GOES-19 `ABI-L2-MCMIPC` (`s3://noaa-goes19`)** | `16` resampled `2 km` CONUS bands (`CMI_C01–C16`: reflectance `1` + brightness temp `K`) | `DQF_C*` arrays are **`uint8`** (`_FillValue=255`) — `np.ma.filled(dqf, -1)` raises `OverflowError`; check solar zenith for True Color/Day Cloud Phase vs. Nighttime Microphysics. | Keyless AWS S3; U.S. public domain. [NOAA GOES AWS](https://registry.opendata.aws/noaa-goes/) |
| **NOAA GOES-19 `ABI-L2-TPWC` & `ABI-L2-DMWC`** | `TPWC` (`10 km` `300×500` `TPW` `mm` clear-sky) & `DMWC` (vector `wind_speed`, `pressure`, `wind_direction`) | `TPWC` exposes **`DQF_Overall`**, **`DQF_Retrieval`**, & **`DQF_SkinTemp`** (no bare `DQF` var!); `DMWC` separates visible `C02` low-level vectors from IR layers. | Keyless AWS S3; U.S. public domain. [NOAA GOES AWS](https://registry.opendata.aws/noaa-goes/) |
| **CIRA RAMMB & EUMETSAT RGB Quick Guides** | Canonical RGB bounds, gamma exponents, and physical feature keys | Documented physical interpretation for Air Mass, Dust, Nighttime Microphysics, Day Cloud Phase, & True Color. | Open training guides. [CIRA RAMMB VISIT Guides](https://rammb.cira.colostate.edu/training/visit/quick_guides/) · [EUMETSAT RGB Recipes](https://user.eumetsat.int/resources/user-guides/rgb-recipes) |

## Verified NetCDF4 checks (December 8, 2026)

| Scan & product | Size & SHA-256 | Verified channels & recipe statistics |
| --- | --- | --- |
| **GOES-19 `MCMIPC` Day (`2026/341/18Z`)** | `55,128,322 B` · `2bff6c23ee8dfa48738ebd9b862bd0b2bc6d817f722d4241c336d77d700caf93` | `(1500, 2500)`, `16` bands (`3,702,837` `DQF=0` IR pixels). `True Color` `G_syn` `p5–p95 = [0.0535, 0.3759]`; Day Cloud Phase means `[0.1208, 0.1651, 0.1935]`; Air Mass `C08 - C10` `[-22.99, -6.76 K]`; `C13 - C07` solar-contaminated **`[-24.92, -1.25 K]`**. |
| **GOES-19 `MCMIPC` Night (`2026/342/06Z`)** | `35,518,423 B` · `d2b50464016d628a314d6986d76680896ef5c20070b39a42e5e287d1c5612928` | `(1500, 2500)` night scan: Air Mass `C08 - C10` `[-23.22, -8.30 K]`, `C12 - C13` `[-30.90, -11.53 K]`; Nighttime Microphysics `C13 - C07` **`[-7.02, +1.62 K]`** (clean without solar `3.9 µm` scatter). |
| **GOES-19 `ABI-L2-TPWC` (`2026/341/18Z`)** | `289,996 B` · `b24f6cef44a53bc195e5194bd3d80288cd79d25055d03b30b73cf1accdcc40a1` | `(300, 500)`, `units='mm'`, `91,574` valid pixels (`0.77–55.60 mm`); `DQF_Overall == 0`: `91,447`; `DQF_Retrieval == 0`: `79,903`. |
| **GOES-19 `ABI-L2-DMWC` (`M6C02`, `2026/341/18Z`)** | `618,740 B` · `2576b56d72f0a68bb7d584aa439980730484915a981fef762219a206f674310f` | `21,624` `DQF=0` vectors, `wind_speed = 3.0–32.35 m/s`, `pressure = 700.4–1000.0 hPa`. |

### Hosted replay

Cast `uint8` `DQF` variables with `.astype(int)` before `np.ma.filled(..., -1)`, inspect `TPWC` multi-DQF names, and test Nighttime Microphysics on `342/06Z` vs. `341/18Z`. For the full channel bounds, gamma math, and standalone decode snippets, see [RGB recipe math](rgb-recipe-math.md).
