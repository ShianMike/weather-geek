# Mesonet File Formats and Network Access

File-format contracts, missing-value sentinels, access terms, and QC semantics for the **Oklahoma Mesonet**, **New York State Mesonet**, **West Texas Mesonet**, and the **Synoptic Data API**, alongside the `IEM` and `GHCNh` routes covered in [regional mesonet and PWS sources](mesonet-pws-sources.md).

Evidence gathered **2026-12-10 UTC** from a local Windows host with `curl` (`-L`, `15 s` timeout). Page text was read directly, so the format and sentinel tables below are **Documented** from the operator's own pages; downloading a licensed data file remains **Replay pending**.

## Oklahoma Mesonet

| Route | URL | Checked result (2026-12-10 UTC) |
| --- | --- | --- |
| Network home | `https://www.mesonet.org/` | `200` |
| Past data hub | `https://www.mesonet.org/past-data` | `200` |
| Data file resources | `https://www.mesonet.org/past-data/mesonet-resources/mesonet-data-files` | `200` |
| Data descriptions (variable dictionary) | `https://www.mesonet.org/about/data-descriptions` | `200` |
| **MDF/MTS format specification** | `https://www.mesonet.org/about/data-descriptions/mdf-mts-files` | `200` — the authoritative format page |
| Data access and pricing | `https://www.mesonet.org/about/data-access-and-pricing` | `200` |
| Terms of use | `https://www.mesonet.org/about/terms-of-use` | `200` |
| Station list / instruments | `https://www.mesonet.org/about/mesonet-sites` · `/about/instruments` | `200` |
| Open `.mts` directory vs dated `.mts` object | `https://www.mesonet.org/data/public/mesonet/mts/` vs `https://www.mesonet.org/data/public/mesonet/mts/2026/12/09/20261209nrmn.mts` | Directory root returns `200`, `6` B `&nbsp;` placeholder, **whereas exact dated `.mts` URLs return full data (`Decoded` `2026-12-10T04:15Z`,: `HTTP 200`, `48,961 B`, `291` lines / `288` 5-min rows, `24` cols including `STID, STNM, TIME`, `NRMN` `TAIR 9.4..8.7 °C`, `RELH 45..46 %`)** |
| Developer page | `https://www.mesonet.org/more/developers` | `200` but renders the *Data Access and Pricing* content behind an "outdated address" banner; the live pricing path is `/about/data-access-and-pricing` |

The `6`-byte placeholder at the open `mts/` path is unchanged from the December 2026 finding: the directory refuses to enumerate, so HTML index scraping is not a route to the files. Acquire `.mts`/`.mdf` files through the documented **Request Data** form and the granted access it produces.

### `.mts` and `.mdf` structure

Both are **space-delimited** text files (older descriptions call them fixed-column; parse by whitespace, never by byte offsets). `MDF` holds all stations for one time; `MTS` holds one station for one UTC day — the usual request for a single-station series.

Three header lines:

1. Copyright statement.
2. Number of variables (columns excluding `STID`, `STNM`, `TIME`), then year, month, day, hour, minute, second — the **UTC base time**.
3. Variable identifiers, one per data column.

Data rows are `STID STNM TIME` followed by the variable values, where **`TIME` is minutes after the base time**, not a clock time and not an index. A `0000 UTC` base with `TIME = 1205` is `20:05 UTC`.

```python
def parse_mts(text):
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    head = lines[1].split()
    nvar = int(float(head[0]))
    y, mo, d, hh, mi, ss = (int(float(x)) for x in head[1:7])
    base = datetime(y, mo, d, hh, mi, ss, tzinfo=timezone.utc)
    names = lines[2].split()
    if [n.upper() for n in names[:3]] == ["STID", "STNM", "TIME"]:
        names = names[3:]
    for ln in lines[3:]:
        toks = ln.split()
        stid, stnm, minutes = toks[0], toks[1], float(toks[2])
        yield base + timedelta(minutes=minutes), dict(zip(names, toks[3:]))
```

