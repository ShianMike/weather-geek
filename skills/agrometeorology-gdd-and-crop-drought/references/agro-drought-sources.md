# Agrometeorology, GDD, and crop drought sources

| Producer & product | Variables, resolution & units | Documented formulas, formats & pitfalls | Access & reuse terms |
| --- | --- | --- | --- |
| **NASA POWER Daily API (`community=AG`)** | Global daily `T2M_MAX`, `T2M_MIN` (`°C`), `ALLSKY_SFC_SW_DWN` (`MJ/m²/d`), `WS2M` (`m/s`), `RH2M` (`%`) | `AG` community delivers `MJ m⁻² d⁻¹` and `2 m` wind directly; missing encodes `-999.0`; apply `30/10 °C` GDD cutoffs. | Keyless HTTPS JSON; NASA open data. [NASA POWER API Docs](https://power.larc.nasa.gov/docs/services/api/) · [POWER Ames Sample](https://power.larc.nasa.gov/api/temporal/daily/point?parameters=T2M_MAX,T2M_MIN,ALLSKY_SFC_SW_DWN,WS2M,RH2M&community=AG&longitude=-93.62&latitude=42.03&start=20260701&end=20260731&format=JSON) |
| **NOAA PSL `EDDI` CONUS Archive** | `0.125°` (`224×464`) CONUS Esri ASCII grids (`ED0–ED4` demand z-scores) | 6-line Esri ASCII header (`nodata_value=-9999`); **positive values** indicate elevated evaporative drought demand. | Keyless HTTPS; U.S. public domain. [PSL EDDI 2026 Dir](https://downloads.psl.noaa.gov/Projects/EDDI/CONUS_archive/data/2026/) |
| **USDM Severity Statistics CSV API** | CONUS / State / County weekly `None`, `D0`, `D1`, `D2`, `D3`, `D4` percent areas | **`D0–D4` are cumulative (`None + D0 == 100%`)**; subtract adjacent columns (`D0 - D1`, etc.) for disjoint areas. | Keyless HTTPS CSV; U.S. public domain (NDMC/USDA/NOAA). [USDM CONUS Stats Sample](https://usdmdataservices.unl.edu/api/USStatistics/GetDroughtSeverityStatisticsByAreaPercent?aoi=us&startdate=11/1/2026&enddate=12/8/2026&statisticsType=1) · [USDM Web Service Info](https://droughtmonitor.unl.edu/DmData/DataDownload/WebServiceInfo.aspx) |
| **NOAA CPC Soil & Palmer Archives** | Historical & operational CONUS Palmer Drought / CPC soil-moisture dirs | Legacy FTP-over-HTTPS directory trees (`htdocs/temp2/`, `wd51yf/`); inspect filenames before bulk fetch. | Keyless HTTPS; U.S. public domain. [CPC Palmer Dir](https://ftp.cpc.ncep.noaa.gov/htdocs/temp2/) · [CPC Soil Moisture Dir](https://ftp.cpc.ncep.noaa.gov/wd51yf/) |

## Verified decodes (December 8, 2026)

| Source / file | Size & SHA-256 prefix | Decoded agro & drought metrics |
| --- | --- | --- |
| **NASA POWER `AG` Ames, IA (`Jul` & `Nov 2026`)** | `Jul` `3,426 B` (`174c0b8710e6`, `elev=310.22 m`) | `Jul`: `18` days `>30 °C`; **Modified 86/50 GDD = `452.82 °C-d` (`815.08 °F-d`)** vs. unmodified `861.93 °F-d`; **FAO-56 `ET₀ = 153.34 mm`** (`10 m` bug `158.60`, Hargreaves `164.86`); `Nov`: `13` freeze (`<=0 °C`), `9` hard freeze (`<=-2.22 °C`). |
| **NOAA PSL `EDDI_ETrs_12wk_20261203.asc`** | `1,767,229 B` · `8a53967eb11a` | `(224, 464)` (`79,831` valid land cells): `-2.0985` to `+2.1047` (`p50=+0.135`), `24.43%` `>=0.8`, `7.83%` `>=1.3`, `1.85%` `>=2.0`. |
| **USDM CONUS CSV (`2026-12-01`)** | `970 B` · `0d7754321b77` (`12` rows) | `None=41.85%`, `D0=58.15%` (`sum=100.00%`), `D1=37.83%`, `D2=17.76%`, `D3=8.16%`, `D4=2.88%` -> disjoint `D0`-only `20.32%`. |

### Hosted replay

Compute July modified 86/50 GDD and FAO-56 Penman-Monteith vs. Hargreaves `ET₀` for Ames, IA (`community=AG`), parse the 6-line Esri ASCII `EDDI` header, and verify USDM cumulative vs. disjoint subtraction. For standalone Python GDD/chill-hour calculators, `(224, 464)` `EDDI` ASCII decoding, and `shapely` USDM agro overlap helpers, see [agro and crop drought recipes](agro-drought-recipes.md).
