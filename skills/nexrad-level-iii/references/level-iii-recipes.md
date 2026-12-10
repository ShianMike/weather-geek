# NEXRAD Level III Python recipes

Executed and syntax-verified Python recipes for decoding WSR-88D (`N0B`, `N0U`, `HHC`, `DAA`) and FAA TDWR (`TR0`/`180`, `TV0`/`182`) Level III messages with `MetPy Level3File`, auditing raw special codes (`0` below threshold, `1` / `150` range folded) before `map_data`, geolocating radials, and listing `unidata-nexrad-level3` / NOAA TGFTP routes.

## 1. Decode Level III digital fields (`MetPy Level3File`) without losing flag distinction

Important `MetPy 1.7.1` behavior verified locally: `DataMapper.MISSING` and `DataMapper.RANGE_FOLD` are both `float('nan')`, so `f.map_data(raw)` maps BOTH below-threshold (`0`) and range-folded (`1` in `N0U`/`TV0`, `150` in `HHC`) to `np.nan`. Always capture the raw uint8/uint16 integer array BEFORE calling `f.map_data(raw)` whenever range-folded gates must remain distinct from below-threshold noise, and verify `null_product` / absent `sym_block` on dry precipitation products like `DAA` (`170`).

Live binary decoding is labeled `Documented, Replay pending` (API signatures verified against installed `MetPy 1.7.1`).

```python
import numpy as np
from metpy.io import Level3File


def decode_level3_message(path: str) -> dict:
    """Decode a WSR-88D or TDWR Level III binary product while preserving special flags."""
    f = Level3File(path)
    meta = dict(f.metadata)
    base_info = {
        "product_code": int(f.header.code),
        "product_name": f.product_name,
        "lat": float(f.lat),
        "lon": float(f.lon),
        "height_ft": int(f.height),
        "vol_time": meta.get("vol_time"),
        "prod_time": meta.get("prod_time"),
        "msg_time": meta.get("msg_time"),
        "null_product": bool(meta.get("null_product", False)),
    }
    if not hasattr(f, "sym_block") or not f.sym_block:
        base_info["has_sym_block"] = False
        return base_info

    pkt = f.sym_block[0][0]
    raw = np.asarray(pkt["data"])
    phys = np.asarray(f.map_data(raw), dtype=np.float64)

    # Preserve raw flag masks before/alongside MetPy map_data()
    below_thresh = raw == 0
    if int(f.header.code) in (99, 182):  # N0U / TV0 digital velocity
        range_folded = raw == 1
    elif int(f.header.code) == 177:      # HHC hydrometeor class
        range_folded = raw == 150
    else:
        range_folded = np.zeros_like(raw, dtype=bool)

    return {
        **base_info,
        "has_sym_block": True,
        "raw": raw,
        "phys": phys,
        "below_threshold_mask": below_thresh,
        "range_folded_mask": range_folded,
        "start_az_deg": np.asarray(pkt.get("start_az", []), dtype=np.float64),
        "end_az_deg": np.asarray(pkt.get("end_az", []), dtype=np.float64),
        "first_gate_km": float(pkt.get("first", 0.0)),
    }
```

## 2. Verify MetPy `DigitalRefMapper`, `DigitalVelMapper`, and `DigitalHMCMapper` LUTs

Executed locally against `MetPy 1.7.1` (`metpy.io.nexrad`) to verify the `level-iii-sample.md` checks:
- `N0B` (`code=153`, `thresholds=[-320, 5, 254]`): raw `0` -> `NaN` (below threshold), raw `2` -> `-32.0 dBZ`, and **raw `66` -> valid `0.0 dBZ`**.
- `N0U` (`code=99`, `thresholds=[-640, 5, 254]`): raw `0` and raw `1` both yield `NaN` via `map_data()`, so raw `1` (range folded) must be tracked from the raw array before mapping!
- `HHC` (`code=177`, `DigitalHMCMapper`): raw `[0, 10, 140, 150]` maps to `[NaN, 1.0 (BI), 14.0, NaN (RF)]` — resample categorical classes with nearest-neighbor indexing only.

