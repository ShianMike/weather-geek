# HAFS-A/B storm grids and tracker retrieval

NOAA's operational hurricane models `HAFS-A` (`hfsa`) and `HAFS-B` (`hfsb`) publish storm-following GRIB2 grids, per-lead tracker output, and coupled-ocean fields on the keyless NODD bucket `s3://noaa-nws-hafs-pds` (open data; NOAA requests attribution). Use them when a request needs model hurricane guidance kept distinct from NHC official forecasts or best tracks, a high-resolution storm-centered grid, or a model-versus-best-track comparison. [NOAA HAFS AWS registry](https://registry.opendata.aws/noaa-nws-hafs/) · [HAFS bucket browser](https://noaa-nws-hafs-pds.s3.amazonaws.com/index.html) · [EMC HAFS pages](https://emc.ncep.noaa.gov/hurricane/HFSA/index.php)

## Bucket layout (Endpoint checked Dec 10, 2026)

Keyless `list-type=2` listings on Dec 10, 2026 returned the root prefixes `hfsa/`, `hfsb/`, `hfsa_retro/`, `hfsb_retro/` (plus `inphfsa/`, `inphfsb/`, `fix/`, `herc/`, `test/`). Cycles live at `hfsa/<YYYYMMDD>/<HH>/` with `HH` in `00/06/12/18`, and each cycle directory is flat: every file carries the storm as its name prefix.

| File stem under `hfsa/<YYYYMMDD>/<HH>/` | Content |
| --- | --- |
| `<storm>.<YYYYMMDDHH>.hfsa.parent.atm.f<FFF>.grb2` (+ `.grb2.idx`) | Storm-following regional parent grid, about `0.06°` (`6 km`); the environment around the cyclone |
| `<storm>.<YYYYMMDDHH>.hfsa.storm.atm.f<FFF>.grb2` (+ `.grb2.idx`) | Storm-centered moving inner nest, about `0.02°` (`2 km`); re-centres on the tracked cyclone every cycle |
| `<storm>.<YYYYMMDDHH>.hfsa.stats.tpc` | Per-lead tracker output for that storm |
| `<storm>.<YYYYMMDDHH>.hfsa.grib.stats.short` | GRIB2 inventory statistics |
| `<storm>.<YYYYMMDDHH>.hfsa.mom6.f<FFF>.nc` | MOM6 ocean coupling (`hfsb` publishes `hycom.2d.f<FFF>.nc` instead) |

- `<storm>` is the ATCF storm number plus a lowercase basin letter: `09l` -> `AL092024`, `10l` -> `AL102024`, `04c` -> `CP042026` (`l` Atlantic, `e` eastern Pacific, `c` central Pacific). One cycle can carry several storms at once: the Dec 10 listing of `hfsa/20240926/12/` held both `09l.*` (Helene) and `10l.*` (Isaac) files, and `hfsa/20261110/12/` held `04c.*` (a central Pacific storm).
- Forecast leads run `f000`-`f126` at 3-hour steps (43 leads; HAFS guidance extends to seven days).
- Cycle-era naming differs, so always list the cycle directory instead of assuming a file exists. The checked 2024 cycles publish only `storm.atm` files (`hfsa/20240926/12/09l.2024092612.hfsa.storm.atm.f000.grb2`, `260,906,366 B`, with `09l.2024092612.hfsa.storm.atm.f000.grb2.idx`, `33,077 B`). The checked 2026 cycles publish the parent/storm pair: `hfsa/20261110/12/04c.2026111012.hfsa.parent.atm.f000.grb2` (`761,800,425 B`, idx `33,348 B`) and `04c.2026111012.hfsa.storm.atm.f000.grb2` (`222,775,176 B`, idx `33,085 B`), with the same split on `hfsb/20261110/12/` (parent `f000` `746,841,156 B`). Confirm each grid's exact spacing from the decoded GRIB2 message rather than the file name.
- `hfsa_retro/` and `hfsb_retro/` hold retrospective cycles (Hurricane Fiona `07l` and Nicole `17l`, 2022, under dates `20220920`-`20220930` and `20221109`-`20221110` per the registry). Retro cycles add research inputs alongside the same grids: `07l.2022092000.hfsa.afos`, `.conf`, `.domain.center` (the moving domain centre), `.dropsonde.tar`, `.hdob.tm00.bufr_d`, and `.holdvars.txt`. The dropsonde and HDOB tail-Doppler files are reconnaissance observations used by the HAFS data assimilation; decode them with [tropical cyclone aircraft recon](../../tropical-cyclone-aircraft-recon/SKILL.md).

## Retrieval and decode recipe

