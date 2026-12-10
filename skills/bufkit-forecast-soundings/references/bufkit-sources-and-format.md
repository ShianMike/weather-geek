# BUFKIT Distribution Routes and File Format Specification

Verified distribution endpoints, post-`SCN26-47` model coverage, and `.buf` / `.cobb` file structures (verification **December 9, 2026 `16:37–16:42 UTC`**).

## 1. Distribution Endpoints & Model Coverage

| Provider / Route | URL / Pattern | Active Models (Dec 9, 2026) | Archive / Historical Coverage | Format & Caveats |
| --- | --- | --- | --- | --- |
| **Iowa State MTArchive (Live & Archive)** | `https://mtarchive.geol.iastate.edu/{YYYY}/{MM}/{DD}/bufkit/{HH}/{model}/{prefix}_{stn}.buf` | `gfs/` (`1,123–1,306` sites), `hrrr/` (`1,687`), `rap/` (`1,907`), `rrfs/` (`1,782`) | Pre-Nov-3-2026 includes `nam/` (`1,815`), `nam4km/`, `gfs/`, `hrrr/`, `rap/` | Keyless `HTTP 200` ASCII `.buf`. Note `gfs3_*.buf` omits smaller airports present in `hrrr_`/`rap_`/`rrfs_` (e.g., `gfs3_kmqt.buf` -> `404`). |
| **IEM BUFKIT JSON API** | `https://mesonet.agron.iastate.edu/api/1/nws/bufkit.json?station={ICAO}&model={MODEL}&fall=1` (also `lon=&lat=`) | `GFS`, `HRRR`, `RAP`, `RRFS` | Live latest run only (**no historical archive lookup**) | Keyless `HTTP 200` JSON (`58` var defs, `source.url`, `profiles`). Returns **`HTTP 422`** for retired `NAM` (`Could not find any profile.`) and historical dates (`Failed to find forecast hour`). |
| **Penn State e-Wall FTP** | `ftp://ftp.meteo.psu.edu/pub/bufkit/{GFS,HRRR,RAP,RRFS}/` | `GFS` (`4,465` files), `HRRR` (`3,405`), `RAP` (`3,845`), `RRFS` (`3,755`) | Frozen `NAM/` (`7,269` stale `.buf`/`.cobb`) | Keyless anonymous FTP `200`; serves both `.buf` soundings and **`.cobb`** (`CobbSnowTool v5.84`) snowfall summaries. *(Note: HTTPS `www.meteo.psu.edu/bufkit/data/...` and `/CONUS/` returned timeouts/`ERR` on the tested Linux host Dec 9.)* |
| **NOAA NOMADS Upstream `bufrsnd`** | `nomads.ncep.noaa.gov/pub/data/nccf/com/{gfs,hrrr,rap,rrfs}/prod/...` | `gfs` (`bufr.tHHz/`, `2,236` WMO files + `.bufrsnd.tar.gz`), `hrrr` (`bufrsnd.tHHz/`), `rap`, `rrfs` (`bufrsnd.tHHz/` + `class1.bufr`) | Rolling operational (~3–7 days) | **`nam/prod/` returns `HTTP 404`** (`SCN26-47`). Exploded `bufr.*` files contain **binary WMO BUFR** (`b"BUFR..."`), not ASCII `.buf`. |

### Filename Prefixes & Typical Volume Geometry (Verified Dec 9, 2026)

| Model | MTArchive Prefix | Cycle Cadence & Forecast Hours | Levels / Vertical Grid | `SNPARM` Count | Surface Cols |
| --- | --- | --- | --- | --- | --- |
| **GFS** | `gfs3_<stn>.buf` | 6-hourly; `141` steps (`KDSM` verified) | `62` levels | `9` (no `CFRL`) | `23` (incl. `EVAP`, `SWEM`, `S01M`) |
| **RRFS** | `rrfs_<stn>.buf` | 6-hourly (`00/06/12/18Z`); **`85` steps** | **`65` levels** | `10` (with `CFRL`) | `33` (with `WXTS..TR`, `SNRA`, etc.) |
| **HRRR** | `hrrr_<stn>.buf` | Hourly: **`49` steps (`00/06/12/18Z`)**, **`19` steps (`01–05/14Z`...)** | `50` levels | `10` (with `CFRL`) | `33` |
| **RAP** | `rap_<stn>.buf` | Hourly; `22` steps | `50` levels | `10` (with `CFRL`) | `33` |
| **NAM (retired)** | `nam_<stn>.buf` / `namm_<stn>.buf` | Pre-2026-11-03 archive only; `85` steps | `60` levels | `10` (with `CFRL`) | `33` |

## 2. Raw BUFKIT `.buf` File Anatomy

A raw `.buf` file contains three sequential ASCII sections:

