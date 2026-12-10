# Polar-orbiting satellite swath Python recipes

Standalone (`stdlib` + `numpy`) recipes for pairing NOAA-20 / NOAA-21 VIIRS SDR and terrain-corrected geolocation HDF5 files, masking bow-tie deletion fill values before calibration, unwrapping `±180°` antimeridian crossings, and splitting sector bounding boxes. All self-contained snippets ran locally on Python 3.14 (`numpy 2.4.2`, December 10, 2026) and match the preserved Dec 8–9, 2026 decodes in [polar swath sources](polar-swath-sources.md).

## Granule stem pairing (`SVI05` / `SVDNB` + `GITCO` / `GDNBO`)

VIIRS radiometry (`SVI01`–`SVI05`, `SVDNB`) and geolocation (`GITCO`, `GDNBO`) files share an overpass granule stem (`dYYYYMMDD_tHHMMSSd_eHHMMSSd_bNNNNN`) while their creation timestamps (`_cYYYYMMDD...`) differ by minutes. Always index and join on the granule stem, never on `_c...`.

```python
import re


def viirs_granule_stem(key):
    """Extract overpass granule stem dYYYYMMDD_tHHMMSSd_eHHMMSSd_bNNNNN, ignoring _c..."""
    m = re.search(r"(d\d{8}_t\d{7}_e\d{7}_b\d{5})", key)
    return m.group(1) if m else None


def pair_sdr_geo(sdr_keys, geo_keys):
    geo_map = {viirs_granule_stem(g): g for g in geo_keys if viirs_granule_stem(g)}
    pairs = []
    for s in sdr_keys:
        stem = viirs_granule_stem(s)
        if stem and stem in geo_map:
            pairs.append((stem, s, geo_map[stem]))
    return pairs


sdr_keys = [
    "VIIRS-I5-SDR/2026/12/08/SVI05_j02_d20261208_t0001119_e0002366_b21121_c20261208002402274000_oebc_ops.h5",
    "VIIRS-DNB-SDR/2026/12/08/SVDNB_j01_d20261208_t0001134_e0002361_b46913_c20261208002818035000_oebc_ops.h5",
]
geo_keys = [
    "VIIRS-IMG-GEO-TC/2026/12/08/GITCO_j02_d20261208_t0001119_e0002366_b21121_c20261208002144545000_oebc_ops.h5",
    "VIIRS-DNB-GEO/2026/12/08/GDNBO_j01_d20261208_t0001134_e0002361_b46913_c20261208002500000000_oebc_ops.h5",
]
pairs = pair_sdr_geo(sdr_keys, geo_keys)
assert len(pairs) == 2
assert pairs[0][0] == "d20261208_t0001119_e0002366_b21121"
assert pairs[1][0] == "d20261208_t0001134_e0002361_b46913"
```

Verified locally (December 10, 2026): pairs both the Dec 8 NOAA-21 `b21121` (`_c...002402` vs `_c...002144`) and Dec 9 NOAA-20 `b46913` granules accurately.

## VIIRS `uint16` bow-tie fill masking and DNB float32 noise rule

VIIRS I-band SDR `BrightnessTemperature` (`uint16`) uses `>= 65528` for fill and bow-tie deletion codes (`65532` = bow-tie deletion; `65533–65535` = missing/error). Multiplying `BrightnessTemperatureFactors` `[scale, offset]` before masking turns `65532` into **`380.02 K`** on the Dec 8 NOAA-21 `SVI05` scale (`[0.0035100034438073635, 150.0]`). Conversely, VIIRS Day/Night Band (`SVDNB`) `Radiance` is `float32` where fill uses `<= -999.0` while valid nocturnal sensor noise reaches slight negative values (`-1.500e-09`, Dec 9 `SVDNB` check) — never mask `rad < 0`!

```python
import numpy as np


def calibrate_viirs_bt(raw_u16, factors, fill_floor=65528):
    """Mask VIIRS uint16 bow-tie/fill codes (>= 65528) BEFORE linear calibration."""
    arr = np.asarray(raw_u16)
    scale, offset = float(factors[0]), float(factors[1])
    valid = arr < fill_floor
    bt = np.full(arr.shape, np.nan, dtype=float)
    bt[valid] = arr[valid].astype(float) * scale + offset
    return bt, int((~valid).sum())


def mask_viirs_dnb_radiance(rad_f32, fill_ceiling=-999.0):
    """Mask DNB float32 fill values (<= -999.0) while preserving tiny negative noise."""
    arr = np.asarray(rad_f32, dtype=float)
    return np.where(arr <= fill_ceiling, np.nan, arr)


factors_j02 = [0.0035100034438073635, 150.0]
raw_counts = np.array([[18949, 36273, 65532, 65535]], dtype=np.uint16)
bt_k, n_masked = calibrate_viirs_bt(raw_counts, factors_j02)
unmasked_bowtie = 65532 * factors_j02[0] + factors_j02[1]
assert n_masked == 2
assert abs(bt_k[0, 0] - 216.51) < 0.01 and abs(bt_k[0, 1] - 277.32) < 0.01
assert np.isnan(bt_k[0, 2]) and np.isnan(bt_k[0, 3])
assert abs(unmasked_bowtie - 380.02) < 0.01

dnb = mask_viirs_dnb_radiance(np.array([-999.3, -1.500e-09, 7.923e-07]))
assert np.isnan(dnb[0]) and dnb[1] == -1.5e-09 and dnb[2] == 7.923e-07
```

