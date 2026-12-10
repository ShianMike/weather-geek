# Recon decoding and diagnostics

Format rules, pitfalls, and pure-Python parsers for `HDOB` and `VDM`. Sources: NHC HDOB bulletin tables (NHOP Appendix G, read 2026-12-09), the NHC 2018 VDM change briefing (E. Blake, Interdepartmental Hurricane Conference 2018, read 2026-12-09), Franklin, Black, and Valde (2000, NHC eyewall wind profile page) and Franklin et al. (2003, Wea. Forecasting; both read 2026-12-09), and HRD-transmitted dropsonde samples read via the archive index on 2026-12-09. Routes and access status are in [Recon sources and formats](recon-sources-and-formats.md).

## HDOB message structure

Each message is one communications header line, one mission/ob identifier line, then 20 data lines. The operator can set the record interval to 30, 60, or 120 seconds, but the meteorological parameters are always 30-second averages along the flight track; the peak wind fields `MMM` and `KKK` are 10-second maxima within the encoding interval, and `ppp` is the rain rate over that same 10-second interval. The nominal record time is the midpoint of the averaging interval (a record at time t includes data out to t+15 s).

Communications headers (Table G-3): `URNT15 KNHC` Atlantic, `URPN15 KNHC` East/Central Pacific, `URPA15 KNHC` West Pacific, `KBIX` as backup CCID. Identifier line (Table G-4): `<mission> HDOB <NN> <YYYYMMDD>`, where `NN` (01-99) is a sequential message counter independent of `RECCO`, `DROP`, and `VORTEX` numbering, and the date is the day of the first data line.

Data line (Table G-5), e.g. the NHC Katrina sample:

```
hhmmss LLLLH NNNNNW PPPP GGGGG XXXX sTTT sddd wwwSSS MMM KKK ppp FF
142230 2612N 08752W 7010 03057 9282 +102 +102 141153 166 148 999 00
```

| Field | Meaning | Notes and pitfalls |
| --- | --- | --- |
| `hhmmss` | Observation time (UTC) | Midpoint of the 30-second averaging interval. |
| `LLLLH` / `NNNNNH` | Latitude `ddmm` + hemisphere; longitude `dddmm` + hemisphere | Hemisphere can be `N`/`S` and `E`/`W`. |
| `PPPP` | Aircraft static pressure, tenths of mb, decimal omitted | If the pressure is 1,000 mb or more the leading `1` is dropped: `0004` = 1000.4 mb. |
| `GGGGG` | Geopotential altitude in meters | |
| `XXXX` | Extrapolated surface pressure **or** D-value (30-second average) | Encoded as extrapolated surface pressure (same encoding as `PPPP`) when the static pressure is 550.0 mb or greater, i.e. flight at or below 550 mb (the usual 700/850-mb missions). Above 550 mb (G-IV altitudes) the field is the D-value in meters, with negative D-values flagged by a +5000 offset (decode `XXXX >= 5000` as `5000 - XXXX`). Do not read a G-IV `XXXX` as a surface pressure. |
| `sTTT` / `sddd` | Temperature and dew point, tenths of deg C (30-second average) | Explicit sign character. |
| `www` + `SSS` | Wind direction (degrees, north = `000`) and speed (kt), 30-second averages | `999` in either group means missing; direction `000` is a valid north wind. |
| `MMM` | Maximum 10-second average flight-level wind in the encoding interval (kt) | `999` = missing. |
| `KKK` | Maximum 10-second average SFMR surface wind in the interval (kt) | `999` = missing. |
| `ppp` | SFMR rain rate (mm/hr) over the 10-second interval of `KKK` | `999` = missing. |
| `FF` | Two quality flags | First digit, position: `0` nominal, `1` lat/lon questionable, `2` geopotential altitude or static pressure questionable, `3` both. Second digit, meteorology: `0` nominal, `1` T/Td, `2` flight-level winds, `3` SFMR, `4` T/Td + winds, `5` T/Td + SFMR, `6` winds + SFMR, `9` T/Td + winds + SFMR. |

### Pure-Python HDOB parser

