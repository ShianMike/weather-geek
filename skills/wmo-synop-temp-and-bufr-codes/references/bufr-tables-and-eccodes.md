# `FM 94` BUFR Binary Anatomy, Tables, and `eccodes` Recipes

Reference guide for decoding WMO `FM 94` BUFR messages using `eccodes`, resolving Master vs Local Table versions, iterating multi-subset bulletins, indexing delayed-replication levels (`#k#element`), and retrieving BUFR streams via WMO WIS2, NOAA, and ECCC.

## BUFR Binary Anatomy and `F-X-Y` Descriptors

A valid BUFR message begins with ASCII `BUFR`, carries a 24-bit total length and 8-bit edition number (`3` or `4`) in Section 0 (8 bytes), and ends with ASCII `7777` in Section 5 (4 bytes).

| Section | Contents & Key Edition 3 vs Edition 4 Differences |
| --- | --- |
| **Section 0** | Indicator (`BUFR`, 3-byte total byte count, 1-byte edition `3` or `4`). |
| **Section 1** | Identification metadata. **Edition 4** (minimum 22 bytes) expands `bufrHeaderCentre` and `bufrHeaderSubCentre` to 2 bytes each, adds `internationalDataSubCategory` and `localDataSubCategory`, uses a 4-digit year (`YYYY`), and includes seconds. **Edition 3** (18 bytes) uses 1-byte centre/sub-centre and a 2-digit year of century. |
| **Section 2** | Optional local-use payload (present only when Section 1 flag bit 7, `0x80`, is set). |
| **Section 3** | Subset count (`numberOfSubsets`), observation/compression flags (`compressedData`), and the sequence of 16-bit `F-X-Y` descriptors (`F` = 2 bits, `X` = 6 bits, `Y` = 8 bits). |
| **Section 4** | Bit-packed observation values matching Section 3 descriptors (plus Section 3 delayed replication counts). |
| **Section 5** | End marker (`7777`). |

### Descriptor Classes (`F-X-Y`)

- **`F = 0` (Table B — Element)**: Atomic quantity (`0-12-101` air temperature in `K`, `0-10-004` pressure in `Pa`, `0-01-125` WIGOS identifier series).
- **`F = 1` (Replication)**: Repeats the next `X` descriptors `Y` times. When **`Y = 0`**, replication is **delayed** and immediately followed by a Table B replication factor (`0-31-000` short 1-bit, `0-31-001` 8-bit, or `0-31-002` 16-bit count stored in Section 4).
- **`F = 2` (Table C — Operator)**: Overrides data width, scale, reference value, or quality-bit association (`2-01-YYY`, `2-02-YYY`, `2-22-000` quality info).
- **`F = 3` (Table D — Sequence)**: Macro expanding to a standard list of `F = 0/1/2/3` descriptors (e.g., `3-07-080` SYNOP, `3-09-052` high-res radiosonde, `3-11-001`/`3-11-008` AMDAR).

---

## Master Table vs Local Table Versions

`eccodes` selects decoding tables from Section 1 keys before parsing Section 4:

- **`masterTableNumber`**: `0` = meteorology, `10` = oceanography.
- **`masterTablesVersionNumber`**: WMO Master Table version (e.g., `35`–`44`; `masterTablesVersionNumber == 0` is uncommon in Edition 4 operational data and indicates no WMO standard table).
- **`localTablesVersionNumber`**: `0` means only WMO Master Table descriptors are used; `> 0` means the originating center (`bufrHeaderCentre`, `bufrHeaderSubCentre`) defined local descriptors (Table B `X >= 48` or `Y >= 192`, Table D `X >= 48` or `Y >= 192`).

### Diagnosing and Fixing Table Mismatches

1. If `codes_set(gid, "unpack", 1)` fails with `ECCODES_NOT_FOUND` / `Unable to find template` or `localTablesVersionNumber` descriptor errors, inspect `masterTablesVersionNumber`, `localTablesVersionNumber`, `bufrHeaderCentre`, and `bufrHeaderSubCentre` **without** unpacking (`unpack=0`).
2. Prepend the center's custom BUFR tables directory before the default `eccodes` definitions path in the environment **before importing `eccodes`**:
   ```bash
   export ECCODES_DEFINITION_PATH="/path/to/center_tables/definitions:/usr/share/eccodes/definitions"
   ```
