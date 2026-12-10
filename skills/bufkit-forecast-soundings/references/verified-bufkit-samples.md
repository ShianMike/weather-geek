# Verified BUFKIT Samples and Hosted Replay (December 9, 2026)

The samples below were checked on December 9, 2026, from 16:37 to 16:42 UTC.
- `Python 3.13.18`, `metpy 1.7.1`, `numpy 2.4.6`, `scipy 1.16.3`, `pandas 3.1.2`, `matplotlib 3.10.0`, `requests 2.34.2`, `sounderpy` (`installed`).

## 1. Endpoints & Feeds Checked (`16:40 UTC`)

| Endpoint / Protocol | HTTP / FTP Status | Observed Contents & Notes |
| --- | --- | --- |
| `https://mtarchive.geol.iastate.edu/2026/12/09/bufkit/{12,06}/` | `HTTP 200` | Live dirs post-`SCN26-47`: **`gfs/`** (`1,306` on `12Z`, `1,123` earlier scan), **`hrrr/`** (`1,687`), **`rap/`** (`1,907`), **`rrfs/`** (`1,782`). `nam/` and `nam4km/` are absent from live 2026 cycles. |
| `https://mtarchive.geol.iastate.edu/2024/05/07/bufkit/00/` & `2024/05/06/bufkit/18/` | `HTTP 200` | Historical pre-retirement dirs: `['gfs', 'hrrr', 'nam', 'nam4km', 'rap']` (`1,815` files in `2024-05-07 00Z nam/`, incl. `nam_kokc.buf`, `nam_ktul.buf`). |
| `https://mesonet.agron.iastate.edu/api/1/nws/bufkit.json` | `HTTP 200` (`GFS`/`HRRR`/`RAP`/`RRFS`) · **`HTTP 422`** (`NAM`) | Verified `KDSM GFS` (`13,447 B`, `62` levels), `KOKC HRRR` (`12,548 B`, `50` levels; `&fall=1`: `163,159 B`, `19` hrs), `KMSP RAP` (`12,572 B`), `KBUF RRFS` (`14,978 B`, `65` levels), and spatial `lon=-97.44&lat=35.22` (`OUN`, `12,532 B`). `model=NAM` returned `HTTP 422` (`Could not find any profile.`); `runtime=2024-05-06T18:00Z` returned `HTTP 422` (`Failed to find forecast hour 22726`). |
| `ftp.meteo.psu.edu` `/pub/bufkit/` vs `www.meteo.psu.edu` | FTP **`200`** · HTTP `200` root / `ERR` subpaths | Keyless FTP listed `GFS` (`4,465`), `HRRR` (`3,405`), `RAP` (`3,845`), `RRFS` (`3,755`), stale `NAM` (`7,269`); downloaded `/pub/bufkit/HRRR/hrrr_kbuf.cobb` (`27` lines, `CobbSnowTool v5.84`, `Run: 20261209/1500`). |
| `nomads.ncep.noaa.gov/pub/data/nccf/com/` `bufrsnd` | `200` (`gfs`/`hrrr`/`rap`/`rrfs`) · **`404` (`nam/prod/`)** | Verified `gfs.t12z.bufrsnd.tar.gz` + `bufr.t12z/` (`2,236` files; `Range` on `bufr.000001.2026120912` returned `HTTP 206`, `b'BUFR\x00\x13\xd6\x03'`), `hrrr.20261209/conus/` (`48` `bufrsnd.tHHz/` dirs), `rap.20261209/` (`32`), `rrfs.20261209/{06,12}/` (`bufrsnd.tHHz/`, `rrfs.tHHz.bufrsnd.tar.gz`, `class1.bufr`). |

## 2. Decoded Raw `.buf` Samples & 1:1 IEM Cross-Verification

