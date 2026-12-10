# Regional Mesonets, GHCN-Hourly, and PWS QC Sources

Verified multi-decade ASOS/AWOS APIs, NOAA NCEI GHCN-Hourly cloud archives, research mesonets, and MADIS/PWS screening portals.

## Provider Catalog

| Producer & Product | Coverage & Variables | Access, Archive & Reuse Terms | Verification (Dec 8, 2026; new rows Dec 10, 2026) | Key Pitfalls |
| --- | --- | --- | --- | --- |
| **Iowa Environmental Mesonet (IEM)** ([Download Portal](https://mesonet.agron.iastate.edu/request/download.phtml) · [DSM Sample CSV](https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py?station=DSM&data=tmpf,dwpf,sknt,p01i&year1=2026&month1=12&day1=7&year2=2026&month2=12&day2=8&tz=Etc%2FUTC&format=onlycomma&latlon=yes&elev=yes)) | Global ASOS/AWOS METAR & U.S. 5-min HF-METAR archives (`tmpf`, `dwpf`, `sknt`, `p01i`, raw `metar`) | Keyless HTTPS CSV (`M`=missing, `T`=trace); ISU IEM open public academic archive | **Decoded** (`DSM`: `302` rows) | 5-min rows mix populated `sknt` with `M` placeholders on hourly `tmpf`/`dwpf`/`p01i`; parse via `csv.DictReader` |
| **NOAA NCEI GHCN-Hourly (AWS)** ([GHCNh Portal](https://www.ncei.noaa.gov/products/global-historical-climatology-network-hourly) · [AWS Bucket](https://noaa-ghcnh-pds.s3.amazonaws.com/?list-type=2&delimiter=/&prefix=hourly/access/&max-keys=15) · [2026 Parquet Prefix](https://noaa-ghcnh-pds.s3.amazonaws.com/?list-type=2&prefix=hourly/access/by-year/2026/&max-keys=10)) | Global multi-network hourly station series in `.psv` (`by-station/`) & `.parquet` (`by-year/<YYYY>/parquet/`) | Keyless AWS S3 (`s3://noaa-ghcnh-pds`); U.S. public domain | **Decoded** (`GHCNh_AAI0000TNCA_por.psv` `238` cols & 2026 Parquet listed) | Legacy `ncei.noaa.gov/oa/global-historical-climatology-network/hourly/...` links returned `404`; use `noaa-ghcnh-pds` S3 |
| **NOAA NCEI GHCN-Daily (AWS)** ([GHCNd AWS Root](https://noaa-ghcn-pds.s3.amazonaws.com/?list-type=2&delimiter=/&max-keys=15)) | Global daily climate observations (`csv/`, `csv.gz/`, `parquet/`, `ghcnd-stations.txt`) | Keyless AWS S3 (`s3://noaa-ghcn-pds`); U.S. public domain | **Endpoint checked** (`HTTP 200` S3 listing) | Tenths of `°C` (`TMAX`/`TMIN`) and tenths of `mm` (`PRCP`) in fixed/CSV legacy formats |
| **Oklahoma Mesonet & NY State Mesonet** ([OK Mesonet](https://www.mesonet.org/) · [Past Data Docs](https://www.mesonet.org/index.php/weather/category/past_data_files) · [NY State Mesonet](https://www.nysmesonet.org/)) | 120+ OK and 126+ NY state research-grade stations (`5-min`, soil, solar, profiles) | Portal / documented research request forms; educational/research vs commercial tiers | **Documented / HTTP 200** (`.mts` open HTML listing empty `6 B`) | Open `/data/public/mesonet/mts/` returned `6 B` placeholder without `.mts` index links; request via documented forms |
| **NOAA MADIS & Synoptic Data** ([MADIS Home](https://madis.ncep.noaa.gov/) · [MADIS QC](https://madis.ncep.noaa.gov/madis_qc.shtml) · [Synoptic Data](https://synopticdata.com/)) | Multi-network mesonet/CWOP integration with Stage 1–3 QC flags (`V`/`C`/`S`/`X`/`Z`/`Q`) | MADIS data distribution requires NOAA/NCEP registration; Synoptic API uses API token | **Documented / HTTP 200** | Legacy `madis-data.ncep.noaa.gov/madisPublic1/data/point/mesonet/netcdf/` returned `404` |
| **CWOP & CoCoRaHS** ([CWOP](https://cwop.rest/) · [CoCoRaHS](https://www.cocorahs.org/)) | Citizen automated stations (CWOP) and manual 24-h gauge precip (`CoCoRaHS`) | Open documentation / community gauge data terms | **Documented / HTTP 200** | `www.wxqa.com` returned `URLError`; unaspirated PWS probes bias warm in calm sun |
| **Oklahoma Mesonet** ([Network](https://www.mesonet.org/) · [MDF/MTS format](https://www.mesonet.org/about/data-descriptions/mdf-mts-files) · [Data access](https://www.mesonet.org/about/data-access-and-pricing)) | Oklahoma research-grade network; 5-minute `TAIR`/`RELH`/`WSPD`/`SRAD`/`PRES`/`RAIN`, 15-minute soil, `9 m` temperature, `2 m` wind | Request Data form; **copyrighted**, no redistribution, cost tiers by user category; QA pre-applied and revisable | **Endpoint checked** (`/past-data`, `/about/data-descriptions/mdf-mts-files`, `/about/data-access-and-pricing` all `200`); format **Documented**; `.mts` file **Replay pending** | Open `/data/public/mesonet/mts/` returns a `6`-byte `&nbsp;` placeholder; space-delimited (not fixed-column) with `TIME` in minutes after a UTC base; sentinels `-999`…`-994` |
| **NYS Mesonet** ([Network](https://www.nysmesonet.org/) · [Data policy](https://www.nysmesonet.org/about/data) · [Request](https://www.nysmesonet.org/weather/requestdata)) | New York standard network of **127 sites** plus `Profiler`, `Flux`, `Snow`, `NYC` sub-networks | Free for personal use, licensed otherwise, cost-recovery fees possible; **copyrighted**, no redistribution or resale; cite Brotzge et al. (2020) | **Endpoint checked** (`/about/data` and `/weather/requestdata` `200`; `/data`, `/weather/current` `404`) | File-format options live in per-sub-network readme PDFs, not on the page; published **known siting problems** for 15 shadowed sites must be treated as expected, not faults |
| **West Texas Mesonet** ([Network](https://www.mesonet.ttu.edu/) · [Observations](https://www.mesonet.ttu.edu/observations)) | **Over 189** 10-metre surface stations and **3** vertically pointing platforms across 100+ counties in West Texas, eastern New Mexico, and Colorado | Site states the network scope; request records from Texas Tech; widely redistributed via Synoptic and MesoWest | **Endpoint checked** (`/` `200`, `3,174 B`; `/observations` `200`) | Client-rendered single-page app — HTML scraping yields no observations; `10 m` wind standard differs from ASOS `10 m`/mesonet conventions and needs the height stated |
| **Synoptic Data API** ([API](https://api.synopticdata.com/v2/) · [QC](https://docs.synopticdata.com/services/mesonet-data-qc) · [QC flag types](https://docs.synopticdata.com/services/qc-flag-types)) | Multi-network mesonet/ASOS/CWOP aggregation with Synoptic and MADIS QC attributes on `/latest`, `/nearesttime`, `/timeseries` | API token **generated from** an API key; all served data provisional; official archives from providers | **Endpoint checked** (`/v2/stations/latest` → `401`, `RESPONSE_CODE 2`, "Invalid token…"); QC semantics **Documented** | Defaults `qc=on`, `qc_remove_data=on`, `qc_flags=off`, `qc_checks=sl_range_check` — the default response is pre-filtered with flags hidden; range check is a single entry point |

The combined **Oklahoma Mesonet & NY State Mesonet** row above records the `120+`/`126+` station counts from the December 8, 2026 check. The operator's own data page now states a **127-site** standard network, so use the per-network rows for current scope and treat the earlier count as superseded rather than contradictory.

## Verified Samples (December 8, 2026)

| Sample | Exact Size & SHA-256 | Decoded Checks & Metadata |
| --- | --- | --- |
| **IEM ASOS `DSM` (`2026-12-07` UTC)** | `17,257 B` · `440f0cfe503b860d7d4d9c0f82a346aea91c36a2d70a2bda8454202a738ba1cc` | `302` rows (`lon=-93.6531`, `lat=41.5339`, `elev=294.00 m`); `sknt`: `3.0–17.0 kt` (`40` `'M'`); `tmpf`: `29.0–47.0 °F` (`278` `'M'`); `dwpf`: `24.0–30.0 °F`; `p01i`: `0.00 in` (`0` `'T'`) |
| **GHCNh `AAI0000TNCA_por.psv` (Range `0-65535`)** | `65,536 B` · `f73c152f04a39fa53fb869a97e4fb164c0935ebd27ad9291287ca055c9ec20c4` | `238` columns; `REINA BEATRIX INTL` `1942-10-09 12:00Z`: `temperature=29.6 °C` (`Quality_Code=1`), `dew_point_temperature=23.0 °C` |

## Endpoint Checks (Local Host, December 10, 2026)

Status codes only — no provider data was downloaded into the repository. These are host-local `curl -L` results and are separate samples above.

| Target | Result | Reading |
| --- | --- | --- |
| `www.mesonet.org/` · `/past-data` · `/about/data-descriptions` · `/about/data-descriptions/mdf-mts-files` · `/about/data-access-and-pricing` · `/about/terms-of-use` · `/about/mesonet-sites` · `/about/instruments` | `200` | Documentation and format pages reachable; the MDF/MTS page is the authoritative format contract |
| `www.mesonet.org/data/public/mesonet/mts/` | `200`, `6` bytes, `&nbsp;` | Still a placeholder — no listing, no files; unchanged from the December 8, 2026 finding |
| `www.mesonet.org/more/developers` | `200` | Renders *Data Access and Pricing* behind an "outdated address" banner; not a developer API |
| `www.nysmesonet.org/` · `/about/data` · `/weather/requestdata` | `200` | Data policy, 127-site scope, readme and policy PDFs, and 15 documented siting-problem sites |
| `www.nysmesonet.org/data` · `/weather/current` · `/weather/data` | `404` | Guessed paths fail; use `/about/data` |
| `www.mesonet.ttu.edu/` · `/observations` | `200`, `3,174 B` | Client-rendered; network scope text: 189+ stations, 3 vertically pointing platforms |
| `api.synopticdata.com/v2/stations/latest` | `401 application/json`, `RESPONSE_CODE 2` | Token must be generated from the API key; the key itself is rejected |
| `docs.synopticdata.com/services/mesonet-data-qc` · `/services/qc-flag-types` · `/services/quality-control` | `200` | QC defaults, check identifiers, and suite composition |
| `docs.synopticdata.com/services/quality-control/qc-flag-types` | `404` | The working path is `/services/qc-flag-types` |

Format and QC semantics derived from those pages, the `.mts` sentinel table, and the testable QC code live in [mesonet file formats and networks](mesonet-file-formats-and-networks.md) and [mesonet and PWS QC suite](mesonet-pws-qc-suite.md).

## Hosted replay

- Replay IEM ASOS (`csv.DictReader`) and `noaa-ghcnh-pds` PSV Range reads.
- Always separate `'M'` from `'T'` before statistical aggregation and verify research-grade vs. PWS siting metadata before comparing nearby stations.
