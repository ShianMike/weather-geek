# HYSPLIT transport and trajectories

Provider routes, the `tdump` trajectory endpoint-file format, 27-member ensemble mechanics, and a pure-Python parser. Evidence refresh: December 10, 2026. Rows marked `Endpoint checked` were listed from the live anonymous archive on that date; everything else is `Documented / Replay pending` (the producer publishes the route, but no hosted run has yet downloaded or decoded a sample for this bundle).

## Provider and route catalog

| Producer & route | Product | Access & terms | Verification (Dec 10, 2026) | Key pitfalls |
| --- | --- | --- | --- | --- |
| NOAA ARL READY HYSPLIT portal ([HYSPLIT.php](https://www.ready.noaa.gov/HYSPLIT.php)) | Interactive web trajectory runs (single, matrix, ensemble) and dispersion runs | Trajectory web runs require **no registration** ([Get/Run HYSPLIT](https://www.arl.noaa.gov/hysplit/getrun-hysplit/)); email-trajectory runs ([HYSPLIT_email.php](https://www.ready.noaa.gov/HYSPLIT_email.php)) use current NCEP meteorology (archived analyses up to ~2 weeks back) | **Documented** (producer pages read via search) | Web runs cap meteorology choices and duration; archived meteorology beyond the web menu requires the S3/FTP archive |
| ARL HYSPLIT desktop (Windows/Mac/Linux GUI) | Full trajectory + dispersion model | Free download; registration form asks for an email address ([HYSPLIT User's Guide PDF](https://www.arl.noaa.gov/documents/reports/hysplit_user_guide.pdf)) | **Documented** | Requires local `CONTROL`/`SETUP` files and ARL-format meteorology |
| ARL HYSPLIT-compatible meteorological archive on AWS (`s3://noaa-oar-arl-hysplit-pds/`, HTTPS root `https://noaa-oar-arl-hysplit-pds.s3.amazonaws.com/`) | HYSPLIT-ready ARL packed files per family: `gdas1`, `gdas0p5`, `gfs0p25`, `nam12`, `hrrr` (+ `hrrr.v1`), plus `edas`, `edas40`, `fnl`, `nams`, `narr`, `ngm`, `reanalysis`, `rrfs`, `wrf27km` | Keyless anonymous S3 XML listing (`?list-type=2&prefix=...`); U.S. public domain; same files also served from ARL's archive server where an email address serves as the FTP password ([S112](https://www.ready.noaa.gov/hysplitusersguide/S112.htm)) | **Endpoint checked**: root delimiter listing returned 15 dataset prefixes (`edas/`, `edas40/`, `fnl/`, `gdas0p5/`, `gdas1/`, `gfs0p25/`, `hrrr.v1/`, `hrrr/`, `nam12/`, `nams/`, `narr/`, `ngm/`, `reanalysis/`, `rrfs/`, `wrf27km/`) plus `index.html` (`37,683 bytes`, modified `2026-12-07`) | One met family covers one period per object (`gdas1/2024/gdas1.apr24.w1` = `598,888,640 bytes`), so subset by HTTP range or download selectively; HRRR objects are hourly and need the day **and hour** in the filename |
| READY gridded-data archive pages ([archives.php](https://www.ready.noaa.gov/archives.php), [READYmetdata.php](https://www.ready.noaa.gov/READYmetdata.php)) | Documentation and browse access for the same ARL met archive; forecast met also served from NCEP NOMADS | Public web pages; S3 CLI examples published on the page | **Documented** | Forecast met (NOMADS) is not the archived analysis met — keep the two explicitly separate |
| HYSPLIT trajectory endpoint file (`tdump`) | ASCII trajectory endpoints + requested diagnostics | Produced by web, email, or desktop runs; plain text | **Format documented** from the [S263 format page](https://www.ready.noaa.gov/hysplitusersguide/S263.htm) (fetched and read on 2026-12-10) | Latitude comes **before** longitude; heights are meters **AGL**; `PRESSURE` is always the first diagnostic |
| ARL meteorological trajectory ensemble ([S253](https://www.ready.noaa.gov/hysplitusersguide/S253.htm), [ensemble tutorial](https://www.ready.noaa.gov/documents/Tutorial/html/traj_ensem.html)) | 27-member grid-offset ensemble from one start | Web ensemble menu or local `SETUP` namelist | **Documented** | Vertical offset defaults to ~250 m (0.01 sigma units), so start ensembles **above 250 m AGL** for an optimal 3×3×3 spread |

### Meteorological archive families (documented coverage)

| Family | Grid | Documented coverage & cadence (ARL AWS registry / archives page) | Typical HYSPLIT use |
| --- | --- | --- | --- |
| `gdas1` | `1°` global | Dec 2004 – present; weekly files (`gdas1/2024/gdas1.apr24.w1`) | Long backward trajectories anywhere on Earth |
| `gdas0p5` | `0.5°` global | Documented on the ARL archive pages; see the bucket's `index.html` for dates | Higher-resolution global trajectories |
| `gfs0p25` | `0.25°` global | Jun 2019 – present; daily | Recent global cases |
| `nam12` | `12 km` CONUS | May 2007 – present; daily (`nam12/2007/05/20070526_nam12`, `362,459,118 bytes`, `Endpoint checked` 2026-12-10) | CONUS plume and convection cases |
| `hrrr` | `3 km` CONUS | Archived but **no longer updated** per the ARL AWS registry | High-resolution historical CONUS cases only |
| `reanalysis` (NCEP/NCAR) | pressure-level reanalysis | 1948 – present; monthly updates (~the 5th of the following month) | Long historical trajectories |
| `wrf27km` | `27 km` | 1980 – present; monthly with a 2–3 month lag | Regional climatological trajectory studies |
| `rrfs` | current NOAA FV3 convection-allowing system | Present in the archive; cadence documented in the bucket's `index.html` | Recent CONUS high-resolution cases |

## `tdump` trajectory endpoint ASCII format (HYSPLIT User's Guide S263)

The trajectory model writes a plain-text endpoint file. The records, as published in [S263](https://www.ready.noaa.gov/hysplitusersguide/S263.htm) (fetched 2026-12-10):

| Record | Fortran layout | Meaning |
| --- | --- | --- |
| `#1` | `I6 [I6]` | Number of meteorological grids used; the second integer is the format version (absent = old format; latest documented version is 2) |
| Loop `#2`, one per grid | `A8`, `5I6` | Meteorological model identification (e.g., `GDAS1`), then the met file's starting Year, Month, Day, Hour, Forecast Hour |
| `#3` | `I6`, `1X,A8`, `1X,A8` | Number of different trajectories; direction (`FORWARD` or `BACKWARD`); vertical motion method (`OMEGA`, `THETA`, ...) |
| Loop `#4`, one per trajectory | `4I6`, `2F9.3`, `1X,F9.2` | Starting year, month, day, hour; starting **latitude, longitude**; starting height above ground (m) |
| `#5` | `I6`, `n(1X,A8)` | Count `n` of diagnostic output variables and their 8-character labels — `PRESSURE` is always first |
| Loop `#6`, one row per trajectory hour | `I6`, `I6`, `5I6`, `I6`, `F8.2`, `2F9.3`, `1X,F9.2`, `n(1X,F9.2)` | Trajectory number; meteorological grid (or antecedent trajectory) number; year, month, day, hour, minute; forecast hour; age of trajectory in hours; **position latitude, longitude**; height in meters above ground; the `n` diagnostic values |

Diagnostic labels seen in a real ensemble `tdump` (ARL HYSPLIT forum file): `PRESSURE THETA AIR_TEMP RAINFALL MIXDEPTH RELHUMID SPCHUMID H2OMIXRA TERR_MSL SUN_FLUX`. Use `TERR_MSL` to convert AGL heights to MSL, `MIXDEPTH` (mixing depth, m) to judge plume trapping, `RAINFALL` for wet removal along the path, and `SUN_FLUX` for photochemistry context.

## Pure-Python `tdump` parser

Standard library only; handles old (single-integer first line) and current header versions, multiple trajectories, backward runs, and any diagnostic count.

```python
from datetime import datetime, timezone

def _expand_year(y):
    return y + 2000 if y < 50 else (y + 1900 if y < 100 else y)

def read_tdumpe(path):
    """Parse a HYSPLIT trajectory endpoint (tdump) file per ARL S263.

    Returns a dict with header metadata and one row dict per endpoint:
    {traj, grid, time, forecast_hour, age_h, lat, lon, height_m_agl, diag}.
    """
    with open(path, encoding="ascii", errors="replace") as fh:
        lines = fh.read().splitlines()

    head = lines[0].split()
    n_grids = int(head[0])
    fmt_ver = int(head[1]) if len(head) > 1 else None  # absent => old format

    met_records = []
    for line in lines[1:1 + n_grids]:  # Record loop #2
        p = line.split()
        met_records.append((p[0], [int(v) for v in p[1:6]]))

    p = lines[1 + n_grids].split()  # Record #3
    n_traj, direction, vertical_motion = int(p[0]), p[1], p[2]

    starts = []  # Record loop #4
    for line in lines[2 + n_grids:2 + n_grids + n_traj]:
        p = line.split()
        starts.append({
            "start_year": _expand_year(int(p[0])), "start_month": int(p[1]),
            "start_day": int(p[2]), "start_hour": int(p[3]),
            "start_lat": float(p[4]), "start_lon": float(p[5]),
            "start_height_m_agl": float(p[6]),
        })

    p = lines[2 + n_grids + n_traj].split()  # Record #5
    n_diag = int(p[0])
    diag_labels = p[1:1 + n_diag]  # PRESSURE always first

    rows = []  # Record loop #6
    for line in lines[3 + n_grids + n_traj:]:
        p = line.split()
        if len(p) < 12 + n_diag:
            continue  # blank or truncated trailer
        rows.append({
            "traj": int(p[0]), "grid": int(p[1]),
            "time": datetime(_expand_year(int(p[2])), int(p[3]), int(p[4]),
                            int(p[5]), int(p[6]), tzinfo=timezone.utc),
            "forecast_hour": int(p[7]), "age_h": float(p[8]),
            "lat": float(p[9]), "lon": float(p[10]),
            "height_m_agl": float(p[11]),
            "diag": dict(zip(diag_labels,
                             (float(v) for v in p[12:12 + n_diag]))),
        })
    return {"format_version": fmt_ver, "met_records": met_records,
            "direction": direction, "vertical_motion": vertical_motion,
            "n_traj": n_traj, "diag_labels": diag_labels,
            "starts": starts, "rows": rows}
```

## 27-member meteorological ensemble and clustering

- **Mechanics:** each member offsets the meteorological data by one grid point in the horizontal and `0.01` sigma units (~`250 m`) in the vertical — all combinations of X, Y, Z offsets give `3 x 3 x 3 = 27` members. Because the offsets act in both directions, start ensembles **above ~250 m AGL** unless the vertical offset is changed (S253 and the ARL ensemble tutorial).
- **Output:** the ensemble run writes one `tdump` containing 27 trajectories, each with its own slightly offset start record; a member with `n_traj = 27` in record `#3` is the signature of an ensemble file.
- **Clustering:** READY's trajectory cluster analysis groups trajectories by Total Spatial Variance (TSV) to distill the 27 members into a few transport patterns; when clustering locally, compare endpoints at matched ages (not matched row indices) and report cluster membership alongside any mean trajectory.

## Decoding pitfalls

- **Latitude precedes longitude** in both the start records and every endpoint row (`2F9.3 - position latitude and longitude`). Readers that assume lon/lat (a common GIS reflex) put trajectories in the wrong hemisphere.
- **Heights are meters AGL.** Convert to MSL by adding the `TERR_MSL` diagnostic (terrain height at the point) when comparing with MSL-based satellite retrievals or aircraft legs.
- **`PRESSURE` is always the first diagnostic**, but the diagnostic list is user-chosen: never hard-code column offsets — parse record `#5` first, then slice `12:12+n_diag`.
- **Backward runs step backward in time:** the date-time fields decrease along the file while age counts up; build time series from the decoded timestamps, not row order.
- **Year tokens may be two digits** in files written by older program versions (e.g., `0` for 2000); expand with a pivot (the parser above uses `< 50` -> 2000s).
- **Multiple trajectories, one file:** matrix/ensemble/height-stack runs concatenate trajectories distinguished only by the first column and their start records; split on `traj` before plotting.
- **Dispersion runs differ:** concentration/dispersion simulations write binary `cdump` plus `MESSAGE`/`WARNING` logs — do not point the `tdump` parser at them.

## Hosted verification status

- **`Endpoint checked` (`2026-12-10`):** Anonymous `s3://noaa-oar-arl-hysplit-pds/` listings (`15` prefixes).
- **`Decoded` (`2026-12-10T05:41Z`, `s3fs 2026.9.0`, `numpy 2.4.6`):** Read `INDX` (`50 + 360*181 = 65,210 B`) + packed Record #2 (`'24 4 1 0 0 099PRSS 9 0.2015748E+01 0.6762306E+03'`, `NEXP` at `hdr[18:22] = 9`, `PREC` at `hdr[22:36] = 2.015748`, `VAR1` at `hdr[36:50] = 676.2306 hPa` South Pole origin) from `s3://noaa-oar-arl-hysplit-pds/gdas1/2024/gdas1.apr24.w1`, and unpacked the `(181, 360)` 1-byte differential field using `val = prev + (byte - 127) / (2.0 ** (7 - nexp))`: **`min = 488.231 hPa`**, **`max = 1040.231 hPa`**, **`mean = 965.251 hPa`**, Equator `[90, 180] = 1008.231 hPa`, North Pole `[180, 0] = 1024.231 hPa`.
- **Still pending (`Replay pending`):** A hosted HYSPLIT execution producing a live `tdump`, real `tdump` diagnostic decode, and 27-member ensemble TSV clustering output.
