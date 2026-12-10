# ARM and NCAR EOL Archives

Access routes, identifier grammar, quality-flag semantics, and campaign holdings for the DOE **Atmospheric Radiation Measurement** (`ARM`) program and the **NCAR Earth Observing Laboratory** (`EOL`) field-campaign archive.

Evidence in this file was gathered on **2026-12-10 UTC** (`curl` locally + confirmation of `https://adc.arm.gov/discovery/` `HTTP 200`, `3,328 B` at `04:14Z`). Order-gated ARM/EOL file downloads remain **`Replay pending`**.

## ARM Data Center (ADC)

| Route | URL | Checked result (2026-12-10 UTC) | Notes |
| --- | --- | --- | --- |
| ADC entry point | `https://adc.arm.gov/` | `301` → `https://adc.arm.gov/discovery/` (`200 text/html`) | Discovery front end is the working entry point today; bookmark `/discovery/` directly. |
| Non-existent path | `https://adc.arm.gov/datadiscovery/` | `404` | Do not guess path variants; the live path is `/discovery/`. |
| Live API root | `https://adc.arm.gov/armlive/` | `200 text/html;charset=UTF-8` | Registration-gated Web API described here. |
| Live API method | `https://adc.arm.gov/armlive/livedata/saveData?...` | `400 application/json` → `{"status":400,"error":"Bad Request","path":"/livedata/saveData"}` | Route exists and rejects the request before authentication. Confirms the API answers JSON errors rather than HTML. |
| Live API method names | `/armlive/livedata/getData`, `/search`, `/listData`, `/latestData` | `404 application/json` | These names are **not** served on the checked path. Take the exact method list from the `/armlive/` page rather than from memory or a blog. |
| Legacy-style API path | `https://adc.arm.gov/armlive/data/query` | `400` | Route resolves; parameter contract unverified. |
| Public documents | `https://www.arm.gov/` · `/data/` · `/campaigns` · `/capabilities/instruments` | `200` | Site pages load; several older paths (`/data/data-quality`, `/data/data-policy`, `/capabilities/sites`, `/publications/technical-reports`) returned `404` and should not be cited from this file. |
| Object-store guess | `https://arm-archive.s3.amazonaws.com/` | `403 AccessDenied` | The bucket name resolves but anonymous listing is denied. Do not attempt key guessing; obtain object keys from an ADC order. |
| Cloud registry guess | `https://registry.opendata.aws/arm/` | `404` | No verified AWS Open Data registry entry from this check. |

**Order and token workflow (documented, not yet replayed).** ADC access is registration-gated: an ADC account is required, and programmatic access uses a per-user token rather than an anonymous key. A bulk request is filed as a Data Discovery *order* over a datastream and date range, and the response is a manifest plus a retrieval URL or token-bearing request rather than a browsable directory. `Replay pending` for: the exact order payload, the token lifetime, and whether an order returns a signed URL, a staging path, or an email notification. Keep the order identifier with the analysis so a re-request reproduces the same files.

### Site and facility codes

The site prefix in a datastream is a facility code, not a network name. Coordinates below are the published site location to a few hundred metres; the authoritative position, elevation, and instrument height for a given file live in its NetCDF global attributes.

| Code | Facility | Location | Status of evidence |
| --- | --- | --- | --- |
| `sgp` | Southern Great Plains | Central Facility near Lamont, Oklahoma | `Documented`; richest continuous profiling and disdrometer record |
| `nsa` | North Slope of Alaska | Barrow / Utqiaġvik, Alaska | `Documented`; Arctic mixed-phase and cloud profiling |
| `ena` | Eastern North Atlantic | Graciosa, Azores | `Documented`; marine boundary layer, ceilometer and profiler suite |
| `amf1` `amf2` `amf3` | ARM Mobile Facilities | Deployment-dependent | `Documented`; site code changes with campaign, so resolve the deployment location from metadata |
| `bnf` | Bankhead National Forest | Northern Alabama | `Documented`; newest fixed site, humid-forest aerosol and convection focus |
| `mao` | Mobile Aerosol Observing System | Deployment-dependent | `Documented`; aerosol/cloud microphysics, limited thermodynamic profiling |

Do not infer a location from the campaign or the site prefix alone. `amf1` files from different years describe different continents, and the NetCDF `location_description`, `latitude`, `longitude`, and `alt` attributes are the only reliable source.

### Datastream naming grammar

