# Recon sources and formats

Platforms, products, and routes for NHC-basin aircraft reconnaissance. Formats and routes below are `Documented` from producer pages and archived samples read on 2026-12-09; live endpoint pulls from this session were refused by several hosts and are listed as hosted-verification items at the end. For decoding rules see [Recon decoding and diagnostics](recon-decoding-and-diagnostics.md).

## Producers and platforms

| Operator | Platforms | Role |
| --- | --- | --- |
| NOAA Aircraft Operations Center | WP-3D Orion (`N42RF`, `N43RF`, mission IDs `NOAA2`/`NOAA3`), Gulfstream IV-SP (`NOAA49`, `NOAA9` in older missions) | Low-level (700/850 mb, 5,000-10,000 ft) eyewall penetrations and pattern missions (WP-3D); high-altitude (about 150-200 mb) synoptic surveillance and dropsonde missions (G-IV). |
| USAF 53rd Weather Reconnaissance Squadron ("Hurricane Hunters", 403rd Wing, Keesler AFB) | WC-130J (mission IDs `AF3xx`) | Tasked NHC fixes and pattern missions at 700 mb, 850 mb (weak systems), or 1,000-ft investigative level. |

Mission identifiers follow the National Hurricane Operations Plan (NHOP) chapter 5 convention, for example `AF306 2808A` = Air Force tail 306, 28th mission of the season on that storm, first deployment of the day; `OB` numbers count observations within the mission.

## Products, WMO headers, and codes

