# KMA GK-2A, CMA FY-4B, and ISRO INSAT-3DS Technical Guide

Technical specifications, bitmask/LUT calibration formulas, CGMS/CF geostationary navigation code, and cross-satellite VZA routing supporting [Asia-Pacific geostationary satellites](../SKILL.md). Math, bitmask, diskless NetCDF4, and VZA calculations below were executed locally (`Python 3.14.0`, `numpy 2.4.2`, `netCDF4 1.7.4`, `pyproj 3.7.2`, December 10, 2026); external NSMC/MOSDAC HDF5 downloads and live S3 re-fetches are `Documented` / `Documented, Replay pending`.

## 1. Constellation Overview & Access Routes

| Satellite / Operator | Nominal SSP | Active Operational Status | Instruments & Cadence | Format & Access Route | Evidence Status |
| --- | --- | --- | --- | --- | --- |
| **KMA GK-2A** (Korea) | `128.2°E` | Operational (replaced `COMS` in Jul 2019) | `AMI` (16 bands: 0.5/1/2 km), `10-min` FD | NetCDF4 on keyless **`s3://noaa-gk2a-pds/AMI/L1B/FD/`** + KMA NMSC/API Hub | `Documented` (bitmask/GSICS/GEOS verified locally) |
| **CMA FY-4B** (China) | `105.0°E` | Relocated from `133°E` to `105°E` (early 2024, replacing `FY-4A` `104.7°E`) | `AGRI` (15 bands: 0.5/1/2/4 km, `15-min` FD) + `GIIRS` sounder (`~12 km`) | HDF5 on **CMA NSMC** portal (free registration) | `Documented, Replay pending` |
| **ISRO INSAT-3DS** (India) | `82.0°E` | Launched Feb 2024 (paired with `INSAT-3DR` at `74.0°E`) | `Imager` (6 bands: 1/4/8 km, `30-min` FD) + `Sounder` (19 ch, `~10 km`) | HDF5 on **ISRO MOSDAC** portal (free registration) | `Documented, Replay pending` |
| **JMA Himawari-9** (Japan) | `140.7°E` | Replaced `Himawari-8` Dec 13, 2022 | `AHI` (16 bands: 0.5/1/2 km, `10-min` FD) | Little-endian HSD v1.3 on keyless `s3://noaa-himawari9/` | See [Himawari AHI](../../himawari-ahi/SKILL.md) |
| **EUMETSAT Meteosat-9 IODC** | `45.5°E` | Replaced Meteosat-8 (`41.5°E`) Oct 2022 | `SEVIRI` (12 bands: 1/3 km, `15-min` FD) | Native/NetCDF via registered EUMDAC (`EO:EUM:DAT:MSG:HRSEVIRI-IODC`) | See [Meteosat imagery](../../eumetsat-meteosat-imagery/SKILL.md) |

## 2. KMA GK-2A AMI: 16 Bands, Bitmasking, GSICS & CF GEOS Navigation

### 2.1 AMI Spectral Channels & Nadir Resolutions

| Band | Name | Center (`µm`) | Nadir Res. | Key Use | Band | Name | Center (`µm`) | Nadir Res. | Key Use |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `01` | `VI004` | `0.47` | `1 km` | Aerosol, True Color blue | `09` | `WV069` | `6.9` | `2 km` | Mid-tropo water vapor |
| `02` | `VI005` | `0.51` | `1 km` | True Color green | `10` | `WV073` | `7.3` | `2 km` | Low-tropo WV / SO₂ |
| `03` | `VI006` | `0.64` | **`0.5 km`** | High-res clouds, True Color red | `11` | `IR087` | `8.6` | `2 km` | Cloud phase, dust |
| `04` | `VI008` | `0.86` | `1 km` | Vegetation, daytime mask | `12` | `IR096` | `9.6` | `2 km` | Total ozone / stratospheric intrusion |
| `05` | `NR013` | `1.38` | `1 km` | Thin daytime cirrus | `13` | `IR105` | `10.5` | `2 km` | Clean IR window, cloud-top BT |
| `06` | `NR016` | `1.61` | `1 km` | Snow/cloud ice phase | `14` | `IR112` | `11.2` | `2 km` | Split-window IR |
| `07` | `SW038` | `3.8` | `2 km` | Night fog, fire hotspots | `15` | `IR123` | `12.3` | `2 km` | Split-window / ash / SST |
| `08` | `WV063` | `6.2` | `2 km` | Upper-tropo water vapor | `16` | `IR133` | `13.3` | `2 km` | CO₂ cloud-top height |

