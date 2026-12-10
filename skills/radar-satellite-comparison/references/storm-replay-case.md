# Reproducible multi-sensor storm replay: Oklahoma severe convection (2024-05-07 02:11 UTC)

This case uses archived radar, satellite, station, and forecast data for the May 7, 2024 storm.

## Fixed storm inputs & verified alignment

| Component | Exact checked source / file | Observation / valid window | Verified value, geometry & physical offset |
| --- | --- | --- | --- |
| **NEXRAD Level II radar** | `s3://unidata-nexrad-level2/2024/05/07/KTLX/KTLX20240507_021123_V06` | `2024-05-07 02:11:23 UTC` (`0.48°` sweep) | Sampled at `(35.60°N, -97.10°W)`: range **`33.79 km`**, azimuth **`28.54°`**, 4/3-Earth beam height **`736.3 m MSL`** (~`352 m AGL` above KTLX), reflectivity **`REF = 16.0 dBZ`**. |
| **GOES-16 ABI CONUS IR** | `s3://noaa-goes16/ABI-L2-MCMIPC/2024/128/02/OR_ABI-L2-MCMIPC-M6_G16_s20241280211173_e20241280213546_c20241280214067.nc` (`40,686,852 B`, SHA-256 `ff2339fa9968841f...`) | `02:11:17.3–02:13:54.6 UTC` (matched to radar within `17 s`) | Domain minimum `CMI_C13` **`201.65 K`** (`10.3 µm` overshooting top). At `(35.60°N, -97.10°W)`, viewing zenith angle **`47.52°`** shifts a `12 km` anvil cloud top **`13.11 km` northwest** on the ABI fixed grid relative to ground-true radar echoes. |
| **Surface ASOS gauges** | IEM Global ASOS (`KOKC`, `KTUL`, `KBVO`, `p01m` + `tmpf`) | `2024-05-07 02:00–03:00 UTC` (`81` lines) | **`KBVO` (Bartlesville)** measured `0.25 mm` (`02:35Z`), **`1.27 mm`** (`02:40Z`, `73.0°F`), **`2.54 mm`** (`02:55Z`). **Missing-input boundary**: `KOKC` (`OKC`) 5-minute rows (`02:00–02:15Z`) carry `p01m = 'M'` (`missing`) before reporting `0.00 mm` at `02:52Z`; exclude `'M'` sub-intervals rather than treating them as dry `0.0 mm`. |
| **NWP QPF benchmark** | `https://storage.googleapis.com/high-resolution-rapid-refresh/hrrr.20240507/conus/hrrr.t01z.wrfsfcf01.grib2` (`APCP` `0-1 hour acc fcst`, `234,826 B`) | Init `01:00Z`, valid `01:00–02:00 UTC` | CONUS domain peak `1 h` accumulated precipitation **`116.44 kg m⁻²` (`mm`)**. Keep run initialization (`01Z`) and accumulation bounds (`01–02Z`, leading the `02:11Z` radar scan by 11 min) explicit before comparing against gauge accumulations. |

## Reproduce the radar and satellite panels

Use the same north-up azimuthal equidistant map for both panels, centered at 35.60° N, 97.10° W. Plot the lowest KTLX reflectivity sweep from 02:11:23.446 to 02:11:39.551 UTC using each ray's azimuth, elevation, gate origin, and spacing. For GOES-16, use the file's fixed-grid projection to sample the 10.3 µm brightness temperature (`CMI_C13`) and keep pixels with `DQF_C13 = 0`. The plotted area extends 88 km west, 122 km east, 73 km south, and 78 km north of the center. [KTLX archive file](https://unidata-nexrad-level2.s3.amazonaws.com/2024/05/07/KTLX/KTLX20240507_021123_V06) · [GOES-16 archive file](https://noaa-goes16.s3.amazonaws.com/ABI-L2-MCMIPC/2024/128/02/OR_ABI-L2-MCMIPC-M6_G16_s20241280211173_e20241280213546_c20241280214067.nc)

To draw the arrow, assume a 12 km cloud top over the map center. Trace the line from the satellite through that point to its first intersection with the GOES projection ellipsoid. Using the projection's satellite position and ellipsoid gives an apparent shift of 13.12 km toward 325.1° clockwise from north. [Parallax calculation](parallax-beam-geometry.md#geostationary-satellite-parallax-displacement)

## Interpretation rules demonstrated

1. **Common window first**: match `KTLX` volume scan (`02:11:23Z`) to `GOES-16 MCMIPC` (`02:11:17–02:13:54Z`) rather than nominal cycle hour.
2. **Beam height vs. cloud top**: at `33.8 km`, KTLX samples near `736 m MSL` (lowest storm inflow/rain core), whereas GOES-16 senses cloud tops near `12 km` displaced `13.11 km` toward the northwest limb (`VZA = 47.52°`).
3. **Absent-input impact**: dropping `KOKC`'s missing `M` sub-reports avoids false zero bias in Oklahoma City, and separating HRRR `01–02Z` forecast accumulation prevents mixing an earlier hour's forecast QPF with the `02:11Z` tornadic supercell interval.
