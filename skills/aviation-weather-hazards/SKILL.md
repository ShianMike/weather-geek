---
name: aviation-weather-hazards
description: Retrieve and decode aviation weather hazards and terminal forecasts (TAF, SIGMET, International SIGMET, G-AIRMET, PIREP, VAAC advisories, and IEM historical aviation archives) from NOAA Aviation Weather Center, Iowa Environmental Mesonet, and NOAA OSPO VAAC. Use when checking turbulence, icing, convective/volcanic-ash SIGMETs, flight-level bounds, or airport TAFs.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Aviation Weather Hazards

Retrieve active TAFs, domestic and international SIGMETs, CONUS G-AIRMETs, PIREPs, and volcanic ash advisories while keeping flight levels (`FL`), MSL altitudes (`ft`), ICAO FIR boundaries, and historical IEM archive routes explicit.

## Overview

Aviation hazards operate on distinct vertical coordinates and issuing authorities: terminal aerodrome forecasts (`TAF`) describe conditions around a specific ICAO airport (`SM`, `KT`, cloud bases `AGL`), `G-AIRMET` slices express altitudes as flight-level hundreds of feet strings (`'300'` = `FL300`), `SIGMET` / `ISIGMET` mix MSL feet (`15000`) and surface (`SFC`/`0`), and `PIREPs` record aircraft-observed turbulence/icing at pressure altitude (`fltlvl=290`). Always normalize altitude units and pair AWC live feeds with IEM archives when historical dates are requested.

## When to Use

- Fetch structured terminal forecasts (`TAF`) alongside surface aerodrome reports (pair with [airport METAR observations](../airport-metar-observations/SKILL.md)).
- Query active U.S. domestic (`airsigmet`) or global FIR-based international (`isigmet`) convective, turbulence, icing, or volcanic ash advisories.
- Retrieve CONUS 3-hourly `G-AIRMET` polygons (`SIERRA`, `TANGO`, `ZULU`) or recent aircraft `PIREPs` around an airport/corridor.
- Route historical U.S. PIREP/SIGMET/CWA queries or international Volcanic Ash Advisory (VAA) checks cleanly.

## Prerequisites

