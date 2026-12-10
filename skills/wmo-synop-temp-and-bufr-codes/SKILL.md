---
name: wmo-synop-temp-and-bufr-codes
description: Decode and verify WMO traditional alphanumeric bulletins (FM 12 SYNOP, FM 13 SHIP, FM 18 BUOY, FM 35 TEMP TTAA/TTBB and FM 32 PILOT PPBB) alongside binary FM 94 BUFR messages via ecCodes. Use when parsing signed temperatures (1snTTT/2snTdTdTd), precipitation trace/tenths codes (6RRRtR 990 and 991-999), pressure rollovers (3P0P0P0P0/4PPPP across 950-1049.9 hPa), or unpacking multi-subset BUFR4 feeds with delayed replication (#k#element) and Master/Local table resolution across WMO WIS2, NOAA TGFTP, OGIMET, and ECCC MSC Datamart.
metadata:
  source: self
  source_type: self
  risk: safe
---

# WMO SYNOP, TEMP, and BUFR Codes

Decode traditional alphanumeric WMO surface and upper-air codes (`FM 12` SYNOP, `FM 13` SHIP, `FM 18` BUOY, `FM 35` TEMP / `PPBB`) and binary `FM 94` BUFR (`eccodes`) across WMO WIS2, NOAA, OGIMET, and ECCC feeds without losing signs, trace flags, pressure rollovers, or delayed-replication levels.

## When to Use

Use this skill whenever raw observations arrive as traditional alphanumeric code (`AAXX`, `BBXX`, `ZZYY`, `TTAA`/`TTBB`/`PPBB`) or binary WMO `FM 94` BUFR (`BUFR` ... `7777`) and you need verified physical values, station identifiers, or quality flags.

- For aviation `METAR`/`SPECI` reports, use [airport METAR observations](../airport-metar-observations/SKILL.md).
- For Skew-T plotting and thermodynamic indices after decoding a sounding, use [upper-air sounding analysis](../upper-air-sounding-analysis/SKILL.md); for Hurricane Hunter dropsondes (`FM 37` TEMP DROP), use [tropical cyclone aircraft recon](../tropical-cyclone-aircraft-recon/SKILL.md).
- For decoded buoy/tide CSV/JSON feeds rather than raw `ZZYY` bulletins, use [marine buoy and tide observations](../marine-buoy-and-tide-observations/SKILL.md).
- For broader station metadata crosswalks, synoptic surface map context, or API fetching, see [weather station discovery](../weather-station-discovery/SKILL.md), [weather observation fetching](../weather-observation-fetching/SKILL.md), and [surface analysis and isobars](../surface-analysis-and-isobars/SKILL.md).

## Required Inputs

- **Bulletin format or stream**: Traditional alphanumeric (`FM 12` `AAXX`, `FM 13` `BBXX`, `FM 18` `ZZYY`, `FM 35` `TTAA`/`TTBB`/`TTCC`/`TTDD`, `FM 32` `PPBB`/`PPDD`) or binary `FM 94` BUFR (Edition 3 or Edition 4).
- **Station/platform context**: Station elevation (critical for disambiguating `3P0P0P0P0` `< 500 hPa` mountain pressures and `4a3hhh` geopotential vs `4PPPP` MSLP) and identifier system (5-digit WMO block/station `IIiii`, call sign `D....D`, buoy `A1bwmbnbnb`, or WIGOS 4-tuple `0-<issuer>-<issue>-<local>`).
- **Provider route**: WMO WIS2 Global Broker/Cache, NOAA `tgftp.nws.noaa.gov`, ECCC MSC Datamart (`dd.weather.gc.ca`), or OGIMET (`ogimet.com/cgi-bin/getsynop`). See [WMO alphanumeric FM codes](references/wmo-alphanumeric-fm-codes.md) and [BUFR tables and ecCodes](references/bufr-tables-and-eccodes.md).

## Procedure

1. **Inspect the message header and classify the code form.**
   - Separate WMO communications headers (`SMxx`, `SIxx`, `SNxx`, `USxx`) from the meteorological code header (`AAXX` = `FM 12`, `BBXX` = `FM 13`, `ZZYY` = `FM 18`, `TTAA`/`TTBB`/`TTCC`/`TTDD` = `FM 35`, `PPBB`/`PPDD` = `FM 32`).
   - For binary `BUFR` payloads, verify the `BUFR` magic bytes, total length, edition (`3` or `4`), and trailing `7777` terminator before calling `eccodes`.
2. **Resolve time, location, and unit indicators from Section 0/1.**
   - Extract `YYGGiw` in `FM 12`/`FM 13` to determine whether wind speeds (`ff` / `00fff`) are in `m s⁻¹` (`iw` in `{0, 1}`) or `kt` (`iw` in `{3, 4}`).
   - In `FM 35` TEMP / `FM 32` PILOT headers (`YYGGid`), check whether `50` was added to `YY` (indicating wind speeds in knots instead of `m s⁻¹`).
   - In `FM 13` and `FM 18`, decode quadrant `Qc` (`1=NE`, `3=SE`, `5=SW`, `7=NW`) before assigning signs to latitude and longitude.
3. **Decode alphanumeric groups with full WMO state preservation.**
   - Check `iRiXhVV` first: `iR=3` means dry / no precipitation occurred (`0.0 mm`, group `6` omitted), whereas `iR=4` means precipitation is missing/not observed (do NOT treat `iR=4` as zero); `iX` separates manned (`1–3`, Table 4677) from automated (`4–7`, Table 4680) weather codes.
   - Decode `1snTTT` and `2snTdTdTd` signs (`sn=0` positive/zero, `sn=1` negative) and fall back to `29UUU` relative humidity when `2` starts with `29`.
   - Decode `3P0P0P0P0` and `4PPPP` across the `950.0–1049.9 hPa` rollover (`raw < 5000 -> +1000.0 hPa`), but guard mountain stations (`< 500 hPa` `P0`) and `4a3hhh` standard-level geopotential heights (`a3` in `{1, 2, 5, 7, 8}`) against false `+1000.0 hPa` shifts.
   - Decode `6RRRtR` using WMO Table 3590 (`001–988` whole mm, `989` `>=989 mm` capped, `990` Trace `<0.05 mm`, `991–999` `0.1–0.9 mm`) and Table 4019 duration `tR`; preserve `79999` as 24-hour trace in Section 3.
   - In `FM 35` TEMP, apply the even/odd tenths sign rule in `TTTDD`, the `DD <= 50` (tenths) vs `DD >= 56` (`DD - 50` whole °C) depression jump, and the `+500` on `fff` (not `dd`) when wind direction ends in `5°`.
4. **Unpack `FM 94` BUFR via `eccodes` with explicit table and subset handling.**
   - Inspect Section 1 (`masterTableNumber`, `masterTablesVersionNumber`, `localTablesVersionNumber`, `bufrHeaderCentre`, `bufrHeaderSubCentre`) before calling `codes_set(gid, "unpack", 1)`. If local descriptors (`localTablesVersionNumber > 0` or `X >= 48` / `Y >= 192`) fail to resolve, prepend the originating center's table directory via `ECCODES_DEFINITION_PATH`.
   - Always check `numberOfSubsets` and `compressedData`. Iterate subsets or read array keys explicitly, and access delayed-replication sequences (`0-31-000`/`0-31-001`/`0-31-002`) via `#k#element` rank indexing (`#1#airTemperature`, `#2#airTemperature`).
   - Convert `CODES_MISSING_DOUBLE` (`-1e100`) and `CODES_MISSING_LONG` (`2147483647`) to `None`/`NaN` immediately upon extraction.
5. **Deduplicate and verify provenance across routes.**
   - When pulling WIS2 MQTT notifications across multiple Global Caches, deduplicate on `properties.data_id` and `properties.integrity` (SHA-512).
   - Record raw token/group evidence, edition/table versions, observation UTC time, and units alongside every decoded value.

## Output and Verification

- Report decoded station/platform ID (WMO `IIiii`, call sign, buoy ID, or WIGOS 4-tuple), observation UTC timestamp, units (`°C`, `hPa`, `mm`, `m s⁻¹` or `kt`), quality/omission flags (`iR`, `iX`, trace/capped indicators), and BUFR Master/Local table versions where applicable.
- Verify at least one signed temperature (`1snTTT` or `TTTDD`), one pressure rollover (`3P0P0P0P0`/`4PPPP`), one special precipitation code (`990` trace or `991–999` tenths), and — for BUFR — `numberOfSubsets`, `masterTablesVersionNumber`/`localTablesVersionNumber`, and `#k#element` counts.
- See [WMO alphanumeric FM codes](references/wmo-alphanumeric-fm-codes.md) for the executed pure-Python `FM 12` SYNOP decoder and `FM 35` helpers, and [BUFR tables and ecCodes](references/bufr-tables-and-eccodes.md) for the `eccodes` multi-subset recipe and executed Edition 4 binary header + synthetic subset harness.

## Realistic Example

**Request:** Decode a cold-front surface `FM 12` SYNOP bulletin from Norman, OK (`72357`), verify trace/tenth precipitation codes and `972.4 hPa` / `1018.2 hPa` pressure rollover, and cross-check an `FM 35` upper-air group plus a 2-subset `BUFR` Edition 4 payload.

1. Run `decode_fm12_synop` on `AAXX 10124 72357 11570 83222 10045 21012 39724 40182 57014 69901 70222 85500 333 10084 21036 69945 79999=` -> `T = 4.5 °C`, `Td = -1.2 °C`, `P_stn = 972.4 hPa`, `MSLP = 1018.2 hPa`, `3-h tendency = -1.4 hPa`, `6h precip = Trace (69901)`, `1h precip = 0.4 mm (69945)`, `24h precip = Trace (79999)`.
2. Decode `FM 35` `14556 24610` -> `-14.5 °C` (`5` is odd), `Td = -20.5 °C` (`56 - 50 = 6 °C` depression), wind `245°` at `110 kt` (`610 >= 500 -> +5°` direction, `110` speed).
3. Inspect BUFR Edition 4 Section 1 (`masterTablesVersionNumber=40`, `localTablesVersionNumber=0`, `bufrHeaderCentre=7`) and unpack 2 subsets via `subsetNumber` and `#k#airTemperature`, mapping `CODES_MISSING_DOUBLE` (`-1e100`) to `None`.

*Verification level:* Self-contained pure-Python `FM 12` SYNOP, `FM 35` `TTTDD`/`ddfff`, BUFR Edition 4 binary header parser, and synthetic multi-subset `#k#element` checks executed locally on `2026-12-10` with `Python 3.14.0`; live WMO WIS2, NOAA TGFTP, OGIMET, ECCC MSC Datamart pulls and C-library `eccodes` runs against operational BUFR4 files are `Documented, Replay pending`.

## Material Limitations

- **Ambiguous pressure rollover & `4a3hhh`**: Decoding `4PPPP` with `< 5000 -> +1000 hPa` works across `950.0–1049.9 hPa` (and standard `500.0–1049.9 hPa`), but high-elevation stations report `4a3hhh` (standard-level geopotential) instead of `4PPPP`, and summit station pressures `< 500 hPa` in `3P0P0P0P0` must not receive `+1000.0 hPa`.
- **Trace vs zero vs missing**: Treating `iR=4` as `0.0 mm`, `6990x` (`RRR=990`) as `990 mm`, or `79999` as `999.9 mm` silently corrupts rainfall totals. Always keep trace (`<0.05 mm` / `<0.1 mm`) and missing flags separate from `0.0`.
- **Manned vs automated weather tables**: Code figure `ww` (Table 4677, `iX=1–3`) and `wawa` (Table 4680, `iX=4–7`) share numeric codes with different meanings (e.g., `ww=20` is drizzle/snow grains in past hour vs `wawa=20` fog in past hour).
- **Local BUFR tables & Windows `eccodes`**: Center-specific BUFR descriptors (`localTablesVersionNumber > 0` or Table B `X >= 48` / `Y >= 192`) fail in `eccodes` without matching center table files on `ECCODES_DEFINITION_PATH`. Note also that the `eccodes` Python wheel requires the native C shared library (`libeccodes`); on hosts without `libeccodes` (such as the local Windows Python environment checked on `2026-12-10`), C-library BUFR decoding must run in a Linux/.
- **OGIMET rate limits & TAC migration**: OGIMET enforces query throttling and blocks automated scraping bursts; meanwhile WMO centers are actively migrating from TAC (`FM 12`/`FM 35`) to `FM 94` BUFR on WIS2, meaning some stations only appear in BUFR or drop alphanumeric Section 3/regional groups during transition.