### 2.2 13-bit DN + 2-bit QF Bitmasking & GSICS/Planck Calibration (executed locally)

In GK-2A `image_pixel_values` (`uint16`), bits `0..13` (`valid_bits` typically `11–14`, e.g., `13` -> mask `(1 << 13) - 1 = 8191`) hold the digital count, while **bits `14–15`** hold a 2-bit quality flag:
- `qf == 0` (`0..16383`): Normal valid pixel (e.g., nadir `6156`).
- `qf == 1` (`16384..32767`): Conditionally usable pixel.
- `qf == 2` (`32768..49151`): **Outside Earth scan / space corner** (e.g., `32768`).
- `qf == 3` (`49152..65535`): **Error pixel** (tracked by variable attribute `number_of_error_pixels`).

```python
import numpy as np
import netCDF4 as nc

# In-memory diskless NetCDF4 fixture mimicking gk2a_ami_le1b_ir105_fd020ge
sample_counts = np.array([[6156, 32768, 20000], [50000, 4096, 16384]], dtype=np.uint16)

with nc.Dataset("gk2a_mem.nc", mode="w", diskless=True, persist=False) as ds:
    ds.createDimension("dim_y", 2)
    ds.createDimension("dim_x", 3)
    v = ds.createVariable("image_pixel_values", "u2", ("dim_y", "dim_x"))
    v[:] = sample_counts
    v.valid_bits = 13
    v.number_of_error_pixels = int(np.sum(((sample_counts >> 14) & 0x3) == 3))
    v.gain_for_space_to_radiance = -0.0155
    v.offset_for_space_to_radiance = 130.0
    v.gsics_coeff_slope = 0.9982
    v.gsics_coeff_intercept = 0.12
    v.wavenumber_cm1 = 952.38
    v.c0, v.c1, v.c2 = -0.145, 1.0008, -1.2e-6

    raw = np.asarray(ds.variables["image_pixel_values"][:], dtype=np.uint16)
    qf = (raw >> 14) & 0x3
    dn = np.where(qf == 0, (raw & ((1 << int(v.valid_bits)) - 1)).astype(float), np.nan)
    rad_op = float(v.gain_for_space_to_radiance) * dn + float(v.offset_for_space_to_radiance)
    # Verify attribute direction in real files before applying inverse vs forward GSICS relation
    rad_gsics = (rad_op - float(v.gsics_coeff_intercept)) / float(v.gsics_coeff_slope)

    C1, C2 = 1.191042e-5, 1.4387752  # mW m^-2 sr^-1 (cm^-1)^-4 and K cm
    nu = float(v.wavenumber_cm1)
    t_eff = (C2 * nu) / np.log(1.0 + (C1 * nu**3) / rad_gsics)
    bt_k = float(v.c0) + float(v.c1) * t_eff + float(v.c2) * t_eff**2

# Verified locally:
# qf=[[0, 2, 1], [3, 0, 1]], dn_13=[[6156, 0, 3616], [848, 4096, 0]], err_pixels=1
# nadir rad_op=34.5820, rad_gsics=34.5241, BT=240.354 K; out_of_scan(32768) & err(50000) -> NaN
```

### 2.3 CGMS / CF `geostationary` Forward & Inverse Navigation (executed locally)

