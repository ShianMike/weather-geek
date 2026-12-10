---
name: regional-mesonets-and-pws-qc
description: Retrieve and quality-control dense regional mesonet observations, Iowa Environmental Mesonet (IEM) multi-decade ASOS/AWOS CSVs, NOAA NCEI GHCN-Hourly (PSV/Parquet) AWS archives, Oklahoma Mesonet MTS/MDF files, New York State and West Texas mesonets, the Synoptic Data API, and personal weather station (PWS / CWOP / MADIS) networks. Use when checking M/T sentinel codes, 5-minute vs hourly ASOS lines, Mesonet -999/-996 sentinels, MADIS and Synoptic QC flags, solar radiation warm bias, spatial buddy outliers, stuck sensors, or wind-sheltering in dense surface networks, and when running an automated pure-Python QC screen.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Regional Mesonets and PWS QC

Retrieve high-frequency regional mesonet, multi-decade ASOS/AWOS (`IEM`), and NCEI `GHCN-Hourly` station time series while enforcing quality-control screening, siting-bias checks, and strict separation between missing (`M`) and trace (`T`) sentinels.

## Overview

Dense regional mesonets (`Oklahoma Mesonet`, `NY State Mesonet`), multi-decade automated airport archives (`IEM ASOS/AWOS`, `NOAA NCEI GHCNh`), citizen precipitation networks (`CoCoRaHS`), and Citizen Weather Observer Program (`CWOP` / `PWS`) feeds behave very differently in calibration, cadence, and metadata transparency. Five-minute high-frequency ASOS downloads mix `sknt` wind lines (carrying `'M'` for temperature and precipitation) with hourly METAR lines; poorly radiation-shielded or rooftop PWS sensors suffer systematic daytime warm bias (`+2` to `+5 °C`) and low wind speeds; bulk `mesonet.org` `.mts` directories can return placeholder indexes without documented acquisition parameters; and an aggregator's default QC can silently delete the data you asked for while hiding the flags that explain why. Pair [weather station discovery](../weather-station-discovery/SKILL.md) and [weather observation fetching](../weather-observation-fetching/SKILL.md) with explicit QC verification, and use [ARM and field campaign profilers](../arm-and-field-campaign-profilers/SKILL.md) when the request needs vertical structure rather than a surface series.

## When to Use

- Extract multi-year ASOS/AWOS time series from **Iowa Environmental Mesonet (`IEM`)** (`asos.py`), keeping `M` (missing) vs `T` (trace precipitation `> 0` and `< 0.01 in`) distinct.
- Locate and decode **NOAA NCEI GHCN-Hourly (`GHCNh`)** global station files (`hourly/access/by-station/*.psv` and `by-year/2026/parquet/`) on public AWS S3 (`s3://noaa-ghcnh-pds`).
- Route requests to state research mesonets (**Oklahoma Mesonet**, **New York State Mesonet**, **West Texas Mesonet**), **NOAA MADIS** QC stages, **Synoptic Data**, **CWOP**, or **CoCoRaHS** gauges.
- Decode an Oklahoma Mesonet `.mts` file: space-delimited, three header lines, `TIME` as minutes after a UTC base, and `-999` through `-994` sentinels rather than numbers.
- Filter a Synoptic Data response correctly, knowing the default request is already range-checked with flags hidden, and reach the QC attributes or turn removal off deliberately.
- Run a repeatable QC screen on a station series: range and sentinel decoding, stuck-sensor and step-spike tests, wet-bulb/dewpoint consistency, an elevation-adjusted spatial buddy check, and a radiation-shield daytime warm-bias verdict.
- Evaluate PWS/CWOP measurements for radiation-shield warm bias, barometer reduction errors, and urban wind sheltering.

## Prerequisites