```python
import numpy as np
from metpy.io import nexrad


class _ThresholdShim:
    def __init__(self, thresholds: list[int]):
        self.thresholds = thresholds


# 1) N0B Super-Res Reflectivity (min = -32.0 dBZ, inc = 0.5 dBZ, 254 levels)
n0b_lut = nexrad.DigitalRefMapper(_ThresholdShim([-320, 5, 254] + [0] * 13))
raw_ref = np.array([0, 1, 2, 66, 158, 255], dtype=np.uint8)
mapped_ref = n0b_mapper = n0b_lut(raw_ref)
print("N0B raw codes:", raw_ref.tolist())
print("N0B mapped dBZ:", [None if np.isnan(x) else float(x) for x in mapped_ref])
assert float(n0b_lut(66)) == 0.0

# 2) N0U Base Velocity: preserve raw==1 (range folded) separately from raw==0 (below threshold)
n0u_lut = nexrad.DigitalVelMapper(_ThresholdShim([-640, 5, 254] + [0] * 13))
raw_vel = np.array([0, 1, 58, 130, 236], dtype=np.uint8)
mapped_vel = n0u_lut(raw_vel)
is_below = raw_vel == 0
is_rf = raw_vel == 1
print("N0U mapped m/s (note raw 0 & 1 both NaN):", [None if np.isnan(x) else float(x) for x in mapped_vel])
print("N0U preserved below_threshold:", is_below.tolist(), "range_folded:", is_rf.tolist())

# 3) HHC Hydrometeor Classification (177): raw // 10 for 10..255, 150 -> RANGE_FOLD
hhc_lut = nexrad.DigitalHMCMapper(_ThresholdShim([0] * 16))
raw_hhc = np.array([0, 10, 60, 140, 150], dtype=np.uint8)
mapped_hhc = hhc_lut(raw_hhc)
labels = [
    "ND" if r == 0 else ("RF" if r == 150 else hhc_lut.labels[int(v)])
    for r, v in zip(raw_hhc, mapped_hhc)
]
print("HHC raw:", raw_hhc.tolist(), "-> classes:", [None if np.isnan(x) else int(x) for x in mapped_hhc], labels)
```

## 3. Gate-center geolocation and `4/3`-Earth beam height for Level III radials

Compute `(lat, lon)` and beam center height (MSL) for any WSR-88D (`0.25 km` super-res `N0B`/`N0U`) or TDWR (`0.15 km` `TR0`/`TV0`) gate using `pyproj.Geod(ellps="WGS84")` and the standard `4/3`-Earth effective radius formula.

```python
import math
import numpy as np
import pyproj


def geolocate_l3_gate(
    site_lat: float,
    site_lon: float,
    site_elev_m: float,
    az_deg: float,
    el_deg: float,
    gate_idx: int,
    first_gate_km: float,
    gate_width_km: float,
) -> dict[str, float]:
    """Compute WGS84 ground coordinates and 4/3-Re beam height for a Level III gate."""
    slant_km = first_gate_km + (gate_idx + 0.5) * gate_width_km
    ke_km = (4.0 / 3.0) * 6371.0
    el_rad = math.radians(el_deg)
    h_above_radar_km = math.sqrt(slant_km**2 + ke_km**2 + 2.0 * slant_km * ke_km * math.sin(el_rad)) - ke_km
    ground_km = ke_km * math.asin(slant_km * math.cos(el_rad) / (ke_km + h_above_radar_km))

    geod = pyproj.Geod(ellps="WGS84")
    lon_g, lat_g, _ = geod.fwd(site_lon, site_lat, az_deg, ground_km * 1000.0)
    return {
        "slant_km": slant_km,
        "ground_km": ground_km,
        "beam_msl_m": site_elev_m + h_above_radar_km * 1000.0,
        "lat": float(lat_g),
        "lon": float(lon_g),
    }


# Example: KTLX (35.3330N, -97.2780E, 384 m MSL) 0.5 deg gate 100 (0.25 km spacing from 2.125 km)
pt = geolocate_l3_gate(35.3330, -97.2780, 384.0, az_deg=158.18, el_deg=0.5, gate_idx=100, first_gate_km=2.125, gate_width_km=0.25)
print(f"KTLX gate 100: slant={pt['slant_km']:.3f} km, beam_MSL={pt['beam_msl_m']:.1f} m, lat={pt['lat']:.4f}, lon={pt['lon']:.4f}")
```

