# WMO Alphanumeric FM Codes (`FM 12`, `FM 13`, `FM 18`, `FM 35`)

Reference tables, encoding pitfalls, delivery routes, and an executed pure-Python `FM 12` / `FM 35` decoder based on WMO Manual on Codes (WMO-No. 306, Vol. I.1).

## Delivery Routes

| Provider / Route | Coverage & Code Forms | Access & Auth | Verification Status (`2026-12-10`) | Key Notes |
| --- | --- | --- | --- | --- |
| **WMO WIS2 Global Broker & Caches** | Global BUFR4 (`FM 94`), migrating away from TAC; surface SYNOP & upper-air TEMP | Keyless MQTT over WebSockets (`globalbroker.meteo.fr:443/mqtt`, `everyone`/`everyone`), HTTPS cache links | `Documented, Replay pending` | See [BUFR tables and ecCodes](bufr-tables-and-eccodes.md) for topic hierarchy and SHA-512 deduplication. |
| **NOAA NWS TGFTP (`tgftp.nws.noaa.gov`)** | Global GTS bulletins: `AAXX` (`FM 12`), `BBXX` (`FM 13`), `TTAA`/`TTBB` (`FM 35`), BUFR (`SL.us008001/DF.bf/`) | Keyless HTTPS/FTP (`https://tgftp.nws.noaa.gov/data/raw/` and `.../SL.us008001/`) | `Documented, Replay pending` | Raw WMO headers (`sm*`, `si*`, `sn*`, `us*`) aggregate multiple reports per text file; split on `=` report terminators. |
| **OGIMET (`ogimet.com`)** | Global archived TAC SYNOP (`AAXX`), SHIP (`BBXX`), TEMP (`TTAA`/`TTBB`), BUOY (`ZZYY`) | Keyless HTTP GET (`https://www.ogimet.com/cgi-bin/getsynop`, `.../getbuoy`, `.../gettemp`) | `Documented, Replay pending` | Parameters: `begin=YYYYMMDDHHmm`, `end=YYYYMMDDHHmm`, `state`/`block`/`wmo`; strictly rate-limited (pause several seconds between calls). |
| **ECCC MSC Datamart (`dd.weather.gc.ca`)** | Canadian & North American surface/marine/upper-air obs in TAC & BUFR | Keyless HTTPS (`https://dd.weather.gc.ca/observations/swob-ml/`, `.../xml/`, GTS bulletins) + AMQP notification feed | `Documented, Replay pending` | Rolling 24–72 h operational retention; SWOB-ML XML complements legacy SYNOP/BUFR streams. |

---

## `FM 12` SYNOP (`AAXX`) Structure and Decoding Rules

Standard layout: `AAXX YYGGiw IIiii iRiXhVV Nddff [00fff] 1snTTT 2snTdTdTd|29UUU 3P0P0P0P0 4PPPP|4a3hhh 5appp 6RRRtR 7wwW1W2|7wawaWa1Wa2 8NhCLCMCH [333 ...] [555 ...] =`

### Critical Indicators (`YYGGiw`, `iRiXhVV`, `Nddff`)

- **`iw` wind indicator** (last digit of `YYGGiw`):
  - `0` = `m s⁻¹` estimated, `1` = `m s⁻¹` anemometer, `3` = `kt` estimated, `4` = `kt` anemometer (`/` = wind missing).
- **`iR` precipitation inclusion indicator** (first digit of `iRiXhVV`):
  - `0`: Group `6RRRtR` in both Section 1 and Section 3.
  - `1`: Group `6RRRtR` in Section 1 only.
  - `2`: Group `6RRRtR` in Section 3 only.
  - `3`: Group `6RRRtR` **omitted because no precipitation occurred** (`0.0 mm`, dry).
  - `4`: Group `6RRRtR` **omitted because data are missing / not observed** (never record as `0.0 mm`).