```python
import re

def _hdob_mb(digits):
    """Pressure in tenths of mb; a leading '1' is dropped at/above 1000 mb."""
    v = int(digits) / 10.0
    return v + 1000.0 if v < 100.0 else v

def parse_hdob_line(line):
    """Decode one Table G-5 HD/HA data line.

    >>> parse_hdob_line("142230 2612N 08752W 7010 03057 9282 +102 +102 "
    ...                 "141153 166 148 999 00")["fl_wind"]
    (141, 153)
    """
    tok = line.split()
    if len(tok) != 13:
        raise ValueError(f"expected 13 fields, got {len(tok)}: {line!r}")
    (t, lat, lon, pppp, ggggg, xxxx, ttt, tdd, wwwsss,
     mmm, kkk, ppp, ff) = tok
    def wind(group):                       # 'wwwSSS'; 999 marks missing
        d, s = group[:3], group[3:]
        return None if "999" in (d, s) else (int(d), int(s))
    def signed(v):                         # '+102' -> 10.2 deg C
        return None if "/" in v else int(v) / 10.0
    fl_mb = _hdob_mb(pppp)
    if fl_mb >= 550.0:                     # XXXX = extrapolated SLP
        extrap_slp, d_value = _hdob_mb(xxxx), None
    else:                                  # XXXX = D-value (m)
        extrap_slp = None
        x = int(xxxx)
        # Negative D-values carry a +5000 offset, so a field >= 5000
        # decodes as 5000 - XXXX (e.g. 5150 -> -150 m).
        d_value = 5000 - x if x >= 5000 else x
    return {
        "time": f"{t[:2]}:{t[2:4]}:{t[4:]}Z",
        "lat": int(lat[:2]) + int(lat[2:4]) / 60.0,
        "lat_hemi": lat[4], "lon_hemi": lon[5],
        "lon": int(lon[:3]) + int(lon[3:5]) / 60.0,
        "fl_pressure_mb": fl_mb,
        "geopotential_alt_m": int(ggggg),
        "extrap_slp_mb": extrap_slp,
        "d_value_m": d_value,
        "temp_c": signed(ttt), "dewpoint_c": signed(tdd),
        "fl_wind_30s": wind(wwwsss),
        "fl_wind_10s_max_kt": None if mmm == "999" else int(mmm),
        "sfmr_wind_10s_max_kt": None if kkk == "999" else int(kkk),
        "sfmr_rain_mmhr": None if ppp == "999" else int(ppp),
        "qc_positional": ff[0], "qc_met": ff[1],
    }

def parse_hdob(text):
    """Decode a full HDOB bulletin into (header, mission, records)."""
    lines = [l.rstrip() for l in text.splitlines() if l.strip()]
    header, mission, records = lines[0], None, []
    for line in lines[1:]:
        if " HDOB " in line:
            mission = re.sub(r"\s+HDOB\s+", " HDOB ", line).strip()
        elif re.match(r"^\d{6}\s", line):
            records.append(parse_hdob_line(line))
    return header, mission, records
```

The Katrina line above is the fixed sample for the local checks described at the end of this reference.

## Vortex Data Message (VDM)

WMO `URNT12` (Atlantic) / `URPN12` (East/Central Pacific). The format was significantly changed in 2018: positions are decimal degrees, an outbound group was added, and each max wind carries a bearing, range, and time. Field map (NHC 2018 briefing, with a worked AL162016 example):