3. Never downgrade `localTablesVersionNumber` manually to force unpacking — silent table substitution shifts bit widths and corrupts every downstream value in Section 4.

---

## Multi-Subset Unpacking and Delayed Replication (`#k#element`)

BUFR messages commonly pack dozens of stations or soundings into one binary file (`numberOfSubsets > 1`) and use delayed replication for variable-length sounding levels, cloud layers, or multi-period precipitation windows.

- **Missing-value sentinels**: `eccodes` returns `CODES_MISSING_DOUBLE` (`-1e+100`) for missing floats and `CODES_MISSING_LONG` (`2147483647`) for missing integers; mask them before unit conversion (`K -> °C`, `Pa -> hPa`).
- **`compressedData == 1` vs `0`**:
  - Uncompressed (`0`): each subset can have its own delayed replication count; iterate per subset with `codes_set(gid, "extractSubset", idx)` + `codes_set(gid, "doExtractSubsets", 1)` (or `subsetNumber` prefix keys after `unpack=1`).
  - Compressed (`1`): all subsets share the same descriptor layout and replication structure, so `codes_get_array` returns length-`numberOfSubsets` arrays for scalar elements, and `#k#element` returns the array for the `k`-th occurrence across subsets.
- **Rank syntax (`#k#element`)**: When an element appears multiple times in a bulletin (e.g., `0-12-101` `airTemperature` across sounding levels or delayed-replicated groups, or `0-04-024` `timePeriod` for `1 h`, `6 h`, `24 h` rainfall), rank `#1#airTemperature` accesses the first occurrence, `#2#airTemperature` the second, and so on. Use `codes_bufr_keys_iterator_new(gid, "ls")` or `skip_read_only` iterators to discover exact key names and ranks in unknown templates.

---

## WMO WIS2, NOAA, and ECCC BUFR Routes

| Route | Endpoint / Topic Pattern | Auth & Format | Verification Status (`2026-12-10`) | Deduplication & Operational Notes |
| --- | --- | --- | --- | --- |
| **WMO WIS2 Global Broker & Caches** | MQTT WebSocket `wss://globalbroker.meteo.fr:443/mqtt` (topics `cache/a/wis2/+/data/core/weather/surface-based-observations/synop/#`, `.../upper-air-observations/temp/#`) | Keyless `everyone`/`everyone`; GeoJSON notifications linking `.bufr4` payloads | `Documented, Replay pending` | Multiple Global Caches (`gc.wis.cma.cn`, `wis2data.kma.go.kr`, etc.) republish identical files. Deduplicate strictly on **`properties.data_id`** and **`properties.integrity`** (`sha512` digest). Assemble WIGOS ID from `wigosIdentifierSeries-wigosIssuerOfIdentifier-wigosIssueNumber-wigosLocalIdentifierCharacter`. |
| **NOAA TGFTP & NCEP PrepBUFR** | `https://tgftp.nws.noaa.gov/SL.us008001/DF.bf/` (GTS BUFR by WMO type/date) and NCEP operational GDAS/NAM `prepbufr` | Keyless HTTPS (TGFTP / NOMADS / AWS NODD) | `Documented, Replay pending` | NCEP `prepbufr` uses NCEP local BUFR tables (`bufrHeaderCentre=7`) embedded in message or NCEP table files; use `ncepbufr` or provide NCEP definitions to `eccodes`. |
| **ECCC MSC Datamart** | `https://dd.weather.gc.ca/observations/` (surface & upper-air BUFR bulletins) | Keyless HTTPS | `Documented, Replay pending` | Rolling operational retention; preserve original `CCCS` / WMO header and retrieval timestamp. |

---

## Production `eccodes` Multi-Subset & `#k#element` Recipe

Requires the native `libeccodes` C shared library (the Windows environment checked on December 10, 2026 lacked `eccodes._eccodes`).