- **`iX` station type & weather group flag** (second digit of `iRiXhVV`):
  - `1–3`: Manned station (`1` = `7wwW1W2` included; `2`/`3` = omitted). Present weather `ww` uses **Table 4677**; past weather `W1W2` uses **Table 4561**.
  - `4–7`: Automated station (`4`/`7` = `7wawaWa1Wa2` included; `5`/`6` = omitted). Present weather `wawa` uses **Table 4680**; `Wa1Wa2` uses **Table 4531**. Do not decode `wawa` with the manned table.
- **`Nddff` and `00fff` wind overflow**:
  - `N`: total sky cover in oktas (`0–8`, `9` = sky obscured by fog/dust/smoke, `/` = missing).
  - `dd`: wind direction in tens of degrees (`00` = calm, `01–36` = `10°–360°`, `99` = variable, `//` = missing).
  - `ff`: 2-digit speed (`00–98`). When speed `>= 99` units, code `ff = 99` and immediately follow with `00fff` (e.g., `02799 00112` = `270°` at `112`).

### Temperature, Dew Point, and Pressure Rollover

- **`1snTTT` and `2snTdTdTd`**:
  - `sn = 0` -> positive or zero (`+TTT / 10.0` °C); `sn = 1` -> negative (`-TTT / 10.0` °C).
  - If humidity is reported as `29UUU` (`sn = 9` in the `2`-group), `UUU` is relative humidity (`%`, `001–100`); dew point was not directly reported.
- **`3P0P0P0P0` (station pressure) & `4PPPP` (MSLP) rollover across `950.0–1049.9 hPa`**:
  - WMO drops the leading `1` whenever pressure is `>= 1000.0 hPa`, encoding tenths of hPa in 4 digits:
    - `0182` -> `1018.2 hPa`
    - `0499` -> `1049.9 hPa`
    - `9500` -> `950.0 hPa`
    - `9724` -> `972.4 hPa`
  - Standard inversion rule for sea-level / low-elevation pressures (`500.0–1049.9 hPa`): `p = (10000 + raw) / 10.0 if raw < 5000 else raw / 10.0`.
  - **Pitfalls**:
    1. **Extreme high-altitude `3P0P0P0P0` (`< 500.0 hPa`)**: Mountain observatories above `~5,500 m` have true station pressures below `500 hPa` (e.g., `4850` = `485.0 hPa`, NOT `1485.0 hPa`). Gate `+1000.0 hPa` by station elevation or `4a3hhh`.
    2. **`4a3hhh` instead of `4PPPP`**: High-elevation stations report geopotential height `hhh` (gpm) of a nearby standard isobaric surface `a3` (`1`=1000 hPa, `2`=925 hPa, `5`=500 hPa, `7`=700 hPa, `8`=850 hPa). Check station metadata before decoding `41xxx`/`42xxx`/`45xxx`/`47xxx`/`48xxx` as MSLP (noting also that an extreme tropical cyclone at `885.0 hPa` encodes as `48850` at sea level).

### Barometric Tendency (`5appp`) and Precipitation (`6RRRtR`, `7R24R24R24R24`)

- **`5appp`** (3-hour pressure change magnitude `ppp / 10.0` hPa):
  - `a in {0, 1, 2, 3}` -> net **positive** (`+ppp/10` hPa; increasing then decreasing higher, increasing then steady, steady/unsteady increase, decreasing/steady then increasing higher).
  - `a == 4` -> steady (`0.0` hPa, `ppp = 000`).
  - `a in {5, 6, 7, 8}` -> net **negative** (`-ppp/10` hPa; decreasing then increasing lower, decreasing then steady, steady/unsteady decrease, steady/increasing then decreasing lower).
- **`6RRRtR`** (WMO Code Table 3590 for `RRR`, Table 4019 for `tR`):
  - `000`: `0.0 mm` (rare; usually omitted via `iR=3`).
  - `001–988`: Whole millimeters (`1–988 mm`).
  - `989`: **`989 mm` or more** (right-censored upper bound; flag `capped=True`).
  - `990`: **Trace** (`< 0.05 mm`, non-zero trace — never decode as `990 mm` or missing).
  - `991–999`: **Tenths of a millimeter** (`0.1–0.9 mm` via `(RRR - 990) * 0.1`).
  - `tR` duration codes: `1`=6 h, `2`=12 h, `3`=18 h, `4`=24 h, `5`=1 h, `6`=2 h, `7`=3 h, `8`=9 h, `9`=15 h, `/` = unknown/regional.