| Field | Content | Example |
| --- | --- | --- |
| `A.` | Date and time of fix | `24/11:12:50Z` |
| `B.` | Latitude/longitude of center (decimal degrees) | `10.97 deg N 082.77 deg W` |
| `C.` | Flight level and minimum height at that standard pressure level | `700 mb 2927 m` |
| `D.` | Minimum sea-level pressure (extrapolated) | `977 mb` |
| `E.` | Surface wind from the center dropwindsonde | `210 deg 11 kt` |
| `F.` | Eye characteristic | `CLOSED`, `OPEN SE`, `NA` |
| `G.` | Eye shape / orientation / diameter | `C20` (circular, 20 nm) |
| `H.` | Maximum inbound observed surface (SFMR) wind | `90 kt` |
| `I.` | Bearing, range, and time of `H` | `144 deg 5 nm 11:07:00Z` |
| `J.` | Maximum inbound observed flight-level wind | `253 deg 78 kt` |
| `K.` | Bearing, range, and time of `J` | `158 deg 8 nm 11:07:30Z` |
| `L.` | Maximum outbound observed surface wind | `95 kt` |
| `M.` | Bearing, range, and time of `L` | `314 deg 5 nm 11:17:00Z` |
| `N.` | Maximum outbound observed flight-level wind | `033 deg 108 kt` |
| `O.` | Bearing, range, and time of `N` | `349 deg 14 nm 11:17:30Z` |
| `P.` | Max flight-level temperature / pressure altitude outside the eye | `10 C / 3042 m` |
| `Q.` | Max flight-level temperature / pressure altitude inside the eye | `18 C / 3045 m` |
| `R.` | Dew point / SST observed inside the eye | `NA / NA` |
| `S.` | Fix determination methods / number of fixes | `12345 / 7` |
| `T.` | Fix accuracy (navigational, meteorological) | `0.02 / 1 nm` |
| `U.` | Aircraft ID, mission ID, storm name, ob number, then remarks (including the leg maximum flight-level wind) | `AF301 0616A OTTO OB 13` |

`NA` marks a missing field; older messages and some eye/fix groups use `/` fillers. Pre-2018 archive VDMs use a different lettering (position in degrees and minutes, no outbound group); decode them with the pre-2018 field map documented in the NHOP appendix and Penn State's METEO 241 VDM guide, and record the format vintage with the result.

### Pure-Python VDM parser (2018 format)

```python
import re

def _vdm_num(s):
    return None if s.strip() in ("NA", "/", "") else s.strip()

def parse_vdm(text):
    """Decode a 2018-format Vortex Data Message into a dict."""
    f = {k: v.strip() for k, v in re.findall(r"^([A-U])\.\s*(.+?)\s*$",
                                             text, re.M)}
    out = {"fix_time": f.get("A"), "raw": f}
    if m := re.match(r"([\d.]+) deg ([NS])\s+([\d.]+) deg ([EW])",
                     _vdm_num(f.get("B", "")) or ""):
        out["center"] = (float(m[1]) * (1 if m[2] == "N" else -1),
                         float(m[3]) * (1 if m[4] == "E" else -1))
    if m := re.match(r"(\d+) mb\s+([-\d]+) m", _vdm_num(f.get("C", "")) or ""):
        out["fl_mb"], out["min_height_m"] = int(m[1]), int(m[2])
    if m := re.match(r"(\d+) mb", _vdm_num(f.get("D", "")) or ""):
        out["mslp_mb"] = int(m[1])
    def drt(k):                            # '144 deg 5 nm 11:07:00Z'
        m = re.match(r"(\d+) deg (\d+) nm (\d{2}:\d{2}:\d{2})Z",
                     _vdm_num(f.get(k, "")) or "")
        return None if not m else m.groups()
    for k, tag in (("E", "sfc"), ("J", "inb_fl"), ("N", "outb_fl")):
        m = re.match(r"(\d+) deg (\d+) kt", _vdm_num(f.get(k, "")) or "")
        out[f"{tag}_wind"] = (int(m[1]), int(m[2])) if m else None
    for k, tag in (("H", "inb_sfc"), ("L", "outb_sfc")):
        m = re.match(r"(\d+) kt", _vdm_num(f.get(k, "")) or "")
        out[f"{tag}_wind_kt"] = int(m[1]) if m else None
    out["inb_sfc_loc"] = drt("I");  out["inb_fl_loc"] = drt("K")
    out["outb_sfc_loc"] = drt("M"); out["outb_fl_loc"] = drt("O")
    if m := re.match(r"([CEN])(\d+)", _vdm_num(f.get("G", "")) or ""):
        out["eye_shape"], out["eye_diam_nm"] = m[1], int(m[2])
    if m := re.match(r"(AF\d+|NOAA\d+)\s+(\d+[A-E])\w*\s+(\S+)\s+OB (\d+)",
                     _vdm_num(f.get("U", "")) or ""):
        out["aircraft"], out["mission"] = m[1], m[2]
        out["storm"], out["ob"] = m[3], int(m[4])
    return out
```

