# Atmospheric composition and ozone sources

| Producer & product | Quantity & units | Format & missing/flag codes | Access & reuse terms |
| --- | --- | --- | --- |
| **NOAA GML Mauna Loa CO₂** | Dry-air mole fraction (`ppm`), `average` & `deseasonalized` | CSV (`#` metadata header); `-99.99` missing, `-1` missing `ndays`, `-0.99` missing `sdev`/`unc`. | Keyless HTTPS; U.S. public domain (cite NOAA GML). [co2_mm_mlo.csv](https://gml.noaa.gov/webdata/ccgg/trends/co2/co2_mm_mlo.csv) |
| **NOAA GML Global CH₄ & N₂O** | Global marine-surface mole fraction (`ppb`), `average` & `trend` | CSV (`#` metadata header); **`-9.99`** sentinel on unfinalized recent `average_unc`/`trend_unc`. | Keyless HTTPS; U.S. public domain. [ch4_mm_gl.csv](https://gml.noaa.gov/webdata/ccgg/trends/ch4/ch4_mm_gl.csv) · [n2o_mm_gl.csv](https://gml.noaa.gov/webdata/ccgg/trends/n2o/n2o_mm_gl.csv) |
| **NASA Ozone Watch (`annual_data.txt`)** & **NOAA GML Ozone** | Antarctic O₃ hole area (`10⁶ km²`, Sep 7–Oct 13) & min O₃ (`DU`, Sep 21–Oct 16); ozonesondes | Fixed-width text (`#` comments, `1979–present`, TOMS/OMI/OMPS + MERRA-2/GEOS FP gap fill). | Keyless HTTPS; U.S. public domain. [NASA Ozone Watch](https://ozonewatch.gsfc.nasa.gov/) · [annual_data.txt](https://ozonewatch.gsfc.nasa.gov/meteorology/annual_data.txt) · [NOAA GML Ozone](https://gml.noaa.gov/ozwv/) |
| **WMO WDCGG** & **WOUDC** | Global greenhouse gas flasks (`CO₂`/`CH₄`/`N₂O`) & ozonesondes/UV | Portal CSV / WOUDC ExtCSV & OGC GeoMet services. | Free/open scientific access with WMO/contributor attribution. [WMO WDCGG](https://gaw.kishou.go.jp/) · [WOUDC](https://woudc.org/) |
| **Copernicus CAMS ADS** | Global `EAC4` chemical reanalysis & `CAMS` forecasts (`O₃`, `CO`, `NO₂`, `SO₂`, `AOD`) | NetCDF4 / GRIB2 via `cdsapi` (ADS endpoint). | Free ADS registration & key; Copernicus / CC BY licence. [Copernicus CAMS ADS](https://ads.atmosphere.copernicus.eu/) |

## Verified checks (December 8, 2026)

| File checked | Size & SHA-256 | Decoded rows & latest reading |
| --- | --- | --- |
| **`co2_mm_mlo.csv`** | `38,821 B` · `163cadae3baa6dec7d3ae066108b50d1018a78447b1b6fc2b6e3936465549d16` | `40` `#` comment lines, `824` monthly rows. Latest (`2026-10`, `26` days): `average = 426.69 ppm`, `deseasonalized = 429.98 ppm` (`unc = 0.13`). |
| **`ch4_mm_gl.csv`** | `24,069 B` · `99218fb2f7076a93bef01dc7ef3c95aac14d774ca14bbd3b7b1fc5cc07a61dac` | `45` `#` comment lines, `518` monthly rows. Latest (`2026-08`): `average = 1936.37 ppb`, `trend = 1943.59 ppb`, `average_unc = "-9.99"` (provisional). |
| **`n2o_mm_gl.csv`** | `14,579 B` · `4031ae431994b22e2601ca6fb952668eec81a214f9ba8f22aa53b657d297875c` | `45` `#` comment lines, `308` monthly rows. Latest (`2026-08`): `average = 340.02 ppb`, `trend = 340.17 ppb`, `average_unc = "-9.99"` (provisional). |
| **`ozonewatch/annual_data.txt`** | `1,890 B` · `bdbd12e5a9c6add8321947dca7be710162fdf99b8a5c43540c8b83d6bf929679` | `46` annual rows (`1979` to `2025`): `1979` (`0.1 × 10⁶ km²`, `225.0 DU`) to **`2025`** (`18.7 × 10⁶ km²`, `138.3 DU`). |
| **`OMI-Aura_L3-OMTO3dtoz_2026m1130_v004`** ([Y2026 Dir](https://ozonewatch.gsfc.nasa.gov/data/omi/Y2026/)) | `202,743 B` · `9793d5d7452e1e48111a6f594961dfeb2183f692e1f8abfe655d2e2cd39d7a7d` | `336` daily 2026 ASCII grids (`180 × 360` at `1.00° × 1.00°` = **`64,800` cells** in v004): `26,347` polar-night/missing `000` cells, `38,453` valid cells (**`207–555 DU`**), **`1,042`** cells `< 220 DU`. |

### Hosted replay

Strip `#` comment lines before `csv.DictReader` on NOAA GML CSVs, check `average_unc == "-9.99"` for preliminary monthly estimates, verify `1979–2025` rows in `annual_data.txt`, and read the `180 × 360` grid header on v004 OMI `Y2026/` daily `3`-digit `DU` files (`000` missing). See also [composition and ozone Python recipes](composition-recipes.md) for NOAA GML `-999.99` parsers, OMI `180×360` spherical `<220 DU` area calculations, and ozonesonde pressure-weighted `DU` integration.