- **Section 3 (`333`)**: `1snTxTxTx` (period max T), `2snTnTnTn` (period min T), `6RRRtR` (supplementary precip), `7R24R24R24R24` (24-h precip in tenths of mm: `0000–9997` = `0.0–999.7 mm`, `9998` = `>= 999.8 mm`, **`9999` = Trace**), `9SpSpspsp` (special phenomena).

---

## `FM 13` SHIP (`BBXX`) and `FM 18` BUOY (`ZZYY`)

| Form | Header & Location Group | Key Marine Sections & Pitfalls |
| --- | --- | --- |
| **`FM 13` SHIP** | `BBXX D....D YYGGiw 99LaLaLa QcLoLoLoLo` (`LaLaLa` & `LoLoLoLo` in tenths of degrees; `Qc` quadrant: `1=NE`, `3=SE`, `5=SW`, `7=NW`) | Drops `3P0P0P0P0`; adds Section 2 (`222Dsvs`: ship course `Ds` & speed `vs`), `0ssTwTwTw` (SST; `ss` even `0/2/4/6` = `+`, odd `1/3/5/7` = `-`, pairing intake/bucket/hull/other sensor type), `2PwPwHwHw` (wind wave period `s` & height in **half-meters** `HwHw * 0.5 m`), `3dw1dw1dw2dw2` (swell directions), `4Pw1Pw1Hw1Hw1` / `5Pw2Pw2Hw2Hw2` (swell waves), `6IsEsEsRs` (ice accretion), `8swTbTbTb` (wet-bulb). |
| **`FM 18` BUOY** | `ZZYY A1bwmbnbnb YYMMJ GGgg/ QcLaLaLaLaLa LoLoLoLoLoLo` (`A1` WMO region, `bw` subregion, `nbnbnb` buoy ID; `YYMMJ` day/month/last-digit-of-year; `GGgg/` UTC hour/min; lat/lon in **thousandths of degrees**) | `111QdQx` starts meteorological section (`Qd` data quality, `Qx` position/platform quality); `222QdQx` starts SST/wave section (`0snTwTwTw`, `2PwPwHwHw`, `20PwaPwaPwa` / `21HwaHwaHwa` tenths-of-s/m); `333Qd1Qd2` starts subsurface T/S & current profiles (`8887k2` depth/T/S groups); `444` carries engineering/drogue QC. Always mask failed `Qd`/`Qx` before using drifting-buoy pressures in synoptic analyses. |

---

## `FM 35` TEMP (`TTAA`/`TTBB`) and `FM 32` PILOT (`PPBB`)

Standard upper-air bulletins split into parts `A` (mandatory levels `<= 100 hPa`: `TTAA`), `B` (significant levels `<= 100 hPa`: `TTBB` + `21212` winds; `PPBB` height winds), `C` (mandatory `> 100 hPa`: `TTCC`), and `D` (significant `> 100 hPa`: `TTDD` / `PPDD`).

- **Header `MiMiMjMj YYGGid`**: Adding `50` to `YY` (`YY > 50`) signals wind speeds in **knots** (`kt`); otherwise speeds are in `m s⁻¹`. `id` is the highest mandatory level with wind data (`/` if none).
- **`TTAA` mandatory level indicators (`PPhhh`)**: `99PPP` (surface pressure, last 3 digits so `< 500 -> +1000` rule for `950–1049 hPa`), `00` (`1000 hPa`), `92` (`925 hPa`), `85` (`850 hPa`), `70` (`700 hPa`), `50` (`500 hPa`), `40` (`400 hPa`), `30` (`300 hPa`), `25` (`250 hPa`), `20` (`200 hPa`), `15` (`150 hPa`), `10` (`100 hPa`). Height `hhh` adds `5000` m or `10000` m above `500 hPa` (`1000`/`925`/`850` wrap negatives via `+500` offset below `0 gpm`).
- **`TTTDD` temperature & dew-point depression**:
  - `TTT` is temperature magnitude in tenths of °C; if the tenths digit (`TTT[2]`) is **odd**, temperature is **negative** (`< 0 °C`); if **even**, temperature is **positive/zero** (`>= 0 °C`). Example: `145` -> `-14.5 °C`; `024` -> `+2.4 °C`.
  - `DD <= 50`: dew-point depression is `DD / 10.0` °C (`0.0–5.0 °C`).
  - `DD >= 56`: dew-point depression is `DD - 50` whole °C (`6–49 °C`, e.g., `56` -> `6 °C`; codes `51–55` are unassigned).