The trailing remark line under `U.` repeats the leg-maximum flight-level wind (`MAX FL WIND 108 KT 349 / 14 NM 11:17:00Z` in the example); parse it when present because the last leg outbound often finds the true maximum.

## RECCO

`URNT11`/`URPN11`, NHC page `MIAREPNT1`. The coded body is a sequence of 5-digit groups carrying the observation time, position, altitude, temperature, dew point, wind, and pressure information, with the mission line in `RMK` (e.g. `RMK AF307 0201A ARTHUR OB 04 SWS = 28 KTS`). Decode against NHOP Appendix G, which contains the group-by-group tables and worked examples. Missing values use `/` fillers, and the high-wind encoding convention below applies to the wind groups.

## TEMP DROP (WMO FM 37) dropsonde messages

`UZNT13`/`UZPN13`, NHC page `MIAREPNT3`. Structure from archived HRD-transmitted samples (read 2026-12-09, e.g. Hurricane Sam 2021: `UZNT13 KWBC 300018`):

- `XXAA`/`TTAA`: mandatory levels (pressure, temperature, dew-point depression, wind, height) for the column below 100 hPa, ending `88999 77999`.
- `XXBB`/`TTBB`: significant levels for temperature and humidity.
- `21212`: winds by geopotential height.
- `31313`: regional/launch group; HRD's archive adds a header line with the sonde serial and release time.
- Recon supplements: group `61616` = aircraft and mission ID (e.g. `NOAA2 1218A SAM OB 19`); group `62626` = drop classification (`EYEWALL`, `EYE`, `CENTER`, `RAINBAND`, ...), splash position `SPL ddmmN dddmmW`, layer-mean winds `MBL WND dddff` (mean 0-500 m), `WL 150 dddff` (mean lowest 150 m), `DLM WND dddff` (deep-layer mean), `LST WND` (last wind), the `AEV` group, and `REL`/`SPG` release and splash positions with times.
- Missing digits are `/` fillers (e.g. `70///` = 700-mb level with missing values; `/////` = an entirely missing group).

Key wind rule (FM 37 and the related upper-air codes): when the wind speed is 100 kt or more, 500 is added to the wind direction and 100 is subtracted from the speed, so the group still fits `dddff`:

```python
def fm37_wind(group):
    """Decode an FM 37 dddff wind group (>=100 kt: dir +500, speed -100)."""
    if "/" in group:
        return None
    d, f = int(group[:3]), int(group[3:])
    if d >= 500:
        d, f = d - 500, f + 100
    return d % 360, f
```

For example `73045` decodes to 230 deg / 145 kt. Confirm on a hosted pull whether the supplementary `MBL WND`/`WL 150` groups apply the same convention (a 2021 training slide decodes `MBL WND 08639` as 086 deg / 139 kt, implying the +500 marker may be lost in some renderings); read them as raw groups until that check is made. The trailing value after `WL 150` (e.g. `083`) is not decoded here; its meaning is a hosted-check item.

## Flight-level wind reduction to the surface

Surface (10 m, 33 ft) wind = reduction factor x flight-level wind, with the factor depending on flight level and region (Franklin et al. 2003, Table 2; NHC eyewall wind profile page):

| Flight level | Eyewall | Outer vortex (in/near convection) | Outer vortex (clear) |
| --- | --- | --- | --- |
| 700 hPa | 0.90 | about 0.80 | about 0.75 |
| 850 hPa | 0.80 | about 0.75 | about 0.80 |
| 925 hPa | 0.75 | (stratified in Table 2) | (stratified in Table 2) |
| 1,000 ft investigative | 0.85 | 0.80 | 0.80 |

