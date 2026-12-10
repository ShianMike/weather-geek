# METAR RMK section decoding and retrieval

This reference decodes the `RMK` (remarks) section of a METAR or SPECI and gives the operational and historical retrieval routes. Group formats follow the U.S. Federal Meteorological Handbook No. 1 (FMH-1); ICAO-origin reports may carry fewer or local remark groups, so leave unrecognized groups uninterpreted rather than guessing. The body groups that pair with remarks (runway visual range, variable wind direction) are included where the remarks reference them.

## RMK group reference

| Group | Form | Decoding |
| --- | --- | --- |
| Automation type | `AO1` / `AO2` | `AO1`: automated station without a precipitation type discriminator; `AO2`: automated station with one. Absent for human-augmented reports. |
| Sea-level pressure | `SLPxxx` | Tenths of hPa with the leading digits dropped: `xxx >= 500` -> `9xx.x hPa`, `xxx < 500` -> `10xx.x hPa`. The rollover is exact: `SLP500` -> `950.0` and `SLP499` -> `1049.9`, so the representable range is `950.0-1049.9 hPa` (`SLP992` -> `999.2`, `SLP015` -> `1001.5`). `SLPNO` marks it missing. |
| Exact tenths temperature/dewpoint | `TsnTTTsnTdTdTd` | Sign digit (`0` positive, `1` negative) plus tenths of a degree Celsius for temperature and dewpoint: `T02220117` -> temperature `+22.2 C`, dewpoint `+11.7 C`; `T10501075` -> `-5.0 / -7.5 C`. Cross-checks the body whole-degree group (`22/12`). |
| 1-hour precipitation | `Prrrr` | Hundredths of an inch in the past hour. `P0000` means zero or a trace: hundredths cannot express a trace, so use the present-weather code to separate a trace (`-RA`, `DZ`, ...) from dry. `P////` marks missing sensor data. |
| 3-/6-hour precipitation | `6RRRR` | Hundredths of an inch for the past 3 or 6 hours (3-hourly at 0000/0600/1200/1800 UTC, 6-hourly otherwise at those cycles). `6////` marks missing. |
| 24-hour precipitation | `7RRRR` | Hundredths of an inch accumulated over the past 24 hours, reported at the midnight cycle. `7////` marks missing. |
| Peak wind | `PK WND dddff/hhmm` | Direction in whole degrees (`ddd`), speed in knots (`ff`), and the occurrence time in UTC (`hhmm`), e.g. `PK WND 26032/1745` = `260 deg` at `32 kt` at `17:45`. |
| Wind shift | `WSHFT hhmm [FROPA]` | Time of a wind shift, with `FROPA` when attributed to a frontal passage, e.g. `WSHFT 1520 FROPA`. |
| Pressure tendency | `PRESFR` / `PRESRR` | Pressure falling rapidly / rising rapidly. |
| Lightning | `[OCNL|FRQ|CONS] LTG[CG|IC|CC] LOC DIR` | Frequency (`OCNL` occasional, `FRQ` frequent, `CONS` continuous), type (`CG` cloud-to-ground, `IC` in-cloud, `CC` cloud-to-cloud), location (`DSNT` distant, `OHD` overhead, `VCNTY` vicinity, `ALQDS` all quadrants), and cardinal directions (`NE`, `NE-W`, ...). |
| Tornado / funnel cloud | `TORNADO ...` / `FUNNEL CLOUD ...` | Followed by distance in miles and/or cardinal direction, e.g. `FUNNEL CLOUD DSNT SW`, `TORNADO 2 NE`. In the body, `+FC` is a tornado and `FC` a funnel cloud in the present-weather code. |
| Snow depth | `4/sss` | Depth of snow on the ground in whole inches at designated stations at 0000/0600/1200/1800 UTC (Documented, FMH-1). |

Body groups that the remarks complement:

- Runway visual range `Rxx/xxxxFT`, e.g. `R17/6000FT`. `M` before the value means below the reportable minimum (`R28L/M1000FT`), `P` after `V` means above the maximum of a variable range (`...V P1800FT`), `V` separates a variable range, and a trailing letter is the trend: `U` rising, `D` decreasing, `N` no change. `RVRNO` in remarks marks missing RVR.
- Variable wind direction: body `VRB` for direction unresolvable by the sensor, and the variation group `dddffVdddff`, e.g. `190V240` between two directions at least 60 degrees apart.
- Wind estimate: `WND DIR EST` in remarks when the direction is estimated (Documented, FMH-1).

Live samples retrieved `2026-12-10` (endpoint checks below): Manila reported `METAR RPLL 100200Z 11008KT 070V170 9999 FEW025 31/24 Q1014 NOSIG RMK A2994` (body variation group `070V170`; inches-of-mercury altimeter in remarks alongside the body `Q1014`), and the Iowa archive returned `KAMW 080000Z AUTO 22008KT 10SM CLR 03/M02 A3010 RMK T00301020 MADISHF` (exact tenths `+3.0/-2.0 C` agreeing with the body `03/M02`; the trailing `MADISHF` is an unrecognized source flag and is left as-is).