- **`ddfff` wind group (contrast with `FM 12` and `FM 37`)**:
  - In `FM 35` TEMP and `FM 32` PILOT, `dd` is tens of degrees (`00–36`) and `fff` is 3-digit speed. Directions are rounded to the nearest `5°`; when direction ends in `5°`, **`500` is added to `fff`** (e.g., `24515` -> `245° / 15`; `24610` -> `245° / 110`).
  - Contrast: `FM 12` SYNOP `Nddff` uses `ff=99` + `00fff` for `>= 99`, whereas Hurricane Hunter `FM 37` TEMP DROP `dddff` adds `500` to `ddd` (`73045` -> `230° / 145 kt`) — see [tropical cyclone aircraft recon](../../tropical-cyclone-aircraft-recon/SKILL.md).
- **`PPBB` (`FM 32` / TEMP wind-by-height) `9tnu1u2u3` groups**:
  - `9` (or `8` in some 500-m / 1000-ft regional variants) marks an altitude index group: `tn` = tens of thousands of feet (or `3,000 m` block index), and `u1`, `u2`, `u3` = units digits (`0–9`, or `/` to skip) assigning the next up to three `ddfff` wind groups to `1000 ft` (`300 m`) increments (`91246` -> `12,000 ft`, `14,000 ft`, `16,000 ft` or `3,600 m`, `4,200 m`, `4,800 m`, per regional Table 3845/national coding practice). Verify unit (`300 m` vs `1,000 ft`) from WMO region/station rules before interpolating to pressure.

---

## Pure-Python `FM 12` SYNOP Decoder and `FM 35` Helpers

Executed and verified locally on `2026-12-10` under `Python 3.14.0` (standard library only).