- Standard HTTP JSON/GeoJSON client (`urllib.request`, `json`).
- See [aviation hazard sources](references/aviation-hazard-sources.md), standalone Python helpers in [aviation parsing recipes](references/aviation-parsing-recipes.md), and the [NOAA AWC Data API](https://aviationweather.gov/data/api/).

## Instructions

1. **Resolve airspace domain, time window, and vertical unit convention.**
   - Determine whether the request covers **terminal airport weather** (`TAF`), **CONUS graphical advisories** (`G-AIRMET`), **domestic/international in-flight hazards** (`SIGMET` / `ISIGMET`), **volcanic ash** (`VAAC` / `VA` `ISIGMET`), or **in-situ aircraft turbulence/icing** (`PIREP`).
   - Record vertical coordinate conventions explicitly before filtering by altitude: e.g. `TAF` ceilings in feet `AGL`, `PIREPs` (`fltlvl=290`) and `G-AIRMET` (`top='400'`, `base='300'`) in flight levels (`× 100 ft`), and `airsigmet`/`isigmet` JSON numeric fields (`base`, `top`, `altitudeHi2`) in **feet** (`15000` = `FL150`).
2. **Fetch live JSON/GeoJSON feeds from NOAA Aviation Weather Center.**
   - **TAF, Area Forecast (`FA`), & CWA/MIS:** `https://aviationweather.gov/api/data/taf?ids=<ICAO_LIST>&format=json`, `/api/data/areafcst?region=<aknorth|akcentral|...>` (`aknorth` verified `HTTP 200`), `/api/data/cwa?format=geojson` (`CWA` polygons), and `/api/data/mis?format=json` (`HTTP 204` when none active). **Note:** AWC discontinued `/api/data/windtemp` (`FD` winds/temps aloft tables, returning **`HTTP 400`**) following the **November 3, 2026 retirement of the NAM model (`SCN26-47`)**; for live North American 6-digit winds/temps aloft tables (`DDSS±TT`, `+50` >100 kt), use ECCC's `FXCN06` stream in [international weather bulletins and discussions](../international-weather-bulletins-and-discussions/SKILL.md).
   - **Domestic AIRMET/SIGMET & Global International SIGMET:** `/api/data/airsigmet?format=geojson` and `/api/data/isigmet?format=geojson` (global coverage across ICAO FIRs such as `WAAF`, with `hazard`, `qualifier`, `dir`, `spd`, `chng`).
   - **G-AIRMET & PIREPs:** `/api/data/gairmet?format=geojson` (`product` = `SIERRA`/`TANGO`/`ZULU`, `forecast` lead hour `0,3,6,9,12`) and `/api/data/pirep?id=<ICAO>&distance=<NM>&format=geojson` (`fltlvl`, `acType`, `tbInt1`, `icgInt1`, `rawOb`).
3. **Cross-check volcanic ash centers and historical aviation archives.**
   - For persistent ash advisories, seismic triggers, or volcano observatory color codes, cross-check [tsunami and volcanic hazards](../tsunami-and-volcanic-hazards/SKILL.md) (`USGS HANS` & `NZ GeoNet VAL`) and [NOAA OSPO VAAC](https://www.ospo.noaa.gov/Products/atmosphere/vaac/) alongside global `isigmet` (`hazard == 'VA'`).
   - Because AWC API endpoints retain recent/active windows only, route historical U.S. SIGMET/AIRMET, Center Weather Advisory (CWA), and PIREP downloads to IEM archives ([IEM PIREPs](https://mesonet.agron.iastate.edu/request/gis/pireps.php), [IEM SIGMETs](https://mesonet.agron.iastate.edu/request/gis/awc_sigmets.phtml), and [IEM CWAs](https://mesonet.agron.iastate.edu/request/gis/cwas.phtml) — avoid `.phtml` on `pireps` or `sigmets.php` which return `404`).
4. **Report active geometry, ICAO FIRs, and vertical bounds.**
   - Retain `icaoId`, `firId`/`firName`, `validTimeFrom`–`validTimeTo`, normalized vertical bounds (`SFC`/`ft`/`FL`), and movement vectors.

## Example

**Request:** Survey live TAFs, CONUS turbulence hazards, global SIGMETs, and Colorado PIREPs on December 8, 2026 (~14:10Z).

1. **TAFs (`KJFK`, `KORD`):** Returned `2` forecasts (`3,532 bytes`), led by `TAF KJFK 081120Z 0812/0918 31012G20KT P6SM SKC ...`.
2. **Global & Domestic SIGMETs:**
   - `isigmet` returned **`131` active international SIGMET polygons** worldwide (`95,285 bytes`), including `WAAA` / `WAAF UJUNG PANDANG FIR` volcanic ash (`ERUPTION MT SEMERU`, `SFC/FL150`, `base=0`, `top=15000 ft`, moving `W 15 kt`).
   - `airsigmet` returned `2` domestic U.S. polygons (`KKCI SIGMET PAPA 2`, `TURB`, `severity=5`, `altitudeHi2=12000` ft = `BLW 120`).
3. **G-AIRMET & PIREPs:** `gairmet` returned `48` features (e.g., `TANGO` `TURB-HI` `MOD`, `base='300'`, `top='400'`, `forecast=6`, valid `15:00Z`); `pirep?id=KDEN&distance=200` returned `7` features including a `B737` smooth turbulence check `FL290` `tbInt1='NEG'`.
4. **Area Forecast (`FA`), `CWA`, `MIS` & Discontinued `windtemp` (Dec 9, 2026):** `areafcst?region=aknorth` returned `FAAK59 PAWU` (`2,087 B`); `cwa?format=geojson` returned `4` features (`2,247 B`); `mis?format=json` returned `HTTP 204` empty; `windtemp` returned **`HTTP 400`** (`SCN26-47` NAM retirement notice).

See [aviation parsing recipes](references/aviation-parsing-recipes.md) for standalone Python TAF, `SIGMET`/`G-AIRMET` altitude normalization, `PIREP`, and `SCN26-47`/`FXCN06` decoding implementations.

## Limitations

- Live AWC API feeds cover active/recent horizons only; multi-day historical U.S. PIREPs and SIGMETs require IEM GIS request forms, and non-U.S. historical SIGMET coverage outside AWC retention may not be publicly archived in full.
- `G-AIRMET` altitude strings (`'300'`, `'400'`) represent `FL` hundreds of feet while `isigmet` / `airsigmet` JSON numeric fields (`15000`, `12000`) are raw feet; blind comparisons without conversion will be off by `100×`.
- Volcanic ash polygons in SIGMETs depict airspace advisories and do not directly supply numerical ash concentration (`mg/m³`).
