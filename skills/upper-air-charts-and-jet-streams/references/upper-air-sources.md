# Upper-air constant-pressure sources and verified checks

| Source & product | Levels & variables | Format & coordinate conventions | Access & reuse terms |
| --- | --- | --- | --- |
| **NOAA GFS `0.25°` Pressure Levels** | `1000`–`1 hPa` (`HGT`, `ABSV`, `UGRD`, `VGRD`, `TMP`, `RH`, `VVEL`) | GRIB2 + `.idx` byte-range files; `lat=[90..-90]`, `lon=[0..359.75]`. | Keyless AWS S3 / NOMADS; U.S. public domain. [NOAA GFS AWS](https://registry.opendata.aws/noaa-gfs-bdp-pds/) · [NOAA NOMADS](https://nomads.ncep.noaa.gov/) |
| **ECMWF IFS `0.25°` Open Data (`oper`)** | Pressure levels (`gh` in `gpm`, `u`, `v`, `t`, `vo` relative vorticity, `q`, `r`) | GRIB2 + JSON-lines `.index`; `lon=[-180..179.75]`. Note ERA5 uses geopotential `z` (`m² s⁻²`), unlike Open Data `gh` (`gpm`). | Keyless HTTPS; **CC BY 4.0** (attribute ECMWF). [ECMWF Forecasts](https://data.ecmwf.int/forecasts/) · [ECMWF Open Data](https://www.ecmwf.int/en/forecasts/datasets/open-data) |
| **NOAA SPC Upper-Air & Mesoanalysis** | Observed radiosonde maps (`925–250 mb`) & hourly CONUS mesoanalysis | Rendered graphics & archived sounding analyses. | Keyless HTTPS; U.S. public domain. [SPC Upper-Air Maps](https://www.spc.noaa.gov/obswx/maps/) · [SPC Mesoanalysis](https://www.spc.noaa.gov/exper/mesoanalysis/) |
| **NOAA WPC Medium-Range 500 hPa & IGRA** | 500 hPa Days 3–7 forecasts & global radiosonde archive (`IGRA v2`) | Rendered charts (WPC) & ASCII/ZIP soundings (IGRA). | Keyless HTTPS; U.S. public domain. [WPC 500 hPa MedRange](https://www.wpc.ncep.noaa.gov/medr/medr.shtml) · [NOAA IGRA](https://www.ncei.noaa.gov/products/weather-balloon/integrated-global-radiosonde-archive) |

## Key unit and parameter traps

| Quantity | GFS GRIB2 | ECMWF Open Data | ERA5 (CDS) | Conversion |
| --- | --- | --- | --- | --- |
| `500 hPa` Height | `HGT` (`gh`, `gpm`) | `gh` (`gpm`) | `z` (`m² s⁻²`) | `dam = gpm / 10`; `gpm = z / 9.80665` |
| Vorticity | `ABSV` (`absv`, `s⁻¹`, absolute) | `vo` (`s⁻¹`, relative) | `vo` (`s⁻¹`, relative) | `ABSV = vo + 2 * 7.2921e-5 * sin(lat)` |
| Jet Wind Speed | `UGRD`/`VGRD` (`m s⁻¹`) | `u`/`v` (`m s⁻¹`) | `u`/`v` (`m s⁻¹`) | `kt = hypot(u, v) * 1.94384` |

## Verified decodes (December 8, 2026)

| Source & fields | Sample bytes & SHA-256 | Decoded upper-air values |
| --- | --- | --- |
| **GFS `20261208/00Z` `f000` (`0.25°`)** (`HGT 500/1000`, `ABSV 500`, `U/V 250`, `TMP 850`) | `hgt500` `809,873 B` (`ee00e543...`) · `hgt1000` `947,522 B` (`7e547bd4...`) · `absv500` `882,067 B` (`fb574ddc...`) · `u250` `584,221 B` (`0be462b9...`) · `v250` `595,825 B` (`de47f1e4...`) · `tmp850` `839,784 B` (`f503060b...`) | Global `1000–500 hPa` thickness: **`480.57–589.53 dam`**; peak `250 hPa` jet core: **`183.68 kt`** at `(-61.5°, 109.0°E)`. At `(40.0°N, 260.0°E / 100.0°W)`: `500 hPa` `HGT = 5614.46 gpm` (**`561.45 dam`**), `1000 hPa` `HGT = 171.53 gpm`, thickness **`544.29 dam`**, `500 hPa` `ABSV = 10.236 × 10⁻⁵ s⁻¹`, `850 hPa` `TMP = +5.32 °C`, `250 hPa` jet = `60.06 kt`. |
| **ECMWF IFS `20261208/00Z` `0h` `gh 500 hPa`** | `bytes=24845833-25245374` (`399,542 B`, `22d693de...`) | Global `gh`: **`4794.21–5946.71 gpm`**. At `(40.0°N, -100.0°E)`: **`5621.71 gpm` (`562.17 dam`)**, within `7.25 gpm` (`0.72 dam`) of the GFS `00Z` analysis. |

### Hosted replay

HTTP `Range`-fetch the six GFS `.idx` messages and the ECMWF `gh@500` `.index` message, decode with `cfgrib`, verify global thickness and jet core bounds, and cross-check `(40°N, 100°W)`. See also [upper-air Python diagnostic recipes](upper-air-recipes.md). For multi-level `1000–300 hPa` `IVT` integration (`(1/g) ∫ q V dp` in Pascals) see [atmospheric rivers and moisture transport](../../atmospheric-rivers-and-moisture-transport/SKILL.md), for boundary-layer `HPBL` and `80 m`/`100 m` hub-height winds see [boundary layer and wind energy](../../boundary-layer-and-wind-energy/SKILL.md), for stratospheric `10–100 hPa` polar-vortex zonal flow (`[u](60°N)`), Wave-1/Wave-2 FFT, `cos(lat)` polar-cap temperature, QBO shear, and `PV=2e-06` dynamic tropopause see [stratospheric dynamics and polar vortex](../../stratospheric-dynamics-and-polar-vortex/SKILL.md), for HRRR/GFS convective shear (`VUCSH`/`VVCSH`), `CAPE`, `SRH`, and `MXUPHL` see [convective indices and mesoscale diagnostics](../../convective-indices-and-mesoscale-diagnostics/SKILL.md), and for `850 hPa` spherical thermal advection, `2D` Petterssen kinematic frontogenesis, `700 hPa` `VVEL`, and Bergeron cyclone deepening see [extratropical cyclones and frontogenesis](../../extratropical-cyclones-and-frontogenesis/SKILL.md).
