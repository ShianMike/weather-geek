# Sounding sources and validation

- NOAA IGRA v2 publishes station inventories, individual upper-air profiles (`data-y2d/` year-to-date ZIPs spanning **`814`** active global stations in 2026 across Russia `RS`, United States `US`, China `CH`, India `IN`, Canada `CA`, Australia `AS`, Brazil `BR`, and others), and separately derived parameters. Verify station metadata, launch time, pressure (`Pa`) and height (`m`) level types, `0.1 °C` / `0.1 m/s` scale factors, `-9999`/`-8888` missing codes, and `A`/`B` QC flags using the archive documentation. [NOAA Integrated Global Radiosonde Archive](https://www.ncei.noaa.gov/products/weather-balloon/integrated-global-radiosonde-archive) · [IGRA v2 `data-y2d/` archive directory](https://www.ncei.noaa.gov/data/integrated-global-radiosonde-archive/access/data-y2d/)

## Verified IGRA v2 sample

Use Norman, Oklahoma, station `USM00072357`, for the **November 24, 2026 12:00 UTC** nominal sounding. Its recorded release time is **11:15 UTC**. The year-to-date ZIP can gain soundings and revise existing profiles under the same URL. [USM00072357 2026 ZIP](https://www.ncei.noaa.gov/data/integrated-global-radiosonde-archive/access/data-y2d/USM00072357-data-beg2026.txt.zip) · [NOAA IGRA fixed-width format](https://www.ncei.noaa.gov/pub/data/igra/data/igra2-data-format.txt)

| Hosted check date | ZIP bytes | SHA-256 | Archive soundings | Levels in selected sounding |
| --- | ---: | --- | ---: | ---: |
| December 8, 2026 | 3,232,685 | `760c85857c634b36429af408f9ed171bc7f965f3a47d21db236edd76f283cd84` | 687 | 198 |
| December 9, 2026 | 3,332,310 | `df4c61a78cf6f1de3a02347312641c2310cba9bd82a6fc4fdb1ef900928959d3` | 710 | 253 |

### Replay the fixed-width decode

1. Download the ZIP. Read `USM00072357-data.txt` with Python's `zipfile` and record the ZIP size and SHA-256. Decode the member as ASCII and preserve the fixed-width spacing.
2. Match `#USM00072357 2026 11 24 12`. Read release time `header[27:31]` and level count `int(header[32:36])`. Read that many data rows. Verify the next line is a new header or the end of the file. Compare the archive count and profile length to the dated result only when the ZIP hash matches.
3. Use the raw rows below to check the parser against fixed input. These are the header and selected data rows from the December 9 run. Read pressure from `row[9:15]` in Pa, geopotential height from `row[16:21]` in metres, temperature from `row[22:27]` in tenths of °C, RH from `row[28:33]` in tenths of a percent, and dew point depression from `row[34:39]` in tenths of °C. Preserve the adjacent pressure, height, and temperature flags at indices `15`, `21`, and `27`. Check for `-9999` (missing) and `-8888` (removed by quality assurance) before scaling fields that use those codes.

```text
#USM00072357 2026 11 24 12 1115  253 ncdc-nws ncdc-gts  351808  -974378
21     0  98833B  345    14B  800    31    20    26
30 -9999  -9999   600 -9999 -9999 -9999    65    93
```

The first data row yields **988.33 hPa, 345 m, 1.4 °C, 80.0% RH, and 3.1 °C dew point depression**. The pressure and temperature flags are `B`. On the second data row, pressure and temperature are missing. The wind direction and speed remain **65°** and **9.3 m/s** from `row[40:45]` and `row[46:51]`, respectively.

## Profile calculations

- MetPy provides examples for unit-aware profiles and parcel calculations and documents separate methods for mixed-layer CAPE/CIN, most-unstable CAPE/CIN, and bulk shear. Record the exact function and inputs used. [MetPy sounding examples](https://unidata.github.io/MetPy/latest/examples/calculations/Sounding_Calculations.html) · [Mixed-layer CAPE/CIN](https://unidata.github.io/MetPy/latest/api/generated/metpy.calc.mixed_layer_cape_cin.html) · [Bulk shear](https://unidata.github.io/MetPy/latest/api/generated/metpy.calc.bulk_shear.html)

## Check the input and layer

- If the source reports temperature **20°C** and dew point depression **5°C** at a level, the dew point at that level is **15°C** after applying the source scale.
- If station elevation is **450 m above mean sea level** and the profile is on the same height reference, a layer from **0 to 6 km above ground** corresponds to **450 to 6,450 m above mean sea level**. Confirm both endpoints lie within the usable winds before reporting bulk shear.
- When comparing an observation with a model sounding, record the horizontal offset, launch versus valid time, and any difference in terrain elevation. Use the same parcel definition and layer for like-for-like diagnostics.
- For gridded `3 km` HRRR and `0.25°` GFS parcel diagnostics (`SBCAPE`/`MLCAPE 90-0 mb` vs. `180-0 mb`/`MUCAPE 255-0 mb`), vector `0–6 km`/`0–1 km` bulk shear (`VUCSH`/`VVCSH`, note GRIB2 `s**-1` metadata quirk for `m s⁻¹`), `SRH`, `LFTX`, and `f001+` `MXUPHL`, pair with [convective indices and mesoscale diagnostics](../../convective-indices-and-mesoscale-diagnostics/SKILL.md).
- For satellite-derived `100`-level thermal/moisture profiles (**NOAA-21 `NUCAPS-EDR`** `2D` `(120, 100)` `Pressure` with `Quality_Flag == 0`) and high-vertical-resolution GNSS radio occultation soundings (**UCAR CDAAC `COSMIC-2 wetPf2`**, `0.100 km` spacing), pair with [satellite microwave and RO soundings](../../satellite-microwave-and-ro-soundings/SKILL.md).


## Non-U.S. IGRA v2 y2d replay (Sydney Airport `ASM00094767`, Dec 9, 2026)

- **Endpoint & object**: `https://www.ncei.noaa.gov/data/integrated-global-radiosonde-archive/access/data-y2d/` lists **`814`** year-to-date ZIP archives (`724` non-U.S.), using suffix **`-data-beg2026.txt.zip`** (note `-data.txt.zip` returns `HTTP 404`).
- **Decoded fixed-width sample**: `ASM00094767-data-beg2026.txt.zip` (`568,324 B`, SHA-256 `0c7250feffa9be1a...`):
  - Last sounding header: `#ASM00094767 2026 10 31 19 1839   95 ncdc-gts          -339464  1511730` -> Launch **`2026-10-31 19:00 UTC`** (actual release `18:39 UTC`), `95` levels, Sydney Airport `-33.9464°S, 151.1730°E`.
  - First level row (`LVTYP=21` surface): `101110B` (`1011.10 hPa`, `PFLAG='B'`), `GPH = 5 m`, `TEMP = 201B` (**`20.1 °C`**, `TFLAG='B'`), `RH = -9999` (missing sentinel), `DPDP = 48` (`4.8 °C` dewpoint depression -> **`Td = 15.3 °C`**), `WDIR = 308°`, `WSPD = 36` (**`3.6 m/s`**).
- For ceilometers, Doppler lidar, NOAA PSL wind profilers, AMDAR, and GNSS PWV, see [vertical profilers, ceilometers, and GNSS PWV](vertical-profilers-and-gnss.md).