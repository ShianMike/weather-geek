---
name: asia-pacific-geo-satellites
description: Retrieve, decode, calibrate, and navigate Asia-Pacific and Indian Ocean geostationary satellite imagery and sounders across KMA GK-2A AMI (128.2 deg E, keyless s3://noaa-gk2a-pds/AMI/L1B/FD/, 13-bit DN + 2-bit QF bitmasking, GSICS coefficients, CF GEOS navigation), CMA FY-4B AGRI/GIIRS (105.0 deg E, NSMC portal, 15-band AGRI, NOM projection & LUTs), and ISRO INSAT-3DS (82.0 deg E, MOSDAC portal, 6-band Imager + 19-channel Sounder HDF5 LUTs), plus cross-satellite VZA and handoff selection with Himawari-9 and Meteosat-IODC.
metadata:
  source: self
  source_type: self
  risk: safe
  category: satellite-observations
---

# Asia-Pacific Geostationary Satellites (`GK-2A`, `FY-4B`, `INSAT-3DS`)

Select, calibrate, bitmask, and geolocate full-disk observations across the three primary Asia-Pacific and Indian Ocean meteorological geostationary operators—**KMA GK-2A** (`128.2°E`), **CMA FY-4B** (`105.0°E`), and **ISRO INSAT-3DS** (`82.0°E`)—alongside seamless Viewing Zenith Angle (VZA) handoffs to **JMA Himawari-9** (`140.7°E`), **EUMETSAT Meteosat-9 IODC** (`45.5°E`), **GOES-18** (`137.2°W`), and polar-orbiting swaths above `70°` VZA.

## When to Use

- You need **keyless full-disk NetCDF4 imagery** over Korea, East China, the Philippines, or the western Pacific from **KMA GK-2A AMI** (`s3://noaa-gk2a-pds/AMI/L1B/FD/`), including `13-bit` DN / `2-bit` quality-flag bitmasking, `gsics_coeff_*` radiance adjustment, Planck brightness temperature, and CGMS/CF `geos` navigation.
- You need **CMA FY-4B** (`105.0°E`) 15-band **AGRI** imagery (including the `7.42 µm` low-level water vapor channel) or **GIIRS** hyperspectral infrared vertical soundings via the NSMC Fengyun portal, mapped onto the NOM geostationary grid with LUT calibration.
- You need **ISRO INSAT-3DS** (`82.0°E`, alongside `INSAT-3DR` at `74.0°E`) 6-band **Imager** or 19-channel **Sounder** HDF5 products via MOSDAC, calibrating 10-bit digital counts through `IMG_*_RADIANCE` and `IMG_*_TEMP` lookup tables.
- You need to rank overlapping geostationary missions by spherical **Viewing Zenith Angle (`VZA`)** and data-access openness (`keyless S3` vs `registered portal`) across South Asia, East Asia, Oceania, and the Pacific.
- Pair neighboring disks and downstream workflows with [Himawari AHI](../himawari-ahi/SKILL.md), [EUMETSAT Meteosat imagery](../eumetsat-meteosat-imagery/SKILL.md), [GOES ABI imagery](../goes-abi-imagery/SKILL.md), [satellite product discovery](../satellite-product-discovery/SKILL.md), [satellite RGB and derived imagery](../satellite-rgb-and-derived-imagery/SKILL.md), [polar-orbiting satellite swaths](../polar-orbiting-satellite-swaths/SKILL.md), and [radar and satellite comparison](../radar-satellite-comparison/SKILL.md).

## Required Inputs

1. **Target point or footprint & UTC time**: Latitude/longitude (`-90..90`, `-180..180`), bounding box (split at `±180°` if crossing the antimeridian), and UTC acquisition window (check historical spacecraft handoffs: `COMS` before Jul 2019 -> `GK-2A`; `FY-4A` `104.7°E` / `FY-4B` `133°E` -> `FY-4B` `105.0°E` operational since early 2024; `INSAT-3D`/`3DR` -> `INSAT-3DS` 2024+).
2. **Physical quantity & spectral band**: Visible/NIR reflectance (`%` or fraction), thermal IR brightness temperature (`K`), radiance (`mW m⁻² sr⁻¹ (cm⁻¹)⁻¹` or `W m⁻² sr⁻¹ µm⁻¹`), or vertical temperature/moisture sounding profile.
3. **Access & registration preference**: Anonymous cloud replay (`s3://noaa-gk2a-pds` or `s3://noaa-himawari9`) vs registered portal retrieval (`KMA NMSC/API Hub`, `CMA NSMC`, `ISRO MOSDAC`—never store credentials or tokens in code or logs).

## Procedure

1. **Rank candidate geostationary sensors by spherical VZA and access tier.**
   - Compute Earth central angle $\cos\theta = \cos\phi\cos(\lambda - \lambda_0)$ and viewing zenith angle $\mathrm{VZA} = \arccos\!\left((r_s\cos\theta - R_e)/\sqrt{R_e^2 + r_s^2 - 2 R_e r_s \cos\theta}\right)$ ($R_e = 6371.0088\text{ km}$, $r_s = 42164.0\text{ km}$, horizon limb $\theta \approx 81.31^\circ$).
   - Enforce **`VZA <= 70°`** for quantitative retrievals and cloud-top brightness temperatures. For **`VZA > 70°`** (high latitudes, e.g., Fairbanks `64.8°N`), switch to polar-orbiting [VIIRS / Metop swaths](../polar-orbiting-satellite-swaths/SKILL.md). When `GK-2A` (`128.2°E`) and `Himawari-9` (`140.7°E`) overlap in East Asia/Australia within ~2–5° VZA, prefer whichever offers keyless cloud objects for the target date (`s3://noaa-gk2a-pds` vs `s3://noaa-himawari9`) or lower local VZA (`Manila`: `GK-2A` `19.08°` vs `Himawari-9` `28.50°`; `Tokyo`/`Sydney`: `Himawari-9` `41.43°`/`40.96°`). Over South Asia (`Mumbai`, `Dhaka`), route to `INSAT-3DR`/`3DS` (MOSDAC) or keyless-fallback `Meteosat-9 IODC` (`45.5°E` via EUMDAC).

2. **Decode KMA GK-2A AMI (`128.2°E`) bitmasks, GSICS calibration, and CF GEOS geometry.**
   - Locate full-disk Level 1B NetCDF4 objects (`10-min` cadence, `16` AMI bands: `0.5 km` `VI006`, `1 km` `VI004/VI005/VI008/NR013/NR016`, `2 km` `SW038/WV063/WV069/WV073/IR087/IR096/IR105/IR112/IR123/IR133`) in keyless `s3://noaa-gk2a-pds/AMI/L1B/FD/<YYYYMM>/<DD>/<HH>/` (prior repo evidence Dec 9, 2026 confirmed `5500×5500` `uint16` `IR096` decoding; KMA NMSC / API Hub serve full KMA catalog).
   - **Mask raw `uint16` `image_pixel_values` BEFORE scaling:** unpack the 2-bit quality flag `qf = (raw >> 14) & 0x3` (`0` normal valid, `1` conditionally usable, **`2` out-of-scan / space e.g. `32768`**, **`3` error e.g. `>= 49152`**) and mask `dn = raw & ((1 << valid_bits) - 1)` (`valid_bits` typically `11–14`, e.g., `13` -> `8191` mask). Inspect `number_of_error_pixels`.
   - Convert counts to operational radiance `L_op = gain * dn + offset`, apply **GSICS correction** using `gsics_coeff_slope` / `gsics_coeff_intercept` (verify attribute direction in metadata), and compute IR brightness temperature via inverse Planck (`C1 = 1.191042e-5`, `C2 = 1.4387752`, wavenumber $\nu$ in `cm⁻¹`) plus band correction `(c0, c1, c2)`.
   - Navigate with CGMS/CF `geostationary` (`sweep_axis='y'`, `lon_0=128.2°E`, `cfac=20466275`, `lfac=-20466275`, `coff=loff=2750.5` for `2 km` FD; note negative `lfac` maps North -> line `0`!).

3. **Decode CMA FY-4B (`105.0°E`) AGRI 15-band & GIIRS NOM HDF5 products.**
   - Retrieve `FY-4B` `L1` full-disk (`15-min` cadence, `2748×2748` at `4 km`, `5496²` at `2 km`, `10992²` at `1 km`, `21984²` at `500 m`) or `GIIRS` hyperspectral IR interferograms (`680–1130 cm⁻¹` LWIR, `1650–2250 cm⁻¹` MWIR at `0.8 cm⁻¹` resolution, `~12 km` footprint) from the registered CMA NSMC portal. Distinguish `FY-4B`'s **15 AGRI channels** (which add `C11` `7.42 µm` low-level water vapor) from `FY-4A`'s 14 channels.
   - Open HDF5 (`NOMChannel01..15` counts, `CALChannel01..15` calibration LUTs) with `h5py` or `Satpy` (`agri_fy4b_l1`). **Mask fill (`65535`) and space (`65534`) counts strictly BEFORE indexing into `CALChannel*` LUTs** (`valid = raw < len(lut)`), keeping `NaN` for invalid pixels. Map `(lat, lon) <-> (line, col)` using the file's NOM GEOS projection attributes (`lon_0=105.0°E`, `sweep_axis='y'`) or NSMC's companion `.raw` geolocation lookup tables.

4. **Decode ISRO INSAT-3DS (`82.0°E`) Imager & Sounder HDF5 LUTs.**
   - Retrieve `INSAT-3DS` (`82.0°E`; verify `Sub_Satellite_Longitude` inside file metadata vs `INSAT-3DR` at `74.0°E`) `3DSIMG` (6-band Imager: `1 km` `IMG_VIS` `0.55–0.75 µm`, `1 km` `IMG_SWIR` `1.55–1.70 µm`, `4 km` `IMG_MIR` `3.8–4.0 µm`, `8 km` `IMG_WV` `6.5–7.1 µm`, `4 km` `IMG_TIR1` `10.3–11.3 µm`, `4 km` `IMG_TIR2` `11.5–12.5 µm`) or `3DSSND` (19-channel Sounder: `18` IR + `1` VIS at `~10 km` nadir) HDF5 products from MOSDAC (free registration).
   - Read raw 10-bit integer counts (`IMG_TIR1`, etc.), mask fill counts (`1023` / `_FillValue`), index into the embedded 1024-entry `IMG_TIR1_RADIANCE` and `IMG_TIR1_TEMP` LUTs, and filter any sentinel entries (`< 0`, e.g., `-999.0`) before downstream radiance/BT calculations.

5. **Document cross-satellite provenance and comparability caveats.**
   - When comparing brightness temperatures across `GK-2A IR105` (`10.5 µm`), `FY-4B C13` (`10.8 µm`), `Himawari-9 B13` (`10.4 µm`), and `INSAT-3DS TIR1` (`10.3–11.3 µm`), record spectral response center/width differences, pixel VZA (parallax and atmospheric limb cooling grow rapidly beyond `60°` VZA), GSICS vs non-GSICS calibration mode, and nominal vs actual scan-line acquisition time.

Full channel tables, bitmask/LUT/Planck/GEOS Python recipes, and VZA benchmark tables live in [GK-2A, FY-4B, and INSAT-3DS reference guide](references/gk2a-fy4b-insat3ds-guide.md).

## Output and Verification

Report:
- Selected spacecraft, orbital longitude verified in metadata, instrument (`AMI` / `AGRI` / `GIIRS` / `Imager` / `Sounder`), channel ID and wavelength (`µm`), UTC scan slot, and VZA (`deg`) at target.
- Route and access status (`Documented` / `Decoded` / `Documented, Replay pending`), package versions (`python`, `numpy`, `netCDF4`, `h5py`/`satpy`), and exact quality-flag / fill masks applied (`qf == 0`, `65534`/`65535`, `1023`).
- Calibrated value and units (`mW m⁻² sr⁻¹ (cm⁻¹)⁻¹`, `%` reflectance, or `K` brightness temperature), resolved `(line, col)` and GEOS round-trip error, and any `VZA > 70°` escalation to polar swaths.

## Realistic Example

Verify bitmasking, GSICS/Planck calibration, CGMS/CF GEOS navigation, HDF5 LUT masking, and multi-satellite VZA routing locally (`Python 3.14.0`, `numpy 2.4.2`, `netCDF4 1.7.4` in-memory `diskless=True`, December 10, 2026):
- **GK-2A 13-bit DN + 2-bit QF & GSICS/Planck**: Input `uint16` `[6156, 32768, 20000]` / `[50000, 4096, 16384]` unpacks to `qf = [[0, 2, 1], [3, 0, 1]]` and `dn_13 = [[6156, 0, 3616], [848, 4096, 0]]` (`number_of_error_pixels = 1`). Masking `qf != 0` sets `32768` (`out-of-scan`) and `50000` (`error`) strictly to `NaN`; nadir count `6156` calibrates to operational radiance `34.5820`, GSICS radiance `34.5241`, and Planck brightness temperature **`240.354 K`**.
- **CGMS/CF GEOS navigation (`pyproj` cross-check `<= 2.78e-17 rad`)**:
  - `GK-2A` (`128.2°E`, `2 km` FD `5500×5500`): `Seoul (37.5665°N, 126.9780°E)` -> `(line=892.17, col=2698.44)` (`roundtrip_err = 1.71e-13°`); `Manila` -> `(1958.19, 2365.57)`; `Tokyo` -> `(972.09, 3247.26)`; `Sydney` -> `(4439.02, 3743.94)`; `London` -> **`off-disk (NaN)`**.
  - `FY-4B` (`105.0°E`, `4 km` NOM `2748×2748`): `Beijing (39.9042°N, 116.4074°E)` -> `(403.10, 1605.50)` (`err = 2.84e-14°`); `Singapore` -> `(1336.13, 1340.67)`.
- **FY-4B & INSAT-3DS LUT masking**: Synthetic `FY-4B NOMChannel13` yields `247.766 K` and `286.227 K` with `2` masked fill/space pixels (`65534`/`65535`); synthetic `INSAT-3DS IMG_TIR1` yields `288.944 K` (`rad=111.681`) and `240.557 K` with `1` masked fill pixel (`1023`).
- **10-city VZA handoff ranking**: Optimal primary sensors select `INSAT-3DR` (`22.41°`) / `INSAT-3DS` (`24.69°`) at Mumbai, `INSAT-3DS` (`29.43°`) at Dhaka, `FY-4B` (`2.11°`) at Singapore, `FY-4B`/`GK-2A` (`47.65°`/`47.75°`) at Beijing, `GK-2A` (`19.08°`, `43.56°`) at Manila and Seoul, `Himawari-9` (`41.43°`, `40.96°`) at Tokyo and Sydney, `GOES-18` (`34.22°`) at Honolulu, and flags `Fairbanks` (`GOES-18 73.63°`, `Himawari-9/GK-2A off-disk`) for polar VIIRS/Metop handoff.

## Material Limitations

- **Portal registration & local `h5py` gap**: Live `CMA NSMC` (`FY-4B`) and `ISRO MOSDAC` (`INSAT-3DS`) downloads require free user accounts (and `h5py` was absent in the local Python environment), so HDF5 LUT recipes for `FY-4B` and `INSAT-3DS` are verified on synthetic fixtures (`Documented, Replay pending` for live portal files). Live `s3://noaa-gk2a-pds` objects were not re-fetched during this local verification run (`Documented`).
- **GSICS convention check**: Depending on processing baseline, GSICS correction attributes in L1B NetCDF headers may represent forward `(L_ref - intercept) / slope` or inverse `slope * L_op + intercept`; always inspect the variable's `long_name` / `comment` metadata before applying `gsics_coeff_*`.
- **Limb parallax & high-VZA distortion**: Beyond `60°–70°` VZA, slant-path atmospheric absorption cools IR window brightness temperatures and high convective tops displace horizontally away from nadir; apply parallax correction before comparing against surface radar ([radar and satellite comparison](../radar-satellite-comparison/SKILL.md)).
