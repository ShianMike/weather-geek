# Verified archive samples

The two archive files are about 42 MB combined. These PowerShell examples run from the skill directory and save the files to a new temporary folder. The CLI takes local filenames.

```powershell
$samples = [System.IO.Directory]::CreateTempSubdirectory('weather-toolkit-')
$goes = Join-Path $samples.FullName 'OR_ABI-L2-CMIPF-M6C13_G19_s20251601800211_e20251601809532_c20251601809581.nc'
$radar = Join-Path $samples.FullName 'KTLX20240507_021123_V06'
Invoke-WebRequest -Uri 'https://noaa-goes19.s3.amazonaws.com/ABI-L2-CMIPF/2025/160/18/OR_ABI-L2-CMIPF-M6C13_G19_s20251601800211_e20251601809532_c20251601809581.nc' -OutFile $goes
Invoke-WebRequest -Uri 'https://unidata-nexrad-level2.s3.amazonaws.com/2024/05/07/KTLX/KTLX20240507_021123_V06' -OutFile $radar
Get-FileHash -LiteralPath $goes, $radar -Algorithm SHA256
```

| File | Expected bytes | Expected SHA-256 |
| --- | ---: | --- |
| GOES-19 ABI Band 13 CMI full disk, 2025-06-09 at 18:00 UTC | 23,851,861 | `6fbac1a6c89bc68c531971169eb9c3967537281781cb1a78ed400ca602d794dd` |
| KTLX Level II, 2024-05-07 at 02:11:23 UTC | 18,313,415 | `ff49ea812d6a4cf8ce313d069baa498b946eea57af4a965e5521c724f75b54ce` |

### GOES ABI

```powershell
python scripts/weather.py goes-pixel $goes --row 1050 --column 1200
python scripts/weather.py goes-pixel $goes --row 0 --column 0
```

