# Marine Buoy and Tide Observation Sources

Verified NOAA NDBC, NOAA CO-OPS, Argo GDAC, and Copernicus Marine routes and decoded sample contracts.

## Provider Catalog

| Producer & Product | Coverage & Variables | Access, Archive & Reuse Terms | Verification (Dec 8, 2026) | Key Pitfalls |
| --- | --- | --- | --- | --- |
| **NOAA NDBC** ([Measurements & Flags](https://www.ndbc.noaa.gov/faq/measdes.shtml) · [Historical Archive](https://www.ndbc.noaa.gov/historical_data.shtml) · [Station Table](https://www.ndbc.noaa.gov/data/stations/station_table.txt)) | Global NOAA moored buoys & U.S. C-MAN stations; wind, gust, `WVHT`, `DPD`, `APD`, `MWD`, `PRES`, `ATMP`, `WTMP`, `DEWP` | Anonymous HTTPS; `realtime2/` (~45 days) & multi-year `.txt.gz` yearly archives; U.S. Public Domain | **Decoded** (`44013`, `46042`, `2024` archive) | Inactive/offline buoys return `404` under `realtime2/` (e.g., `41002.txt` = `404`); **`MM` in `realtime2` vs `99.00`/`999`/`99.0` in historical files** |
| **NOAA CO-OPS API** ([Data API](https://api.tidesandcurrents.noaa.gov/api/prod/)) | U.S. coastal, estuarine & Great Lakes gauges; 6-min & hourly `water_level`, `predictions`, met sensors | Anonymous HTTPS JSON/CSV (`datagetter`); multi-decade verified + live; U.S. Public Domain | **Decoded** (`8518750` `MLLW`, `NAVD`, `predictions`, `2024` verified) | Use **`datum=NAVD`** (not `NAVD88`); separate `q='p'` (preliminary) from `q='v'` (verified) and inspect `f` flag bitfield |
| **Argo GDAC (Ifremer)** ([Ifremer GDAC](https://data-argo.ifremer.fr/) · [Argo Data Guide](https://argo.ucsd.edu/data/data-from-gdacs/)) | Global ice-free ocean (plus biogeochemical floats); NetCDF profiles (`PRES`, `TEMP`, `PSAL`, QC arrays) | Anonymous HTTPS (no registration); real-time & delayed-mode since ~1999; CC BY 4.0 | **Decoded** (`20261208_prof.nc` + legacy `D13857_001.nc`) | Early temperature-only floats omit `PSAL`; same-day multi-profile files are `'R'`/`'A'` (`DATA_MODE='D'` arrives months later after DMQC) |
| **Copernicus Marine In Situ TAC** ([Copernicus Marine](https://marine.copernicus.eu/)) | Global NRT and multi-year NetCDF buoys, moorings, tide gauges, gliders, HF radar | HTTPS / Copernicus Marine Toolbox (free registered account required); EU Copernicus Open License | **Documented** (registration required) | Requires user credentials; check platform ID & QC convention (`DM` / `QC` flags) when mixing with NDBC |

## Verified Samples (December 8, 2026)

| Source | Exact Checked Request / File | Size & SHA-256 | Decoded Values & Sentinels |
| --- | --- | --- | --- |
| NDBC `44013` realtime | `https://www.ndbc.noaa.gov/data/realtime2/44013.txt` | `604,044 bytes` · `6b5e84b48ff0a56efdcf0a2093b4dbddc5f2bf0c8791c58b5b1c0addacce12c4` | `6,426` lines; `2026-12-08 13:20`: `WDIR=260°`, `WSPD=8.0 m/s`, `WVHT=0.9 m`, `DPD=3 s`, `WTMP=10.2 °C`, `PRES=1018.6 hPa`, `VIS/PTDY/TIDE=MM` (`41002.txt` returned HTTP `404`) |
| NDBC `46042` realtime | `https://www.ndbc.noaa.gov/data/realtime2/46042.txt` | `603,104 bytes` · `f199c82ccfb8ee33c6ef7f8d664c287f0401321eed5ca5edaa407c0f21e14f1f` | `6,416` lines; `2026-12-08 13:10`: `WVHT=3.9 m`, `APD=10.1 s`, `WTMP=18.7 °C`, `PRES=1026.1 hPa`, `DPD=MM` |
| NDBC `44013` historical 2024 | `https://www.ndbc.noaa.gov/data/historical/stdmet/44013h2024.txt.gz` | `794,978 bytes` (gz) · `0a1fe23e42e9ae50d40ad6cc0f79c6646f4ebedfde34111e3251b74bb73c998a` | `52,667` lines; `2024-01-01 00:00` shows historic sentinels `WVHT=99.00 DPD=99.00 APD=99.00 MWD=999 VIS=99.0 TIDE=99.00` |
| NOAA CO-OPS `8518750` live + verified | `datagetter?...station=8518750&product=water_level&datum=MLLW` (+ `NAVD`, `predictions`, `20240101`) | `4,558 bytes` (`MLLW` JSON) · `5522e790f522f0924f0d273ece60ffebb620542917dda8d5931b70c6fb95cc2a` | `2026-12-08 13:48 GMT`: `MLLW=1.454 m` (`q=p, f=1,0,0,0`), `NAVD=0.608 m` (`MLLW-NAVD=+0.846 m`), `pred=1.382 m` (`residual=+0.072 m`); `2024-01-01 00:00`: `0.589 m` (`q=v, f=0,0,0,0`) |
| Argo GDAC multi-profile & legacy float | `https://data-argo.ifremer.fr/geo/atlantic_ocean/2026/12/20261208_prof.nc` (& `dac/aoml/13857/profiles/D13857_001.nc`) | `4,882,944 bytes` · `6eaeabb47b91989c35cfd10fd69891594247d20df94b690793c176a87b69fc8f` | `N_PROF=51` (`R=28, A=23`); `sample[0]` (`platform=2904124`, `lat=25.045, lon=-95.428`): `PRES=1.00 dbar`, `TEMP=24.501 °C`, `PSAL=36.751 PSU`, `QC='111111'`. Legacy `D13857_001.nc` (`18,704 bytes`) omitted `PSAL` (`KeyError`) |

## Hosted replay

- Replay with `python -m pip install -q netCDF4` for Argo NetCDF files; NDBC/CO-OPS require only Python standard library (`gzip`, `json`, `urllib.request`).
- **Verified Dec 9, 2026 NDBC Wave Spectra & Copernicus auth check (`numpy 2.4.6`):**
  - **NDBC `46042.spec` & `46042.data_spec` (`149,871` / `1,437,077 B`, SHA-256 `a96bbe510dab2c21...`):** For `2026-12-09 14:40 UTC`, reported `WVHT = 4.2 m` agrees closely with $H_{m0} = 4\sqrt{\sum_i S(f_i)\Delta f_i} = \mathbf{4.067\text{ m}}$ across `46` spectral frequency bins (`-0.133 m` trapezoidal integration vs summary rounding tolerance `±0.2 m`; handle missing spectral rows cleanly before trapezoidal summation).
  - **Copernicus Marine STAC/In Situ (`HTTP 200` web app):** Requires registered Copernicus Marine credentials for authenticated NRT/historic buoy NetCDF downloads.
- For PSMSL Revised Local Reference (RLR) monthly sea-level series (`7000 mm` arbitrary datum offset, `-99999` sentinel), UHSLC Fast Delivery hourly tide CSVs (`-32767` sentinel), NOAA RTOFS tripolar ocean currents, and Coral Reef Watch v3.1 bleaching stress, see [ocean currents and marine heatwaves](../../ocean-currents-and-marine-heatwaves/SKILL.md). For standalone Python NDBC, spectral $H_{m0}$, CO-OPS datum/residual, and Argo QC recipes, see [marine observation recipes](marine-recipes.md).
