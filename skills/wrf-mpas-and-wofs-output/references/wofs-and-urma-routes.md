# WoFS Ensemble and URMA Analysis Routes

Evidence log for **NSSL WoFS** and **NOAA URMA/RTMA** access routes. Endpoint checks ran on **`2026-12-10` (`02:07–03:00 UTC`)**, and byte-range GRIB2 decodes on **`2026-12-10T04:14Z`** (`eccodes 2.50.0`) upgraded **NOAA URMA `2.5 km` (`2dvaranl` + `2dvarerr`)** to **`Decoded`** and re-confirmed `s3://noaa-wofs-pds` absent (`False`) on the tested Linux host.

## 1. NSSL WoFS (Warn-on-Forecast System)

### 1.1 System description (Documented; source pages fetched and read `2026-12-10`)

- **Baseline WoFS**: rapidly-updating, storm-scale ensemble analysis and forecast system for individual thunderstorms; **`18` forecast members at `3 km`** horizontal resolution. Source: NSSL realtime documentation `https://wof.nssl.noaa.gov/realtime/docs/info.pdf` (fetched, `222,100` bytes; text extracted — `Sample checked`).
- **WoF Hybrid**: an additional **deterministic** member at **`1.5 km`**, built from a hybrid 3DVAR + Ensemble Kalman Filter analysis (flow-dependent background error covariances from the baseline WoFS ensemble). Labeled **member #19 "WoF Hybrid"** in the viewer, with output in **`10`-minute increments** versus the baseline's **`5`-minute** plots. Same source PDF.
- **Run cadence and latency** (from `https://wof.nssl.noaa.gov/descrip.php`, fetched and read `2026-12-10`): forecasts initialized **at the top of each hour run out to `3 h`**; **half-hour inits run only `90` minutes**. Products step through a "Forecast Minute" `00..90` (or `00..180` for 3-h products) in **5-minute intervals**. Radar data are assimilated continuously: an init a half hour later has assimilated radar **two additional times** (≈ `15`-min assimilation cadence). One hour of observed NSSL **MRMS** radar is backfilled ahead of the initialization in the viewer.
- **Product families** (same source): categories Environment, QPF/Rad/Sat, Severe, Rotation, Verification; ensemble **probabilities `0..1`** of exceeding a threshold (member fraction), **percentiles `0..100` in `10%` increments**, and **probability-matched mean** composite reflectivity overlays (`35`/`50 dBZ` contours).
- **Fields** (`Documented`, from NSSL/SPC WoFS documentation): maxima over the forecast window such as **`UP_HELI_MAX`** (maximum 2–5 km AGL updraft helicity, the rotation-category swath field) and **`REFD_MAX`** (maximum simulated composite reflectivity), plus QPF and member fields. "Paintball" plots are per-member `UP_HELI_MAX` swaths overlaid for visual spread.
- **Documented data streams**: NSSL THREDDS NetCDF families **`wofs_ALL_*`** (all members), **`wofs_ENS_*`** (ensemble statistics/probabilities), and **`wofs_SWT_*`** on `5`-minute and `15`-minute cadences. These names and the `noaa-wofs-pds` AWS bucket are **Documented** from NOAA/NSSL material — the live endpoint checks below did not resolve them.

### 1.2 Endpoint evidence (checked `2026-12-10`, `02:07–02:50 UTC`)