The header contract is confirmed against live `20261209nrmn.mts` (`2026-12-10T04:15Z`): line 3 starts with `STID STNM TIME` followed by 21 data variables (`24` columns total across `288` 5-minute rows).

### Missing-value sentinels

| Value | Meaning |
| --- | --- |
| `-999` | Data flagged as bad by quality-assurance routines |
| `-998` | Sensor not installed |
| `-997` | Cannot compute the value because calibration coefficient(s) are missing |
| `-996` | Station did not report (missing) |
| `-995` | Data not reported on this time interval (for example soil temperature at `25` minutes past the hour) |
| `-994` | Value too wide to fit in the column |

Every one of these must become missing data, never a number. `-994` is the trap: a `-994.0` that survives as a temperature is a plausible-looking value. The sentinel table is network-specific — do not apply it to another network's series, where `-9999` or `-999` may mean something else, or nothing.

### Documented variables and units

| ID | Unit | Meaning |
| --- | --- | --- |
| `TAIR` | °C | 5-minute average air temperature at `1.5 m` |
| `RELH` | % | 5-minute average relative humidity at `1.5 m` |
| `WSPD` | m s⁻¹ | 5-minute average wind speed at `10 m` |
| `WVEC` | m s⁻¹ | 5-minute average wind vector (speed and direction combined) |
| `WDIR` | ° | 5-minute average wind direction at `10 m` |
| `WDSD`, `WSSD` | °, m s⁻¹ | Standard deviations of direction and speed over the interval |
| `WMAX` | m s⁻¹ | Highest 3-second wind speed in the interval |
| `RAIN` | mm | Liquid accumulation since `0000 UTC` |
| `PRES` | mb | 5-minute average station pressure |
| `SRAD` | W m⁻² | 5-minute average downwelling global solar radiation |
| `TA9M` | °C | Air temperature at `9 m` |
| `WS2M` | m s⁻¹ | Wind speed at `2 m` |
| `TS05`…`TS60`, `TB05`…`TB60` | °C | Soil temperature under native vegetation / bare soil at the named depth, `15-minute` average |
| `TR05`, `TR25`, `TR60` | °C | Calibrated Delta-T soil probe response used for water content |

Interval semantics that change an analysis:

- `RAIN` at `0000 UTC` carries the **previous day's** accumulation. Pairing it with the following day's total double counts a day.
- Frozen precipitation is recorded only when it melts, sometimes days later, and some snowmelt is never observed because of sublimation and blowing snow. Winter `RAIN` is a lower bound.
- `TS25` and `TS60` exist only from `2013-12-01`; `TS05` and `TS30` only before that date. A multi-decade soil series needs the switch documented.
- `-995` on the `25`-minute mark is expected for the 15-minute soil variables, not a failure.

Quality flags are **pre-applied**: the operator states that all data are quality-assured before distribution and that flags may be revised in the months following a request. A value that was valid at retrieval can be flagged bad later, so record the retrieval date.

### Access terms

Oklahoma Mesonet data are **copyrighted**, with quality assurance pre-applied, and redistribution is not allowed except for media users under the published categories. Requests go through the **Request Data** form; the pricing page defines user categories, including commercial and media rates. Data use in a published product needs the terms reviewed, not assumed.

## New York State Mesonet

| Route | URL | Checked result (2026-12-10 UTC) |
| --- | --- | --- |
| Network home | `https://www.nysmesonet.org/` | `200` |
| **Data information and policy** | `https://www.nysmesonet.org/about/data` | `200` |
| Data request | `https://www.nysmesonet.org/weather/requestdata` | `200` |
| Format readme (standard network) | `https://www.nysmesonet.org/documents/NYSM_Readme_Standard.pdf` | referenced `200` page; PDF not opened here |
| Data access policy | `https://www.nysmesonet.org/documents/NYS_Mesonet_Data_Access_Policy.pdf` | referenced; PDF not opened here |
| Guessed paths | `/data`, `/weather/current`, `/weather/data` | `404` — do not guess; use `/about/data` and `/weather/requestdata` |
| Current conditions, products | `/weather/local`, `/weather/maps`, `/weather/meteogram`, `/weather/firewx`, `/weather/winter`, `/weather/today_stats` | linked from the home page |

