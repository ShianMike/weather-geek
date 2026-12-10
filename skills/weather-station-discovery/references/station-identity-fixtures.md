# Station identity, relocations, crosswalks, trace/zero/missing flags, and regional fixtures

All identifiers, dates, coordinates, and values below were verified runs on December 9, 2026.

## 1. Station relocation & replacement (`Denver WSFO -> Denver International Airport`)

Checking NCEI [`isd-history.csv`](https://www.ncei.noaa.gov/pub/data/noaa/isd-history.csv) demonstrates why merging airport series by station name alone introduces discontinuities:

| USAF / WBAN | Station Name | ICAO | Latitude | Longitude | Elevation (`m`) | Begin | End | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `724690 / 23062` (`999999 / 23062` early) | `DENVER WSFO` / `DENVER STAPLETON AIRFIELD` | `KDNR` | `+39.750` | `-104.867` | `1612.0` (`1626.1` early) | `1940-05-15` | `1995-03-01` | Urban/older Stapleton site (`~20.9 km` WSW of DIA, `-35.2 m` lower). |
| `725650 / 03017` | `DENVER INTERNATIONAL AIRPORT` | `KDEN` | `+39.847` | `-104.656` | `1647.2` | `1994-07-18` | `2025-08-27+` | Open prairie replacement (`1994–1995` overlap window separates relocation shift). |

Keep pre-1995 `WBAN 23062` (`KDNR`) separate from `WBAN 03017` (`KDEN`), check overlap months cleanly, and verify elevation + exposure changes before trend or extreme calculations.

## 2. Evidenced WIGOS / ICAO / WMO / GHCN crosswalk

| Network / Registry | Norman, OK (`Max Westheimer`) | Oklahoma City (`Will Rogers World Airport`) | Manila / Ninoy Aquino Intl (`RPLL`) |
| --- | --- | --- | --- |
| **WIGOS ID (`OSCAR/Surface`)** | `0-20000-0-72357` (`id=10420`, `35.18083°N, -97.43778°E, 344.9 m`, **Endpoint checked**) | `0-20000-0-72353` | `0-20000-0-98429` |
| **ICAO / WMO Block-Stn** | `KOUN` / `72357` | `KOKC` / `72353` (`USAF 723530 / WBAN 13967`) | `RPLL` / `98429` |
| **GHCN / IEM ASOS ID** | — (`USC00346386` co-located Norman COOP `35.18°N`) | `USW00013967` (`GHCNd`) | `RPM00098429` / IEM `RPLL` (`14.5069°N, 121.0042°E, 19.24 m`) |

Always check period availability alongside ID matching: for example, Norman COOP `USC00346386` reports daily precipitation in `GHCNd` through `2026-12`, whereas hourly automated ASOS belongs to airport `KOKC` (`USAF 723530 / WBAN 13967`, `35.388°N, -97.600°E, 389.9 m`).

## 3. Distinguishing trace (`T`), measured `0.0`, and missing (`-9999`) precipitation

Decodings of NOAA NCEI fixed-width `.dly` and zipped `.csv.gz` archives (`PRCP` stored in tenths of `mm`, `÷ 10.0`) on December 9, 2026 illustrate critical format behavior:

- **OKC (`USW00013967.csv.gz`)**: `2026-01-01` & `2026-01-02` carried `VALUE='0', MFLAG=NaN` (**measured `0.0 mm`**), whereas `2026-01-14` & `2026-01-30` carried `VALUE='0', MFLAG='T'` (**trace precipitation `< 0.25 mm`**, NOT true zero!).
- **Norman COOP fixed-width (`USC00346386.dly`, `2026-12` `PRCP`)**: `1,070` rows in `.csv.gz` since `2024-01` silently omitted `4` missing days, whereas fixed-width `.dly` explicitly writes **`-9999`** alongside trace and zero:
  - Day 3 (`2026-12-03`): `69` (`6.9 mm`)
  - Day 6 (`2026-12-06`): `307` (**`30.7 mm`**)
  - Day 7 (`2026-12-07`): `0` with `MFLAG='T'` (**Trace**)
  - Day 8 (`2026-12-08`): `0` with `MFLAG=' '` (**Measured `0.0 mm`**)
  - Day 9+ (`2026-12-09+`): **`-9999`** (**Missing / future unpopulated days**).
- **Subic Bay, PH (`RPW00041224.dly`, `2026-12` `PRCP`)**: Day 1 = `6` (`0.6 mm`, `MFLAG='H'` incomplete-day flag), Day 2 = `-9999` (missing), Day 3 = `0` (`0.0 mm`, `MFLAG='H'`). Note GHCNh AWS S3 keys use `s3://noaa-ghcnh-pds/hourly/access/by-year/YYYY/psv/GHCNh_<ID>_YYYY.psv` (bare `/2026/` returns `404`), verified on December 9, 2026: `GHCNh_RPI0000RPLC_2026.psv` (`4,128,256 B`, `2026-08-11T23:00:00` `T=26.0 °C`), `GHCNh_KEI0000HKEL_2026.psv` (`8,204,764 B`, `2026-12-05T18:00:00` `T=17.0 °C`), and `GHCNh_FJI0000NFFN_2026.psv` (`6,137,836 B`, `2026-12-05T19:00:00` `T=27.0 °C`).

## 4. Verified station observations across Africa, Pacific Islands, Central Asia, and the Caribbean

Decoded via NOAA NCEI / IEM Global ASOS (`mesonet.agron.iastate.edu/cgi-bin/request/asos.py`, `HTTP 200`), WMO WIS2 MQTT/BUFR4, and ACTRIS Cloudnet on December 9, 2026:

| Region | Country & Portal Context | Operator / Route & ID | Observation Time (UTC) | Verified Value & Quality Check |
| --- | --- | --- | --- | --- |
| **Africa** | Kenya (`new.tahmo.org/climate-data/` `HTTP 200`) | `HKJK` Nairobi JKIA (IEM ASOS / `KEI0000HKJK`) | `2026-12-08 23:30 UTC` | `1.3275°S, 36.9164°E, 1624.0 m`: **`T = 18.00 °C`**, `p01m = 0.00 mm`, `mslp = 'M'` (missing sentinel preserved across `41` obs). |
| **Africa** | Cabo Verde (`Mindelo`) | ACTRIS Cloudnet (`20261209_mindelo_classification.nc`) | `2026-12-09` (`265,271 B`) | `cloud_base_height_amsl`: `1,624/1,627` valid retrievals (`730.1–13,544.8 m`, first `10,177.42 m`). |
| **Pacific Islands** | Fiji (`met.gov.fj/climate-services/climate-data/` `HTTP 200`; `prod-ppin.sprep.org` `HTTP 403` Cloudflare gate) | `NFFN` Nadi Intl (IEM ASOS / `FJI0000NFFN`) | `2026-12-08 23:00 UTC` | `17.7554°S, 177.4434°E, 13.77 m`: **`T = 30.00 °C`**, `p01m = 0.00 mm`, `mslp = 'M'` (`24` hourly obs). |
| **Central Asia** | Kyrgyzstan & Kazakhstan | `0-417-0-38461` (WIS2 BUFR4 via CMA/KMA caches) & `UAAA` Almaty (IEM ASOS) | `2026-12-09 14:40 UTC` (`0-417-0-38461`) · `2026-12-08 23:30 UTC` (`UAAA`) | Kyrgyz WIS2: `41.69577°N, 70.63989°E` decoded (`eccodes`, `-1e+100` missing sentinels); Almaty `43.2056°N, 77.0439°E, 1575.0 m`: **`T = -5.00 °C`**, `p01m = 0.00 mm` (`52` obs). |
| **Caribbean** | Jamaica | `MKJP` Kingston Norman Manley (`JMI0000MKJP` family) | `2026-12-08 23:00 UTC` | `17.9357°N, 76.7875°W, 3.00 m`: **`T = 29.00 °C`**, `p01m = 0.00 mm`, `mslp = 'M'` (`24` obs). |