```
<site><datastream><facility>.<level>.<YYYYMMDD>.<HHMMSS>.<ext>
sgp    metE13            .b1     .20240520 .000000  .nc
```

- `site` — the facility code above, lowercase (`sgp`, `nsa`, `ena`, `amf1`, `bnf`).
- `datastream` — instrument mnemonic plus any facility or platform suffix (`met`, `915rwpwindcon`, `30saot`, `dl`, `aeri`, `mwr`, `sonde`). Suffixes such as `E13`, `C1`, or `I4` identify an extended facility or instrument instance, not a level.
- `level` — processing level. `00` denotes an unprocessed or level-unspecified product; `a0`/`a1` are instrument-level (raw, then calibrated or corrected); `b1` is the merged, best-estimate value-added product that analyses usually want; `c1` marks a campaign- or phase-specific processing; `s1` marks specialized or non-standard processing. Level definitions are set per datastream and can be redefined at reprocessing, so read the datastream's own documentation rather than assuming `b1` always means "the good one".
- `YYYYMMDD.HHMMSS` — the **file start time in UTC**, not a processing date. A daily product starts at `000000`; an hourly product increments `HH`. Two files can share a datastream and a date while covering different windows.
- `ext` — NetCDF. ARM distributes both NetCDF classic (`.cdf`) and newer NetCDF-4/HDF5 (`.nc`, occasionally `.h5`) objects; the extension differs by product, so take the name from the order manifest and do not glob a single pattern.

Sorting filenames lexicographically gives chronological order only within a fixed datastream, level, and extension mix.

### `qc_<var>` bitmask decoding

Each measurement `<var>` is usually accompanied by an integer `qc_<var>`. Treat it as bits, never as a boolean.

| Bit | Value | Meaning | Handling |
| --- | --- | --- | --- |
| 0 | `1` | Value is missing or not reported; the data field carries `-9999` | Drop. A `-9999` with this bit clear means the mask was not read. |
| 1 | `2` | Value is below the variable's `valid_min` | Drop; physically implausible |
| 2 | `4` | Value is above the variable's `valid_max` | Drop; physically implausible |
| 3 | `8` | Change from the previous value exceeds `valid_delta` | Suspect; keep only where the use case tolerates spikes, and report the count |
| 4+ | `16`, `32`, … | Datastream-specific, including manual data-quality assessment | Read `flag_meanings` |

Filtering policy, stated per product:

- **Climatological or trend statistics.** Require `qc == 0`. Any set bit removes the sample.
- **Operational replay or event reconstruction.** Require bits `0`–`2` clear (`qc & 0b111 == 0`) and permit bit 3, reporting how many samples the delta test would have removed.
- **Instrument comparison.** Keep all bits, analyze flagged and unflagged populations separately. This is the only case where retaining a range-flagged value is defensible, and it must be labelled.

Read the variable attributes rather than trusting this table:

```python
import netCDF4
ds = netCDF4.Dataset("sgpmetE13.b1.20240520.000000.nc")
qc = ds.variables["qc_temp_mean"]
print(qc.flag_masks, qc.flag_meanings)   # authoritative for this datastream
v = ds.variables["temp_mean"]
print(v.valid_min, v.valid_max, v.valid_delta)
```

Bit numbering in `flag_masks` is expressed as decimal powers (`[1, 2, 4, 8]`), not bit indices, so a mask test is `(qc & mask) != 0` — not `qc >> bit`.

## NCAR EOL campaign and special instruments

### Catalog and SPA workflow

| Route | URL | Checked result (2026-12-10 UTC) | Notes |
| --- | --- | --- | --- |
| EOL data archive | `https://data.eol.ucar.edu/` | `200 text/html` | Same result recorded for this host in December 2026; the archive is a single-page application. |
| Project portal | `https://data.eol.ucar.edu/master_lists/generated/perils/` | `200 text/html` | Per-campaign generated listing; the `relampago` and `perils` portals were previously recorded `200`. |
| Dataset path | `https://data.eol.ucar.edu/api/dataset/485.106` | `200 text/html` | Returns the SPA shell, **not** JSON. Do not build a JSON client against `/api/dataset/<pid>`. |

The working workflow is: search the catalog by campaign, instrument, and date to resolve a dataset **PID** (for example `485.106` for RaXPol during PECAN), open that dataset's page, then use the SPA *Order Data* request. Larger holdings are staged rather than served as a browsable file tree, and some datasets are restricted or embargoed. Address questions and access requests to `datahelp@eol.ucar.edu`, and keep the dataset PID plus DOI with derived products.