```python
def _signed_tenths(digits: str) -> float | None:
    """Decode snTTT / snTdTdTd / snTxTxTx ('0' = +, '1' = -, '/' = missing)."""
    if "/" in digits or len(digits) != 4:
        return None
    sign = -1.0 if digits[0] == "1" else 1.0
    return sign * (int(digits[1:]) / 10.0)


def _rollover_pressure_hpa(digits: str, high_station: bool = False) -> float | None:
    """Decode 4-digit pressure across 950.0-1049.9 hPa (with <500 hPa mountain guard)."""
    if "/" in digits or len(digits) != 4:
        return None
    raw = int(digits)
    if high_station and raw >= 4000:
        return raw / 10.0
    return (10000 + raw) / 10.0 if raw < 5000 else raw / 10.0


def _decode_precip_6(group: str) -> dict:
    """Decode WMO 6RRRtR (Table 3590: 990=trace, 991-999=0.1-0.9 mm, 989=>=989 mm)."""
    rrr_s, tr_s = group[1:4], group[4]
    tr_hours = {"1": 6, "2": 12, "3": 18, "4": 24, "5": 1, "6": 2, "7": 3, "8": 9, "9": 15}
    duration_h = tr_hours.get(tr_s)
    if "/" in rrr_s:
        return {"precip_mm": None, "trace": False, "capped": False, "duration_h": duration_h, "raw": group}
    rrr = int(rrr_s)
    if rrr == 990:
        return {"precip_mm": 0.0, "trace": True, "capped": False, "duration_h": duration_h, "raw": group}
    if 991 <= rrr <= 999:
        return {"precip_mm": round((rrr - 990) * 0.1, 1), "trace": False, "capped": False, "duration_h": duration_h, "raw": group}
    if rrr == 989:
        return {"precip_mm": 989.0, "trace": False, "capped": True, "duration_h": duration_h, "raw": group}
    return {"precip_mm": float(rrr), "trace": False, "capped": False, "duration_h": duration_h, "raw": group}


def _decode_tendency_5(group: str) -> dict:
    """Decode 5appp 3-hour barometric tendency (characteristic a sets sign)."""
    a_ch, ppp_s = group[1], group[2:5]
    if a_ch == "/" or "/" in ppp_s:
        return {"characteristic": None, "tendency_3h_hpa": None}
    a = int(a_ch)
    mag = int(ppp_s) / 10.0
    signed = mag if a in (0, 1, 2, 3) else (0.0 if a == 4 else -mag)
    return {"characteristic": a, "tendency_3h_hpa": signed}


def decode_fm12_synop(report: str, high_station: bool = False) -> dict:
    """Decode Section 0, Section 1, and core Section 3 groups of a WMO FM 12 AAXX message."""
    tokens = report.strip().rstrip("=").split()
    if len(tokens) < 5 or tokens[0] != "AAXX":
        raise ValueError(f"Expected AAXX FM 12 header, got {report!r}")

    yyggw, station, irixhvv, nddff = tokens[1:5]
    iw_map = {"0": ("m/s", "estimated"), "1": ("m/s", "anemometer"), "3": ("kt", "estimated"), "4": ("kt", "anemometer")}
    wind_unit, wind_method = iw_map.get(yyggw[4], (None, None))
    ir = int(irixhvv[0]) if irixhvv[0].isdigit() else None
    ix = int(irixhvv[1]) if irixhvv[1].isdigit() else None

    out = {
        "station": station,
        "day_utc": int(yyggw[:2]),
        "hour_utc": int(yyggw[2:4]),
        "wind_unit": wind_unit,
        "wind_method": wind_method,
        "iR": ir,
        "iX": ix,
        "station_type": "manned" if ix in (1, 2, 3) else ("automated" if ix in (4, 5, 6, 7) else None),
        "precip_status": "dry_omitted" if ir == 3 else ("missing_omitted" if ir == 4 else "included"),
        "cloud_oktas": None if nddff[0] == "/" else int(nddff[0]),
        "wind_dir_deg": None if nddff[1:3] in ("//", "99") else int(nddff[1:3]) * 10,
        "wind_variable": nddff[1:3] == "99",
        "wind_speed": None if nddff[3:5] == "//" else int(nddff[3:5]),
        "temp_c": None,
        "dewpoint_c": None,
        "rh_pct": None,
        "station_pressure_hpa": None,
        "mslp_hpa": None,
        "geopotential_ref_hpa": None,
        "geopotential_gpm": None,
        "tendency_3h_hpa": None,
        "precip_sec1": None,
        "precip_sec3": [],
        "tmax_c": None,
        "tmin_c": None,
        "precip_24h_mm": None,
        "precip_24h_trace": False,
    }

    idx = 5
    if idx < len(tokens) and tokens[idx].startswith("00") and len(tokens[idx]) == 5 and out["wind_speed"] == 99:
        out["wind_speed"] = int(tokens[idx][2:])
        idx += 1

    section = 1
    for tok in tokens[idx:]:
        if tok in ("333", "444", "555"):
            section = int(tok[0])
            continue
        if len(tok) != 5:
            continue
        lead = tok[0]
        if section == 1:
            if lead == "1":
                out["temp_c"] = _signed_tenths(tok[1:])
            elif lead == "2":
                if tok[1] == "9":
                    out["rh_pct"] = None if "/" in tok[2:] else int(tok[2:])
                else:
                    out["dewpoint_c"] = _signed_tenths(tok[1:])
            elif lead == "3":
                out["station_pressure_hpa"] = _rollover_pressure_hpa(tok[1:], high_station=high_station)
            elif lead == "4":
                a3_map = {"1": 1000, "2": 925, "5": 500, "7": 700, "8": 850}
                if tok[1] in a3_map and out["mslp_hpa"] is None and high_station:
                    out["geopotential_ref_hpa"] = a3_map[tok[1]]
                    out["geopotential_gpm"] = int(tok[2:])
                else:
                    out["mslp_hpa"] = _rollover_pressure_hpa(tok[1:], high_station=False)
            elif lead == "5":
                out["tendency_3h_hpa"] = _decode_tendency_5(tok)["tendency_3h_hpa"]
            elif lead == "6":
                out["precip_sec1"] = _decode_precip_6(tok)
        elif section == 3:
            if lead == "1":
                out["tmax_c"] = _signed_tenths(tok[1:])
            elif lead == "2":
                out["tmin_c"] = _signed_tenths(tok[1:])
            elif lead == "6":
                out["precip_sec3"].append(_decode_precip_6(tok))
            elif lead == "7":
                raw24 = tok[1:]
                if raw24 == "9999":
                    out["precip_24h_mm"] = 0.0
                    out["precip_24h_trace"] = True
                elif "/" not in raw24:
                    out["precip_24h_mm"] = int(raw24) / 10.0

    return out


def decode_fm35_tttdd(group: str) -> tuple[float | None, float | None]:
    """Decode FM 35 TEMP TTTDD (even/odd tenths sign; DD >= 56 -> DD - 50 C)."""
    if "/" in group or len(group) != 5:
        return None, None
    t_abs = int(group[:3]) / 10.0
    temp_c = -t_abs if (int(group[2]) % 2 == 1) else t_abs
    dd = int(group[3:5])
    dep_c = dd / 10.0 if dd <= 50 else (float(dd - 50) if dd >= 56 else None)
    dp_c = round(temp_c - dep_c, 1) if dep_c is not None else None
    return round(temp_c, 1), dp_c


def decode_fm35_wind(group: str) -> tuple[int, int] | None:
    """Decode FM 35 / FM 32 ddfff (+500 on fff means direction ends in 5 deg)."""
    if "/" in group or len(group) != 5:
        return None
    dd, fff = int(group[:2]), int(group[2:])
    extra_dir = 5 if fff >= 500 else 0
    speed = fff - 500 if fff >= 500 else fff
    return (dd * 10 + extra_dir) % 360, speed
```