## Retrieval routes

- Operational and recent: NOAA Aviation Weather Center data API, `https://aviationweather.gov/api/data/metar?ids=<ICAO>&format=raw&hours=<N>` for raw reports and `...&format=json` for structured records. Verified `2026-12-10` for `RPLL`: JSON fields include `icaoId`, `receiptTime`, `obsTime` (Unix seconds), `reportTime`, `temp`, `dewp`, `wdir`, `wspd`, `visib`, `altim`, `metarType` (METAR/SPECI), `rawOb` (the full raw report including the RMK section), `lat`, `lon`, and `elev`. Parse `rawOb` for remarks; the structured fields do not carry them. [AWC Data API](https://aviationweather.gov/data/api/) · [AWC product definitions](https://aviationweather.gov/help/data/)
- Historical: Iowa Environmental Mesonet ASOS request service, `https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py?station=<ID>&data=metar&year1=YYYY&month1=MM&day1=DD&year2=YYYY&month2=MM&day2=DD`, returning `station,valid,metar` CSV with the raw report. Verified `2026-12-10` for `KAMW` over 2026-12-08/09, with five-minute reports and intact RMK sections. International stations are served through IEM's per-country network download interface; verify the station's network there before bulk requests.
- Long-term archives: NCEI Integrated Surface Database (ISD) Global Hourly, `https://www.ncei.noaa.gov/access/services/data/v1?dataset=global-hourly&stations=<WMO-ID>&startDate=...&endDate=...&format=csv` (endpoint checked `2026-12-10`: CSV header returned). ISD keeps the raw METAR text in its REM section (Documented, ISD format documentation), so RMK groups survive ingestion; map the station's WMO/ISD identifier first. [NOAA Global Hourly](https://www.ncei.noaa.gov/products/land-based-station/integrated-surface-database)

For TAFs, SIGMETs, and other aviation products, use [aviation weather hazards](../../aviation-weather-hazards/SKILL.md).

## Pure-Python RMK parser

```python
import re

CARDINALS = {"N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE", "S", "SSW",
             "SW", "WSW", "W", "WNW", "NW", "NNW"}
LOC_WORDS = {"DSNT", "OHD", "VCNTY", "ALQDS"} | CARDINALS

def _detail_tokens(toks, j):
    """Consume direction/location/distance tokens after a keyword group."""
    taken = []
    while j < len(toks):
        t = toks[j]
        if (t in LOC_WORDS or re.fullmatch(r"[NSEW]{1,3}(-[NSEW]{1,3})+", t)
                or re.fullmatch(r"\d{1,2}", t)):
            taken.append(t)
            j += 1
        else:
            break
    return taken, j

def parse_rmk(raw):
    """Decode common METAR/SPECI RMK groups (FMH-1 conventions). Pure stdlib."""
    out = {}
    body, _, rmk = raw.partition(" RMK ")
    toks = rmk.split()

    m = re.search(r"\b(AO[12])\b", rmk)
    if m:
        out["automation"] = m.group(1)      # AO1: automated, no precip discriminator; AO2: with

    m = re.search(r"\bSLP(\d{3})\b", rmk)
    if m:
        n = int(m.group(1))                 # tenths of hPa, thousands digit dropped
        out["slp_hpa"] = 900 + n / 10 if n >= 500 else 1000 + n / 10
    elif re.search(r"\bSLPNO\b", rmk):
        out["slp_hpa"] = None               # missing

    m = re.search(r"\bT([01])(\d{3})([01])(\d{3})\b", rmk)
    if m:
        out["temp_c"] = (1 if m.group(1) == "0" else -1) * int(m.group(2)) / 10
        out["dewp_c"] = (1 if m.group(3) == "0" else -1) * int(m.group(4)) / 10

    for tok in toks:                        # 1-h Prrrr / 3-6-h 6RRRR / 24-h 7RRRR
        m = re.fullmatch(r"([P67])(////|\d{4})", tok)
        if m:
            key = {"P": "p01h_in", "6": "p36h_in", "7": "p24h_in"}[m.group(1)]
            g = m.group(2)
            out[key] = None if g == "////" else int(g) / 100

    m = re.search(r"\bPK WND (\d{3})(\d{2,3})(?:/(\d{2,4}))?\b", rmk)
    if m:
        out["peak_wind"] = {"dir_deg": int(m.group(1)), "speed_kt": int(m.group(2)),
                            "time": m.group(3)}

    m = re.search(r"\bWSHFT (\d{2,4})( FROPA)?\b", rmk)
    if m:
        out["wind_shift"] = {"time": m.group(1), "frontal_passage": bool(m.group(2))}

    if re.search(r"\bPRESFR\b", rmk):
        out["pressure_tendency"] = "falling rapidly"
    if re.search(r"\bPRESRR\b", rmk):
        out["pressure_tendency"] = "rising rapidly"

    out["rvr"] = []
    for m in re.finditer(r"\bR(\d{2}[LCR]?)/(M?)(\d{4})(?:V(P?)(\d{4}))?FT([UDN])?\b", body):
        out["rvr"].append({"runway": m.group(1), "rvr_ft": int(m.group(3)),
                           "below_min": m.group(2) == "M",
                           "var_ft": int(m.group(5)) if m.group(5) else None,
                           "above_max": (m.group(4) or "") == "P",
                           "trend": {"U": "rising", "D": "decreasing",
                                     "N": "no change"}.get(m.group(6))})

    out["lightning"], out["convective"] = [], []
    i = 0
    while i < len(toks):
        t = toks[i]
        if t in ("OCNL", "FRQ", "CONS") and i + 1 < len(toks) and toks[i + 1].startswith("LTG"):
            t = toks[i + 1]                               # frequency + LTG type + location
            seq = [toks[i]] + ([t[3:]] if len(t) > 3 else [])
            tail, i = _detail_tokens(toks, i + 2)
            out["lightning"].append(" ".join(seq + tail))
            continue
        if t.startswith("LTG"):
            seq = [t[3:]] if len(t) > 3 else []          # LTGCG / LTGIC / LTGCC
            tail, i = _detail_tokens(toks, i + 1)
            out["lightning"].append(" ".join(seq + tail))
            continue
        if t in ("TORNADO", "FUNNEL"):
            kind = "TORNADO" if t == "TORNADO" else "FUNNEL CLOUD"
            j = i + 1
            if t == "FUNNEL" and j < len(toks) and toks[j] == "CLOUD":
                j += 1
            tail, j = _detail_tokens(toks, j)
            out["convective"].append({"type": kind, "detail": " ".join(tail)})
            i = j
            continue
        i += 1
    return out
```

Deterministic local checks (`2026-12-10`, no external data): synthetic-but-canonical samples exercising every group above, including the exact SLP rollover (`SLP500` -> `950.0`, `SLP499` -> `1049.9`, `SLP992` -> `999.2`, `SLP015` -> `1001.5`), negative tenths (`T10501075` -> `-5.0/-7.5 C`), trace-versus-missing precipitation (`P0000` decodes as `0.00` in; `6////`/`7////` as missing), `PK WND 26032/1745`, `WSHFT 1520 FROPA`, `OCNL LTGCG DSNT NW`, `R28L/M1000VP1800FT`, and `FUNNEL CLOUD DSNT SW`. Example run:

```python
>>> parse_rmk("KOKC 101753Z AUTO 22015G25KT 190V240 1/2SM R17/6000FT -TSRA BR "
...           "BKN010 OVC020 22/12 A2992 RMK AO2 PK WND 26032/1745 WSHFT 1710 "
...           "SLP013 T02220117 P0012 60002 70042 PRESRR LTG DSNT NE")
{'automation': 'AO2', 'slp_hpa': 1001.3, 'temp_c': 22.2, 'dewp_c': 11.7,
 'p01h_in': 0.12, 'p36h_in': 0.02, 'p24h_in': 0.42,
 'peak_wind': {'dir_deg': 260, 'speed_kt': 32, 'time': '1745'},
 'wind_shift': {'time': '1710', 'frontal_passage': False},
 'pressure_tendency': 'rising rapidly',
 'rvr': [{'runway': '17', 'rvr_ft': 6000, 'below_min': False, 'var_ft': None,
          'above_max': False, 'trend': None}],
 'lightning': ['DSNT NE'], 'convective': []}
```

## Evidence

| Item | Level |
| --- | --- |
| AWC API raw and JSON responses for `RPLL` (live report with `RMK A2994`, JSON field names) | Endpoint checked `2026-12-10` |
| IEM `asos.py` CSV for `KAMW` (five-minute cadence, intact `RMK T00301020`) | Endpoint checked `2026-12-10` |
| NCEI ISD Global Hourly data service (CSV response) | Endpoint checked `2026-12-10`; REM raw-text preservation Documented |
| Group formats and decodings (FMH-1 conventions) | Documented (FMH-1; AWC product definitions) |
| `parse_rmk` behavior & toolkit `metar-rmk` live/offline checks | **Verified (`2026-12-10T04:13–04:16Z`):** Live AWC reports (`KJFK 100351Z RMK AO2 SLP192 T00611011`, `KOKC 100352Z RMK AO2 SLP204 T00830000`, `KORD 100351Z RMK AO2 SLP128 T00281011 $`, `RPLL 100400Z RMK A2991`) + archived IEM `KAMW` (`090005Z RMK T10001010 MADISHF`, `307` rows) decoded cleanly (`HTTP 200`). |