```python
import eccodes

CODES_MISSING_DOUBLE = eccodes.CODES_MISSING_DOUBLE
CODES_MISSING_LONG = eccodes.CODES_MISSING_LONG


def _clean_num(val):
    if val in (CODES_MISSING_DOUBLE, CODES_MISSING_LONG):
        return None
    return val


def inspect_and_unpack_bufr(bufr_path: str) -> list[dict]:
    """Read BUFR headers, validate table versions, and unpack all subsets with #k#rank keys."""
    records = []
    with open(bufr_path, "rb") as fh:
        while True:
            gid = eccodes.codes_bufr_new_from_file(fh)
            if gid is None:
                break
            try:
                header = {
                    "edition": eccodes.codes_get(gid, "edition"),
                    "centre": eccodes.codes_get(gid, "bufrHeaderCentre"),
                    "subcentre": eccodes.codes_get(gid, "bufrHeaderSubCentre"),
                    "master_table": eccodes.codes_get(gid, "masterTableNumber"),
                    "master_ver": eccodes.codes_get(gid, "masterTablesVersionNumber"),
                    "local_ver": eccodes.codes_get(gid, "localTablesVersionNumber"),
                    "num_subsets": eccodes.codes_get(gid, "numberOfSubsets"),
                    "compressed": bool(eccodes.codes_get(gid, "compressedData")),
                }
                eccodes.codes_set(gid, "unpack", 1)

                for subset_idx in range(1, header["num_subsets"] + 1):
                    # Prefix '#subset_idx#' or extract individual subset for uncompressed variable lengths
                    prefix = f"/subsetNumber={subset_idx}/" if not header["compressed"] and header["num_subsets"] > 1 else ""
                    wigos = (
                        f"{_clean_num(eccodes.codes_get(gid, prefix + 'wigosIdentifierSeries'))}-"
                        f"{_clean_num(eccodes.codes_get(gid, prefix + 'wigosIssuerOfIdentifier'))}-"
                        f"{_clean_num(eccodes.codes_get(gid, prefix + 'wigosIssueNumber'))}-"
                        f"{eccodes.codes_get(gid, prefix + 'wigosLocalIdentifierCharacter').strip()}"
                    )
                    temps_k = []
                    k = 1
                    while True:
                        rank_key = f"{prefix}#{k}#airTemperature"
                        try:
                            val = eccodes.codes_get(gid, rank_key)
                        except eccodes.KeyValueNotFoundError:
                            break
                        c_val = _clean_num(val)
                        temps_k.append(None if c_val is None else round(c_val - 273.15, 2))
                        k += 1

                    records.append({"header": header, "subset": subset_idx, "wigos_id": wigos, "temps_c": temps_k})
            finally:
                eccodes.codes_release(gid)
    return records
```

---

## Pure-Python BUFR Edition 4 Header Parser & Synthetic Unpacking Harness

Executed and verified locally on `2026-12-10` under `Python 3.14.0` to validate Edition 4 Section 0/1 binary decoding, table-version inspection, WIGOS 4-tuple assembly, `#k#element` delayed-replication extraction, and `CODES_MISSING_DOUBLE` filtering without requiring `libeccodes`.