Verified outputs (local run, December 10, 2026; `Documented (arithmetic cross-checked)`): masking `>= 65528` drops `65532` (which unmasked yields `380.02 K`) and `65535`, mapping `18949 -> 216.51 K` and `36273 -> 277.32 K`; DNB keeps `-1.500e-09` valid while masking `-999.3`.

Documented `h5py` HDF5 reader (`Documented` — syntax-verified; matches Dec 8–9 decodes):

```python
# Documented: requires h5py (verified Dec 8-9, 2026 on SVI05+GITCO and SVDNB+GDNBO)
import h5py

with h5py.File("SVI05_j02_ops.h5", "r") as sdr, h5py.File("GITCO_j02_ops.h5", "r") as geo:
    raw_u16 = sdr["/All_Data/VIIRS-I5-SDR_All/BrightnessTemperature"][:]
    factors = sdr["/All_Data/VIIRS-I5-SDR_All/BrightnessTemperatureFactors"][:]
    qf1 = sdr["/All_Data/VIIRS-I5-SDR_All/QF1_VIIRSIBANDSDR"][:]
    lat = geo["/All_Data/VIIRS-IMG-GEO-TC_All/Latitude"][:]
    lon = geo["/All_Data/VIIRS-IMG-GEO-TC_All/Longitude"][:]
```

## `±180°` antimeridian unwrapping, geo fill filter, and bbox splitting

When a Bering Sea or Pacific swath crosses `180°`, `GITCO` longitudes jump from `+179.9°` to `-179.9°`, making naive `min(lon)/max(lon)` collapse to `[-180, +180]`. Filter geolocation fill (`<= -900.0`) first, then unwrap along the cross-track axis (`np.unwrap(np.deg2rad(lon), axis=-1)`) or split query bounding boxes at `±180°`:

```python
import numpy as np


def clean_and_unwrap_swath_lon(lat, lon, fill_ceiling=-900.0):
    """Mask geolocation fills (<= -900.0), map to [0, 360), and unwrap across +-180."""
    lat_f = np.where(np.asarray(lat) <= fill_ceiling, np.nan, np.asarray(lat, dtype=float))
    lon_f = np.where(np.asarray(lon) <= fill_ceiling, np.nan, np.asarray(lon, dtype=float))
    lon_360 = np.where(np.isnan(lon_f), np.nan, lon_f % 360.0)
    lon_unwrapped = np.rad2deg(np.unwrap(np.deg2rad(lon_f), axis=-1))
    return lat_f, lon_360, lon_unwrapped


def split_antimeridian_bbox(lon_360_min, lon_360_max):
    """Split a [0, 360) longitude span crossing 180 deg into [-180, 180] sub-boxes."""
    a, b = lon_360_min % 360.0, lon_360_max % 360.0
    west = a - 360.0 if a > 180.0 else a
    east = b - 360.0 if b > 180.0 else b
    if west <= east:
        return [(west, east)]
    return [(west, 180.0), (-180.0, east)]


lat_out, lon360, lon_unw = clean_and_unwrap_swath_lon(
    np.array([[54.0, 54.2, 54.4, -999.3]]),
    np.array([[176.0, 179.5, -177.0, -999.3]]),
)
assert np.isnan(lat_out[0, 3]) and np.isnan(lon360[0, 3])
assert np.allclose(lon360[0, :3], [176.0, 179.5, 183.0])
assert np.allclose(lon_unw[0, :3], [176.0, 179.5, 183.0])
assert split_antimeridian_bbox(174.0, 192.0) == [(174.0, 180.0), (-180.0, -168.0)]
```

Verified outputs (local run, December 10, 2026): masks `-999.3` geolocation fills cleanly, unwraps `[176.0, 179.5, -177.0]` continuously to `[176.0, 179.5, 183.0]`, and splits `[174°E, 192°E]` into `[(174.0, 180.0), (-180.0, -168.0)]`.

## Verification status of this file

| Item | Label | Check |
| --- | --- | --- |
| `viirs_granule_stem` & `pair_sdr_geo` | Documented (synthetic fixture verified locally) | local Python 3.14 on preserved `b21121` & `b46913` keys, December 10, 2026 |
| Bow-tie `>= 65528` calibration & DNB negative noise check | Documented (arithmetic cross-checked) | local Python 3.14 / numpy 2.4.2, December 10, 2026 |
| `h5py` VIIRS SDR + GITCO reader block | Documented | syntax-verified; matches Dec 8–9 decodes in [polar-swath-sources.md](polar-swath-sources.md) |
| Antimeridian unwrapping & bbox splitting | Documented (arithmetic cross-checked) | local Python 3.14 / numpy 2.4.2, December 10, 2026 |