| Request | Response | Evidence level |
| --- | --- | --- |
| `https://wof.nssl.noaa.gov/` | `HTTP 200` — NSSL WoFS product site (links: `/realtime/`, `/about.php`, `/status.html`, `descrip.php`) | Endpoint checked |
| `https://wof.nssl.noaa.gov/realtime/` and `/realtime/docs/info.pdf`, `/descrip.php` | `HTTP 200`; PDF `222,100 B`, text extracted; member/cadence statements quoted above | Sample checked |
| `https://cbwofs.nssl.noaa.gov/` (`/Forecast` viewer, account login offered) | `HTTP 200` — forecast viewer (Member #19 "WoF Hybrid" toggle documented in the PDF) | Endpoint checked |
| `https://wof.nssl.noaa.gov/thredds/catalog.html`, `/thredds/`, `/thredds/catalog/catalog.html`, `/thredds/fileServer/`, `/thredds/dodsC/` | **`HTTP 404`** on every THREDDS path tried; same for `cbwofs.nssl.noaa.gov/thredds/catalog.html` | Endpoint checked (access failure) |
| `https://noaa-wofs-pds.s3.amazonaws.com/?list-type=2` | **`NoSuchBucket`**; name variants `noaa-wofs-archive`, `noaa-wofs`, `noaa-oar-wofs`, `noaa-wof-pds`, `noaa-nssl-wofs` all `NoSuchBucket` | Endpoint checked (access failure) |
| `https://registry.opendata.aws/noaa-wofs/` | `HTTP 404` (no AWS Open Data registry entry); `https://www.nssl.noaa.gov/projects/wof/` | Endpoint checked (access failure; `410` on the projects page) |

**Interpretation and next route.** The verified surfaces are the NSSL viewers and the official documentation. Bulk programmatic access (THREDDS catalog, AWS bucket) did not resolve from this network on the check date. Treat every `wofs_ALL_*` / `wofs_ENS_*` / `wofs_SWT_*` file-level claim as `Documented — Replay pending`, and re-resolve the catalog path (or request the current access route from NSSL) before a hosted decode. Record the exact request and response if a future check succeeds or still fails.

### 1.3 Working with WoFS once files resolve

- Distinguish **member fields** (18 baseline members + WoF Hybrid at a different grid), **window maxima** (`UP_HELI_MAX` is a maximum over the remaining forecast window, not an instantaneous field), and **member-fraction probabilities** (`0..1`). Do not average `UP_HELI_MAX` across grids.
- Do not mix `5`-minute and `15`-minute streams in a time series without checking the stream's cadence; note the viewer's `90`-min versus `180`-min forecast lengths when comparing across cycles.
- All baseline products are experimental and rapidly updated: cite initialization time, valid minute, member set, and viewer/source for every value.

## 2. NOAA URMA (Unrestricted Mesoscale Analysis)

### 2.1 URMA versus RTMA (Documented)

| Product | Grid | Latency | Observation content | Use |
| --- | --- | --- | --- | --- |
| **URMA** (`urma2p5`) | `2.5 km` NDFD-type CONUS grid (polar stereographic, per NWS documentation); sibling domains for Alaska (`akurma`), Hawaii (`hiurma`) | Delayed (~`6 h`), published after extra observations arrive | Assimilates additional late reports (e.g., 5-min ASOS, cooperative gauges, MADIS) | Best-quality gridded analysis; verification baseline |
| **RTMA** (`rtma2p5`) | Same analysis family/grid | ~`1 h` real-time | Fewer (earlier) observations | Nowcasting; fastest surface analysis |

Both analyses also feed downstream products; the distinction to record when quoting values is which analysis (and hour) a grid came from.

### 2.2 Verified routes (checked `2026-12-10`)

**AWS S3 `s3://noaa-urma-pds`** (keyless HTTPS listing, `Endpoint checked`):

| Domain prefix | Coverage listed on check date |
| --- | --- |
| `urma2p5.<YYYYMMDD>/` | CONUS `2.5 km`; earliest observed `urma2p5.20140129/`, latest `urma2p5.20261210/` |
| `akurma.<YYYYMMDD>/` | Alaska; earliest observed `akurma.20160106/` |
| `hiurma.<YYYYMMDD>/` | Hawaii; earliest observed `hiurma.20160822/` |
| `pcpurma.<YYYYMMDD>/` | precipitation/snowfall analysis family; earliest observed `20200719/`, latest `20261208/` |

No Puerto-Rico URMA prefix was found under the `p*` namespace (checked `2026-12-10`); a PR analysis route remains unresolved in this bucket — the documented next route is the NOMADS RTMA stream (`prrtma.*` folders, `Endpoint checked`, see below).

**File families inside `urma2p5.<YYYYMMDD>/`** (keys listed, `Endpoint checked`; contents via `.idx`, `Sample checked`):

| Key pattern | Contents |
| --- | --- |
| `urma2p5.t<HH>z.2dvaranl_ndfd.grb2_wexp` (+ `.idx`) | Hourly analysis fields on the NDFD CONUS grid (`wexp` = wind-expanded domain file) |
| `urma2p5.t<HH>z.2dvarerr_ndfd.grb2_wexp` (+ `.idx`) | Matching **analysis-uncertainty** ("analysis/forecast error") fields |
| `urma2p5.t<HH>z.2dvarges_ndfd.grb2_wexp` (+ `.idx`) | First-guess/background fields |
| `urma2p5.<YYYYMMDDHH>.pcp_01h.mask.grb2` / `.pcp_01h.wexp.grb2` (+ `.idx`) | `1`-hour precipitation analysis (two domain variants) |
| `urma2p5.<YYYYMMDDHH>.pcp_06h.wexp.grb2` (+ `.idx`) | `6`-hour precipitation analysis |

`pcpurma` example (Sample checked): `pcpurma.20260101/snowfall_wexp.2026010100.06h.grb2`, whose index reads `ASNOW:surface:0-6 hour acc fcst` (`d=2025123118`), i.e. the 6-h snowfall accumulation ending `2026010100`.

**`2dvaranl` message inventory** (`urma2p5.t18z.2dvaranl_ndfd.grb2_wexp.idx`, `d=2026120918`, first 14 messages, `Sample checked`; byte offsets are message starts):

`1 HGT:surface @0` · `2 PRES:surface @7,490,118` · `3 TMP:2 m above ground @21,065,993` · `4 DPT:2 m @27,151,750` · `5 UGRD:10 m @33,237,507` · `6 VGRD:10 m @39,323,264` · `7 SPFH:2 m @46,345,262` · `8 WDIR:10 m @51,962,898` · `9 WIND:10 m @57,580,534` · `10 GUST:10 m @63,198,170` · `11 VIS:surface @69,752,047` · `12 CEIL:cloud ceiling @78,178,407` · `13 HTSGW:surface @80,340,701` · `14 TCDC:entire atmosphere` — each message ≈ `6 MB`, so the full file is large: subset by byte range instead of downloading whole files. The `2dvarerr` index mirrors this list with the trailing column `analysis/forecast error` (e.g., `TMP:2 m above ground:anl:analysis/forecast error @13,575,875`).

**NOMADS** (`Endpoint checked`):

- `https://nomads.ncep.noaa.gov/pub/data/nccf/com/urma/prod/` → `HTTP 200`; lists `urma2p5.20261127/` .. `urma2p5.20261210/` (**~`14`-day rolling retention**) and the sibling domains. A `Range` GET of `.../urma2p5.20261209/urma2p5.t18z.2dvaranl_ndfd.grb2_wexp` returned `HTTP 206` — byte-range subsetting works.
- `pub/data/nccf/com/urma2p5/` returns `HTTP 403` (directory and guessed-file probes blocked) — use the `com/urma/prod/` path.
- RTMA: `pub/data/nccf/com/rtma/prod/` → `HTTP 200`, domains `rtma2p5`, `rtma2p5_ru`, `akrtma`, `gurtma`, `hirtma`, `prrtma`, plus `airport_temps/` (date folders such as `akrtma.20261201/`); version folder `com/rtma/v2.10/`; grib filter `https://nomads.ncep.noaa.gov/cgi-bin/filter_rtma2p5.pl` → `HTTP 200` (no `filter_urma2p5.pl`, `404`).

### 2.3 Decoding recipes & verification (**`Decoded` `2026-12-10T04:14Z`**)

- **`Decoded` (`2026-12-10T04:14Z`, `eccodes 2.50.0`, `s3fs 2026.9.0`):** Range-fetched and decoded `s3://noaa-urma-pds/urma2p5.20261209/urma2p5.t18z.2dvaranl_ndfd.grb2_wexp` (`:TMP:2 m above ground:`, `missingValue=-9999.0`) and paired `...2dvarerr_ndfd.grb2_wexp` (`TMP:2m` `analysis/forecast error`). Both decoded cleanly on the full **`(1597, 2345)`** CONUS NDFD grid with **`3,744,965 / 3,744,965` valid points** (`0` masked cells): **`ANL` `256.520.. 304.200 K`** (`[798, 1172] = 278.620 K`) paired with **`ERR` `0.380.. 3.400 K`** (`[798, 1172] = 0.920 K`). Also confirmed `s3.exists("noaa-wofs-pds") == False` (`2026-12-10T04:14Z`) and `https://data.nssl.noaa.gov/thredds/catalog.xml` raised `ConnectionResetError(104, 'Connection reset by peer')` on the tested Linux host (`2026-12-10T05:34Z`, Zenodo returned `MPAS-Model.tar` code archive rather than a live `wrfout`/`wofs` forecast grid).

**HTTP Range subsetting by `.idx` offsets** (worked example with the offsets listed above; run on the hosted runtime and record the returned bytes):

```python
import requests

BASE = "https://noaa-urma-pds.s3.amazonaws.com/urma2p5.20261209"
FIELDS = {"t2m": (21_065_993, 27_151_749),   # TMP:2 m   (msg 3, ends before DPT)
          "d2m": (27_151_750, 33_237_506),    # DPT:2 m   (msg 4)
          "u10": (33_237_507, 39_323_263),    # UGRD:10 m (msg 5)
          "v10": (39_323_264, 46_345_261)}    # VGRD:10 m (msg 6)
for name, (a, b) in FIELDS.items():
    r = requests.get(f"{BASE}/urma2p5.t18z.2dvaranl_ndfd.grb2_wexp",
                     headers={"Range": f"bytes={a}-{b}"}, timeout=60)
    r.raise_for_status()
    assert len(r.content) == b - a + 1, "byte range mismatch"
    open(f"/tmp/urma_{name}.grib2", "wb").write(r.content)
```

Fetch the matching `2dvarerr` message offsets the same way (from `...2dvarerr_ndfd.grb2_wexp.idx`) before quoting uncertainty.

**Full-file decode with cfgrib** (fixed input with deterministic assertions):

```python
import cfgrib
ds = cfgrib.open_dataset("/tmp/urma_full.grb2", backend_kwargs={"indexpath": ""})
# select t2m / d2m / u10 / v10; grid is the NDFD polar-stereographic CONUS 2.5 km grid
# verify: valid time 2026-12-09 18Z, grid shape, no masked CONUS holes beyond the domain mask
```

Notes: keep `indexpath=""` for local files to avoid stale index sidecars; the `wexp` files include the wind-expanded domain (water/expanded points) — restrict to the analysis mask when comparing with land stations; precipitation files are interval analyses (`pcp_01h`, `pcp_06h`), not cumulative series, so never difference them across hours.

### 2.4 Verification checklist

1. Index/offset integrity: message byte span matches `Content-Length`; GRIB2 `discipline`/`parameter` agree with the `idx` line; valid time matches the requested hour.
2. Grid identity: confirm the polar-stereographic NDFD CONUS grid (`2.5 km`) against the GRIB2 grid description before comparing with other analyses (RTMA siblings use matching grids).
3. Pair each quoted analysis value with the `2dvarerr` uncertainty (ratio or absolute), especially near coastlines and complex terrain.
4. Label the analysis hour and domain (`urma2p5` vs `akurma`/`hiurma`/`pcpurma` vs RTMA) in every reported number.
