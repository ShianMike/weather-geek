# SFCOA sources and parameters

Producer, routes, sectors, cadence, and archive options for the NOAA Storm Prediction Center hourly objective mesosanalysis (SFCOA, `www.spc.noaa.gov/exper/mesoanalysis/`). Live-route evidence in this reference was gathered with direct HTTP requests on 2026-12-10 (about 03:05-03:30 UTC, desktop User-Agent `weather-nerd-skill-check/1.0`); record a fresh check time when re-verifying. Parameter definitions, thresholds, and formula implementations are in [Mesoanalysis diagnostics](mesoanalysis-diagnostics.md).

## Method and cadence

From the live SPC pages (root index and `help/begin.html`, both retrieved 2026-12-10):

- The SPC runs a comprehensive surface objective analysis scheme called SFCOA. The system runs at the top of each hour, using the latest 40 km RAP forecast grids as a first guess.
- A 2-pass Barnes surface objective analysis runs around :05 past each hour; the surface data are then merged with the latest RAP forecast/analysis upper-air data into a 3-dimensional analysis, and each gridpoint is post-processed with the NSHARP sounding routine to calculate about 100 diagnostic fields.
- Products are usually updated by :15 after each hour (`Documented` on the help page). Live check: at 03:10:59 UTC on 2026-12-10 the sector-19 freshness files already served the 03 UTC surface OA (`sfctime.txt` = `12/10/26 03 UTC`) with upper air from the 02Z RAP cycle +1 h forecast (`mdltime.txt` = `26121002f001`), and the point endpoints returned `20261210/0300` values. The point-profile composition string is `03Z Surface OA, 02Z F001 RAP`.
- Parcel conventions: `sb` = surface-based parcel, `ml` = mean parcel in the lowest 100 mb, `mu` = most unstable parcel in the lowest 300 mb; CAPE/LI use the virtual temperature correction. Effective-layer definitions are in [Mesoanalysis diagnostics](mesoanalysis-diagnostics.md).

## Sectors

Sector numbering from the live root index (`Endpoint checked` 2026-12-10; the viewer route is `new/viewsector.php?sector=<N>`):

| Sector | Name | Sector | Name |
| --- | --- | --- | --- |
| `11` | Northwest (`NW`) | `17` | East Central (`EC`) |
| `12` | Southwest (`SW`) | `18` | Southeast (`SE`) |
| `13` | Northern Plains (`N Plns`) | `19` | National / CONUS |
| `14` | Central Plains (`C Plns`) | `20` | Midwest (`MW`) |
| `15` | Southern Plains (`S Plns`) | `21` | Great Lakes (`GL`) |
| `16` | Northeast (`NE`) | `22` | Gulf Basin (`GB`) |

## Routes and evidence

All URLs are on `https://www.spc.noaa.gov`. Evidence levels follow the project conventions.