- Eyewall values are the operational standards: 0.90 at 700 hPa and 0.80 at 850 hPa; 925-hPa missions use about 0.75. Individual storms deviate, most often in rapidly intensifying or weakening systems where flight-level and surface trends disagree (the 1998 Mitch example in the NHC profile page).
- High-altitude (G-IV) eyewall reduction of about 0.93 is recorded from NHC practice; it is not in Franklin et al. (2003) Table 2 as read, so treat it as `Replay pending` for its primary source.
- Dropsonde layer means are preferred where available: `WL150` (mean wind over the lowest 150 m) and `MBL500` (mean over the lowest 500 m). Spot surface winds from a sonde are usually not representative of a 1-minute sustained wind; NHC practice estimates the surface wind as about 0.80 x MBL500 and uses WL150 similarly, with the mean profile peaking about 500 m above the surface (roughly 20% above the 700-mb wind in the eyewall).

## SFMR surface wind caveats

- The Stepped Frequency Microwave Radiometer retrieves 10-second-average surface wind and rain rate from C-band brightness temperatures. Its `HDOB` fields are 10-second maxima (`KKK`, `ppp`).
- Rain contamination: the retrieval degrades in heavy rain; treat rain rates above roughly 30 mm/hr (and low-SNR retrievals) as suspect. The exact threshold is recorded from project practice and awaits a hosted documentation check.
- High-end bias: the deployed wind algorithm has a documented upward bias at very high wind speeds (above roughly 120-130 kt) relative to new dropsonde WL150 calibrations.
- Shallow-water/coastal bias: brightness-temperature emissivity assumptions break down over shallow water (shoaling) and near land; discard or flag SFMR winds near the coast and over shelf waters.
- SFMR measures a surface footprint (a few km wide), not a point; a peak SFMR reading is a 10-second swath maximum.

## D-value and sea-level-pressure extrapolation

- D-value = geopotential altitude minus pressure altitude (the standard-atmosphere altitude of the measured static pressure). At 700/850-mb flight levels it maps the storm's pressure anomaly: the eyewall shows negative D-value near the RMW and the eye a strong positive D-value.
- The extrapolated sea-level pressure in `HDOB` `XXXX` (at or below 550-mb flight) and the `VDM` minimum pressure are derived hydrostatically from the flight-level pressure and true altitude, with the D-value anchoring the reduction below the aircraft (`PS ~ P_700-or-850 + D-value correction`, assuming a standard-atmosphere virtual-temperature profile below flight level). Each meter of D-value corresponds to roughly 0.1 mb near 700 mb, so the minimum D-value at the center coincides with the minimum extrapolated pressure in the `VDM`.
- A center dropsonde splash pressure is the direct check: when the `VDM` remarks or the dropsonde `SPL` group give a splash pressure, compare it to the extrapolated `VDM` value (typical agreement is within a few mb; larger differences flag a violated extrapolation assumption, e.g., a decoupled boundary layer).

## Fixed-sample checks and hosted-verification items

Local fixed-sample checks (2026-12-09, run locally, not hosted): the NHC Katrina line decodes as 14:22:30Z, 26.20 N (87.87 W), flight-level pressure 701.0 mb, geopotential 3,057 m, extrapolated SLP 928.2 mb, flight-level wind 141 deg / 153 kt, 10-second flight-level max 166 kt, SFMR max 148 kt, rain rate missing, QC nominal; the 2018-format VDM example decodes as fix 24/11:12:50Z at 10.97 N 82.77 W, 700 mb / 2,927 m, MSLP 977 mb, inbound flight-level max 253 deg / 78 kt at 158 deg / 8 nm, outbound max 033 deg / 108 kt at 349 deg / 14 nm, eye C20; the FM 37 group `73045` decodes as 230 deg / 145 kt; and the Sam 2021 dropsonde supplement yields mission `NOAA2 1218A SAM OB 19`, class `EYEWALL`, `MBL WND 08639`, `WL 150 07132`, release `2049N05789W 235953`, splash `2055N05804W 000448`. Re-verify in the hosted runbook.

Hosted checks still pending: one live NHC or IEM bulletin per product; the exact negative-D-value discriminator against a real above-550-mb (`G-IV`) `HDOB` sample (the NHOP wording "adding 5000" is implemented here as the offset convention `XXXX >= 5000 -> D = 5000 - XXXX`); the +500 convention in `62626` wind groups; the trailing `WL 150` value; the G-IV 0.93 factor source; and the SFMR rain threshold. Record each check with the object, retrieval time, expected value, and result per the project verification conventions.