Both GK-2A (`lon_0 = 128.2°E`, `2 km` FD `5500×5500`: `coff=loff=2750.5`, `cfac=20466275`, `lfac=-20466275`) and FY-4B NOM (`lon_0 = 105.0°E`, `4 km` FD `2748×2748`: `coff=loff=1373.5`, `cfac=10233137`, `lfac=-10233137`) use `sweep_axis = 'y'` with WGS84 (`A = 6378.137 km`, `B = 6356.7523142 km`, `H = 42164.0 km`). Notice **negative `lfac`** places the North Pole near `line = 0` (`y_rad` positive North):

```python
import numpy as np

A, B, H = 6378.137, 6356.7523142, 42164.0
E2 = (A**2 - B**2) / A**2

def geos_fwd_cgms(lat_deg, lon_deg, lon0_deg, coff, loff, cfac, lfac):
    phi, lam, lam0 = np.deg2rad([lat_deg, lon_deg, lon0_deg])
    phi_c = np.arctan((B**2 / A**2) * np.tan(phi))
    r_l = B / np.sqrt(1.0 - E2 * np.cos(phi_c)**2)
    r1 = H - r_l * np.cos(phi_c) * np.cos(lam - lam0)
    r2 = -r_l * np.cos(phi_c) * np.sin(lam - lam0)
    r3 = r_l * np.sin(phi_c)
    rn = np.sqrt(r1**2 + r2**2 + r3**2)
    vis = (r1 * (H - r1) - r2**2 - (A**2 / B**2) * r3**2) >= 0.0
    x_rad = np.arctan(-r2 / r1)
    y_rad = np.arcsin(r3 / rn)
    col = coff + np.rad2deg(x_rad) * (cfac / 65536.0)
    line = loff + np.rad2deg(y_rad) * (lfac / 65536.0)
    return np.where(vis, line, np.nan), np.where(vis, col, np.nan)

def geos_inv_cgms(line, col, lon0_deg, coff, loff, cfac, lfac):
    x_rad = np.deg2rad((col - coff) * 65536.0 / cfac)
    y_rad = np.deg2rad((line - loff) * 65536.0 / lfac)
    cosx, sinx, cosy, siny = np.cos(x_rad), np.sin(x_rad), np.cos(y_rad), np.sin(y_rad)
    a_t = cosy**2 + (A**2 / B**2) * siny**2
    b_t = -2.0 * H * cosx * cosy
    c_t = H**2 - A**2
    sd2 = b_t**2 - 4.0 * a_t * c_t
    if sd2 < 0:
        return np.nan, np.nan
    rn = (-b_t - np.sqrt(sd2)) / (2.0 * a_t)
    s1, s2, s3 = H - rn * cosx * cosy, rn * sinx * cosy, rn * siny
    lat = np.rad2deg(np.arctan((A**2 / B**2) * s3 / np.hypot(s1, s2)))
    lon = (lon0_deg + np.rad2deg(np.arctan2(s2, s1)) + 180.0) % 360.0 - 180.0
    return float(lat), float(lon)
```

Verified locally against `pyproj 3.7.2` (`+proj=geos +lon_0=128.2 +sweep=y`, `d_scan_rad <= 2.78e-17`):
- `GK-2A` (`128.2°E`): `Seoul` -> `(line=892.17, col=2698.44, err=1.71e-13°)`; `Manila` -> `(1958.19, 2365.57, err=1.42e-14°)`; `Tokyo` -> `(972.09, 3247.26, err=2.77e-13°)`; `Sydney` -> `(4439.02, 3743.94, err=2.06e-13°)`; `London` -> `off-disk (NaN)`.
- `FY-4B` (`105.0°E`, `4 km` NOM): `Beijing` -> `(403.10, 1605.50, err=2.84e-14°)`; `Singapore` -> `(1336.13, 1340.67, err=3.97e-11°)`.

## 3. CMA FY-4B (`105.0°E`) AGRI 15-Band & GIIRS Guide

