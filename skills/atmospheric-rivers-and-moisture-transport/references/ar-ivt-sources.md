# Atmospheric rivers and moisture transport sources

| Producer & archive | Quantities, levels, & scale | Format, integration rule, & quirks | Access & reuse terms |
| --- | --- | --- | --- |
| **NOAA GFS `0.25°` (`s3://noaa-gfs-bdp-pds`)** | `PWAT` (`mm` = `kg m⁻²`) + `SPFH` (`kg/kg`), `UGRD`/`VGRD` (`m s⁻¹`) across `1000, 925, 850, 700, 600, 500, 400, 300 mb` | GRIB2 + `.idx` `HTTP 206`. Always convert `hPa -> Pa` (`× 100`) before `(1/g) ∫ q V dp` trapezoidal integration (`g = 9.80665`). | Keyless AWS S3 / NOMADS; U.S. public domain. [NOAA GFS AWS](https://registry.opendata.aws/noaa-gfs-bdp-pds/) |
| **ECMWF IFS `0.25°` Open Data (`oper`)** | Global Total Column Water Vapor (`tcwv` `kg m⁻²`) & pressure-level `q`/`u`/`v` | GRIB2 + JSON `.index` byte ranges; cross-check `tcwv` vs GFS `PWAT`. | Keyless HTTPS; **CC BY 4.0**. [ECMWF Forecasts](https://data.ecmwf.int/forecasts/) |
| **CW3E, NOAA PSL AR Portal, NESDIS `bTPW` & WPC QPF** | AR1–AR5 scale definitions, blended satellite TPW (`bTPW`), & quantitative precipitation forecasts (`QPF`) | Web portals & operational advisories (`cw3e.ucsd.edu/ARscale/` returned `404` on Dec 8 — link `cw3e.ucsd.edu/`). | Open academic & U.S. public domain. [CW3E Portal](https://cw3e.ucsd.edu/) · [NOAA PSL AR Portal](https://psl.noaa.gov/arportal/) · [NESDIS bTPW](https://www.ospo.noaa.gov/Products/bTPW/) · [WPC QPF](https://www.wpc.ncep.noaa.gov/qpf/qpf2.shtml) |

## Verified integration (December 8, 2026)

| Source & fields | Sample bytes & SHA-256 | Verified IVT, PWAT & contrast metrics |
| --- | --- | --- |
| **GFS `20261208/00Z` `f000` (`1000–300 hPa` `SPFH`/`U`/`V` + `PWAT`)** | `24` level msgs `19,316,393 B`; `PWAT` `1,184,371 B` (`f17fb5aa...`) | `IVT >= 250`: `175,221` cells; `>= 500`: `26,581`; `>= 750`: `7,401`. NE Pacific AR core **`(41.25°N, 215.0°E)`**: **`IVT = 627.3 kg m⁻¹ s⁻¹`** (`925 hPa` `q=0.00878, spd=19.24 m/s`; `850 hPa` `q=0.00755, spd=22.93 m/s`), `GFS PWAT = 30.47 mm` vs `ECMWF tcwv = 22.74 mm`. |
| **Equatorial `PWAT` vs Tropical Cyclone `IVT` Contrast** | `ECMWF tcwv` `352,706 B` (`93805938...`, global `0.24–80.99 mm`) | South Indian Ocean vortex `(-6.25°S, 82.5°E)` hit `IVT = 4,936.0 kg m⁻¹ s⁻¹` (`850 hPa` `72.23 m/s`, `PWAT = 77.68 mm`), whereas equatorial Pacific `(0.0°, 191.75°E)` held `PWAT = 69.41 mm` with lower `IVT = 599.0 kg m⁻¹ s⁻¹`. |

### Hosted replay

HTTP `Range`-fetch the 24 GFS pressure-level slices (`1000–300 hPa`), sort `p_Pa = p_hPa * 100.0` ascending, integrate with `np.trapezoid(..., x=p_Pa, axis=0) / 9.80665`, and verify `627.3 kg m⁻¹ s⁻¹`.