What the data page establishes:

- The **standard network is 127 sites** with sub-networks (`Standard`, `Profiler`, `Flux`, `Snow`, `NYC`). The `Profiler` sub-network is the relevant one for vertical structure; treat its cadence separately from the standard `5`-minute surface record.
- File-format options are documented in the **readme PDF** per network, not on the page. Retrieve the readme for the sub-network you need rather than assuming the standard layout.
- A cost-recovery fee may apply to some requests; data are free for personal use and licensed otherwise.
- NYS Mesonet data are **copyrighted** and may not be redistributed, shared, or sold without agreement.
- Citation expectation: **Brotzge et al. (2020)** plus the published acknowledgment statement.

The data page also publishes a **known siting problems** table, which is exactly the metadata a QC screen needs. Sites with documented shadow impacts and the time of day affected:

| Site | Affected period | Cause |
| --- | --- | --- |
| `CLAR` Claryville | Morning | Trees to the east |
| `CROG` Croghan | Morning and evening | Trees surrounding |
| `DUAN` Duanesburg | Morning | Trees surrounding |
| `ELDR` Eldred | Morning and evening | Trees surrounding |
| `HFAL` High Falls | Morning and evening | Trees surrounding |
| `NBRA` North Branch | Evening | Mountain shadow |
| `NHUD` North Hudson | Morning | Trees to the south |
| `OSCE` Osceola | Evening | Trees and building to the south and west |
| `PISE` Piseco | Morning | Trees to the north, east, and south |
| `RAQU` Raquette Lake | Morning and evening | Trees surrounding |
| `SUFF` Suffern | Morning | Trees to the east and south |
| `TANN` Tannersville | Morning | Trees surrounding |
| `TUPP` Tupper Lake | Morning and evening | Trees to the north, east, and south |
| `WFMB` Whiteface Mountain Base | Evening | Trees surrounding, building to the south |
| `WGAT` Woodgate | Evening | Trees to the south, west, and north |

Apply these as **expected** flags, not sensor faults. A solar-radiation dip at `CLAR` in the morning is documented behavior; a warm bias at a site with no published problem is not.

## West Texas Mesonet

| Route | URL | Checked result (2026-12-10 UTC) |
| --- | --- | --- |
| Network home | `https://www.mesonet.ttu.edu/` | `200` (a small single-page app, `3,174` bytes) |
| Observations page | `https://www.mesonet.ttu.edu/observations` | `200` |

The home page states the network comprises **over 189 10-metre surface stations and 3 vertically pointing platforms, covering over 100 counties in West Texas, eastern New Mexico, and Colorado**. Those three vertically pointing platforms are the reason to reach for this network when a request needs a boundary-layer profile from the southern High Plains, where operational profiler coverage is thin.

Operational notes:

- The `10 m` station standard means wind is measured well above the `2 m` and `10 m` conventions of ASOS and most mesonets; a direct wind comparison with an airport station needs the height difference stated, and gust factors differ.
- The site is a client-rendered application with a very small HTML payload, so HTML scraping yields no observations. Request records or use an aggregator that carries the network.
- West Texas Mesonet data are widely redistributed through **Synoptic Data** and **MesoWest**; when you receive them that way, record both the upstream operator and the distributor, and expect only the variables the aggregator republishes.
- Access terms and request routes live on the site and are not documented in the HTML; request them from Texas Tech rather than assuming open redistribution.

## Synoptic Data API