DOI resolution is stable enough to cite directly:

| Campaign holding | DOI | Resolves to |
| --- | --- | --- |
| PECAN RaXPol | `10.5065/D6VD6WV2` | `data.eol.ucar.edu/dataset/485.106` |
| ESCAPE RaXPol | `10.26023/R6GB-28D4-CH01` | `data.eol.ucar.edu/dataset/619.009` |
| VORTEX-SE 2017 RaXPol | `10.5065/D6XG9PV1` | `data.eol.ucar.edu/dataset/541.009` |
| VORTEX2 DOW6 | `10.26023/XFZK-7QSA-K60M` | `data.eol.ucar.edu/dataset/114.102` |
| VORTEX2 DOW7 | `10.26023/58QZ-0F1G-RE0Q` | `data.eol.ucar.edu/dataset/114.103` |

For the radar side of those holdings, including CfRadial and DORADE decoding, use [mobile research radars](../../mobile-research-radars-raxpol-dow/SKILL.md) instead of duplicating it here.

### Campaign and instrument index

Campaign membership is `Documented`; per-dataset PIDs are cited only where the DOI above was resolved.

| Campaign | Field years | Region | Profiling and surface instruments to expect | Archive route |
| --- | --- | --- | --- | --- |
| **PECAN** | 2015 | Kansas and the central Great Plains | Fixed and mobile profiling sites, mobile radars, surface flux and mesonet arrays, nocturnal PBL emphasis | EOL catalog by name; verified RaXPol PID `485.106` |
| **VORTEX2** | 2009–2010 | Central Great Plains | Mobile mesonets, StickNets, mobile radars, mobile soundings | EOL catalog; verified DOW PIDs `114.102`, `114.103` |
| **VORTEX-SE** | 2016–2018 | Southeast United States | Mobile mesonets, profiling systems, mobile radars, radiosondes | EOL catalog; verified RaXPol PID `541.009` |
| **PERiLS** | 2022–2023 | Lower Mississippi and Ohio valleys | Mobile radars, profiling systems, surface networks, soundings; QLCS focus | `master_lists/generated/perils/` portal (`200`) |
| **RELAMPAGO** | 2018–2019 | Córdoba and Mendoza, Argentina | Mobile radars, disdrometers, surface networks, soundings; deep convection and hail | `master_lists/generated/relampago/` portal (`200`) |
| **TORUS** | 2019 | Southern and central Great Plains | Mobile mesonets, research UAS, mobile radars; supercell focus | EOL catalog by campaign name; no PID verified here |

Related campaign instruments that appear alongside the EOL holdings include the OU/NSSL **CLAMPS** mobile profiling trailer (AERI, Doppler lidar, microwave radiometer, surface station) and the **ISFS** surface flux systems. Treat them as campaign-specific datasets with their own principal-investigator access terms rather than as EOL-standard products.

## Reuse terms

- **ARM.** Data are distributed for research and education under the DOE ARM data policy; the ADC assigns a DOI per datastream and expects acknowledgment of the facility and the underlying instrument mentors. Commercial redistribution is a separate question — confirm before shipping ARM data inside a product.
- **EOL.** Most campaign datasets are open for research with citation of the dataset DOI; some are embargoed during analysis or restricted by the principal investigator. The SPA request is the access record.
- **Both.** Keep the retrieved object identity, retrieval time, and any checksum with the analysis. Neither archive guarantees that a reprocessed product is byte-identical to an earlier request.

## Sample verification (`2026-12-10T05:32Z`)

- **`Decoded` — ACTRIS Cloudnet Profiler Classification (`netCDF4 1.7.5.1.post1`, `requests 2.34.2`):** Queried `https://cloudnet.fmi.fi/api/files?product=classification&limit=1` (`HTTP 200`), downloaded live `20261210_laquila_classification.nc` (site `L'Aquila`), and decoded `target_classification` (`shape = (600, 502)`, `height = 839.5 .. 15660.2 m`, classes `{0: 263485, 1: 1479, 2: 3325, 3: 2818, 4: 45, 5: 12, 8: 26624, 9: 94, 10: 3318}`).
- **`Endpoint checked`:** `https://adc.arm.gov/discovery/` (`HTTP 200`, `3,328 B`) and `https://data.eol.ucar.edu/` (`HTTP 200`, `1,453 B`) confirmed reachable on the tested Linux host; ARM/EOL direct data orders remain token/SPA-order gated (`Replay pending`).
