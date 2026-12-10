# LMA and ground lightning network sources

3D VHF Lightning Mapping Arrays (LMAs) and ground LF/VLF stroke networks, alongside the spaceborne optical sensors catalogued in [lightning sources](lightning-sources.md). Evidence refresh: December 10, 2026. Rows marked `Endpoint checked` were queried live on that date; everything else is `Documented / Replay pending` — no LMA file has yet been retrieved or decoded on a hosted run for this bundle.

## VHF LMA physics and the LYLOUT file

An LMA measures the arrival time of impulsive VHF radiation from the discontinuous propagation (breakdown steps) of lightning channels, in an unused local television channel — usually `60–66 MHz` (the former TV channel 3 band) — at several to tens of GPS-timed stations, and locates each radiation **source** by time-of-arrival in latitude, longitude, and altitude. OKLMA documents timing errors of ~`10s ns` and position errors of ~`10s m` in-network, with an effective range of roughly `100–200 km` before errors grow and station counts fall. Each solution is over-determined, so every source carries a reduced `chi^2`, a received power (`dBW`), and a bitmask of contributing stations. A **source is not a flash**: tens to hundreds of sources make one flash, and flashes must be clustered before flash rates or flash extent mean anything.

New Mexico Tech's `lma_analysis` program writes the standard ASCII export, `LYLOUT_YYMMDD_HHMMSS_SSSS.dat` (optionally `.gz` / `.bz2` compressed, where `SSSS` is the file duration in seconds):

- **Dynamic header block:** analysis program name, the file start time line (`YY MM DD HH MM SS.mmm`), network center, the station table (station names and locations, fixed-width because names contain white space), station statistics, and a `Data:` line naming the columns, followed by a `Data format:` line (observed in real files: `15.9f 12.8f 13.8f 9.2f 6.2f 5.1f 7x`). The header length varies with the station table, so **scan to the `*** data ***` marker line rather than hard-coding header line counts**.
- **One source per row after `*** data ***`:** UTC seconds-of-day, latitude (`deg`), longitude (`deg`), altitude (`m` above mean sea level), reduced `chi^2`, power (`dBW`), and a hexadecimal bitmask of contributing stations (field width `7`, e.g. `0x0003`). Columns are matched by name from the `Data:` line; variants without the power column exist.
- **Station-count decode:** `bin(int(mask, 16)).count('1')` (e.g., `0x0003` -> `2` stations; `0x3fff` -> `14`).
- **Mandatory QC before science** (Fuchs et al. 2016 defaults): keep `n_stations >= 6` (some campaign processing requires `>= 7`), `chi2 <= 1.0` (flash counts are reported as not very sensitive to this choice), and `0 <= alt < 20000 m` MSL.
- **Flash clustering (xlma contract):** sources separated by **at most `0.15 s` in time and `3 km` horizontally** belong to the same flash (DBSCAN-style connected components), with a minimum points-per-flash threshold (xlma/radarx gridded products use **`>= 10` sources per flash**).

## Pure-Python LYLOUT parser

Standard library only; handles `.dat` and `.dat.gz`, dynamic headers, the power-less variant, seconds-of-day rollover past midnight, and the QC/clustering contract.