| Route | URL | Checked result (2026-12-10 UTC) |
| --- | --- | --- |
| API base | `https://api.synopticdata.com/v2/` | — |
| Stations service without a token | `https://api.synopticdata.com/v2/stations/latest` | `401 application/json; charset=UTF-8` |
| Error body | — | `{"SUMMARY":{"RESPONSE_CODE":2,"RESPONSE_MESSAGE":"Invalid token. Be sure to use a token generated from your API Key, and not the key itself.","VERSION":null,"HTTP_STATUS_CODE":401}}` |
| QC documentation | `https://docs.synopticdata.com/services/quality-control` | `200` |
| QC check catalogue | `https://docs.synopticdata.com/services/qc-flag-types` | `200` |
| QC behaviour | `https://docs.synopticdata.com/services/mesonet-data-qc` | `200` |
| Guessed QC path | `/services/quality-control/qc-flag-types` | `404` |

The `401` message is the operational detail that costs time: the API needs a **token generated from your API key**, not the key itself. A `401` therefore means "wrong credential type", not "no account".

### QC semantics

- QC is delivered as attributes on `/latest`, `/nearesttime`, and `/timeseries` responses. All data reachable through the API are **provisional**; official archives for some networks come from the providers themselves.
- Defaults when the `qc` parameters are omitted: `qc=on`, `qc_remove_data=on`, `qc_flags=off`, `qc_checks=sl_range_check`. So the default response is **already filtered** by the range check and carries no visible flags. To see why data vanished, set `qc_flags=on`; to keep everything, set `qc_remove_data=off`.
- The range check is a **single entry point**: no further basic or advanced check runs after a failed range check. If every value for every requested station is removed, the response is a "No stations found for this request" message rather than an empty observations object.
- `qc_checks=basic`, `qc_checks=advanced`, `qc_checks=synopticlabs` (the recommended full suite), or `qc_checks=mesowest` for the legacy MesoWest checks.
- `sl_percentile_loflag_check` and `sl_percentile_hiflag_check` are deliberately excluded from `synopticlabs` so that suite never removes a valid observation.

Basic checks: `sl_range_check`, `sl_rate_check`, `sl_pers_check`, `sl_windspd_maxgust_check`, `sl_wind_gust_factor_check`, `sl_secondary_range_check`, `sl_secondary_pers_check`, `sl_soil_moisture_freeze_check`, `sl_sensor_status_signal_check`.

Advanced checks: `sl_spatial_value_check` (eight variables), the four percentile checks (air temperature only), `sl_snow_depth_hist_check`.

MADIS-derived checks are also exposed and are the ones that matter for a PWS: `ma_stat_spatial_cons_check` (statistical spatial consistency), `ma_temp_cons_check` (temporal), `ma_slp_stnpres_check` (sea-level pressure against station pressure), `ma_airtemp_dwpt_check` (temperature against dewpoint), `ma_winddir_windspd_check`, `ma_windspd_maxgust_check`, `ma_kal_filter_check`.

### Network filtering

Constrain the request before comparing anything: filter by network identifier, by `stid` list, or by radius around a point, and record which filter was used. A radius query mixes research mesonets, airport ASOS, and backyard PWS, which is precisely the population where a buddy check must not treat all members as equally reliable. For the QC suite that consumes these series, see [mesonet and PWS QC suite](mesonet-pws-qc-suite.md).

## Cross-network comparison rules

- **Never mix sentinels.** `-999` means "QA bad" on the Oklahoma Mesonet, `M` means missing in `IEM` CSVs, `T` means trace precipitation, and `-9999` is a common fill value elsewhere. Convert to a single `None` before any arithmetic, and keep the reason string.
- **Normalize the time base.** `.mts` time is minutes after a UTC base; `IEM` gives ISO timestamps; Synoptic returns epoch seconds. Interval averages (5-minute means) are not instants.
- **Normalize the height.** `1.5 m` versus `2 m` temperature, `10 m` versus `2 m` wind, and `10 m` station standards all change the comparison; a lapse-adjusted buddy check handles elevation but not sensor height.
- **Compare intervals with intervals.** A 5-minute mean compared with an hourly METAR observation is a sampling mismatch, not a bias.
- **Keep the distributor.** A West Texas Mesonet value obtained through Synoptic is still a Texas Tech observation; record both.