| Route | Use | Status |
| --- | --- | --- |
| `/exper/mesoanalysis/` | Landing page with sector links and the SFCOA method description. | `Endpoint checked` 2026-12-10, HTTP 200 (25,924 B); sector links `?sector=11`-`22` enumerated from the page. |
| `/exper/mesoanalysis/new/viewsector.php?sector=<N>` | Interactive sector viewer (parameter menu, underlays, point tools). | `Endpoint checked` for sector 19, HTTP 200 (64,526 B). The menu carries 162 parameter image keys and 87 help keys. |
| `/exper/mesoanalysis/s<sector>/<parm>/<parm>.gif` | Live analysis image for a parameter (fixed name, overwritten hourly). | `Sample checked`: `s19/mlcp/mlcp.gif` returned HTTP 200, 49,026 B, GIF89a magic, served as `image/gif`. A `_sf` suffix variant is used for upper-air "filled" contour fields under the surface underlay (route documented in the viewer JavaScript). |
| `/exper/mesoanalysis/s<sector>/p/<parm>/<parm>.gif` | Forecast-variant image (`p/` prefix set by the viewer's forecast mode). | `Documented` from the viewer JavaScript; `s19/p/mlcp/mlcp.gif` returned HTTP 404 at check time (2026-12-10), so treat the forecast variant as generated only when SPC enables that mode. |
| `/exper/mesoanalysis/s<sector>/<parm>/<parm>_<YYMMDDHH>.gif` | Archived hourly parameter image (per-sector, same directory as the live image). | `Endpoint checked`: `s19/mlcp/mlcp_26120918.gif` HTTP 200 (49,368 B); `s19/mlcp/mlcp_21052718.gif` HTTP 200 (74,894 B); `s19/mlcp/mlcp_12052718.gif` HTTP 404 (older hours not present); `s15/stpc/stpc_26060518.gif` HTTP 200 (29,226 B). Per-sector coverage back to at least 2021; older hours fall back to the classic archive below. |
| `s<sector>/rgnlrad/rad_20<YYMMDD>_<HH>00.gif`, `bigsfc/sfc_...`, `1kmv/vis_...`, `vadprof/vadprof_...`, `warns/warns_...` | Radar, surface obs, visible satellite, VAD profile, and watch/warning underlay images for an archived hour. | `Documented` from the archive-viewer JavaScript; not individually retrieved this session. |
| `/exper/mesoanalysis/s<sector>/mdltime.txt`, `s<sector>/sfctime.txt` | Freshness: RAP cycle/forecast hour and surface-OA valid hour. | `Endpoint checked`: `26121002f001` and `12/10/26 03 UTC` at 03:10:59 UTC on 2026-12-10. The viewer flags data older than 3 hours. |
| `new/getPointValues.php?lat=<lat>&lon=<lon>` | SFCOA point values for the latest analysis, returned as an HTML table titled `<YYYYMMDD>/<HHMM> SfcOA Point Values`; `-9999` is the missing sentinel. | `Endpoint checked` for 35.2, -97.4: HTTP 200, `20261210/0300` values (SBCAPE 0, 0-6 km shear 53 kt, 0-1 km SRH 79, STP fixed 0.0, STP effective `-9999`, Bunkers right 321/46). |
| `new/getPointProfile.php?lat=&lon=` | Point profile metadata as JSON (`z`, `spd`, `dir`, `effbot`, `efftop`, `bunkers_r`, `bunkers_l`, `mean_sm`, `meta`). | `Endpoint checked`: HTTP 200, JSON with `-9999` missing sentinels and `meta` = `03Z Surface OA, 02Z F001 RAP`. |
| `new/getPointSkewT.php?lat=&lon=` | Point sounding (JSON arrays of pressure, height, temperature, dew point, winds). | `Endpoint checked`: HTTP 200, 768 B JSON for 35.2, -97.4 (e.g. `pres` from 975 to 100 hPa). |
| `new/getSounding.php?lat=&lon=` | Sounding retrieval used by the viewer. | `Documented` from the viewer JavaScript; the call returned HTTP 500 at check time (2026-12-10), likely needing additional parameters. `Replay pending`. |
| `new/getclimoenv.php?lat=&lon=&src=` | Tornado-climatology/environment popup for a point. | `Documented` from the viewer JavaScript; not retrieved this session. |
| `new/archiveviewer.php?sector=<N>&parm=<parm>` | Archive viewer that assembles the hourly `<parm>_<YYMMDDHH>.gif` loop for a sector. | `Endpoint checked`: sector 19 / `mlcp`, HTTP 200. |
| `/exper/mesoanalysis/help/help_<parm>.html` | Per-parameter definition page. | `Endpoint checked` for 15 pages (see below), all HTTP 200. |
| `/exper/mesoanalysis/help/begin.html` | Classic introduction and parameter explanation (Thompson, SPC). | `Endpoint checked`, HTTP 200 (27,989 B). Note: its fixed-layer STP shows an older 4-term form; the per-parameter help pages are current (see [Mesoanalysis diagnostics](mesoanalysis-diagnostics.md)). |
| `/exper/ma_archive/` with `/exper/ma_archive/images_s4/<YYYYMMDD>/<HH>_<parm>.gif` | Classic national-sector archive ("Archive National Sector (s4)"): coverage 03 May 2005 - 17 Oct 2005 (17z-03z), then Oct 18 2005 - present, 24 hr. | `Endpoint checked`: day directories list through the current day; `images_s4/20261209/03_mlcp.gif` HTTP 200 (46,175 B). National sector only, older parameter set. |

## Parameter keys

The sector viewer menu carries 162 image keys; the ones used for severe-environment work (label -> key, from the live sector-19 menu):

| Label | Key | Label | Key |
| --- | --- | --- | --- |
| Sgfnt Tornado (effective layer), STP-eff | `stpc` | SR Helicity - Sfc-1km / -3km / -500m | `srh1`, `srh3`, `srh5` |
| Sgfnt Tornado (fixed layer), STP-fix | `stor` | SR Helicity - Effective (ESRH) | `effh` |
| Supercell Composite | `scp` | Bulk Shear - Effective (EBWD) | `eshr` |
| Sgfnt Hail (SHIP) | `sigh` | Critical Angle | `crit` |
| Violent Tornado Parameter | `vtp`, `vtp3` | CAPE - 100mb Mixed-Layer (MLCAPE/MLCIN) | `mlcp` |
| SHERBE / Modified SHERBE | `sherbe`, `moshe` | CAPE - Surface-Based / Most-Unstable | `sbcp`, `mucp` |
| Mid-Level Lapse Rates (700-500 mb) | `laps` | CAPE - Downdraft (DCAPE) | `dcape` |
| Sfc Dwpt / 700-500mb Lapse Rates | `tdlr` | Bulk Shear - Sfc-1/3/6/8km | `shr1`, `shr3`, `shr6`, `shr8` |
| Prob EF0+/EF2+/EF4+ given RM supercell | `ptstpe`, `pstpe`, `pvstpe` | Large Hail Parameter / Hail Parameters | `lghl`, `hail` |

Help pages `Endpoint checked` (HTTP 200, definitions extracted into [Mesoanalysis diagnostics](mesoanalysis-diagnostics.md)): `stpc`, `stor`, `scp`, `sigh`, `vtp`, `sherbe`, `moshe`, `crit`, `srh5`, `effh`, `eshr`, `mlcp`, `dcape`, `laps`, `mbcp`.

## Iowa Environmental Mesonet archive options

SPC publishes no SFCOA GRIB2; for numeric grid work, recompute fields from the same inputs IEM archives (all `Endpoint checked` 2026-12-10; note the slashed date in the path):

- IEM model archive root: `https://mesonet.agron.iastate.edu/archive/data/YYYY/MM/DD/model/` - day listings observed for `ffg`, `gfs`, `hrrr`, `lamp`, `ndfd`, `rap`, `rtma`, `wpc`.
- RAP: `.../model/rap/HH/rap.tHHz.awp130f000.grib2` (analysis, AWIPS 130 grid) plus `f001`-`f006` forecasts. This is the raw upper-air background SFCOA builds on, at the model's native grid rather than SPC's ~40 km analysis grid.
- HRRR: `.../model/hrrr/HH/hrrr.tHHz.3kmf00.grib2` (3 km CONUS, `f00`/`f01`, plus a `refd` reflectivity file).
- RTMA: `.../model/rtma/HH/rtma.tHHz.awp2p5f000.grib2` (2.5 km surface-only analysis; `Sample checked`: the 2026-12-10 00Z file returned HTTP 200, 24,738,066 B).
- GRIB-to-TIFF browser: `https://mesonet.agron.iastate.edu/GIS/tiff/` lists recent file inventories per service (`?service=rtma` etc.).
- Unsashed `archive/data/YYYYMMDD/` paths 404; use the `YYYY/MM/DD` form. No dedicated IEM mirror of the SPC mesoanalysis was found (web search checked 2026-12-10), so historical SFCOA values come from SPC's own image/point routes or by recompute from these GRIB2 files.

For GRIB2 decode rules and parcel/level metadata traps, see [convective indices and mesoscale diagnostics](../../convective-indices-and-mesoscale-diagnostics/SKILL.md) and [weather model runs](../../weather-model-runs/SKILL.md); for archived observed soundings to cross-check profiles, see [upper-air sounding analysis](../../upper-air-sounding-analysis/SKILL.md). For the difference between SFCOA and official surface pressure/frontal analyses, see [surface analysis and isobars](../../surface-analysis-and-isobars/SKILL.md).

## Differences vs raw HRRR / RAP / RTMA fields

- SFCOA vs raw RAP: SPC blends all available surface observations into the latest RAP first guess with a 2-pass Barnes objective analysis, then merges RAP upper-air and runs NSHARP per gridpoint. A raw RAP `awp130f000` analysis has no observation blending and different resolution; SFCOA point values will disagree with raw RAP point extractions, especially in surface-based moisture and in derived composites.
- SFCOA vs HRRR: HRRR is a 3 km convection-allowing forecast model (IEM keeps `f00`/`f01`); it is not an observation-blended analysis, its fixed-layer diagnostics use its own parcel definitions, and its effective-layer composites are not the SPC-operational ones. Use HRRR for storm-scale structure and SFCOA for the storm-environment analysis.
- SFCOA vs RTMA: RTMA is a 2.5 km surface-only analysis (temperature, dew point, wind, pressure); it carries no upper air and no derived composite parameters. SFCOA's surface fields are blended onto a coarser (~40 km) grid but extend through the depth of the atmosphere via the RAP merge.
- Timing: SFCOA is hourly, valid at the top of the hour, published ~:15 (observed fully served by ~:11 in the live check); HRRR/RAP cycles and RTMA hourly analyses have their own publication delays, so an "hour XX" comparison must align valid times, not issue times.

## Hosted verification status

1. Re-confirmed `https://www.spc.noaa.gov/exper/mesoanalysis/s19/sfctime.txt` (`'12/10/26 04 UTC'`) and `mdltime.txt` (`'26121003f001'`) live on **2026-12-10T04:14 UTC**.
2. Still pending: capture live `getPointValues.php` / `getPointProfile.php` during an active severe-weather event with non-zero effective-layer `STP`/`SCP`/`ESRH`, `getSounding.php` required parameters (`HTTP 500` on bare query), and exact `MOSHE`/`MAXTEVV` sign conventions.
2. Retrieve one `getSounding.php` response with the full working parameter set (HTTP 500 at check time) and one `getclimoenv.php` response.
3. Verify the `p/` forecast-mode image route on a day SPC enables forecast-mode display (404 for `mlcp` at check time).
4. Sample a radar/satellite/warns underlay image for an archived hour to confirm the `rad_20<YYMMDD>_<HH>00.gif` family.
5. Determine the earliest per-sector archive hour (2021-05-27 verified; 2012-05-27 absent for sector 19) sector by sector, and the classic-archive parameter availability before 2011.
6. Recompute one diagnostic (for example MLCAPE or LR75) from IEM RAP `awp130f000` for a recent hour and compare against the SFCOA image/point value for the same valid time, recording the expected disagreement from the observation blending.