| Sample & URL | Size & SHA-256 | Shape, Sentinels & Header Values | Decoded Check & 1:1 API Match |
| --- | --- | --- | --- |
| **`Live GFS`**: `https://mtarchive.geol.iastate.edu/2026/12/09/bufkit/06/gfs/gfs3_kdsm.buf` | `631,472 B` · `31711227e90c2cd750658440ffb9e05a84a33eadf6421ab3874c080dd2851f3c` | `KDSM` (`725460`), `141 × 62`, `9 SNPARM` (no `CFRL`), `23` surface cols, `10,814` `-9999.00` sentinels. | Level `0`: `PRES=985.0 hPa, TMPC=2.74 °C, DWPC=-2.22 °C, DRCT=236.31°, SKNT=4.90 kt, HGHT=294.0 m`. Matched IEM `bufkit.json` `source.url` identically (`diff = 0.0` across all `6` fields). |
| **`Live HRRR`**: `https://mtarchive.geol.iastate.edu/2026/12/09/bufkit/14/hrrr/hrrr_kmqt.buf` | `77,208 B` · `2c827698d9d8f9489e5fe8ac70a45441bfc15e4669ed46cb9d8458ec0f17d5a6` | `KMQT` (`727430`), `19 × 50` (14Z run vs `49 × 50` on 12Z), `10 SNPARM`, `33` surface cols, `1,187` sentinels. | Level `0`: `PRES=957.9, TMPC=-1.66, DWPC=-4.10, HGHT=435.31`. Matched IEM `bufkit.json` `source.url` identically (`diff = 0.0`). On 12Z `hrrr_kmqt.buf` (`198,910 B`, `514e8cc7...`), `49 h` `P01M` totaled `4.19 mm`. |
| **`Live RAP`**: `https://mtarchive.geol.iastate.edu/2026/12/09/bufkit/12/rap/rap_kmqt.buf` | `89,124 B` · `fad3c16d2718e0708c3c5f489087fc0054bd0d7b958ab48feae9f685cd698ece` | `KMQT`, `SELV=337.0`, `22 × 50`, `1,330` sentinels. | Level `0`: `PRES=970.6, TMPC=-0.76, HGHT=346.05`; `OMEG` span `-1.700..+3.300 µbar/s`. |
| **`Live RRFS`**: `https://mtarchive.geol.iastate.edu/2026/12/09/bufkit/12/rrfs/rrfs_kmqt.buf` | `439,784 B` · `8308e0bd9facab317fd3e855a59216264792967bfa91dab3f732f01728ad4987` | `KMQT`, `SELV=416.0`, **`85 × 65`**, `6,513` `-9999.00` sentinels (incl. sfc `CFRL`, `f00` `PMSL`). | Level `0`: `PRES=960.4, TMPC=-3.36, DWPC=-4.67, HGHT=428.35`; `OMEG` `-2.400..+2.600 µbar/s`. |
| **`Hist HRRR` (Barnsdall EF4)**: `https://mtarchive.geol.iastate.edu/2024/05/07/bufkit/00/hrrr/hrrr_ktul.buf` | `196,529 B` · `c97173346cb5047b1daedcdff5314fcefbc6f177833d0f19078f80f57a7daac4` | `KTUL` (`723560`), `49 × 50`, `2,362` sentinels; `OMEG` min **`-27.900`** `µbar/s`. | Peak `f=03` (`240507/0300`): native `CAPE=2681.3 J/kg`, `LCLP=952.7 hPa`, `PWAT=50.0` vs MetPy `SBCAPE=2853.7, MLCAPE=2789.5, MUCAPE=2865.6, LCL=952.6 hPa, LFC=857.6 hPa, 0–1 km SRH=414.0, 0–3 km SRH=526.4 m²/s², 0–6 km shear=65.0 kt`. |
| **`Hist NAM` (retired archive)**: `https://mtarchive.geol.iastate.edu/2024/05/07/bufkit/00/nam/nam_kokc.buf` | `389,008 B` · `89e9d7b3dd656df334a4e5fc3bf97b97d7a9423fdff03e58cf6ef332634ce55b` | `KOKC` (`723530`), `85 × 60`, `3,282` sentinels (`19:18Z` pre-outbreak `f=00`: `CAPE=4163.92 J/kg`, `HLCY=350.0`). | `Surface[0]`: `PMSL=998.2, PRES=955.9, T2MS=25.44 °C, TD2M=21.47 °C, USTM=14.0, VSTM=11.6`. |

## 3. Winter Diagnostics & Verified PNG Renders (`KMQT` Dec 9 `HRRR` & `KTUL` May 7 `HRRR`)

- **Winter & Momentum-Transfer Diagnostics (`KMQT` `HRRR 12Z` `f=12` -> `261210/0200`):**
  - **DGZ (`-12..-18 °C`):** `645.2..602.8 hPa` (`3530..4045 m`, `514 m` thick), `min_OMEG=-0.100`, `max_RH=89.5%`, `cross_hair=True`.
  - **Bourgouin & Cobb:** `E_warm=16.14 J/kg`, `E_cold=3494.2 J/kg` -> warm nose `> 13.2 J/kg` (surface `WXTR=1.0`); conditional Cobb SLR `8.50:1` with `P01M=0.96 mm` (`0.321 in/h` liquid-equivalent rate). Stable boundary layer (`theta_sfc=276.87 K`, `ML_top_idx=0`, `gust=7.6 kt`).
- **Verified PNG Renders:**
  - `/tmp/bufkit_skewt_hodo.png`: valid `\x89PNG\r\n\x1a\n`, `1301×1235 px`, `357,352 B`, rendered in `0.63 s`.
  - `/tmp/bufkit_overview_meteogram.png`: valid `\x89PNG\r\n\x1a\n`, `1800×1200 px`, `313,592 B`, rendered in `0.75 s`.

## 4. Hosted Replay

```bash
python -m pip install -q metpy matplotlib numpy scipy pandas requests
```

Execute `parse_bufkit_text` and diagnostic/plotting steps from [BUFKIT diagnostics and display](bufkit-diagnostics-and-display.md) against MTArchive historical (`hrrr_ktul.buf` `2024-05-07 00Z`, `nam_kokc.buf`) and current (`gfs3_kdsm.buf`, `hrrr_kmqt.buf`, `rap_kmqt.buf`, `rrfs_kmqt.buf`) URLs + `IEM bufkit.json`; verify both PNG files start with `\x89PNG\r\n\x1a\n`.
