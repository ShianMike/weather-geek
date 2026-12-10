# Date-aware global geostationary mission selector

Select the right geostationary (GEO) platform and band for a point and UTC timestamp before fetching radiance or imagery. Geometry values below were verified analytically in Python (December 9, 2026) alongside live OSPO GOES status checks (`HTTP 200`, `66,357 chars`).

## Active platforms and historical handoff dates

Check historical platform swaps before building S3/EUMDAC paths so a 2019–2024 request does not query a post-2025 operational spacecraft:

| Nominal slot | Sub-satellite lon | Active operational spacecraft (Dec 2026) | Prior operational handoffs (check request date!) | Status / archive reference |
| --- | --- | --- | --- | --- |
| **GOES-East** | `75.2°W` | **GOES-19** | `GOES-16` primary East until **Apr 2025** (`noaa-goes16` archive) | [NOAA GOES Status](https://prod-east-ospo.woc.noaa.gov/operations/goes/status.html) |
| **GOES-West** | `137.2°W` (`137.0°W` GOES-18) | **GOES-18** | `GOES-17` primary West until **Jan 2023** (`noaa-goes17` archive) | [NOAA GOES AWS](https://registry.opendata.aws/noaa-goes/) |
| **Meteosat 0°** | `0.0°` | **Meteosat-12 (`MTG-I1` FCI)** + **Meteosat-10/11 (`MSG` SEVIRI)** | `MSG-4` / `Meteosat-11` (`0°` RSS/FDS); check MTG-I1 (`EO:EUM:DAT:0662`/`0665`) vs `MSG:HRSEVIRI` date | [EUMETSAT Data Store](https://data.eumetsat.int/) |
| **Meteosat IODC** | `45.5°E` | **Meteosat-9 / MSG-2** (`45.5°E`) | Earlier `Meteosat-8` (`41.5°E` until Oct 2022) / `Meteosat-7` (`57.5°E` IODC pre-2017) | [EUMETSAT `HRSEVIRI-IODC`](https://user.eumetsat.int/catalogue/EO%3AEUM%3ADAT%3AMSG%3AHRSEVIRI-IODC) |
| **INSAT-3D / 3DR / 3DS** | `74.0°E` / `82.0°E` | **INSAT-3DS** (`74°E`) / **INSAT-3DR** (`74°E`) | `INSAT-3D` (`82°E` prior series) | [ISRO MOSDAC INSAT](https://www.mosdac.gov.in/insat-3d-data-products) |
| **CMA Fengyun-4** | `105.0°E` (`FY-4B`) / `104.7°E` (`FY-4A`) | **FY-4B (`AGRI`/`GIIRS`)** | `FY-4A` shifted / earlier `104.7°E` operational record | [CMA NSMC Fengyun](https://data.nsmc.org.cn/DataPortal/en/data/structure.html) |
| **KMA GK2A** | `128.2°E` | **GK2A (`AMI`)** | `COMS` / `MI` before July 2019 | [KMA NMSC AMI](https://nmsc.kma.go.kr/enhome/html/base/cmm/selectPage.do?page=static.utilization.software) |
| **JMA Himawari** | `140.7°E` | **Himawari-9 (`AHI`)** | **Himawari-8** operational until **Dec 13, 2022** | [JMA Himawari](https://www.data.jma.go.jp/mscweb/data/himawari/) |

## Spherical viewing zenith angle (VZA) selector

Compute nadir angle cosine $\cos\psi = \cos\phi\cos(\lambda - \lambda_0)$ (for equator-orbiting GEO at sub-satellite longitude $\lambda_0$) and viewing zenith angle $\mathrm{VZA} = \mathrm{atan2}\!\left(\sin\psi,\ \cos\psi - R_e/r_s\right)$ using $R_e = 6378.137\text{ km}$ and $r_s = 42164.169\text{ km}$ ($R_e/r_s \approx 0.15127$). The geometric horizon lies near $\cos\psi = R_e/r_s$ ($\psi \approx 81.3^\circ$); operational radiances degrade rapidly past **VZA $> 70^\circ$–$75^\circ$**, where polar-orbiting VIIRS/Metop swaths become the primary quantitative route.

## Verified global point routing benchmark (December 9, 2026)

| Target location (lat, lon) | Primary GEO (VZA) | Backup / alternate GEO (VZA) | Edge / coverage guidance |
| --- | --- | --- | --- |
| **Honolulu, US** (`21.31°, -157.86°`) | **GOES-18 West** (`34.38°`) | **Himawari-9** (`71.81°`) | `GK2A` (`83.71°`) is near/beyond limb horizon; prefer GOES-18 West (`137.2°W`) across the Central Pacific. |
| **Midway Atoll** (`28.21°, -177.38°`) | **GOES-18 West** (`54.95°`) | **Himawari-9** (`56.25°`) | Antimeridian seam: split sector bounding boxes cleanly across `±180°`; both missions match closely. |
| **Manila, PH** (`14.60°, 120.98°`) | **GK2A** (`19.09°`) | **FY-4B** (`25.21°`) · **Himawari-9** (`28.50°`) | Keyless `noaa-himawari` / `noaa-gk2a-pds` serve overlapping coverage for tropical western Pacific storms. |
| **Mumbai, IN** (`19.08°, 72.88°`) | **INSAT-3DS** (`24.70°`) | **Meteosat-IODC** (`38.33°`) · **FY-4B** (`42.72°`) | Use `INSAT-3DS` (MOSDAC) or `EO:EUM:DAT:MSG:HRSEVIRI-IODC` (`45.5°E`) as the Indian Ocean open fallback. |
| **Nairobi, KE** (`-1.29°, 36.82°`) | **Meteosat-IODC** (`10.33°`) | **Meteosat-0°** (`42.73°`) · **INSAT-3DS** (`52.04°`) | `Meteosat-IODC` sits near nadir over East Africa; `Meteosat-0°` (`MTG`/`MSG`) provides fast full-disk cross-check. |
| **London, UK** (`51.51°, -0.13°`) | **Meteosat-0°** (`58.96°`) | **Meteosat-IODC** (`72.50°`) | Outside Himawari-9 visible disk (`outside-disk`); Meteosat-0° is mandatory for quantitative UK/W-EU GEO IR. |
| **Santiago, CL** (`-33.45°, -70.67°`) | **GOES-19 East** (`39.21°`) | **GOES-18 West** (`78.97°`) | Near optimal GOES-East view; `GOES-West` exceeds `75°` VZA in the Andes shadow. |
| **Reykjavik, IS** (`64.15°, -21.94°`) | **Meteosat-0°** (`74.53°`) | `GOES-19 East` (`83.53°`) | Near GEO limb (`> 70°` VZA); escalate to polar **JPSS VIIRS** or **Metop** swaths for crisp coastal brightness temperatures. |

See also: [discovery and VZA routing Python recipes](discovery-routing-recipes.md).