```python
import gzip
import re
from datetime import datetime, timedelta, timezone

QC_MIN_STATIONS = 6             # Fuchs et al. (2016) default
QC_MAX_CHI2 = 1.0                # Fuchs et al. (2016) default
QC_ALT_RANGE_M = (0.0, 20000.0) # keep 0-20 km MSL

def _find_start_dt(header, path):
    """UTC start datetime: first header line of 'YY MM DD HH MM SS.mmm',
    else the LYLOUT_YYMMDD_HHMMSS_SSSS filename."""
    for ln in header:
        p = ln.split()
        if len(p) >= 6 and all(p[i].isdigit() for i in range(5)):
            y = int(p[0])
            y = y + 2000 if y < 50 else (y + 1900 if y < 100 else y)
            try:
                return datetime(y, int(p[1]), int(p[2]), int(p[3]), int(p[4]),
                                int(float(p[5])), tzinfo=timezone.utc)
            except ValueError:
                continue
    m = re.search(r"LYLOUT_(\d{2})(\d{2})(\d{2})_", str(path))
    if m:
        y = int(m.group(1)); y = y + 2000 if y < 50 else y + 1900
        return datetime(y, int(m.group(2)), int(m.group(3)),
                        tzinfo=timezone.utc)
    raise ValueError("start time not found in header or filename")

def read_lma_sources(path):
    """Parse an lma_analysis LYLOUT .dat / .dat.gz VHF source file."""
    opener = gzip.open if str(path).endswith(".gz") else open
    with opener(path, "rt", encoding="ascii", errors="replace") as fh:
        text = fh.read().splitlines()

    data_at = next((i for i, ln in enumerate(text) if "*** data ***" in ln), None)
    if data_at is None:
        raise ValueError("no '*** data ***' marker in " + str(path))
    header = text[:data_at]

    start_dt = _find_start_dt(header, path)
    day_base = datetime(start_dt.year, start_dt.month, start_dt.day,
                        tzinfo=timezone.utc)

    # Canonical column order; a 'Data:' line overrides it by name.
    columns = ["time", "lat", "lon", "alt", "chi2", "power", "mask"]
    for ln in header:
        if ln.strip().lower().startswith("data:"):
            names = [t.strip().lower() for t in ln.split(":", 1)[1].split(",")]
            columns = [n for n in names if n] or columns

    sources = []
    for ln in text[data_at + 1:]:
        p = ln.split()
        if len(p) < 6:
            continue
        mask = p[-1]  # last token: hex station bitmask
        n_stations = bin(int(mask, 16)).count("1")
        vals = dict(zip(columns[: len(p) - 1], (float(v) for v in p[:-1])))
        sources.append({
            "time": day_base + timedelta(seconds=vals["time"]),
            "lat": vals["lat"], "lon": vals["lon"], "alt": vals["alt"],
            "chi2": vals["chi2"], "power": vals.get("power"),
            "mask": mask, "n_stations": n_stations,
        })
    return {"start": start_dt, "sources": sources}

def qc_sources(sources, min_stations=QC_MIN_STATIONS, max_chi2=QC_MAX_CHI2,
               alt_range=QC_ALT_RANGE_M):
    """Apply the mandatory LMA QC; keep the removed counts for reporting."""
    kept = [s for s in sources if s["n_stations"] >= min_stations
            and s["chi2"] <= max_chi2
            and alt_range[0] <= s["alt"] <= alt_range[1]]
    return kept, len(sources) - len(kept)

def cluster_flashes(sources, dt_s=0.15, dr_km=3.0, min_points=10):
    """Single-linkage time-space clustering with the xlma flash contract.

    Sources within dt_s seconds and dr_km horizontal kilometers join the same
    flash; flashes with fewer than min_points sources are discarded. Pure
    Python is fine for file-level exploration but slow for millions of
    sources -- use pyxlma or radarx for production products.
    """
    import math
    from collections import deque

    srcs = sorted(sources, key=lambda s: s["time"])
    n = len(srcs)
    labels = [-1] * n
    flash_id = 0
    for i in range(n):
        if labels[i] != -1:
            continue
        labels[i] = flash_id
        queue = deque([i])
        while queue:
            j = queue.popleft()
            tj = srcs[j]["time"].timestamp()
            lo = j
            while lo > 0 and tj - srcs[lo - 1]["time"].timestamp() <= dt_s:
                lo -= 1
            hi = j
            while hi + 1 < n and srcs[hi + 1]["time"].timestamp() - tj <= dt_s:
                hi += 1
            for k in range(lo, hi + 1):
                if labels[k] != -1:
                    continue
                dk = math.hypot(
                    (srcs[k]["lat"] - srcs[j]["lat"]) * 111.32,
                    (srcs[k]["lon"] - srcs[j]["lon"])
                    * 111.32 * math.cos(math.radians(srcs[j]["lat"])))
                if dk <= dr_km:
                    labels[k] = flash_id
                    queue.append(k)
        flash_id += 1
    groups = {}
    for lab, s in zip(labels, srcs):
        if lab >= 0:
            groups.setdefault(lab, []).append(s)
    return [pts for pts in groups.values() if len(pts) >= min_points]
```

For gridded flash-density products and lightning-jump detection on top of these sources, the reference implementations are the MIT-licensed `xlma-python` (pyxlma) and `radarx` packages; radarx documents a comparison decode of NSSL deployable LMA `PERiLS` IOP2 files (30 March 2022, 23–24 UTC, six files, `4.22 M` sources kept at `chi2 <= 1`) against the xlma gridded product `LYLOUT_220330_230000_3600_map500m.nc` (`500 m` aeqd grid, `1001^2` cells, `5`-min intervals, DBSCAN `3 km` / `0.15 s`, `>= 10` sources per flash).

## Archive routes

