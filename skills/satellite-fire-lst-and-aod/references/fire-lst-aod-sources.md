# Satellite fire, land surface temperature, and AOD sources

| Producer & product | Variables, resolution & units | Quality masks & documented pitfalls | Access & reuse terms |
| --- | --- | --- | --- |
| **GOES-19 `ABI-L2-FDCC`** (`s3://noaa-goes19`) | CONUS `2 km`: `Mask` codes, `Power` (`MW`), `Temp` (`K`), `Area` (`m²`) | Filter strictly to active fire `Mask` classes (`10–15`, `30–35`); `Area` populates more cells (`30`) than valid fire detections (`13`). | Keyless AWS S3; U.S. public domain. [NOAA GOES AWS](https://registry.opendata.aws/noaa-goes/) |
| **GOES-19 `ABI-L2-LSTC`** (`s3://noaa-goes19`) | CONUS `2 km` (`1500×2500`): clear-sky skin `LST` (`K`), `DQF`, `PQI` | Skin temperature differs from `2 m` air temperature; filter `DQF == 0` (`uint8` `_FillValue=255`). | Keyless AWS S3; U.S. public domain. [NOAA GOES AWS](https://registry.opendata.aws/noaa-goes/) |
| **GOES-19 `ABI-L2-AODC`** (`s3://noaa-goes19`) | CONUS `2 km` (`1500×2500`): `AOD` at `550 nm` (dimensionless `1`), `DQF` | `DQF` is 3-tier (`0` High, `1` Medium, `2` Low, `3` No retrieval); `DQF == 2` reaches `4.999` over bright surfaces; valid floor `-0.05`. | Keyless AWS S3; U.S. public domain. [NOAA GOES AWS](https://registry.opendata.aws/noaa-goes/) |
| **NASA AERONET Version 3 Direct Sun** | Ground sun-photometer `AOD_500nm`, `AOD_440nm`, `440-870_Angstrom_Exponent` | Skip `5` header preamble lines (`if_no_html=1`) before CSV header; missing entries encode `-999.` (`DD:MM:YYYY` dates). | Keyless HTTPS query; NASA open data. [NASA AERONET](https://aeronet.gsfc.nasa.gov/) · [AERONET GSFC Sample](https://aeronet.gsfc.nasa.gov/cgi-bin/print_web_data_v3?site=GSFC&year=2026&month=12&day=1&year2=2026&month2=12&day2=7&AOD15=1&AVG=10&if_no_html=1) |
| **NASA FIRMS (MODIS / VIIRS `375 m`)** | Global polar active fire thermal hotspots (`FRP`, `MW`), NRT & archive | Higher spatial sensitivity than `2 km` ABI `FDCC`, requires free `MAP_KEY` for API CSV/JSON (`HTTP 400 Invalid MAP_KEY.` without key Dec 9). | Free API key (`400` unauth Dec 9); NASA open data. [NASA FIRMS](https://firms.modaps.eosdis.nasa.gov/) |
| **NOAA-20 VIIRS Gridded LST (`GRIDDED_VIIRS_LST_D`)** | Global daily polar gridded day land surface temperature (`LST_Day`, `QC_Day`, `DQF`, `View_Angle_Day`, `View_Time_Day`) | Keyless AWS S3 (`s3://noaa-nesdis-n20-pds/GRIDDED_VIIRS_LST_D/`), ~300 MB daily NetCDF4; separate day/night composites & view-time offsets across swath seams. | **Decoded** (`s20260909`, `300,027,377 B`, SHA-256 `8110791c8cbcf352...`); U.S. public domain. [NOAA JPSS AWS](https://registry.opendata.aws/noaa-jpss/) |

## Verified decodes (December 8, 2026)

| Scan / station | Size & SHA-256 | Decoded counts, quality tiers & bounds |
| --- | --- | --- |
| **GOES-19 `FDCC` (`2026/341/18Z`)** (`OR_ABI-L2-FDCC-M6_G19_s20263411801170...nc`) | `490,866 B` · `44632797634d54fa` | `13` fire pixels (`Mask` `{15: 1, 30: 6, 33: 2, 34: 1, 35: 3}`); `9` finite `Power` (`29.72–105.37 MW`), `6` `Temp` (`400.77–809.88 K`), `6` `Area` (`4,000–126,997 m²`). |
| **GOES-19 `LSTC` (`2026/341/18Z`)** (`OR_ABI-L2-LSTC-M6_G19_s20263411801170...nc`) | `2,890,281 B` · `53ca80dc5559ace5` | `(1500, 2500)`: `626,975` `DQF=0` pixels, `LST = 259.27–319.42 K` (**`-13.88` to `+46.27 °C`**, median `+21.51 °C`). |
| **GOES-19 `AODC` (`2026/341/18Z`)** (`OR_ABI-L2-AODC-M6_G19_s20263411801170...nc`) | `8,188,389 B` · `73954f7201ab498d` | `DQF=0` (`874,897`): `p50=0.0456`, `p95=0.1633`, `max=1.065`; `DQF<=1` (`1,433,057`): `max=2.345`; `DQF=2` (`489,772`): `p95=1.251`, **`max=4.999`**. |
| **AERONET v3 `GSFC` (`Dec 1–7, 2026`)** | `189,618 B` · `66be9bb27325` | `5` preamble lines, `173` rows (`0` missing): `AOD_500nm = 0.0108–0.1005`, `AOD_440nm = 0.0107–0.1170`, `AE(440-870) = 0.0409–1.7406`. |

### Hosted replay

Download `ABI-L2-FDCC`, `ABI-L2-LSTC`, and `ABI-L2-AODC` NetCDF4 files from `noaa-goes19`, inspect `Mask` / `DQF` class distributions before taking statistics, and compare `AODC` `DQF == 0` vs. `DQF == 2` and AERONET v3.

See also: [fire, LST, and AOD Python recipes](fire-lst-aod-recipes.md).
