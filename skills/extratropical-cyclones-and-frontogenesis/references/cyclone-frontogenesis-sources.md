# Extratropical cyclone and frontogenesis sources

Official global NWP byte-range endpoints, marine high-seas bulletins, and verified checks (all checked on December 8, 2026).

## Primary routes

| Source | Access & format | Verified coverage & notes | Link |
| --- | --- | --- | --- |
| NOAA GFS `0.25°` AWS | Keyless GRIB2 + `.idx` `Range` (`s3://noaa-gfs-bdp-pds`) | `(721, 1440)` global `0.25°`, `Pa` `PRMSL`, `K` `TMP:850`, `m s⁻¹` `U/VGRD`, `Pa s⁻¹` `VVEL:700` | [NOAA GFS AWS archive](https://registry.opendata.aws/noaa-gfs-bdp-pds/) |
| ECMWF IFS `0.25°` Open Data | Keyless GRIB2 + `.index` JSON offsets (**CC BY 4.0**) | `(721, 1440)` global `-180..179.75°`, `msl` in `Pa` (`sfc`) | [ECMWF Forecasts Root](https://data.ecmwf.int/forecasts/) |
| NOAA OPC High Seas Directory | Keyless NWS ASCII bulletins (`KWBC` / `PHFO`) | Active `north_atlantic.txt` (`HSFAT1`), `east_pacific_1.txt` (`HSFEP1`), `north_hawaii.txt` (`HSFNP`) | [NOAA OPC Portal](https://www.weather.gov/opc/) · [Atlantic Briefing](https://ocean.weather.gov/shtml/A_brief.php) · [Surface Chart GIF](https://ocean.weather.gov/P_sfc_full_ocean_color.png) |
| Met Office UK Storm Centre | Public storm naming & seasonal index | Reference portal for UK/Ireland/Netherlands named extratropical windstorms | [UK Storm Centre](https://www.metoffice.gov.uk/weather/warnings-and-advice/uk-storm-centre/index) |

## Decoded verification highlights (December 8, 2026)

- **GFS `0.25°` (`gfs.20261208/00/atmos/`):** `f000` (`4,821,028 B`, `b6d7c0dd09e4`) and `f024` (`4,795,306 B`, `359c743323b6`) showed N Atlantic `978.55 -> 993.35 hPa` (`-0.695 Bergeron`), N Pacific `973.84 -> 989.13 hPa` (`-0.645 Bergeron`), intensifying **Kuroshio low** `994.83 hPa (37.25°N, 143.50°E) -> 982.08 hPa (41.00°N, 160.50°E)` (`+0.729 Bergeron`), and **Labrador low** `984.77 -> 978.32 hPa` (`+0.303 Bergeron`).
- **ECMWF IFS `0.25°` (`20261208/00z`):** `f000` `msl` (`518,400 B`, `70a8f78e36ca`) gave N Atl `978.79 hPa (46.25°N, -42.75°E)` and N Pac `972.15 hPa (59.25°N, -152.00°E)`; `f024` (`511,152 B`, `9e382f3d9a75`) gave N Atl `979.59` and N Pac `984.47 hPa`.
- **Frontogenesis metric verification:** Peak `850 hPa` `F_2D` at `(63.75°N, 340.50°E)` measured **`123.11 K (100 km)⁻¹ (3 h)⁻¹`** with true `dx = a cos(φ) Δλ` vs **`23.83`** without `cos(φ)`.
- **OPC Bulletins (`tgftp.nws.noaa.gov`):** `north_atlantic.txt` (`6,216 B`, SHA-256 `aebb35e30ea5...`, `1 STORM`, `3 GALE`, `979–999 MB`), `east_pacific_1.txt` (`6,615 B`, SHA-256 `5b7345dff479...`, `1 STORM`, `3 GALE`, `967–1002 MB`), and `north_hawaii.txt` (`2,100 B`, SHA-256 `8d62b9253022...`, `1 GALE`); legacy URL guesses `fznt01.kwbc.hsf.at2.txt` and `fzpn01.kwbc.hsf.ep2.txt` returned `HTTP 404`, and `north_pacific.txt` held a `48 B` (`bb8972510bea...`) header stub (checked Dec 8, 2026).

See also: [cyclone and frontogenesis Python recipes](cyclone-frontogenesis-recipes.md).