```python
import struct

CODES_MISSING_DOUBLE = -1e100
CODES_MISSING_LONG = 2147483647


def parse_bufr_ed4_header(data: bytes) -> dict:
    """Parse WMO FM 94 BUFR Edition 4 Section 0 and Section 1 binary headers."""
    if len(data) < 34 or data[:4] != b"BUFR" or data[-4:] != b"7777":
        raise ValueError("Missing BUFR/7777 framing")
    total_len = int.from_bytes(data[4:7], "big")
    edition = data[7]
    if edition != 4:
        raise ValueError(f"Expected BUFR Edition 4, got {edition}")
    sec1 = data[8:]
    sec1_len = int.from_bytes(sec1[0:3], "big")
    (
        master_table, centre, subcentre, update_seq, opt_flag,
        data_cat, intl_subcat, local_subcat, master_ver, local_ver,
        year, month, day, hour, minute, second,
    ) = struct.unpack(">BHHBBBBBBBHBBBBB", sec1[3:22])
    return {
        "total_length_bytes": total_len,
        "edition": edition,
        "section1_length_bytes": sec1_len,
        "masterTableNumber": master_table,
        "bufrHeaderCentre": centre,
        "bufrHeaderSubCentre": subcentre,
        "updateSequenceNumber": update_seq,
        "section2Present": bool(opt_flag & 0x80),
        "dataCategory": data_cat,
        "internationalDataSubCategory": intl_subcat,
        "localDataSubCategory": local_subcat,
        "masterTablesVersionNumber": master_ver,
        "localTablesVersionNumber": local_ver,
        "typicalTime": f"{year:04d}-{month:02d}-{day:02d}T{hour:02d}:{minute:02d}:{second:02d}Z",
    }


def unpack_synthetic_subsets(subsets: list[dict]) -> list[dict]:
    """Simulate ecCodes multi-subset & #k#element delayed-replication extraction."""
    out = []
    for idx, s in enumerate(subsets, start=1):
        wigos = (
            f"{s['wigosIdentifierSeries']}-{s['wigosIssuerOfIdentifier']}-"
            f"{s['wigosIssueNumber']}-{s['wigosLocalIdentifierCharacter']}"
        )
        replicated_t = []
        for k in range(1, s["delayedDescriptorReplicationFactor"] + 1):
            val = s.get(f"#{k}#airTemperature", CODES_MISSING_DOUBLE)
            replicated_t.append(None if val == CODES_MISSING_DOUBLE else round(val - 273.15, 2))
        out.append({"subset": idx, "wigos_id": wigos, "levels_c": replicated_t})
    return out
```

### Verified Local Check Results (`2026-12-10`, Synthetic Fixture)

- Constructed a valid 41-byte BUFR Edition 4 frame (`BUFR` + 22-byte Section 1 + 7-byte payload + `7777`) -> `edition = 4`, `masterTablesVersionNumber = 40`, `localTablesVersionNumber = 0`, `bufrHeaderCentre = 7`, `typicalTime = '2026-12-10T12:00:00Z'`.
- Unpacked 2 subsets with delayed replication (`delayedDescriptorReplicationFactor` `2` and `1`) -> `subset 1`: `wigos_id = '0-20000-0-72357'`, `levels_c = [12.0, None]` (`CODES_MISSING_DOUBLE` `-1e+100` mapped cleanly to `None`); `subset 2`: `wigos_id = '0-417-0-38461'`, `levels_c = [-3.5]`.

## Sample verification (`2026-12-10T05:31–05:41Z`)

- **`Decoded` — Live NOAA TGFTP `FM 12` SYNOP (`smaa01.ammc..txt`):** `https://tgftp.nws.noaa.gov/data/raw/sm/` listed `2,140` bulletins (note double-dot filenames like `smaa01.ammc..txt`); decoded `SMAA01 AMMC 091800 RRD | AAXX 09184 | 89817...` cleanly (station `89817`). Note `https://www.ogimet.com/cgi-bin/getsynop?block=10382&begin=...` returned `HTTP 200` with `0` lines on the tested Linux host.
- **`Decoded` — Live WMO WIS2 MQTT `FM 94` `BUFR4` (`eccodes 2.50.0`):** Connected to `globalbroker.meteo.fr:443` (`websockets`, `everyone`/`everyone`), verified `ru-roshydromet` `WIGOS_0-20000-0-25922_20261210T030000.bufr4` (`247 B`, SHA-512 `True`), and unpacked `kg-kyrgyzhydromet` `WIGOS_0-417-0-38461_20261210T053000.bufr4` (`384 B`, `1` subset, `typicalDate=20261210`, `typicalTime=053000`, missing `airTemperature=-1e+100` mapped cleanly to `None`) and `ng-nimet` `WIGOS_0-566-0-65286_20261124T020000.bufr4` (`latitude=11.14011°N`, `longitude=7.65640°E`). Confirmed Python `eccodes` requires `codes_bufr_new_from_file(fh)` (there is no `codes_bufr_new_from_message`).
- **Toolkit `synop-parse`:** Decoded live `smaa01.ammc..txt` end-to-end (`exit=0`).
