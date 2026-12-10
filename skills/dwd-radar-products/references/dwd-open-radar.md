# DWD product routes and checks

| Request | DWD route | Verify |
| --- | --- | --- |
| Single-site reflectivity, Doppler velocity or dual polarization | [Site file directory](https://opendata.dwd.de/weather/radar/sites/) · [DWD ODIM sweep guide](https://www.dwd.de/DE/leistungen/opendata/help/schluessel_datenformate/hdf/ODIM-Beschreibung.pdf?__blob=publicationFile&v=2#page=3) | Match site, moment, filter, scan mode and tilt. For example, use `sweep_vol_z/ess/` for Essen volume-scan reflectivity. A published file can carry just one sweep and moment. |
| National reflectivity | [HX public files](https://opendata.dwd.de/weather/radar/composite/hx/) · [HX product sheet](https://www.dwd.de/DE/leistungen/radarprodukte/radarkomposit_hx_hdf5.pdf?__blob=publicationFile&v=2#page=1) | HX is a reflectivity composite with a documented 250 m grid. For the numeric top view, check `DBZH`, the product's actual scan bounds, and valid coverage. |
| Observed precipitation depth | [Operational RADOLAN index](https://opendata.dwd.de/weather/radar/radolan/) · [Recent RW HDF5 archives](https://opendata.dwd.de/climate_environment/CDC/grids_germany/hourly/radolan/recent/hdf5/) | RW is an hourly gauge-adjusted depth. Read the accumulation bounds from the selected object. Use the exact product identifier for other RADOLAN intervals. |
| Radar nowcast | [RADVOR directory](https://opendata.dwd.de/weather/radar/radvor/) · [RV composite directory](https://opendata.dwd.de/weather/radar/composite/rv/) · [DWD RADOLAN and RADVOR format guide](https://www.dwd.de/DE/leistungen/radolan/radolan_info/radolan_radvor_op_komposit_format_pdf.pdf?__blob=publicationFile&v=26) | Check the specific product's issue time, lead, accumulation and validity. Keep extrapolated precipitation identifiable in the result. |
| Long-term reprocessed precipitation | [CDC RADKLIM RW collection](https://opendata.dwd.de/climate_environment/CDC/help/landing_pages/doi_landingpage_RADKLIM_RW_V2017.002-en.html) · [CDC terms of use](https://opendata.dwd.de/climate_environment/CDC/Terms_of_use.pdf) | Pin the reprocessing version and inspect its coverage. The CDC Open Data terms specify CC BY 4.0. Check the terms for the selected route if it is outside CDC. |

## Observed HX file

**Decoded** (December 8, 2026): DWD's `composite_hx_20261208_1100-hd5` opened as ODIM HDF5 2.3. The top-view `DBZH` grid had 4,800 rows and 4,400 columns at 250 m spacing. The root nominal time was 11:00 UTC and the dataset reported **11:00:03–11:00:34 UTC** on December 8, 2026. At zero-based row `2589`, column `2114`, packed code `24569` decoded to **7.98 dBZ**. At row `2317`, column `2253`, code `0` meant `undetect`. The file SHA-256 was `9568e033e8211403a85a5c61304034e86ca1e3065031d8cff344806ca9415c5f`. [DWD HX listing](https://opendata.dwd.de/weather/radar/composite/hx/)

The operational listing rotates. Use a dated object and read its own metadata for any new check. Confirm current archive coverage separately when an older object is needed.

## Observed RADVOR/RV nowcast & RADKLIM check (December 9, 2026)

- **RADVOR/RV 5-min nowcast composite (`Decoded`, December 9, 2026)**: `https://opendata.dwd.de/weather/radar/composite/rv/composite_rv_20261209_1425.tar` (`11,909,120 B`, SHA-256 `8f830312bb4da92a...`) bundles `25` leads (`_000-hd5` to `_120-hd5`). Lead `composite_rv_20261209_1425_060-hd5` (`H5rad 2.3` `COMP` `MAX`, `1200×1100` `uint32`) stores 5-min extrapolated precipitation depth (`ACRR`, valid window **`15:20:00–15:25:00 UTC`**) with `gain=0.0009999999317806213`, `offset=-0.0009999999317806213`, `nodata=4294967295` (`541,494`), `undetect=0` (`443,359`), and `335,147` valid cells peaking at **`2.885 mm`**.
- **RADKLIM historical RW archive (`Endpoint checked`, December 9, 2026)**: Verified `HTTP 200` on `https://opendata.dwd.de/climate_environment/CDC/grids_germany/hourly/radolan/reproc/2017_002/bin/2023/` (`RW2017.002_202301.tar.gz`, `202302`, `202303`, ...; TAR member decode `Replay pending`). For **Decoded** operational `RW` HDF5 and CDC legacy `.bin.gz` checks, see [DWD RADOLAN precipitation](../../dwd-radolan-precipitation/SKILL.md).

- **DWD `ess` `0.5°` native ODIM vs MRRL `ESS_` Archive II (`Decoded`, December 9, 2026)**:
  - DWD `sweep_vol_z/ess/hdf5/filter_simple/` sweeps `_00`–`_09` are **not** monotonic in elevation (`_00=5.50°`, `_04=1.50°`, **`_05=0.50°`** `(360, 720)`, `_06=8.00°`, `_09=25.00°`), whereas MRRL `ESS_` reorders sweeps bottom-up (`sweep 0 = 0.483°`).
  - Matching DWD `ras07-stqual-vol5minng01_sweeph5onem_dbzh_05-2026120914380100-ess-10410-hd5` (`168,207 B`, SHA-256 `3dc7a4ba900e67ed...`, `14:38:01Z`, `el=0.50°`, `250 m` bins) against MRRL `ESS__20261209143557.ar2v` (`570,818 B`, SHA-256 `e377e31300550cb7...`, volume start `14:35:57Z`, `sw0 el=0.483°`, `first_gate=0.125 km`) yielded **`corr = 0.9835`** and **`MAE = 0.84 dBZ`** across `n = 44,366` matched valid gates (`r > 10 km`), with point-spike quantization/beam-edge offsets (for example `DWD[91, 175] = 53.30 dBZ` vs `MRRL = 24.5 dBZ` at `az=91.52°, r=43.875 km`).

## Verification status summary

| Product / Route | Evidence tier | Date verified | Checked object / summary |
| --- | --- | --- | --- |
| DWD `HX` national composite | **Decoded** | Dec 8, 2026 | `composite_hx_20261208_1100-hd5` (`4800×4400`, `24569 -> 7.98 dBZ`) |
| DWD `RADVOR/RV` 5-min nowcast (`_060-hd5`) | **Decoded** | Dec 9, 2026 | `composite_rv_20261209_1425.tar` (`1200×1100` `uint32` `ACRR`, peak `2.885 mm`) |
| DWD `sweep_vol_z/ess` (`_05` `0.50°`) vs MRRL `ESS_` | **Decoded** | Dec 9, 2026 | `ras07-..._05-2026120914380100-ess-10410-hd5` (`corr=0.9835`, `MAE=0.84 dBZ`) |
| CDC `RADKLIM 2017.002` archive directory | **Endpoint checked** | Dec 9, 2026 | `HTTP 200` on `reproc/2017_002/bin/2023/` (`RW2017.002_202301.tar.gz`..); TAR decode pending |

See also [DWD radar Python recipes](dwd-radar-recipes.md).