Expect **316.38 K** at **33.96626° N, 112.66702° W**, quality code `0`, at the first pixel. Allow `0.01 K` and `0.001°` in each coordinate. The second pixel should return `off_earth` with null coordinates and value. [NOAA GOES data collection](https://www.ncei.noaa.gov/products/goes-terrestrial-weather-abi-glm) · [NOAA GOES-19 reference grid](https://www.star.nesdis.noaa.gov/atmospheric-composition-training/documents/goes19_abi_full_disk_lat_lon.zip)

### NEXRAD

```powershell
python scripts/weather.py nexrad-gate $radar --sweep 1 --ray 4 --moment VEL --gate 0
python scripts/weather.py nexrad-gate $radar --sweep 1 --ray 4 --moment VEL --gate 69
python scripts/weather.py nexrad-gate $radar --sweep 1 --ray 4 --moment VEL --gate 282
python scripts/weather.py nexrad-gate $radar --sweep 1 --ray 4 --moment VEL --gate 370
python scripts/weather.py nexrad-gate $radar --sweep 1 --ray 4 --moment REF --gate 365
```

These samples use elevation number `2` and azimuth number `5`, at roughly `158.178°`. Velocity gates `0` and `69` are **−7.5 m/s** and **+23.0 m/s** at slant ranges of **2,125 m** and **19,375 m**. Gates `282` and `370` are `range_folded` and `below_threshold`. Reflectivity gate `365` is valid **0 dBZ**. [NOAA NEXRAD Level II product documentation](https://www.ncei.noaa.gov/products/radar/next-generation-weather-radar) · [NEXRAD open archive listing](https://registry.opendata.aws/noaa-nexrad/)

### BUFKIT

```powershell
Invoke-WebRequest -Uri 'https://www.weather.gov/source/otx/bufkit/gfs_kpdx.buf' -OutFile 'gfs_kpdx.buf'
python scripts/weather.py bufkit-parse gfs_kpdx.buf
python scripts/weather.py bufkit-parse gfs_kpdx.buf --forecast-hour 3
```

The Spokane office file `gfs_kpdx.buf` (checked 2026-12-10, `620,589 B`, CRLF text, 141 forecast hours for KPDX from 2026-05-08 12:00Z) parses with station `KPDX`, `SNPARM` `PRES;TMPC;TMWC;DWPC;THTE;DRCT;SKNT;OMEG;HGHT`, and the GFS surface series (`PMSL`, `T2MS`, `TD2M`, and other station-hour parameters). At forecast hour `0` the file's own GEMPAK values decode as `LCLP = 957.02 hPa`, `LCLT = 278.84 K`, and `PWAT = 13.95 mm`; `bufkit-parse` computes the surface-based parcel LCL as **956.97 hPa / 278.84 K (5.69 °C)**, precipitable water as **13.90 mm**, and CAPE/CIN of **0.0 J/kg**, matching the file's `CAPE = 0.00` and `CINS = 0.00` for that stable profile. Across all 141 forecast hours the computed LCL temperature matches `LCLT` exactly to **0.01 K**, the computed LCL pressure stays within **0.25 hPa** of `LCLP`, and computed precipitable water stays within **0.1 mm** of `PWAT`. Missing values (`-9999.00`, for example `DWPC` at 141.3 hPa and all higher levels) decode as `null`. [BUFKIT homepage](https://training.weather.gov/wdtd/tools/BUFKIT/) · [parameter definitions](http://www.meteo.psu.edu/bufkit/bufkit_parameters.txt)

### NWS alerts

```powershell
python scripts/weather.py nws-alerts --area OR
python scripts/weather.py nws-alerts --file saved_alerts.geojson
```

Checked 2026-12-10: `GET https://api.weather.gov/alerts/active?area=OR` with `User-Agent: WeatherDataToolkit/0.2 (weather-nerd command-line toolkit)` returned HTTP 200 with `7` features (Wind Advisory among them, all with `geometry: null`, decoded through their `ORZ`/`WAZ` UGC zones and empty VTEC lists). `?point=45.52,-122.68` and the URL-encoded form `point=45.52%2C-122.68` both return HTTP 200 (`0` features at check time), while the current API rejects a `limit` parameter with HTTP 400 (`query.limit is not recognized`), so the toolkit only sends `area` or `point`. A VTEC string such as `/O.NEW.KAKQ.TO.W.0001.240101T1705Z-240101T1745Z/` decodes to product class `O`, action `NEW` (new event), office `KAKQ`, phenomenon `TO`, significance `W`, event tracking number `1`, with begin `2024-01-01T17:05:00Z` and end `2024-01-01T17:45:00Z`. [api.weather.gov service reference](https://www.weather.gov/documentation/services-web-api) · [VTEC users guide](https://www.weather.gov/vtec/)

### ERA5 grid and geostationary geometry

```powershell
python scripts/weather.py era5-info --point 52.52 -97.44 --time 2026-12-10T14:30Z
python scripts/weather.py geo-vza --point 52.52 13.405
```

`era5-info` normalizes the western longitude `-97.44°` to **262.56°E** and snaps to node **262.50°E / 52.50°N**, reports the cos(latitude) spherical weight **0.608761** for `52.5°`, the descending `latitude=slice(90, -90)` selection, and the exact `gs://gcp-public-data-arco-era5/ar/full_37-1h-0p25deg-chunk-1.zarr-v3` plus `s3://nsf-ncar-era5/e5.oper.{an.sfc,an.pl,fc.sfc.accumu,invariant}` paths; a sub-hourly time resolves to the containing hourly step (`14:30Z` to `14:00Z`). For Berlin, `geo-vza` ranks **Meteosat-12** first with a viewing zenith angle of **61.33°** (elevation `28.67°`), flags INSAT-3DS as `high_viewing_angle` at **85.84°**, and marks GOES-19 `off_disk` because its central angle `89.15°` exceeds the **81.31°** disk edge; at the subsatellite point the angle is exactly `0°` with slant range `35,793.0 km`, and the antipode is off disk for the nearest satellite. [ARCO-ERA5](https://registry.opendata.aws/ecmwf-era5/) · [geostationary coverage](https://www.eumetsat.int/weather-satellites)

### GRIB2 `.idx` and ECMWF `.index` byte ranges

```powershell
python scripts/weather.py grib-idx --file gfs.t00z.pgrb2.0p25.f000.idx --var PRMSL --level "mean sea level"
python scripts/weather.py grib-idx --url https://nomads.ncep.noaa.gov/pub/data/nccf/com/aigfs/prod/aigfs.20261210/00/model/atmos/grib2/aigfs.t00z.sfc.f006.grib2.idx --var TMP --level "2 m above ground"
python scripts/weather.py grib-idx --file ifs_0p25_oper.index --var 2t
```

`grib-idx` auto-detects wgrib2 `.idx` lines and ECMWF Open Data JSON-lines `.index` sidecars. For consecutive sub-messages sharing a starting byte offset (such as `4.1` and `4.2`), `end_byte` resolves to one byte before the next strictly greater offset, and the final record in a `.idx` file emits an open-ended range (`bytes=<start>-`). In the verified NOAA GFS `20261208/00Z` check, `1:0:d=2026120800:PRMSL:mean sea level:anl:` followed by record `2` at byte `869669` yields `Range: bytes=0-869668` (`869,669` bytes). [NOAA NCEP AIGFS inventory](https://www.nco.ncep.noaa.gov/pmb/products/aigfs/) · [ECMWF Open Data](https://www.ecmwf.int/en/forecasts/datasets/open-data)

### ODIM `H5rad 2.x` inspection and cell sampling

```powershell
python scripts/weather.py odim-inspect volume.h5
python scripts/weather.py odim-inspect volume.h5 --dataset dataset1 --quantity DBZH --row 226 --col 79
python scripts/weather.py odim-inspect composite.h5 --quantity ACRR --row 0 --col 0
```

`odim-inspect` imports `netCDF4` or `h5py` lazily at runtime (so `--help` runs cleanly without optional HDF5 packages), reports `Conventions`, `odim_version`, root `what`/`where` groups, numerically sorted `dataset1..N` sweeps (`elangle_deg`, `nbins`, `nrays`, `rstart`, `rscale_m`, and `rstart_units` `km` in ODIM 2.0–2.3 vs `m` in 2.4), and per-quantity `gain`, `offset`, `nodata`, and `undetect`. When `--row` and `--col` are supplied, raw packed values are tested against `nodata` (including unsigned wraparound such as `-1` on `uint8` `255` and `NaN` floats) and `undetect` before applying `raw * gain + offset`, returning explicit `status` values (`valid`, `undetect`, `nodata`). [ODIM 2.4 specification](https://www.eumetnet.eu/wp-content/uploads/2021/07/ODIM_H5_v2.4.pdf)

### NHC aircraft reconnaissance (`HDOB`, `VDM`, `RECCO`, `TEMP DROP`)

```powershell
python scripts/weather.py recon-parse --text "URNT15 KNHC 281430`nNOAA2 1218A KATRINA HDOB 05 20050828`n142230 2612N 08752W 7010 03057 9282 +102 +102 141153 166 148 999 00"
python scripts/weather.py recon-parse --file vdm_bulletin.txt --type vdm
python scripts/weather.py recon-parse --file dropsonde.txt --type temp_drop
```

On the Katrina `HDOB` line above, `recon-parse` decodes `2005-08-28T14:22:30Z`, `26.2° N, 87.87° W`, flight-level pressure `701.0 hPa`, extrapolated SLP `928.2 hPa`, 30-s flight-level wind `141° / 153 kt`, 10-s peak `166 kt`, SFMR surface wind `148 kt`, and rain rate `null` (`999`). Above `550 hPa` (e.g., NOAA G-IV missions), `XXXX` switches cleanly to D-value in meters (`>= 5000 -> 5000 - XXXX`). For `TEMP DROP` `62626` lines (such as Hurricane Sam 2021 `OB 19`), `recon-parse` extracts `EYEWALL`, `MBL WND`, `DLM WND`, `WL 150`, `REL`/`SPL` positions and times, and FM 37 `+500` high-wind codes (`73045 -> 230° / 145 kt`). [NHC Reconnaissance](https://www.nhc.noaa.gov/recon.php)

### WMO `FM 12` SYNOP bulletins

```powershell
python scripts/weather.py synop-parse --text "AAXX 12124 72357 32970 41812 10200 20100 39815 40132 52012 60021 70210="
python scripts/weather.py synop-parse --file synop_bulletin.txt
```

The sample decodes station `72357` at `12 UTC` (`wind_unit: kt`), cloud `4/8`, wind `180° / 12 kt`, air temperature `20.0 °C`, dewpoint `10.0 °C`, station pressure `981.5 hPa`, sea-level pressure `1013.2 hPa` (handling rollover across `950.0–1049.9 hPa`), 3-h pressure tendency `+1.2 hPa` (`a=2` increasing), precipitation `2.0 mm` over `6 h` (`tR=1`, while preserving `6990x` as `trace` and `6991x–6999x` as `0.1–0.9 mm`), and `70210`. Section 3 (`333 ...`) tokens are kept isolated so maximum/minimum temperature groups never overwrite Section 1 air temperature or dewpoint.

### GNSS Precipitable Water Vapor (`gnss-pwv`)

```powershell
python scripts/weather.py gnss-pwv --trotot-mm 2228.1 --lat 45.9558 --elev-m 200.9 --pressure-hpa 961.29 --temp-k 259.66
python scripts/weather.py gnss-pwv --trotot-mm 2374.1 --lat 45.9558 --elev-m 200.9 --pressure-hpa 977.26 --temp-k 297.23
python scripts/weather.py gnss-pwv --file ALGO.2026.001.trop.gz --lat 45.9558 --elev-m 200.9 --pressure-hpa 961.29 --temp-k 259.66
```

Checked against the Algonquin (`ALGO`) UNR IGS20 replay: the winter case (`TROTOT = 2228.1 mm`, `P = 961.29 hPa`, `T = 259.66 K`) yields `ZHD = 2188.59 mm`, `ZWD = 39.51 mm`, `Tm = 257.16 K`, `Pi = 0.14680`, and **`PWV = 5.80 mm`**; the summer case (`TROTOT = 2374.1 mm`, `P = 977.26 hPa`, `T = 297.23 K`) yields `ZHD = 2224.95 mm`, `ZWD = 149.15 mm`, `Pi = 0.16198`, and **`PWV = 24.16 mm`**. Non-finite inputs, `999.9 mm` UNR missing sentinels, out-of-range parameters, and non-physical negative `ZWD` (such as passing a `1000 hPa` sea-level pressure on the winter case) exit cleanly without tracebacks. [UNR IGS20 tropospheric archive](https://geodesy.unr.edu/gps_timeseries/IGS20/trop/)
