# Solar Radiation and Agrometeorological Sources

Verified NASA POWER API latency/unit contracts, NOAA SURFRAD, NOAA CPC UV Index, and NREL NSRDB references.

## Provider Catalog

| Producer & Product | Coverage & Variables | Access, Archive & Reuse Terms | Verification (Dec 8, 2026) | Key Pitfalls |
| --- | --- | --- | --- | --- |
| **NASA POWER API** ([API Docs](https://power.larc.nasa.gov/docs/services/api/) · [Sample Point JSON](https://power.larc.nasa.gov/api/temporal/daily/point?parameters=ALLSKY_SFC_SW_DWN,ALLSKY_SFC_UV_INDEX,T2M,PRECTOTCORR,GWETTOP&community=RE&longitude=-105.27&latitude=40.01&start=20261201&end=20261205&format=JSON)) | Global daily/hourly/climatology (`1981–present`): solar irradiance (`kW-hr/m²/day`), UV, `T2M`, `PRECTOTCORR`, `GWETTOP`, RH, wind | Anonymous HTTPS REST JSON/CSV; `RE`/`AG`/`SB` communities; NASA Open Data | **Decoded** (Boulder `Nov 25–Dec 5, 2026`) | MERRA-2 met updates faster than CERES `ALLSKY`/`CLRSKY`/`UV`; mask `-999.0` per variable (`× 3.6` converts `kWh/m²` -> `MJ/m²`) |
| **NOAA SURFRAD** ([SURFRAD Portal](https://gml.noaa.gov/grad/surfrad/) · [AFTP Root](https://gml.noaa.gov/aftp/data/radiation/surfrad/)) | 7+ U.S. surface radiation benchmark sites; 1-min `dw_solar`, direct/diffuse SW, LW, PAR, UVB | Anonymous HTTPS directory (`gml.noaa.gov/aftp/...`); U.S. Public Domain | **Endpoint checked** (`root=200`, `tbl/2026/` probe `RemoteDisconnected`) | Verify exact station subfolder listing cleanly and handle transient `gml.noaa.gov` connection resets |
| **NOAA CPC UV Index** ([CPC UV Index](https://www.cpc.ncep.noaa.gov/products/stratosphere/uv_index/)) | U.S. cities & CONUS stratospheric/cloud-adjusted UV Index forecasts & bulletins | Anonymous HTTPS web/ASCII products; U.S. Public Domain | **Documented / HTTP 200** | Forecasts represent solar-noon weighted erythemally active UV dose |
| **NREL NSRDB** (`nsrdb.nrel.gov`) | Americas/South Asia half-hourly satellite GHI/DNI/DHI (`2 km`–`4 km`) PSM v3/v4 | Free NREL Developer API key / HSDS AWS; open with attribution | **Unresolved (`URLError` on test host)** | `nsrdb.nrel.gov` failed host connection during Dec 8 probe; verify API access from caller environment |

## Verified Samples (December 8, 2026)

| Source | Exact Checked Request | Size & SHA-256 | Decoded Checks & Per-Variable Latency |
| --- | --- | --- | --- |
| NASA POWER Daily Point (`RE`) | `https://power.larc.nasa.gov/api/temporal/daily/point?parameters=ALLSKY_SFC_SW_DWN,CLRSKY_SFC_SW_DWN,ALLSKY_SFC_UV_INDEX,T2M,PRECTOTCORR,GWETTOP&community=RE&longitude=-105.27&latitude=40.01&start=20261125&end=20261205&format=JSON` | `2,110 bytes` · `f531c4f593bb575c8c40009b4bf35873698428251f116fe08b1cad04b9ee5829` | Coords `[-105.27, 40.01, 1801.15 m]`, `fill=-999.0`: `T2M` (`-0.31 °C`), `PRECTOTCORR` (`1.78 mm/day`), `GWETTOP` (`0.34`) valid `11/11` days; `ALLSKY_SFC_SW_DWN` valid `7/11` days (latest `Dec 1 = 1.7412 kW-hr/m²/day`); `CLRSKY_SFC_SW_DWN` & `UV` all `-999.0` |
| NOAA SURFRAD HTTP Root | `https://gml.noaa.gov/aftp/data/radiation/surfrad/` | `11,657 bytes` (`200`) | Directory HTML accessible (`tbl/2026/` probe returned `RemoteDisconnected` on follow-up) |

## Hosted replay

- Replay using Python standard library `json` and `urllib.request` with `fill_value=-999.0` filtering per parameter. For standalone Python POWER lag masking, SURFRAD 48-column closure checks, and FAO-56 Penman-Monteith `ET₀` recipes, see [solar and ET0 recipes](solar-agro-recipes.md).
- **Verified Dec 9, 2026 SURFRAD daily `.dat` replay (`requests 2.34.2`, `numpy 2.4.6`):** Downloaded [`tbl26340.dat`](https://gml.noaa.gov/aftp/data/radiation/surfrad/tbl/2026/tbl26340.dat) (`351,412 B`, SHA-256 `41262afdae434f02...`, Table Mountain CO, `2026-12-06`). Skip the `2`-line header, check `-9999.9` missing sentinels per column and `qc == 0` quality flags: **`1,440`** 1-minute rows (`0` missing sentinels), peaking at **`dw_solar = 348.2 W/m²`** (`qc=0`, direct `212.7 W/m²`, diffuse `246.7 W/m²`) at `2026-12-06 18:18 UTC` (`±0.1 W/m²` tolerance).
- **Pending external check:** NREL NSRDB HSDS / API key query remains unresolved from restricted hosts. For crop **Modified 86/50 GDD**, **FAO-56 Penman-Monteith `ET₀` (`community=AG` `WS2M` at `2 m`) vs. Hargreaves**, freeze counts, and **NOAA PSL `EDDI`** evaporative drought grids, see [agrometeorology, GDD, and crop drought](../../agrometeorology-gdd-and-crop-drought/SKILL.md).