1. Resolve the storm ID (basin, number, year) and cycle (`YYYYMMDDHH`), then convert the storm ID to the file prefix `<number><lowercase basin letter>`.
2. List the cycle with a keyless request such as `https://noaa-nws-hafs-pds.s3.amazonaws.com/?list-type=2&delimiter=/&prefix=hfsa/<YYYYMMDD>/<HH>/` and pick the storm's files. Cycles without an active storm in an NHC basin publish no storm files (e.g. `hfsa/20261201/12/` listed zero keys on Dec 10).
3. Choose the grid by use: the `storm.atm` nest for storm structure and intensity fields, the `parent.atm` grid for the surrounding environment. Each grid-lead object is large (`0.2`-`0.8 GB`), so subset before downloading.
4. Read the `.grb2.idx` sidecar first and use HTTP Range selection: the sidecars are wgrib2-style inventories (`<seq>:<startbyte>:d=<YYYYMMDDHH>:<var>:<level>:<fcst>:` — verified **`750` lines** on `2026111012` `04c` `f000` and **`749` lines** on `2024092612` `09l` `f024`, starting at `1:0:d=...:PRMSL:mean sea level:...`). Fetch with `Range: bytes=<start>-<end>` and inspect against the inventory line.
5. Decode the fetched GRIB2 with `eccodes`/`cfgrib`, **masking bitmap fill explicitly (`bitmapPresent=1`)**: set `eccodes.codes_set(mid, "missingValue", float("nan"))` BEFORE calling `codes_get_array(mid, "values")` (otherwise `eccodes` defaults missing/outside-domain mask pixels on the moving storm nest to **`9999.0`**, corrupting `min`/`max` statistics!). Verify `Ni`/`Nj`, `di`/`dj`, and grid bounds from the decoded message (`storm.atm` `(801, 1001)` at `0.02° × 0.02°`; `parent.atm` `(1361, 1681)` at `0.06° × 0.06°`).
6. Pair the grids with the per-lead tracker file `<storm>.<YYYYMMDDHH>.hfsa.stats.tpc` (`62` lines on `09l.2024092612.hfsa.stats.tpc`, tabular header `HOUR | LATITUDE | LONGITUDE | MIN PRESS (hPa) | MAX SFC WIND(KTS)`) alongside operational NHC ATCF a-decks under techniques `HFSA` and `HFSB`.

## ATCFunix alignment and best-track comparison

- ATCF a-decks (forecast aids, ATCFunix format): `https://ftp.nhc.noaa.gov/atcf/aid_public/a<basin><number><year>.dat.gz`, e.g. `aal092026.dat.gz`. Best-track b-decks: `https://ftp.nhc.noaa.gov/atcf/btk/b<basin><number><year>.dat`, e.g. `bal092024.dat`, with central Pacific best tracks under `atcf/btk/cphc/`. Technique mnemonics are listed in `https://ftp.nhc.noaa.gov/atcf/docs/nhc_techlist.dat` (operational `HFSA` and `HFSB` alongside `AVNO`, `HWRF`, `CTCX`); the ATCF database format document and the tcvitals README sit in the same `atcf/docs/` directory.
- ATCFunix rows are comma-delimited: basin, storm number, valid `YYYYMMDDHH`, technique, position in `0.1°` with `N`/`S`/`E`/`W` suffixes, maximum sustained wind in knots (NHC 1-minute convention), MSLP in hPa, then 34/50/64-kt wind-radii quadrants. `CARQ` rows carry quality-controlled vortex fixes. Match storm ID, technique, valid time, and forecast lead together.
- Keep HAFS 1-minute winds unconverted when comparing against NHC best tracks; convert explicitly, with method and uncertainty, when comparing against 10-minute agencies.
- Verify an alignment by comparing, for one cycle and lead, the tracker position with the nest grid centre and with the b-deck fix at the same valid time. The nest follows the tracker's storm centre, so a large disagreement means a mismatched storm, cycle, or lead.

## Evidence (`Endpoint checked` + **`Decoded`** `2026-12-10`)

- **`Decoded` (`2026-12-10T04:14–04:16Z`, `Python 3.13.18`, `eccodes 2.50.0`, `s3fs 2026.9.0`):**
  - `hfsa/20261110/12/04c.2026111012.hfsa.storm.atm.f000.grb2` (`.idx` `750` lines): `PRMSL` (`469,869 B`), `UGRD:10m` (`258,567 B`), `VGRD:10m` (`258,777 B`) decoded on **`(801, 1001)` `0.0200° × 0.0200°`** grid (`lat=[3.20, 19.20]`, `lon=[185.81, 205.81]`, `bitmapPresent=1`, `457,510` masked cells): **`min PRMSL = 1002.96 hPa`**, **`max 10 m wind = 18.10 m s⁻¹ (35.2 kt)`**.
  - `hfsa/20261110/12/04c.2026111012.hfsa.parent.atm.f000.grb2` (`.idx` `750` lines): `PRMSL` (`1,466,577 B`) decoded on **`(1361, 1681)` `0.0600° × 0.0600°`** grid (`lat=[-25.80, 55.80]`, `lon=[140.40, 241.20]`).
  - `hfsa/20240926/12/09l.2024092612.hfsa.storm.atm.f024.grb2` (Hurricane Helene, `.idx` `749` lines): `PRMSL` (`511,846 B`), `UGRD`/`VGRD:10m` decoded on **`(801, 1001)` `0.0200° × 0.0200°`** grid (`lat=[26.59, 42.59]`, `lon=[267.03, 287.03]`, `bitmapPresent=1`, `391,559` masked cells): **`min PRMSL = 972.74 hPa`**, **`max 10 m wind = 26.34 m s⁻¹ (51.2 kt)`**.
  - `09l.2024092612.hfsa.stats.tpc` & `04c.2026111012.hfsa.stats.tpc`: `62` lines decoded (`ATTENTION...NATIONAL HURRICANE CENTER`, `HURRICANE HELENE 09L`, `HOUR | LATITUDE | LONGITUDE | MIN PRESS (hPa) | MAX SFC WIND(KTS)`).
- `Endpoint checked` Dec 10, 2026: bucket root prefixes; `hfsa/20261209/`, `hfsa/20261110/12/`, `hfsa/20240926/12/`, `hfsb/20240926/12/`, `hfsa_retro/20220920/00/`, empty `hfsa/20261201/12/`.
- `Documented`: bucket terms, SNS topic (`arn:aws:sns:us-east-1:709902155096:NewHAFSObject`), `HFSA`/`HFSB` ATCF techniques, and NHC ATCF deck routes.

For agency archives, wind-averaging conventions, IBTrACS, and best-track checks, see [agency archives and checks](track-sources.md). For the reconnaissance observations that feed HAFS data assimilation, see [tropical cyclone aircraft recon](../../tropical-cyclone-aircraft-recon/SKILL.md).