- Standard HTTP client + Python `csv.DictReader` for pipe-delimited (`.psv`) or comma-separated downloads (`pyarrow`/`duckdb` optional for `GHCNh` `.parquet`).
- Python 3.10+ standard library for the bundled QC suite (no `numpy` or `pandas` required).
- Check [regional mesonet and PWS sources](references/mesonet-pws-sources.md), [mesonet file formats and networks](references/mesonet-file-formats-and-networks.md) for the `.mts` contract, sentinels, and Synoptic QC semantics, and [mesonet and PWS QC suite](references/mesonet-pws-qc-suite.md) for the runnable screen. Also [NOAA MADIS QC docs](https://madis.ncep.noaa.gov/madis_qc.shtml).

## Instructions

1. **Resolve station tier, variables, and quality requirements.**
   - Separate **research-grade state mesonets** (maintained WMO-height `1.5 m`/`2 m`/`9–10 m` sensors, solar-shielded aspirators, pyranometers, soil probes), **ASOS/AWOS reference stations**, **CoCoRaHS** calibrated manual 4-inch gauges ([CoCoRaHS](https://www.cocorahs.org/); cross-link [storm spotter and field observations](../storm-spotter-and-field-observations/SKILL.md)), and **crowdsourced PWS / CWOP** stations.
2. **Retrieve IEM ASOS/AWOS CSVs safely.**
   - Query [IEM ASOS download interface](https://mesonet.agron.iastate.edu/request/download.phtml) / `/cgi-bin/request/asos.py` with `tz=Etc%2FUTC&format=onlycomma&latlon=yes&elev=yes`.
   - Parse with `csv.DictReader` so `station,valid,lon,lat,elevation,tmpf,dwpf,sknt,p01i` columns never shift indices. Filter `'M'` before `float()` casts and convert `'T'` (trace precip) explicitly according to analysis rules rather than coercing silently to `0.0` or `NaN`. Inspect whether sparse `'M'` temperature counts reflect 5-minute wind-only lines mixed into the series.
3. **Access NOAA NCEI GHCN-Hourly on AWS (`noaa-ghcnh-pds`).**
   - While legacy HTTP paths (`/oa/.../by-year/2026/psv/`) returned `HTTP 404` on December 8, 2026, **`https://noaa-ghcnh-pds.s3.amazonaws.com/`** serves keyless object listings and files across **`hourly/access/by-station/GHCNh_<ID>_por.psv`** (`238` pipe-delimited columns with paired `*_Quality_Code`, `*_Measurement_Code`, `*_Report_Type`, and `*_Source_Code` metadata) and **`hourly/access/by-year/<YYYY>/parquet/GHCNh_<ID>_<YYYY>.parquet`**. Also verify [GHCN-Hourly product docs](https://www.ncei.noaa.gov/products/global-historical-climatology-network-hourly) and daily `s3://noaa-ghcn-pds`.
4. **Apply PWS / CWOP and regional mesonet screening rules.**
   - Reject or flag CWOP/PWS readings lacking aspirated shields during peak insolation, flag anomalous sea-level pressure offsets (`+/- 3 hPa` spatial neighbor mismatch), and check NOAA **MADIS** [QC framework](https://madis.ncep.noaa.gov/madis_qc.shtml) (`V` verified, `C`/`S` coarse/spatial passed, `X`/`Z`/`Q` rejected/questionable). Verify [Oklahoma Mesonet past data rules](https://www.mesonet.org/index.php/weather/category/past_data_files), [NY State Mesonet](https://www.nysmesonet.org/), and [Synoptic Data](https://synopticdata.com/) terms before bulk scripting.
5. **Decode Oklahoma Mesonet `.mts`/`.mdf` files as space-delimited, not fixed-column.**
   - Three header lines: copyright, then variable count plus the **UTC base time**, then variable IDs. Data rows are `STID STNM TIME` plus values, and `TIME` is **minutes after the base time** (`1205` under a `0000 UTC` base is `20:05 UTC`).
   - Convert `-999` (QA bad), `-998` (not installed), `-997` (missing calibration), `-996` (not reported), `-995` (not on this interval, e.g. 15-minute soil at 25 past), and `-994` (too wide for column) to missing before any arithmetic. `-994` is the dangerous one: it looks like a plausible value.
   - Handle documented interval semantics: `RAIN` at `0000 UTC` carries the **previous** day's total, frozen precipitation is recorded only when it melts, and `TS25`/`TS60` only exist from `2013-12-01`. Do not scrape the open `mts/` directory — it returns a `6`-byte placeholder; use the Request Data route.
6. **Apply network-specific metadata before blaming the sensor.**
   - **NYS Mesonet** publishes 15 sites with documented tree, building, or mountain shadows and the time of day affected (`CLAR`, `CROG`, `DUAN`, `ELDR`, `HFAL`, `NBRA`, `NHUD`, `OSCE`, `PISE`, `RAQU`, `SUFF`, `TANN`, `TUPP`, `WFMB`, `WGAT`). A morning radiation dip there is expected behavior.
   - **West Texas Mesonet** stations measure wind at `10 m` across 100+ counties with three vertically pointing platforms; state the measurement height when comparing with an airport station.
7. **Request Synoptic Data with the QC behaviour you intend.**
   - Send the **token generated from the API key**, not the key: a `401` with `RESPONSE_CODE 2` means wrong credential type. Defaults are `qc=on`, `qc_remove_data=on`, `qc_flags=off`, `qc_checks=sl_range_check`, so a default response is already range-filtered with the flags hidden.
   - Set `qc_flags=on` to see why values disappeared, `qc_remove_data=off` to keep them, and `qc_checks=synopticlabs` for the full suite. The range check is a single entry point, so a range failure hides every other check result.
8. **Run the QC screen and report per-flag counts.** Use [mesonet and PWS QC suite](references/mesonet-pws-qc-suite.md): range and sentinel decode, stuck-run and step-spike tests, `Td <= Tw <= T` consistency, an elevation/lapse-adjusted Barnes buddy check with a MAD-derived scale, and a daytime-versus-night warm-bias verdict for shield screening. Record the radius, lapse rate, thresholds, and reference station, because a percentage alone cannot be audited.

## Example

**Request:** Fetch IEM ASOS/AWOS 5-minute + hourly observations for Des Moines (`DSM`) across December 7, 2026, inspect a live `GHCNh` period-of-record station PSV header on AWS S3, and re-check the Oklahoma Mesonet, Synoptic, and NYS Mesonet access routes before scripting a multi-network comparison.

1. **IEM ASOS `DSM` (`2026-12-07` UTC, `17,257 B`, `SHA-256 440f0cfe...`, `302` rows):**
   - Columns: `['station', 'valid', 'lon', 'lat', 'elevation', 'tmpf', 'dwpf', 'sknt', 'p01i']` (`-93.6531, 41.5339, 294.00 m`).
   - Wind `sknt` populated on `262/302` lines (`3.0–17.0 kt`, `40` `'M'`), whereas `tmpf`, `dwpf`, and `p01i` contained **`278` `'M'`** tokens on high-frequency 5-minute lines and **`24` hourly rows** (`tmpf = 29.0–47.0 °F`, `dwpf = 24.0–30.0 °F`, `p01i = 0.00 in`, `0` `'T'`).
2. **NOAA NCEI GHCN-Hourly AWS (`GHCNh_AAI0000TNCA_por.psv`, `Range: bytes=0-65535`, `SHA-256 f73c152f...`):**
   - `238` pipe-delimited (`|`) columns; first row (`1942-10-09 12:00Z`, `REINA BEATRIX INTL`, `12.5010, -70.0150`, `18.0 m`): `temperature=29.6 °C` (`Quality_Code='1'`, `Report_Type='SAO-Airway'`, `Source_Code='223'`), `dew_point_temperature=23.0 °C` (`Quality_Code='1'`).
   - Verified `2026` yearly Parquet keys under `hourly/access/by-year/2026/parquet/` (`GHCNh_ACW00011647_2026.parquet`, `463,809 B`).
3. **Operational endpoint quirk (`mesonet.org/data/public/mesonet/mts/`):**
   - While [mesonet.org](https://www.mesonet.org/) and [past data docs](https://www.mesonet.org/index.php/weather/category/past_data_files) returned `HTTP 200`, open directory scraping at `/data/public/mesonet/mts/` (and `2026/12/08/`) returned a `6`-byte HTTP `200` placeholder with `0` `.mts` links; use documented Oklahoma Mesonet acquisition tools/forms rather than HTML index scraping.
4. **Oklahoma Mesonet format walkthrough (`/about/data-descriptions/mdf-mts-files`, `HTTP 200`, December 10, 2026):**
   - Header line `14 2024 5 20 0 0 0` reads as `14` value columns with base time `2024-05-20 00:00 UTC`. A data row `NRMN 116 1205 ...` places that observation at `20:05 UTC`, because `TIME` is minutes after the base.
   - A `TAIR` field of `-996` decodes to "station did not report", **not** `-996 °C`; `-994` is the sentinel that most often survives a careless cast as a plausible value. Format is `Documented` and the parser is verified against a synthetic fixture (see [mesonet and PWS QC suite](references/mesonet-pws-qc-suite.md#verification-performed)); a licensed `.mts` retrieval remains `Replay pending`.
5. **Synoptic credential and QC behaviour (`401`, December 10, 2026):**
   - `https://api.synopticdata.com/v2/stations/latest` without a token returned `401 application/json` with `{"SUMMARY":{"RESPONSE_CODE":2,"RESPONSE_MESSAGE":"Invalid token. Be sure to use a token generated from your API Key, and not the key itself.",...}}`. The failure mode is credential *type*, not a missing account.
   - Because the documented defaults are `qc_remove_data=on` and `qc_flags=off`, an apparently empty variable list usually means the range check removed the data invisibly; re-request with `qc_flags=on` before concluding the station is down.
6. **NYS Mesonet metadata, not sensor error (December 10, 2026):** `/about/data` (`HTTP 200`) publishes a 127-site standard network and 15 sites with documented shadows by time of day. A `SRAD` deficit at `CLAR` before noon is catalogued behavior; flagging it as a failed pyranometer manufactures a false positive.

## Limitations

- Unaspirated or rooftop PWS/CWOP sensors introduce warm daytime bias (`+2` to `+5 °C`) and obstructed wind gusts unless screened against MADIS/mesonet spatial checks.
- IEM ASOS downloads interleave 5-minute 1-min-derived wind updates (holding `'M'` for `tmpf`/`p01i`) with hourly METAR observations; failing to group or filter `'M'` tokens distorts hourly completeness.
- Legacy direct URLs (`ncei.noaa.gov/oa/.../by-year/2026/psv/`, `madis-data.ncep.noaa.gov/madisPublic1/data/point/mesonet/netcdf/`, and `www.wxqa.com`) returned `404` or transport `URLError` on December 8, 2026.
- Oklahoma Mesonet data are **copyrighted** with redistribution prohibited outside the published categories, and its sentinels are network-specific. Applying `-999`/`-996` to another network, or to a variable whose valid range includes those values, silently corrupts the series.
- An `.mts` file's `RAIN` at `0000 UTC` is the previous day's accumulation and frozen precipitation appears only after melt, so winter and day-boundary totals are lower bounds, not measurements.
- NYS Mesonet data are copyrighted with no redistribution, and its format lives in per-sub-network readme PDFs, so the standard-network layout is not a safe assumption for `Profiler` or `Flux` files.
- Synoptic Data responses are provisional and filtered by default; a station can look absent because the range check removed it, and no further QC check runs after a range failure.
- Automated QC thresholds are judgement calls. A buddy check assumes the station's coordinates and elevation are correct, a shield verdict needs an aspirated reference, and a PWS must never serve as that reference.
- West Texas Mesonet stations measure wind at `10 m` over a 100+ county footprint; comparing them with airport or `2 m` records without stating the height difference produces spurious wind bias.