### Verified Local Check Results (`2026-12-10`, Synthetic Fixtures)

- **Lowland station rollover + trace/tenths (`72357`)**: `AAXX 10124 72357 11570 83222 10045 21012 39724 40182 57014 69901 70222 85500 333 10084 21036 69945 79999=` -> `T = 4.5 °C`, `Td = -1.2 °C`, `P_stn = 972.4 hPa`, `MSLP = 1018.2 hPa`, `tendency = -1.4 hPa`, `precip_sec1 = 0.0 mm (trace=True, 6 h)`, `precip_sec3[0] = 0.4 mm (1 h)`, `precip_24h_trace = True`.
- **High-mountain station + `00fff` + `29UUU` (`06680`, `high_station=True`)**: `AAXX 10121 06680 34/// 02799 00112 11083 29088 34850 48150 52018=` -> `precip_status = 'dry_omitted'`, `station_type = 'automated'`, `wind = 270° @ 112`, `T = -8.3 °C`, `RH = 88 %`, `P_stn = 485.0 hPa`, `geopotential = 150 gpm @ 850 hPa`, `tendency = +1.8 hPa`.
- **Capped `989` + `iR=4` missing (`98430`)**: `AAXX 10124 98430 41660 60908 10294 20248 40098 69892=` -> `precip_status = 'missing_omitted'`, `MSLP = 1009.8 hPa`, `precip_sec1 = 989.0 mm (capped=True, 12 h)`.
- **FM 35 `TTTDD` & `ddfff`**: `14556 -> (-14.5 °C, -20.5 °C)`, `02418 -> (2.4 °C, 0.6 °C)`, `24515 -> (245°, 15)`, `24610 -> (245°, 110)`.