| Producer & network | Coverage & observable | Access, archive & terms | Verification (Dec 10, 2026) | Key pitfalls |
| --- | --- | --- | --- | --- |
| **OK-LMA** (NOAA NSSL + CIWRO/University of Oklahoma) | Central Oklahoma; 3D VHF sources in the former TV channel 3 band (`60–66 MHz`); timing errors ~`10s ns`, position errors ~`10s m` | Current 2/10-min source accumulations and archives at [apps.nssl.noaa.gov/oklma/](https://apps.nssl.noaa.gov/oklma/) with the archive under [archive.php](https://apps.nssl.noaa.gov/oklma/archive.php); `oklma.org` is the short alias | **Documented** (NSSL pages read via search); the `oklma.org` fetch on 2026-12-10 returned "site does not allow automated access" — no listing was obtained | Bulk source files are not a keyless public dump; contact the operators for full-resolution archives; OKLMA also feeds campaign subsets hosted elsewhere |
| **NASA GHRC LMA collections** ([ghrc.nsstc.nasa.gov](https://ghrc.nsstc.nasa.gov/), discovery via [CMR](https://cmr.earthdata.nasa.gov/search/collections)) | NALMA (North Alabama, ASCII from 2019-12-17 ongoing), DCLMA (Washington D.C., ASCII from 2025-02-01 ongoing), RELAMPAGO LMA (11-station network in north-central Argentina, Nov 2018–Apr 2019), GOES-R PLT OKLMA (2017-03-01 to 2017-06-01, compressed ASCII) | Free NASA Earthdata login; CMR discovery by short name | **Endpoint checked** (CMR collection + granule check `2026-12-10T05:41Z`): `NALMA` -> `C2683433889-GHRC_DAAC`, `DCLMA` -> `C4013649749-GHRC_DAAC`, `RELAMPAGOLMA` -> `C1979892577-GHRC_DAAC`; direct GET on `LMA_NA_6.1_080_2001-11-24_12-00-00.dat.gz` returned **`HTTP 302`** redirect to `urs.earthdata.nasa.gov/oauth/authorize` (granule download requires Earthdata Login; `Replay pending`) | GHRC ASCII layout follows the LYLOUT family but verify each collection's header variants and time coverage before bulk decoding |
| **NCAR EOL / DASH campaign holdings** ([data.eol.ucar.edu](https://data.eol.ucar.edu/), [catalog.eol.ucar.edu](https://catalog.eol.ucar.edu/)) | VORTEX-SE 2016 NALMA (source- and flash-level, IOP gzipped tars of columnar ASCII, [dataset 527.018](https://data.eol.ucar.edu/dataset/527.018)); `PERiLS_2022` (NSSL deployable 8-station LMA, `60–66 MHz`; campaign catalog incl. GOES-16 GLM L2 LCFCA [dataset 610.003](https://data.eol.ucar.edu/dataset/610.003)); TELEX 2003/2004 (OKLMA was integral; [project page](https://www.eol.ucar.edu/field_projects/telex)) | Free NCAR EOL / DASH registration | **Documented** (EOL pages read via search) | Campaign archives are event-scoped, not continuous: check IOP dates and station deployments per event before requesting "the whole season" |
| **Vaisala NLDN** | U.S. CG strokes (and some IC), polarity, peak current (`kA`) | Commercial subscription; curated research subsets by license | **Documented** | Proprietary; detection-efficiency upgrades across years break naive trend analysis |
| **Earth Networks / AEM ENTLN** | Global LF; IC+CG classification, polarity, peak current (`kA`) | Commercial subscription; research agreements | **Documented** | Same commercial caveats as NLDN |
| **WWLLN** ([wwlln.net](https://wwlln.net/)) | Global VLF stroke timing/locations | University research/institutional and commercial feeds; restricted redistribution | **Documented** (see [lightning sources](lightning-sources.md)) | Skewed to stronger strokes; efficiency varies with station spacing |
| **EUCLID** ([euclid.org](https://www.euclid.org/)) | Europe LF CG/IC strokes, polarity, `kA` | Requests via national member NMS/partners | **Documented** (see [lightning sources](lightning-sources.md)) | No unified open pan-European archive |
| **Blitzortung** ([blitzortung.org](https://www.blitzortung.org/)) | Global community VLF/LF time-of-arrival strokes | Free real-time maps and public archive views; **raw data access is limited to participants** or explicitly permitted, non-commercial projects; derived displays carry CC-BY-SA 4.0 | **Documented** (Blitzortung compendium/contact pages read via search on 2026-12-10) | Community-built, heterogeneous detection efficiency; not a calibrated CG-stroke archive — never a drop-in substitute for NLDN-class data |

## Decoding pitfalls and cross-links

- Sources vs. flashes vs. strokes: an LMA row is one VHF **source**; a GLM record is one optical **flash**; an NLDN/ENTLN record is one **stroke** with polarity and `kA`. A "lightning count" without its object type is unanswerable — state which one you counted.
- The header is dynamic: parse to `*** data ***`, read the `Data:` line for column names, and cross-check the station table against decoded masks (a source "detected" by stations that do not exist indicates a column misalignment).
- Seconds-of-day `time` plus the header date builds UTC timestamps; rollover past `86400` s lands in the next day — do not truncate.
- Altitude is **MSL**, unlike many radar products' AGL heights.
- For storm context pair with [GOES ABI imagery](../../goes-abi-imagery/SKILL.md) and [severe storm reports](../../severe-storm-reports/SKILL.md); for flash-rate trend diagnostics (lightning jumps) see [convective indices and mesoscale diagnostics](../../convective-indices-and-mesoscale-diagnostics/SKILL.md); for the mobile radars deployed in the same campaigns see [mobile research radars](../../mobile-research-radars-raxpol-dow/SKILL.md).