1. **Header Declarations (can wrap across lines):**
   ```text
   SNPARM = PRES;TMPC;TMWC;DWPC;THTE;DRCT;SKNT;OMEG;CFRL;HGHT
   STNPRM = SHOW;LIFT;SWET;KINX;LCLP;PWAT;TOTL;CAPE;LCLT;CINS;EQLV;LFCT;BRCH
   ```
2. **Repeated Forecast-Hour Profile Blocks:**
   - Metadata lines: `STID = KTUL STNM = 723560 TIME = 240507/0000` + `SLAT = 36.20 SLON = -95.90 SELV = 199.0` + `STIM = 0` (`STIM` = forecast sequence index, `0`-based).
   - Bulk indices as **`KEY = VALUE`** pairs (e.g., `SHOW = -3.42  LIFT = -5.37 ... CAPE = 2260.96 ...`). Note `EQLV` and `LFCT` encode `-9999.00` when zero CAPE exists.
   - Level header (`PRES   TMPC   TMWC   DWPC   THTE   DRCT   SKNT   OMEG` / `CFRL   HGHT`) followed by level data lines wrapped at **8 numeric fields per line** (`10` fields = `8` on line 1 + `2` on line 2).
3. **Hourly Surface Meteogram Table (EOF):**
   - Begins with `STN YYMMDD/HHMM` followed by wrapped header lines (`23` cols on GFS, `33` cols on HRRR/RAP/RRFS/NAM) and wrapped numeric rows matching `<STNM> <YYMMDD/HHMM> ...` at the exact token count `len(surface_cols)`.

## 3. Parameter & Unit Reference

### Profile Parameters (`SNPARM`)

| Code | Meaning | Units & Notes |
| --- | --- | --- |
| `PRES` | Atmospheric pressure | `hPa` (`mb`), decreasing upward from surface to ~`100–50 hPa` |
| `TMPC`, `TMWC`, `DWPC` | Air temp, wet-bulb temp, dew point | `°C` |
| `THTE` | Equivalent potential temperature ($\theta_e$) | `K` |
| `DRCT`, `SKNT` | Wind direction & speed | `degrees` (`0–360°`), **`knots`** (`kt`) |
| `OMEG` | Pressure vertical velocity ($\omega = dp/dt$) | **`microbars/s` (`× 10⁻¹ Pa/s`)** — negative = upward ascent (verified `-0.1` to `-3.6` winter, `-27.9` convective) |
| `CFRL` | Model fractional cloud cover (`0–100%` or `0–1` scaled) | Present in `HRRR`/`RAP`/`RRFS`/`NAM`; omitted in `GFS`; `-9999.00` common at `f00` (`RRFS`) |
| `HGHT` | Geopotential height | `meters MSL` (`HGHT[0]` ~ model terrain `SELV` + boundary offset) |

### Surface Meteogram Parameters (Common & Model-Specific)

| Code | Meaning & Units | Model Notes |
| --- | --- | --- |
| `PMSL`, `PRES` | Mean sea-level & surface station pressure (`hPa`) | `PMSL` can be `-9999.00` at `RRFS` `f00` (`surface_rows[0]`). |
| `T2MS`, `TD2M`, `SKTC`, `Q2MS` | 2 m temp (`°C`), 2 m dewpoint (`°C`), skin temp (`°C`), 2 m mixing ratio (`g/kg`) | Use `T2MS` + `PRES` for momentum-transfer surface potential temp $\theta_{sfc}$. |
| `UWND`, `VWND` | Lowest-level/10 m wind components (**`m/s`**, NOT `kt`) | Convert `m/s -> kt` (`× 1.94384`) before comparing with `SKNT` (`kt`). |
| `P01M` (`C01M`) | 1-hour total (and convective) liquid-equivalent precipitation (`mm`) | `-9999.00` at `f00` (`STIM = 0`) in `HRRR`/`RAP`/`RRFS`/`NAM`; `0.00` at `GFS` `f00`. |
| `WXTS`, `WXTP`, `WXTZ`, `WXTR` | Binary precipitation-type flags (`1.0` active, `0.0` off): Snow, Ice Pellets, Freezing Rain, Rain | Cross-check against Bourgouin energy layers; mixed precip can set multiple flags or differ near `0 °C`. |
| `LCLD`, `MCLD`, `HCLD` | Low / Mid / High cloud fraction | `%` or tenths depending on converter; check `0..100` vs `-9999.00`. |
| `USTM`, `VSTM`, `HLCY` | Bunkers/storm motion `U/V` (`m/s`) & 0–3 km SRH (`m²/s²`) | Present on `33`-col mesoscale models (`HRRR`/`RAP`/`RRFS`/`NAM`); omitted on `GFS`. |
| `SNFL`, `WTNS`, `SNRA`, `SWEM`, `S01M`, `EVAP`, `R01M`, `BFGR` | Model snow/water diagnostics: `SNFL`/`SWEM`/`S01M` snow, `SNRA` SLR, `EVAP` (`GFS`), `R01M` runoff, `BFGR` baseflow | Heavily `-9999.00` in dry hours or `f00`; parse sentinels to `NaN`. |