NHOP Appendix G ("RECCO, HDOB, and TEMP DROP, and VDM codes, tables, and regulations") is the controlling format document; NHC republishes the `HDOB` tables as the [HDOB bulletin description](https://www.nhc.noaa.gov/abouthdobs_2007.shtml) and [PDF](https://www.nhc.noaa.gov/pdf/HDOB-specification.pdf) (read 2026-12-09).

| Product | WMO / CCID headers | NHC text page | Content |
| --- | --- | --- | --- |
| `HDOB` High-Density Observations | `URNT15 KNHC` Atlantic, `URPN15 KNHC` East/Central Pacific, `URPA15 KNHC` West Pacific; `KBIX` is the backup CCID | recon FTP/text trees (see routes below) | 20 lines of 30/60/120-second flight-track data per message: flight-level wind, pressure, temperature, dew point, extrapolated surface pressure or D-value, and SFMR surface wind and rain rate. |
| `VDM` Vortex Data Message | `URNT12` Atlantic, `URPN12` East/Central Pacific (also relayed via `KWBC`) | [MIAREPNT2](https://www.nhc.noaa.gov/text/MIAREPNT2.shtml) / [MIAREPPN2](https://www.nhc.noaa.gov/text/MIAREPPN2.shtml) | One center fix: time, position, flight level and minimum height, extrapolated minimum sea-level pressure, center-dropsonde surface wind, eye character and diameter, and inbound/outbound SFMR and flight-level wind maxima with bearing, range, and time. Format changed in 2018 (see decoding reference). |
| `RECCO` coded reconnaissance observation | `URNT11` (Atlantic; `URPN11` East/Central Pacific) | [MIAREPNT1](https://www.nhc.noaa.gov/text/MIAREPNT1.shtml) | Compact 5-digit-group coded observation from a leg, with the mission line in the `RMK`; documented with examples in NHOP Appendix G. Example header read 2026-12-09: `000 URNT11 KNHC 011802 97779 17564 30287 80418 07600 05025 20192 /9794 40525 RMK AF307 0201A ARTHUR OB 04`. |
| `TEMP DROP` dropsonde message (WMO code form FM 37) | `UZNT13` Atlantic, `UZPN13` East/Central Pacific | [MIAREPNT3](https://www.nhc.noaa.gov/text/MIAREPNT3.shtml) | Coded mandatory (`XXAA`/`TTAA`) and significant (`XXBB`/`TTBB`) levels plus winds, with recon supplements in groups `61616` (mission) and `62626` (drop class, splash, layer-mean winds `MBL WND`, `WL 150`, `DLM WND`, `LST WND`, release and splash positions). |

The `api.weather.gov` equivalents of the NHC text pages are the product-type endpoints such as `https://api.weather.gov/products/types/MIAREPNT2` (`Documented`; the API requires a caller User-Agent and refused automated reads from this session). NHC also publishes a supplementary recon feed page, `MIAREPNTSUP`.

## Access routes

| Route | Use it for | Status |
| --- | --- | --- |
| NHC text pages `https://www.nhc.noaa.gov/text/MIAREPNT{1,2,3}.shtml` (and `MIAREPPN{1,2,3}.shtml` for East/Central Pacific) | Latest products during an active mission. | `Documented`; automated read of `www.nhc.noaa.gov` refused this session, hosted check pending. |
| NHC recon archive `https://www.nhc.noaa.gov/archive/recon/<YYYY>/REPNT{1,2,3}/` with per-file names like `REPNT3-KNHC.202501202307.txt` | Per-product archive by year; `REPNT1` RECCO, `REPNT2` VDM, `REPNT3` TEMP DROP by observed folder naming. | `Documented` (directory listings observed 2026-12-09; e.g. a January 2025 dropsonde file). Live listing pull pending hosted check. |
| NHC FTP recon tree `ftp.nhc.noaa.gov/pub/forecasts/recon/` (HTTP mirror `https://www.nhc.noaa.gov/ftp/pub/forecasts/recon/`) and the task-noted `ftp.nhc.noaa.gov/pub/products/nhc/recon/` | Bulk pulls of the same text products off the FTP server. | `Documented`; directory listings were search-indexed but not fetched this session. |
| IEM AFOS archive `https://mesonet.agron.iastate.edu/cgi-bin/afos/retrieve.py?pil=URNT15` (also `pil=URNT12`, `pil=URNT11`, `pil=UZNT13`, and `URPN`/`UZPN` variants) | Retrieving raw bulletins by AFOS PIL from the IEM text archive, including off-season historical samples. | `Documented` (IEM AFOS service); live query pending hosted check. |
| `api.weather.gov/products/types/<TYPE>` (`MIAREPNT2` etc.) | Structured (JSON) access to NHC-issued recon text. | `Documented`; requires User-Agent, refused automated access this session. |
| NOAA HRD dropsonde archive `https://www.aoml.noaa.gov/ftp/pub/hrd/data/dropsonde/` (also `/ftp/hrd/data/dropsonde/`) | Per-mission transmitted messages (`transmit/*.xmt`), HRD spline analyses, operationally QC'd full-resolution (`operproc`) data, raw files, netCDF (most NOAA/USAF flights 2019 onward), and BUFR since 2019; back to 1996 for some 53rd WRS files. Platform folders include `AFRES<yy>` (Air Force) and `HURR<yy>` (NOAA). | `Documented` (README and file samples read via index 2026-12-09); `aoml.noaa.gov` refused direct automated reads, hosted pull pending. |
| HRD ERDDAP `https://erddap.aoml.noaa.gov/hdb/erddap/files/dropsonde_2018_2021/` | Browsing the same dropsonde collection through an ERDDAP files interface. | `Documented`. |
| HRD storm pages and README `https://www.aoml.noaa.gov/hrd/Storm_pages/sondeREADME.pdf` | Archive layout, file-type descriptions, and the requested acknowledgment ("GPS-dropsonde data are provided courtesy of the NOAA/AOML/Hurricane Research Division"). | `Documented` (read via search index). |

For storm-centered context, pair these with the agency advisories in [NWS text products](../../nws-text-products-and-discussions/SKILL.md) and the storm identity rules in [tropical cyclone tracks](../../tropical-cyclone-tracks/SKILL.md). For profile analysis of a decoded dropsonde, see [upper-air sounding analysis](../../upper-air-sounding-analysis/SKILL.md).

## Sample verification (`2026-12-10T04:15Z`)

- **NHC archive tree (`https://www.nhc.noaa.gov/archive/recon/2024/`, `HTTP 200`):** Exact directory listing returned `['AHONT1/', 'AHOPA1/', 'AHOPN1/', 'REPNT0/', 'REPNT1/', 'REPNT2/', 'REPNT3/', 'REPPA0/', 'REPPA1/', 'REPPA3/', 'REPPN0/', 'REPPN1/', 'REPPN2/', 'REPPN3/', 'REPRPD/']`, confirming **`AHONT1/`** (`AHOPA1/`/`AHOPN1/` Pacific) as the exact NHC `HDOB` archive folder alongside **`REPNT1/`** (`RECCO`), **`REPNT2/`** (`VDM`, `88,943 B` HTML index), and **`REPNT3/`** (`TEMP DROP`).
- **Decoded Hurricane Milton (`2024-10-08`) archive samples (`requests 2.34.2`):**
  - `HDOB`: `AHONT1-KWBC.202410080054.txt` (`1,434 B`, `259` files listed for `2024-10-08`; `URNT15 KWBC 080054`, `NOAA2 1014A MILTON HDOB 29`): line `004500 2155N 09028W 7518 02224 9696 +160 +172 034107 110 /// /// 05` (`extrap SLP 969.6 hPa`, `30s FL 034° / 107 kt`, `10s peak FL 110 kt`, `SFMR=///`, `rain=///`, `qf=05`).
  - `RECCO`: `REPNT1-KNHC.202410081353.txt` (`136 B`, `30` files on `2024-10-08`; `URNT11 KNHC 081353`).
  - `VDM`: `REPNT2-KNHC.202410081747.txt` (`459 B`, `22` files on `2024-10-08`; `URNT12 KNHC`, `AL142024`): fix `A. 08/16:53:30Z` at `B. 22.47 deg N 088.29 deg W`, `D. EXTRAP 927 mb`, max inbound SFMR wind **`H. 137 kt`** (`I. 274 deg 5 nm 16:52:00Z`), max inbound flight-level wind **`J. 013 deg 122 kt`** (`K. 284 deg 6 nm 16:51:30Z`), remark `MAX FL WIND 131 KT 267 / 20 NM 15:25:00Z`.
  - `TEMP DROP`: `REPNT3-KWBC.202410080801.txt` (`1,226 B`, `138` files on `2024-10-08`; `UZNT13 KWBC`): surface `99005` (`1005.0 hPa`, `065° / 24 kt`) and mandatory `925`/`850`/`700`/`500` hPa levels (`92732`/`85461`/`70097`/`50582`), plus `62626 MBL WND 05526 AEV 40001 DLM WND 24006 005169 WL150 06024 08`.
- **Negative / access checks (`2026-12-10` on the tested Linux host):**
  - `https://api.weather.gov/products/types/MIAREPNT2` returned **`HTTP 200`** (`71 B`).
  - `https://www.aoml.noaa.gov/ftp/pub/hrd/data/dropsonde/` returned **`HTTP 403`** (`919 B`) even on the tested Linux host; use NHC `archive/recon/<YYYY>/REPNT3/` for keyless automated dropsonde text retrieval.
  - `https://mesonet.agron.iastate.edu/cgi-bin/afos/retrieve.py?pil=URNT15...` returned `ERROR: Could not Find: URNT15` (`2024-10-08`) and `afos/list.json?pil=MIAREPNT2` returned **`HTTP 422`** (`String should have at most 6 characters`); use 4–6 char PILs on `afos/list.json` or NHC's own `archive/recon/` tree.
- **Still pending hosted:** Live in-flight pull during an active 2026 mission and full binary HRD `netCDF`/`BUFR` dropsonde decoding behind an interactive/permitted download.