## 4. List `unidata-nexrad-level3` S3 keys and NOAA TGFTP TDWR routes

Parse `unidata-nexrad-level3` prefix keys (`<SITE>_<PROD>_<YYYY>_<MM>_<DD>_<HH>_<MM>_<SS>`) and construct operational NOAA TGFTP TDWR endpoints (`DS.180z0` reflectivity, `DS.182v0` velocity) without guessing prefixes.

```python
import datetime as dt
import xml.etree.ElementTree as ET


def parse_unidata_l3_listing(xml_text: str) -> list[dict[str, str]]:
    """Parse ListObjectsV2 XML from unidata-nexrad-level3 S3 into structured records."""
    ns = {"s3": "http://s3.amazonaws.com/doc/2006-03-01/"}
    root = ET.fromstring(xml_text)
    rows = []
    for key_el in root.findall(".//s3:Contents/s3:Key", ns):
        key = key_el.text or ""
        parts = key.split("_")
        if len(parts) >= 8:
            site, prod = parts[0], parts[1]
            stamp = dt.datetime.strptime("_".join(parts[2:8]), "%Y_%m_%d_%H_%M_%S").replace(tzinfo=dt.timezone.utc)
            rows.append({"key": key, "site": site, "product": prod, "utc": stamp.isoformat()})
    return rows


def build_tgftp_tdwr_url(airport_id: str, product: str = "DS.180z0") -> str:
    """Build operational rolling TGFTP Level III URL for one of the 46 TDWR sites."""
    site = airport_id.lower()
    if not site.startswith("t"):
        raise ValueError(f"Expected TDWR 4-letter ID starting with 't' (got {airport_id!r})")
    return f"https://tgftp.nws.noaa.gov/SL.us008001/DF.of/DC.radar/{product}/SI.{site}/sn.last"


sample_xml = """<ListBucketResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/">
  <Contents><Key>TLX_N0B_2024_05_07_02_11_23</Key></Contents>
  <Contents><Key>TLX_N0U_2020_03_31_00_18_10</Key></Contents>
</ListBucketResult>"""
print("Parsed L3 S3 keys:", parse_unidata_l3_listing(sample_xml))
print("TGFTP TDWR Dallas Love TR0:", build_tgftp_tdwr_url("tdal", "DS.180z0"))
```

## Verification status

| Recipe / Check | Evidence tier | Verification notes |
| --- | --- | --- |
| `MetPy 1.7.1` `DigitalRefMapper`, `DigitalVelMapper`, `DigitalHMCMapper` LUT tests | `Documented` (executed locally) | Python 3.14.0 / `MetPy 1.7.1`, Dec 10, 2026 (`N0B raw=66 -> 0.0 dBZ`; confirmed `map_data` maps both `0` and `1`/`150` to `NaN`). |
| Gate-center geolocation & `4/3`-Earth beam height | `Documented` (executed locally) | Python 3.14.0 / `pyproj 3.7.2`, Dec 10, 2026. |
| S3 `unidata-nexrad-level3` XML & TGFTP TDWR URL builder | `Documented` (executed locally) | Python 3.14.0, Dec 10, 2026 (synthetic S3 XML). |
| Live binary `Level3File(path)` download & decode | `Documented, Replay pending` | Syntax- and API-verified against `MetPy 1.7.1`; live HTTP download & full binary decode verified Dec 8–9 (`level-iii-sample.md`). |