| AGRI Band | Center (`µm`) | Bandwidth (`µm`) | Nadir Res. | Notes (vs FY-4A 14-band) |
| --- | --- | --- | --- | --- |
| `C01` | `0.47` | `0.45–0.49` | `1.0 km` | Blue aerosol / True Color |
| `C02` | `0.65` | `0.55–0.75` | **`0.5 km`** | High-resolution red VIS |
| `C03` | `0.825` | `0.75–0.90` | `1.0 km` | Vegetation / NIR |
| `C04` | `1.379` | `1.371–1.386` | `2.0 km` | Daytime cirrus |
| `C05` | `1.61` | `1.58–1.64` | `2.0 km` | Snow / cloud ice phase |
| `C06` | `2.25` | `2.10–2.35` | `2.0 km` | Cloud particle effective radius |
| `C07` | `3.75` (High) | `3.50–4.00` | `2.0 km` | Fire / hotspot saturation range |
| `C08` | `3.75` (Low) | `3.50–4.00` | `4.0 km` | Surface / low cloud night fog |
| `C09` | `6.25` | `5.80–6.70` | `4.0 km` | Upper-tropospheric water vapor |
| `C10` | `6.95` | `6.75–7.15` | `4.0 km` | Mid-tropospheric water vapor |
| **`C11`** | **`7.42`** | `7.24–7.60` | `4.0 km` | **Added on FY-4B**: low-level WV |
| `C12` | `8.55` | `8.30–8.80` | `4.0 km` | Cloud phase / SO₂ / dust |
| `C13` | `10.8` | `10.3–11.3` | `4.0 km` | Clean thermal window (BT / SST) |
| `C14` | `12.0` | `11.5–12.5` | `4.0 km` | Split-window / moisture / ash |
| `C15` | `13.3` | `13.0–13.6` | `4.0 km` | CO₂ absorption / cloud-top height |

- **GIIRS Hyperspectral IR Sounder**: Interferometer spanning `680–1130 cm⁻¹` (LWIR) and `1650–2250 cm⁻¹` (MWIR) at `0.8 cm⁻¹` spectral resolution (`~12 km` nadir IFOV + `1 km` VIS context camera), retrieving 3D temperature and humidity profiles across China and adjacent oceans.
- **HDF5 LUT calibration (`NOMChannel*` / `CALChannel*`)**: Mask space (`65534`) and fill (`65535`) strictly BEFORE indexing the 12-bit (`0..4095`) calibration LUT (`CALChannel13`):

```python
import numpy as np

# Synthetic 12-bit FY-4B NOMChannel13 + CALChannel13 LUT check (executed locally)
cal_lut_fy4b = np.linspace(180.0, 330.0, 4096)
nom_ch13 = np.array([[1850, 65534], [2900, 65535]], dtype=np.uint16)
valid_fy = nom_ch13 < len(cal_lut_fy4b)
bt_fy = np.full(nom_ch13.shape, np.nan, dtype=float)
bt_fy[valid_fy] = cal_lut_fy4b[nom_ch13[valid_fy]]
# Verified locally: bt_00=247.766 K, bt_10=286.227 K, n_nan=2
```

- **NOM Grid Sizes**: Full-disk NOM grids span `2748×2748` (`4 km`), `5496×5496` (`2 km`), `10992×10992` (`1 km`), and `21984×21984` (`500 m`). NSMC also distributes static NOM `.raw` `(lat, lon)` lookup arrays alongside L1 HDF5 files.

## 4. ISRO INSAT-3DS (`82.0°E`) Imager & Sounder Guide

Always verify `Sub_Satellite_Longitude` in the HDF5 metadata (`82.0°E` for `INSAT-3DS` / `INSAT-3D` vs `74.0°E` for `INSAT-3DR`).

| Imager Dataset Key | Band | Spectral Range (`µm`) | Nadir Res. | Companion Calibration LUT Keys |
| --- | --- | --- | --- | --- |
| `IMG_VIS` | Visible | `0.55–0.75` | `1 km` | `IMG_VIS_ALBEDO` / `IMG_VIS_RADIANCE` |
| `IMG_SWIR` | Shortwave IR | `1.55–1.70` | `1 km` | `IMG_SWIR_RADIANCE` |
| `IMG_MIR` | Mid-IR | `3.80–4.00` | `4 km` | `IMG_MIR_RADIANCE`, `IMG_MIR_TEMP` |
| `IMG_WV` | Water Vapor | `6.50–7.10` | `8 km` | `IMG_WV_RADIANCE`, `IMG_WV_TEMP` |
| `IMG_TIR1` | Thermal IR-1 | `10.3–11.3` | `4 km` | `IMG_TIR1_RADIANCE`, `IMG_TIR1_TEMP` |
| `IMG_TIR2` | Thermal IR-2 | `11.5–12.5` | `4 km` | `IMG_TIR2_RADIANCE`, `IMG_TIR2_TEMP` |

