# Heat Stress and Biometeorology Sources

Verified NOAA NBM (`APTMP`/`TMP`), NWS HeatRisk, Heat Index/Wind Chill guidance, and Copernicus UTCI (`ERA5-HEAT`) routes.

## Provider Catalog

| Producer & Product | Coverage & Metrics | Access, Archive & Reuse Terms | Verification (Dec 8, 2026) | Key Pitfalls |
| --- | --- | --- | --- | --- |
| **NOAA NBM (`noaa-nbm-grib2-pds` & NOMADS)** ([NOMADS NBM](https://nomads.ncep.noaa.gov/pub/data/nccf/com/blend/prod/) · [AWS NBM Registry](https://registry.opendata.aws/noaa-nbm/)) | CONUS 2.5 km (`2345×1597`), AK, HI, PR; `APTMP` (Apparent Temp, `K`), `TMP` (`2t`), `RH`, `WIND` | Anonymous HTTPS HTTP `Range` via `.idx` (`noaa-nbm-grib2-pds` & NOMADS); rolling/archive; U.S. Public Domain | **Decoded** (`blend.t12z.core.f001.co`) | Use `noaa-nbm-grib2-pds` (generic `noaa-nbm-pds` prefix listings returned no `.grib2` files); standard `.core` has `APTMP` (Wind Chill/Heat Index composite), not `WBGT` |
| **NOAA WPC HeatRisk** ([WPC HeatRisk](https://www.wpc.ncep.noaa.gov/heatrisk/)) | CONUS 7-day daily categorical `0–4` health-calibrated heat risk guidance | Anonymous HTTPS web portal & NWS endpoints; U.S. Public Domain | **Documented / HTTP 200** | Categorical `0–4` climatology/acclimation risk score, NOT an equivalent temperature (`°F`/`°C`) |
| **NWS Heat Index & Wind Chill Standards** ([Heat Index](https://www.weather.gov/safety/heat-index) · [Wind Chill](https://www.weather.gov/safety/cold-wind-chill-chart)) | Empirical shaded Heat Index (`>= 80 °F`) and Wind Chill (`<= 50 °F`, `> 3 mph` wind) | Public operational reference formulas & charts; U.S. Public Domain | **Documented / HTTP 200** | Heat Index assumes shade + light wind; direct-sun exposure requires `WBGT` / globe temperature or `UTCI` |
| **Copernicus CDS Historical UTCI (`ERA5-HEAT`)** ([CDS UTCI Dataset](https://cds.climate.copernicus.eu/datasets/derived-utci-historical)) | Global `0.25°` (`1940–present`) hourly Universal Thermal Climate Index (`UTCI`, `K`) + mean radiant temp | Free Copernicus CDS account & `cdsapi` key; Copernicus License (`CC BY`) | **Documented / HTTP 200** | Authenticated CDS queue required for NetCDF/GRIB downloads; physiological model assumes walking outdoors |

## Verified Samples (December 8, 2026)

| Product | Exact Checked URL / Byte Range | Size & SHA-256 | Decoded Grid & Checks |
| --- | --- | --- | --- |
| NOAA NBM `APTMP` (`2 m`) | `.../blend.20261208/12/core/blend.t12z.core.f001.co.grib2` (`Range: bytes=0-2273300`, `.idx` line `1`) | `2,273,301 bytes` (`206`) · `dda960e9d426e658468100e4a2435ff2a88a61337517ebd85538e9a9ddbbdb8c` | `aptmp`, `units='K'`, `2345×1597` (`154` idx lines), `239.20–304.40 K` (`-33.95` to `+31.25 °C`) |
| NOAA NBM `TMP` (`2 m`) | `.../blend.20261208/12/core/blend.t12z.core.f001.co.grib2` (`Range: bytes=127826091-129880035`, `.idx` line `133`) | `2,053,945 bytes` (`206`) · `8e7511a82b23a15594bec926e3a14bcf10b956ac41b9c42c566972a79a7d3efe` | `2t`, `units='K'`, `2345×1597`, `250.20–301.10 K` (`-22.95` to `+27.95 °C`) |
| AWS `noaa-nbm-grib2-pds` | `https://noaa-nbm-grib2-pds.s3.amazonaws.com/?list-type=2&prefix=blend.20261208/12/core/&max-keys=5` | XML listing (`200`) | Active `.ak` & `.co` `.grib2` / `.grib2.idx` keys verified |

## Hosted replay

- Replay after `python -m pip install -q eccodes numpy` using either AWS `noaa-nbm-grib2-pds` or NOAA NOMADS byte-range `.idx` offsets.
- **Wave 12 UHI, degree days, & pollen unlocks (Dec 8):** Quantify nocturnal canopy UHI (`ΔT_min = +7.64 °F` NYC vs `MGJ`), **NOAA `RTMA` `2.5 km`** `2dvaranl`/`2dvarerr`, **CPC fuel-weighted HDD** (`UtilityGas=16` vs `Population=14` vs `Electricity=9`), and **NCEI multi-base normals** via [urban heat island and energy weather](../../urban-heat-island-and-energy-weather/SKILL.md). Also verified **DWD Open Data Pollen Hazard Index JSON** (`https://opendata.dwd.de/climate_environment/health/alerts/s31fg.json`, `15,986 B`, `5150c1445fed`, `27` regions, `8` pollen types).
- Pending extensions: authenticated Copernicus CDS `derived-utci-historical` NetCDF check and NBM extended forecast `WBGT` / experimental product checks when available. For standalone Python NWS Heat Index, Wind Chill, Stull wet-bulb, WBGT, UTCI, and NBM `.idx` helpers, see [heat stress recipes](heat-stress-recipes.md).
