# Level III archive check

NOAA NCEI catalogs Level III products separately from Level II. The public Unidata Level III archive lists product and station prefixes. For the example below the bucket lists `TLX_N0B_2024_05_07_02_11_23`. Confirm the time semantics and product code inside the file. [NOAA Level III archive](https://www.ncei.noaa.gov/access/metadata/landing-page/bin/iso?id=gov.noaa.ncdc%3AC00708) · [Public NEXRAD distribution](https://registry.opendata.aws/noaa-nexrad/)

| Field | Checked result |
| --- | --- |
| Station and product | `TLX` for KTLX, `N0B`, numeric product code `153`, Super Resolution Reflectivity Data Array |
| Volume start and product generation | 2024-05-07 **02:11:23 UTC** and **02:11:41 UTC**, respectively |
| Elevation | Native elevation number `1`, **0.5°** |
| Encoding check | The product threshold fields and MetPy's mapping agree that digital code `66` maps to valid **0 dBZ**. Treat the low special codes according to the product definition. |
| File identity | 290,243 bytes, SHA-256 `3b1e2499a584a47066a45fa4ca5f7507c067b2fbdce5d5e1fd37f9da7f8695ad` |

The checked object is a Level III digital reflectivity product. Retain the source product's gate spacing and quantization when comparing it with a coincident Level II sweep. [Exact archived Level III object](https://unidata-nexrad-level3.s3.amazonaws.com/TLX_N0B_2024_05_07_02_11_23) · [MetPy Level3File](https://unidata.github.io/MetPy/latest/api/generated/metpy.io.Level3File.html) · [ROC Class 1 User format](https://www.roc.noaa.gov/public-documents/icds/2620001AD.pdf)


## Verified velocity, dual-pol classification, accumulation, and TDWR products (Dec 9, 2026)

| Network & Product | Object checked (`unidata-nexrad-level3` / NOAA TGFTP) | Bytes & SHA-256 prefix | Decoded geometry, codes & physical verification |
| --- | --- | --- | --- |
| **NEXRAD Velocity (`N0U`)** | `TLX_N0U_2020_03_31_00_18_10` | `104,041 B` · `064ad889bfe7bccd` | Product code **`99`**, `(360, 1200)`, `35.3330°N, -97.2780°E`, `2020-03-31 00:18:10Z`, mapped physical values **`-36.0` to `+53.0`** (verify kt vs m/s threshold table). |
| **NEXRAD Hydrometeor Class (`HHC`)** | `TLX_HHC_2020_03_30_00_49_38` | `4,665 B` · `1b8b9607ca1948b0` | Product code **`177`**, `(360, 920)`, `2020-03-30 00:49:38Z`, categorical classes **`1.0` to `14.0`** (`raw=[0, 10, 140]` — keep categorical/nearest resampling!). |
| **NEXRAD Digital Acc. Array (`DAA`)** | `TLX_DAA_2020_03_30_00_49_38` | `239 B` · `8aacda7937e36d0b` | Product code **`170`**, `VCP 32`, null/dry `sym_block` metadata + `ProdDesc` (`op_mode=1, sym_off=60`) verifying clean empty-precip accumulation handling. |
| **TDWR Base Reflectivity (`TR0` / `DS.180z0`)** | `https://tgftp.nws.noaa.gov/SL.us008001/DF.of/DC.radar/DS.180z0/SI.tdal/sn.last` | `50,324 B` · `1ffb322d11ce341e` | Product code **`180`**, Dallas Love Field TDWR (`32.9260°N, -96.9680°E`), `2026-12-09 14:34:20Z`, `(360, 592)`, `65,061` valid bins, **`-22.0` to `+60.0 dBZ`** (`46` airport `SI.*` dirs listed). |
| **TDWR Base Velocity (`TV0` / `DS.182v0`)** | `https://tgftp.nws.noaa.gov/SL.us008001/DF.of/DC.radar/DS.182v0/SI.tdal/sn.last` | `44,916 B` · `98d5233e90ac99d6` | Product code **`182`**, `SI.tdal` (`32.9260°N, -96.9680°E`), `2026-12-09 14:34:20Z`, `(360, 592)`, `65,061` valid bins, **`-44.0` to `+44.5`**. Note: TGFTP serves operational rolling scans across `46` airports; unidata AWS `unidata-nexrad-level3` primarily archives WSR-88D prefixes (`TBW_`, `TLX_`, etc.). |

See also [NEXRAD Level III Python recipes](level-iii-recipes.md).