- **INSAT-3DS Sounder (`19` channels)**: `18` infrared channels (SWIR, MWIR, LWIR across CO₂/H₂O/O₃ absorption lines) plus `1` visible cloud-context channel at `~10 km` (`290 µrad`) nadir sampling for atmospheric temperature/moisture/ozone profiles.
- **10-bit HDF5 LUT decoding (executed locally)**:

```python
import numpy as np

# Synthetic 10-bit INSAT-3DS IMG_TIR1 + LUTs with 1023 fill -> -999.0 sentinel
temp_lut = np.linspace(330.0, 180.0, 1024); temp_lut[1023] = -999.0
rad_lut  = np.linspace(150.0,  10.0, 1024); rad_lut[1023]  = -999.0
img_tir1 = np.array([[280, 1023], [610, 0]], dtype=np.uint16)

valid_in = (img_tir1 < len(temp_lut)) & (img_tir1 != 1023)
bt_in = np.full(img_tir1.shape, np.nan, dtype=float)
rad_in = np.full(img_tir1.shape, np.nan, dtype=float)
bt_in[valid_in] = temp_lut[img_tir1[valid_in]]
rad_in[valid_in] = rad_lut[img_tir1[valid_in]]
bt_in = np.where(bt_in < 0.0, np.nan, bt_in)
# Verified locally: bt_00=288.944 K (rad=111.681), bt_10=240.557 K, n_nan=1
```

## 5. Cross-Satellite VZA & Handoff Selector (executed locally)

Computed analytically with $R_e = 6371.0088\text{ km}$, $r_s = 42164.0\text{ km}$, horizon limb `81.31°`, and operational `VZA <= 70°` quantitative ceiling:

| City (`lat°, lon°`) | Primary GEO (`VZA`) | 2nd GEO (`VZA`) | 3rd GEO (`VZA`) | Recommended Route / Handoff Rule |
| --- | --- | --- | --- | --- |
| **Mumbai** (`19.08, 72.88`) | `INSAT-3DR` (`22.41°`) | `INSAT-3DS` (`24.69°`) | `Meteosat-9 IODC` (`38.32°`) | MOSDAC INSAT; `Meteosat-9` (`45.5°E`) via EUMDAC if open EU feed preferred. |
| **Dhaka** (`23.81, 90.41`) | `INSAT-3DS` (`29.43°`) | `FY-4B` (`32.34°`) | `INSAT-3DR` (`33.42°`) | `INSAT-3DS` near nadir; `FY-4B` (`105°E`) strong backup. |
| **Singapore** (`1.35, 103.82`) | `FY-4B` (`2.11°`) | `INSAT-3DS` (`25.60°`) | `GK-2A` (`28.56°`) | `FY-4B` sits `2°` from nadir; keyless **`GK-2A`** (`28.56°`) gives `10-min` open S3 route. |
| **Beijing** (`39.90, 116.41`) | `FY-4B` (`47.65°`) | `GK-2A` (`47.75°`) | `Himawari-9` (`52.52°`) | `FY-4B` and keyless `GK-2A` nearly tie (`0.10°` VZA gap). |
| **Manila** (`14.60, 120.98`) | **`GK-2A`** (`19.08°`) | `FY-4B` (`25.21°`) | `Himawari-9` (`28.50°`) | Keyless `s3://noaa-gk2a-pds` beats `Himawari-9` by `9.4°` VZA. |
| **Seoul** (`37.57, 126.98`) | **`GK-2A`** (`43.56°`) | `Himawari-9` (`45.87°`) | `FY-4B` (`49.27°`) | `GK-2A` primary + keyless S3. |
| **Tokyo** (`35.68, 139.65`) | **`Himawari-9`** (`41.43°`) | `GK-2A` (`43.17°`) | `FY-4B` (`55.20°`) | `Himawari-9` (`s3://noaa-himawari9`) primary; `GK-2A` near-equal keyless backup. |
| **Sydney** (`-33.87, 151.21`) | **`Himawari-9`** (`40.96°`) | `GK-2A` (`46.45°`) | `FY-4B` (`62.64°`) | `Himawari-9` primary; `GK-2A` keyless fallback (`+5.5°` VZA). |
| **Honolulu** (`21.31, -157.86`) | **`GOES-18`** (`34.22°`) | `Himawari-9` (`71.80°`, high) | `GK-2A` (`83.70°`, high) | Central Pacific handoff to [GOES ABI](../../goes-abi-imagery/SKILL.md) (`137.2°W`). |
| **Fairbanks** (`64.84, -147.72`) | `GOES-18` (`73.63°`, high) | `Himawari-9` (`90.97°`, off-disk) | `GK-2A` (`96.13°`, off-disk) | Exceeds `70°` VZA; hand off to [polar-orbiting swaths](../../polar-orbiting-satellite-swaths/SKILL.md). |

