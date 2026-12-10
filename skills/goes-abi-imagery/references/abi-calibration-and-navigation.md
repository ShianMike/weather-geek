# ABI L1b calibration and fixed-grid navigation

This reference covers Level 1b (`Rad`) retrieval, radiance calibration, and the exact fixed-grid navigation math for the ABI `goes_imager_projection`. It complements the [GOES archive check](goes-sample.md), which fixes a verified L2 CMI sample. The equations follow the GOES-R Product Definition and User's Guide (PUG), Volume 5, Section 4.2, as presented in NOAA's fixed-grid training; the PUG and data book are indexed at the [GOES-R documents page](https://www.goes-r.gov/resources/docs.html) (endpoint checked `2026-12-10`).

## Active platforms, buckets, and objects

| Platform | Role | Projection origin | Anonymous bucket |
| --- | --- | --- | --- |
| GOES-19 | GOES-East operational | `-75.2` | `s3://noaa-goes19` (`https://noaa-goes19.s3.amazonaws.com`) |
| GOES-18 | GOES-West operational | `-137.2` | `s3://noaa-goes18` (`https://noaa-goes18.s3.amazonaws.com`) |
| GOES-16 / GOES-17 | earlier dates | `-75.2` / `-137.2` | `s3://noaa-goes16` / `s3://noaa-goes17` |

- Endpoint checked `2026-12-10`: both `noaa-goes19` and `noaa-goes18` list `ABI-L1b-RadF/2025/...` and `ABI-L1b-RadF/2026/...` prefixes, so L1b full-disk radiances are published for both active platforms.
- Always read `longitude_of_projection_origin` from the file's `goes_imager_projection` instead of hard-coding it; the platform table above is the operational snapshot.
- Object names carry the scan times: `OR_ABI-L1b-RadF-M6C13_G19_s20251601800211_e20251601809532_c20251601809576.nc` is the L1b Band 13 full disk whose scan starts `2025-06-09T18:00:21Z` (endpoint checked `2026-12-10`, listed under `ABI-L1b-RadF/2025/160/18/`). Its L2 CMI counterpart for the same scan is the archived object in the [GOES archive check](goes-sample.md), `OR_ABI-L2-CMIPF-M6C13_G19_s20251601800211_e20251601809532_c20251601809581.nc`.
- Band-to-band L1b resolutions: C02 `0.5 km`, C01/C03/C05 `1 km`, the rest `2 km`. Full disk is `5424 x 5424` at `2 km`; CONUS is `2500 x 1500` at `2 km` (Documented, PUG). Confirm each file's actual `x`/`y` dimensions before indexing.

## Calibration from `Rad`

L1b stores packed radiances in the `Rad` variable (declared units in the file). Readers that honor `scale_factor`/`add_offset` deliver physical radiances directly.

### Reflective bands C01-C06

```
RF  = kappa0 * Rad            # reflectance factor, kappa0 from Rad attributes
BRF = RF / cos(SZA)            # bidirectional reflectance factor
```

- `kappa0` comes from the `Rad` variable attributes; keep the file's declared radiance units when applying it.
- Compute the solar zenith angle `SZA` at the pixel's geodetic location and the scan start time, and mask `SZA >= 90 deg` (night) rather than dividing by a negative cosine.

### Emissive bands C07-C16

```
Tb = ( planck_fk2 / ln( (planck_fk1 / Rad) + 1 ) - planck_bc1 ) / planck_bc2
```

- Coefficients `planck_fk1`, `planck_fk2`, `planck_bc1`, `planck_bc2` come from the `Rad` variable attributes, per band and spacecraft.
- Guard the logarithm: mask `Rad <= 0` to `NaN` first. `Rad = 0` makes the log argument infinite and negative radiances are unphysical; without the mask the formula yields garbage or a floating-point error instead of a missing value.
- Local deterministic check (`2026-12-10`, NumPy): the inverse is exact against the forward band-adjusted Planck function `L = planck_fk1 / (exp(planck_fk2 / (planck_bc1 + planck_bc2 * T)) - 1)` over `180-400 K` (max `|Tb - T| = 5.7e-14 K`), and `Rad <= 0` maps to `NaN`.
- Band 13 (10.3 um) is the clean longwave window used by the archive check; band 7 (3.9 um) also has a reflective solar component, so state which part of the signal you mean when using it during daylight.

## Exact fixed-grid navigation

The file's `goes_imager_projection` variable carries the projection attributes used below: `semi_major_axis` (6378137.0 m), `semi_minor_axis` (6356752.31414 m), `perspective_point_height` (35786023.0 m), `longitude_of_projection_origin`, and `sweep_angle_axis`. For ABI the sweep axis is `"x"`: the east-west scan angle `x` is a rotation about the polar axis, then the north-south angle `y` tilts the line of sight. Grids with `sweep_angle_axis = "y"` (Himawari AHI, Meteosat) decompose the angles differently; use [Himawari AHI](../../himawari-ahi/SKILL.md) or [Meteosat imagery](../../eumetsat-meteosat-imagery/SKILL.md) for those. In the file, `x` increases east and `y` increases north; rows run north to south, so `y[0]` is the positive north edge.

```python
import numpy as np

def abi_xy_to_latlon(x, y, p):
    """ABI fixed-grid scanning angles (rad) -> geodetic lat/lon (deg).

    x, y: the file's 'x'/'y' variables (or any scan angles); p: the
    goes_imager_projection variable. Returns (lat, lon, disc); disc <= 0
    (or NaN) marks off-Earth pixels.
    """
    a = float(p.semi_major_axis)                    # 6378137.0 m
    b = float(p.semi_minor_axis)                    # 6356752.31414 m
    hp = float(p.perspective_point_height)          # 35786023.0 m
    lon0 = float(p.longitude_of_projection_origin)  # -75.2 (GOES-19)

    rs = hp + a                    # geocentric satellite radius
    cx, sx = np.cos(x), np.sin(x)
    cy, sy = np.cos(y), np.sin(y)
    A = cy**2 + (a / b)**2 * sy**2
    disc = (rs * cx * cy)**2 - A * (rs**2 - a**2)   # ray-Earth discriminant
    sd = np.sqrt(np.where(disc > 0, disc, np.nan))
    s = rs * cx * cy - sd
    t = s / A                                       # slant range to the ground point

    px = rs - t * cy * cx
    py = t * cy * sx
    pz = t * sy
    lat = np.degrees(np.arctan2(a**2 * pz, b**2 * np.hypot(px, py)))  # geodetic
    lon = lon0 + np.degrees(np.arctan2(py, px))
    return lat, lon, disc
```

The closed form is the ray-ellipsoid intersection written out: with the satellite at geocentric radius `rs = perspective_point_height + semi_major_axis`, the discriminant `disc` decides whether the line of sight for `(x, y)` hits the Earth, `t` is the near-intersection slant range, and the geodetic latitude uses the ellipsoid surface normal at the intersection point.

Local deterministic check (`2026-12-10`, NumPy):

- Round trip against the forward equations (geocentric latitude, geodetic-to-ellipsoid radius, `x = atan2(r_c cos(phi_c) sin(dlon), rs - r_c cos(phi_c) cos(dlon))`, same form for `y`) closes to `4.9e-16 rad` over an on-disk angle grid.
- The recovered intersection sits on the reference ellipsoid to `8.9e-15` (normalized residual).
- The sub-satellite scan point `x = y = 0` returns exactly `(0.0, longitude_of_projection_origin)`.
- Off-Earth example: `x = y = 0.20 rad` gives `disc < 0`, so those pixels mask cleanly instead of producing coordinates.
- Cross-check against the [GOES archive check](goes-sample.md) evidence: pixel `(row 1050, col 1200)` of the GOES-19 full disk corresponds to scan angles `x = -0.084651868 rad`, `y = +0.092740095 rad` (west and north, consistent with a west-of-center column and a north-of-center row), and this function returns `33.96626 N, 112.66702 W` for them, matching the verified CMI sample to `1e-5 deg`.

Use the file's `x` and `y` variables as the scan angles; do not reconstruct them from assumed grid constants. The 2-km infrared full-disk steps are about `56 microrad` (the ABI base angle is `28 microrad`), but exact origins differ between products and versions. For static full-disk or CONUS grids, the NOAA reference lat/lon files linked from the [GOES archive check](goes-sample.md) are a cross-check; mesoscale sectors move, so always compute their navigation from the file.

## `DQF` `uint8` pitfall

L2 CMI/MCMIP files carry `DQF` as `uint8` with classes `0` good, `1` quantized bit compression, `2` conditionally usable, `3` off-Earth/bad (Documented, L2 CMI product definition; multi-band MCMIP files carry one DQF per band). Because the stored type is unsigned, sentinel replacement corrupts or fails unless you cast first:

```python
import numpy as np

dqf = np.ma.filled(ds["DQF"].astype("float32"), np.nan)   # cast BEFORE filling
# or: dqf = ds["DQF"].values.astype("float32"); dqf[off_earth] = -1.0
```

- `np.ma.filled(ds["DQF"], -1)` on the raw `uint8` array silently wraps `-1` to `255`.
- Assigning `np.nan` into a `uint8` array raises a cast error (or corrupts on older NumPy), which is easy to miss inside a larger pipeline.
- Keep the integer classes when you only need the documented meanings; cast when mixing DQF with float masks or `-1`/`NaN` sentinels.

## Clean L1b + L2 CMI replay

```python
import xml.etree.ElementTree as ET

import numpy as np
import requests
import xarray as xr

NS = "{http://s3.amazonaws.com/doc/2006-03-01/}"

def list_bucket(bucket, prefix, limit=64):
    """List object keys in a public NOAA GOES S3 bucket."""
    r = requests.get(f"https://{bucket}.s3.amazonaws.com/", params={
        "list-type": "2", "prefix": prefix, "max-keys": str(limit)}, timeout=30)
    r.raise_for_status()
    return [e.findtext(f"{NS}Key") for e in ET.fromstring(r.content).iter(f"{NS}Contents")]

def fetch(bucket, key, path):
    """Anonymous HTTPS download; or: aws s3 cp s3://<bucket>/<key> <path> --no-sign-request."""
    with requests.get(f"https://{bucket}.s3.amazonaws.com/{key}", stream=True,
                      timeout=120) as r:
        r.raise_for_status()
        with open(path, "wb") as f:
            for chunk in r.iter_content(1 << 20):
                f.write(chunk)
    return path

BUCKETS = {"GOES-19": "noaa-goes19", "GOES-18": "noaa-goes18"}   # East / West

# 1) L1b radiance for the archived GOES-19 C13 scan starting 2025-06-09 18:00 UTC
bucket = BUCKETS["GOES-19"]
prefix = "ABI-L1b-RadF/2025/160/18/OR_ABI-L1b-RadF-M6C13"
key = list_bucket(bucket, prefix)[0]
l1b = xr.open_dataset(fetch(bucket, key, "l1b.nc"), engine="h5netcdf")

rad = l1b["Rad"].data                      # scaled radiance in the file's units
attrs = l1b["Rad"].attrs
rad = np.where(rad > 0, rad, np.nan)        # guard before the Planck log
tb = (attrs["planck_fk2"] / np.log(attrs["planck_fk1"] / rad + 1.0)
      - attrs["planck_bc1"]) / attrs["planck_bc2"]

# 2) Navigation: scan angles -> geodetic lat/lon, off-Earth mask
p = l1b["goes_imager_projection"]
x, y = l1b["x"].data, l1b["y"].data
lat, lon, disc = abi_xy_to_latlon(x[None, :], y[:, None], p)
off_earth = ~(disc > 0)

# 3) L2 CMI for the same scan: calibrated values + DQF (uint8 cast first)
cmi_key = list_bucket(bucket, "ABI-L2-CMIPF/2025/160/18/OR_ABI-L2-CMIPF-M6C13")[0]
cmi = xr.open_dataset(fetch(bucket, cmi_key, "cmi.nc"), engine="h5netcdf")
dqf = np.ma.filled(cmi["DQF"].astype("float32"), np.nan)

# 4) Cross-check the L1b-derived brightness temperature against the CMI value
#    at the archive-check pixel (expect agreement well inside 0.01 K).
row, col = 1050, 1200     # verified sample: 316.38 K, DQF 0, 33.96626 N, 112.66702 W
print("L1b Tb:", tb[row, col], "CMI:", float(cmi["CMI"][row, col]), "DQF:", dqf[row, col],
      "lat/lon:", lat[row, col], lon[row, col])
```

Keep the object names, retrieval time, and computed values in the report, and state the tolerance against the archive-check pixel.

## Evidence

| Item | Level |
| --- | --- |
| GOES-19 East / GOES-18 West active roles, projection origins, buckets, `ABI-L1b-RadF` availability for 2025-2026 | Endpoint checked `2026-12-10` (S3 listings; exact C13 object names for the archived scan) |
| Exact object-name pairs for the 2025-06-09 18:00 UTC Band 13 scan (L1b + L2 CMI) | Endpoint checked `2026-12-10` |
| Calibration formulas (`kappa0`, Planck band correction), band resolutions, DQF classes, `sweep_angle_axis = "x"` | Documented (GOES-R PUG Vol. 5 Sec. 4.2 via NOAA STAR training; [GOES-R documents](https://www.goes-r.gov/resources/docs.html)) |
| Fixed-grid closed-form navigation and Planck inverse | Local deterministic check `2026-12-10` (round trip `4.9e-16 rad`, ellipsoid residual `8.9e-15`, Planck round trip `5.7e-14 K`, off-Earth mask, archive-check pixel reproduced) |
| Real-file decode: **`GOES-19` `ABI-L1b-RadF` (`C13`) Planck `Tb` vs `ABI-L2-CMIPF`** & **`ABI-L1b-RadC` (`C02`) `kappa0` + raw `DQF` dtype** | **`Decoded` (`2026-12-10T04:14–04:16Z`, `xarray 2025.12.0`, `h5netcdf 1.8.3`, `s3fs 2026.9.0`)**: At `(row=1050, col=1200)` on `OR_ABI-L1b-RadF-M6C13_G19_s20251601800211...c20251601809576.nc` (`x = -0.084643997`, `y = 0.093043998` rad -> `34.10485°N, -112.54758°E`), `Rad = 133.6218`, Planck **`Tb = 316.3672 K`** vs paired `ABI-L2-CMIPF` **`CMI = 316.3828 K`** (**`abs diff = 0.015563 K`**). On `OR_ABI-L1b-RadC-M6C02_G19_s20251601801179...nc`: `kappa0 = 1.995700e-03`, `Rad(500, 1000) = 201.105` -> **`RF = 0.4013`**. Also confirmed raw unscaled `DQF` (`mask_and_scale=False`) has **`int8`** storage dtype (`float32` once `xarray` auto-scales), so always cast before assigning `-1`/`NaN`. |

For multi-band RGB recipes on the L2 side, see [satellite RGB and derived imagery](../../satellite-rgb-and-derived-imagery/SKILL.md); for cloud retrievals, see [cloud cover, fog, and visibility](../../cloud-cover-fog-and-visibility/SKILL.md).
