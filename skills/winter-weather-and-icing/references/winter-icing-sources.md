# Winter weather and icing sources

| Producer & dataset | Variables, resolution, & intervals | Format & caveats | Access & reuse terms |
| --- | --- | --- | --- |
| **NOAA WPC WSSI (`outlooks/wpc_wssi`)** | Day 1–3 Overall Impact, Snow Amount, Snow Load, Ice Accumulation, Blowing Snow, Flash Freeze | ArcGIS MapServer REST / GeoJSON (`25` layers under `outlooks/wpc_wssi`, NOT `hazards/wpc_wssi` which returns `code: 404`). | Keyless HTTPS; U.S. public domain. [WPC WSSI MapServer](https://mapservices.weather.noaa.gov/vector/rest/services/outlooks/wpc_wssi/MapServer?f=json) · [WPC WSSI Home](https://www.wpc.ncep.noaa.gov/wwd/wssi/wssi.php) · [WPC PWPF](https://www.wpc.ncep.noaa.gov/pwpf/wwd_accum_probs.php) |
| **NOAA NOHRSC National Snowfall Analysis v2 (`sfav2`)** | CONUS `4 km` snowfall accumulation (`6h`, `24h`, `48h`, `72h`, season-to-date) in `m` | NetCDF4 (`var="Data"`, `_FillValue=-99999.0`), GeoTIFF, & GRIB2 (`grid184`); `1 m = 39.3701 in`. | Keyless HTTPS; U.S. public domain. [NOHRSC Snowfall Home](https://www.nohrsc.noaa.gov/snowfall/) · [NOHRSC v2 `202612` Archive](https://www.nohrsc.noaa.gov/snowfall_v2/data/202612/) |
| **NOAA NBM (`noaa-nbm-grib2-pds`)** | CONUS `2.5 km` (`1597×2345`) `ASNOW`, `FICEAC`, `SNOWLVL` percentiles & deterministic fields | GRIB2 + `.idx`; `cfgrib` surfaces `ASNOW`, `SNOWLVL`, & `FICEAC` under `unknown` (`units='unknown'`). | Keyless AWS S3 / NOMADS; U.S. public domain. [NOAA NBM AWS](https://registry.opendata.aws/noaa-nbm/) · [NOMADS NBM](https://nomads.ncep.noaa.gov/pub/data/nccf/com/blend/prod/) |
| **NOAA GFS `0.25°` (`noaa-gfs-bdp-pds`)** | Global `CSNOW`, `CFRZR`, `CICEP`, `CRAIN` (`Code table 4.222`), `SNOD` (`m`), `WEASD` (`kg m⁻²`) | GRIB2 + `.idx`; `SNOD`/`WEASD` gives aged bulk pack SLR, not fresh storm snowfall ratios. | Keyless AWS S3 / NOMADS; U.S. public domain. [NOAA GFS AWS](https://registry.opendata.aws/noaa-gfs-bdp-pds/) |
| **ECCC HRDPS `2.5 km` Continental** | High-res Canadian/northern U.S. `BLSN`, `CONDAFZPCPN`, `APCP` on `RLatLon0.0225` | GRIB2 (requires `cftime` or `decode_times=False` for `proleptic_gregorian` in `cfgrib`). | Keyless MSC Datamart; ECCC End-use Licence. [ECCC HRDPS Docs](https://eccc-msc.github.io/open-data/msc-data/nwp_hrdps/readme_hrdps_en/) |

## Verified decodes (December 8, 2026)

| Source & sample | Size, Range, & SHA-256 | Decoded checks & caveats |
| --- | --- | --- |
| **WPC `outlooks/wpc_wssi/MapServer`** | `25` layers (`Day 1` query: `2,000` features) | Verified `Overall_Impact_Day_1` (`product="WINTER STORM SEVERITY INDEX"`, `issue_time="12Z 2026/12/08"`, `impact="WINTER WEATHER AREA"`); confirmed `hazards/wpc_wssi/MapServer` returns error `404`. |
| **NOHRSC `sfav2_CONUS_24h_2026120812.nc`** | `325,842 B` · `6535b988716b998b25238c35943671293bf01a07c353cd13799aaa76bc19b850` | `(850, 1500)`, `units="m"`, `_FillValue=-99999.0`, `511,046` valid / `763,954` masked; peak **`0.31997 m` (`12.60 in`)** at `(48.54°N, -121.1°E)`. |
| **NBM `blend.20261208/12Z` `f024` (`ASNOW`, `SNOWLVL`, `FICEAC`)** | `ASNOW 50%` `491,642 B` (`a3ee5349...`) · `90%` `571,144 B` (`a642d7a7...`) · `SNOWLVL 50%` `1,202,845 B` (`0adf622e...`) · `FICEAC 6h` `525,145 B` (`9955254b...`) · `FICEAC 50%` `468,791 B` (`7b857369...`) | `(1597, 2345)` CONUS: `ASNOW 50%` max `0.049` (`23,339` >0) vs `90%` max `0.079` (`156,712` >0); `SNOWLVL 50%` `0.0–4288.0`; `FICEAC 18-24h` max `1.024` (`43,725` >0) vs `50%` `1.006` (`175` >0); all surface as `cfgrib` `unknown`. |
| **GFS `20261208/00Z` `f024` (`CSNOW`/`CFRZR`/`CICEP`/`CRAIN`, `SNOD`/`WEASD`)** | `CSNOW` `41,999 B` (`77c9ba03...`) · `CFRZR` `598 B` (`8014a94f...`) · `CICEP` `381 B` (`f72a611a...`) · `CRAIN` `99,075 B` (`f5fdf22b...`) · `SNOD` `611,591 B` (`8b5bbc2d...`) · `WEASD` `589,907 B` (`5e098f90...`) | `(721, 1440)`: binary `[0.0, 1.0]` counts `109,286` snow, `103` freezing rain, `114` sleet, `122,802` rain; `CSNOW 18-24h ave` (`bitsPerValue=3`) also binary `[0.0, 1.0]`. Bulk `(SNOD*1000)/WEASD` across `314,017` cells (`WEASD >= 5 kg m⁻²`): median **`9.56`** (`p10=3.03`, `p90=9.98`). |

### Hosted replay

Check `.idx` lines before decoding NBM winter `unknown` records, mask `-99999.0` on NOHRSC `sfav2`, and query WSSI under `outlooks/wpc_wssi/MapServer`. For standalone Python WSSI guards, NOHRSC masking, NBM `.idx` relabeling, and GFS p-type/SLR helpers, see [winter and icing recipes](winter-icing-recipes.md).