## 6. Verification Status of This File

| Check | Evidence level | Details |
| --- | --- | --- |
| `GK-2A` 13-bit DN + 2-bit QF bitmask, diskless NetCDF4 GSICS/Planck (`240.354 K`) | Documented (synthetic fixture verified locally) | `Python 3.14.0`, `numpy 2.4.2`, `netCDF4 1.7.4`, December 10, 2026 |
| CGMS/CF `geos` forward/inverse navigation (`GK-2A` & `FY-4B`, `<= 2.78e-17 rad` vs `pyproj`) | Documented (verified locally) | `Python 3.14.0`, `numpy 2.4.2`, `pyproj 3.7.2`, December 10, 2026 |
| `FY-4B` 12-bit (`65534`/`65535`) & `INSAT-3DS` 10-bit (`1023`/`-999.0`) LUT calibration | Documented (synthetic fixture verified locally) | `Python 3.14.0`, `numpy 2.4.2`, December 10, 2026 |
| 10-city spherical VZA & handoff ranking (`8` active GEO spacecraft) | Documented (verified locally) | `Python 3.14.0`, exact geometry matching `geo.py`, December 10, 2026 |
| Live `s3://noaa-gk2a-pds` object retrieval | Documented | Keyless S3 stream documented; not re-fetched in this local session |
| `CMA NSMC` (`FY-4B` HDF5) & `ISRO MOSDAC` (`INSAT-3DS` HDF5) file decodes | Documented, Replay pending | Portal registration required; `h5py` absent locally |

## Sample verification (`2026-12-10T05:32Z`)

- **`Decoded` — Live `KMA GK-2A` `AMI` `IR105` Full Disk (`s3fs 2026.9.0`, `netCDF4 1.7.5.1.post1`):** Downloaded `s3://noaa-gk2a-pds/AMI/L1B/FD/202612/10/00/gk2a_ami_le1b_ir105_fd020ge_202612100000.nc` (`34,841,524 B`, `(5500, 5500)` `uint16`): verified `channel_name = 'IR105'`, `number_of_error_pixels = 0`, `min_pixel_value = 729`, `max_pixel_value = 32768`, nadir `[2750, 2750]` 13-bit `DN = 3250`, off-disk corner `[0, 0]` `raw = 32768` (`2-bit QF = 2`), `DN_to_Radiance_Gain = -0.0198196955`, `DN_to_Radiance_Offset = 161.580139`, `earth_equatorial_radius = 6378137.0 m`.
- **`Endpoint checked`:** `satellite.nsmc.org.cn/DataPortal/cn/home/index.html` (`HTTP 200`, `85,473 B`) and `www.mosdac.gov.in/` (`HTTP 200`, `63,621 B`); bulk HDF5 downloads remain registration-gated (`Replay pending`).
