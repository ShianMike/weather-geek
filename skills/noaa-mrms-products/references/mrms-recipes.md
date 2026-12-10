# NOAA MRMS Python recipes

Executed and syntax-verified Python workflows for listing `s3://noaa-mrms-pds`, decompressing `.grib2.gz` frames safely, decoding GRIB2 arrays where `eccodes`/`cfgrib` report `shortName='unknown'`, applying product-family-specific MRMS sentinel masks (`-3.0`, `-1.0`, `-99.0`, `-999.0`), normalizing `0–360°` longitudes across `CONUS`/`GUAM`/`CARIB`, and accumulating non-overlapping hourly QPE.

## 1. Parse `noaa-mrms-pds` S3 XML and decompress `.grib2.gz` safely

`s3://noaa-mrms-pds` (`us-east-1`, Oct 2020–present) exposes keyless HTTPS `ListObjectsV2` XML listings under `<DOMAIN>/<PRODUCT>/<YYYYMMDD>/`. Decompress `.grib2.gz` in memory or a temporary file and confirm `b"GRIB"` .. `b"7777"` framing before invoking a GRIB2 decoder.

```python
import gzip
import xml.etree.ElementTree as ET


def parse_mrms_s3_keys(xml_text: str, prefix: str = "") -> list[str]:
    """Extract sorted MRMS .grib2.gz keys from an S3 ListObjectsV2 XML response."""
    ns = {"s3": "http://s3.amazonaws.com/doc/2006-03-01/"}
    root = ET.fromstring(xml_text)
    keys = [el.text for el in root.findall(".//s3:Contents/s3:Key", ns) if el.text]
    if prefix:
        keys = [k for k in keys if k.startswith(prefix)]
    return sorted(k for k in keys if k.endswith(".grib2.gz"))


def gunzip_and_check_grib2(gz_bytes: bytes) -> bytes:
    """Decompress .grib2.gz bytes and verify GRIB2 start/end framing."""
    raw = gzip.decompress(gz_bytes)
    if not (raw.startswith(b"GRIB") and raw.endswith(b"7777")):
        raise ValueError("Decompressed payload does not have valid GRIB...7777 framing")
    return raw


sample_xml = """<ListBucketResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/">
  <Contents><Key>CONUS/MultiSensor_QPE_01H_Pass2_00.00/20261208/MRMS_MultiSensor_QPE_01H_Pass2_00.00_20261208-000000.grib2.gz</Key></Contents>
  <Contents><Key>CARIB/MergedBaseReflectivityQC_00.50/20261209/MRMS_MergedBaseReflectivityQC_00.50_20261209-000058.grib2.gz</Key></Contents>
</ListBucketResult>"""
keys = parse_mrms_s3_keys(sample_xml, prefix="CONUS/")
print("Matched CONUS key:", keys[0])
fake_gz = gzip.compress(b"GRIB\x00\x00\x00\x02" + b"\x00" * 16 + b"7777")
decoded_grib = gunzip_and_check_grib2(fake_gz)
print("Decompressed GRIB2 length:", len(decoded_grib), "magic OK:", decoded_grib[:4] == b"GRIB")
```

## 2. Decode decompressed MRMS GRIB2 (`eccodes` / `cfgrib`, `Replay pending`)

Because MRMS uses NSSL local GRIB2 tables (`209/6/37` for hourly Pass 2 QPE, `209/11/0` for `MergedBaseReflectivityQC_00.50`), `eccodes` and `cfgrib` routinely report `shortName='unknown'`, `units='unknown'`, and `bitmapPresent=0`. Always identify the product from the S3/NCEP key and inspect discipline/category/parameter triplets explicitly (`Documented, Replay pending` — requires `eccodes` / `cfgrib`).

```python
import eccodes


def decode_mrms_grib2_eccodes(grib2_path: str) -> dict:
    """Decode a decompressed MRMS GRIB2 file with eccodes, retaining local parameter triplets."""
    with open(grib2_path, "rb") as fp:
        gid = eccodes.codes_grib_new_from_file(fp)
        if gid is None:
            raise ValueError(f"No GRIB2 message found in {grib2_path}")
        try:
            ni = eccodes.codes_get(gid, "Ni")
            nj = eccodes.codes_get(gid, "Nj")
            triplet = (
                eccodes.codes_get(gid, "discipline"),
                eccodes.codes_get(gid, "parameterCategory"),
                eccodes.codes_get(gid, "parameterNumber"),
            )
            values = eccodes.codes_get_array(gid, "values").reshape((nj, ni))
            lat_first = eccodes.codes_get(gid, "latitudeOfFirstGridPointInDegrees")
            lon_first = eccodes.codes_get(gid, "longitudeOfFirstGridPointInDegrees")
            di = eccodes.codes_get(gid, "iDirectionIncrementInDegrees")
            dj = eccodes.codes_get(gid, "jDirectionIncrementInDegrees")
        finally:
            eccodes.codes_release(gid)
    return {
        "triplet": triplet,
        "values": values,
        "lat_first": lat_first,
        "lon_first": lon_first,
        "di_deg": di,
        "dj_deg": dj,
    }
```

## 3. Product-family-aware MRMS sentinel masking

Never apply one hard-coded mask across all MRMS products! Verified sentinels in [mrms-access.md](mrms-access.md) differ by product family:
- `qpe` (`MultiSensor_QPE_*`, `RadarOnly_QPE_*`): `-3.0` = no coverage; valid `0.0 mm` MUST be preserved.
- `reflectivity` (`MergedBaseReflectivityQC`, `SeamlessHSR`): `-99.0` = missing data AND `-999.0` = no coverage; valid negative dBZ (e.g., `-31.5 dBZ`) MUST be preserved.
- `severe_hail` (`MESH`, `MESH_Max`, `EchoTop_18`, `VIL_Density`): `-3.0` = no coverage AND `-1.0` = zero/below-threshold background inside valid coverage.
- `dualpol` (`MergedRhoHV`, `MergedZdr`): `-999.0` AND `-99.0` (plus `-3.0` border cells); valid negative `ZDR < 0 dB` and `RhoHV > 1.0` (up to `1.05`) MUST be preserved.
- `flash` (`FLASH_CREST_*`, `FLASH_QPE_*`): `-999.0` = no coverage.
- `precip_flag` (`PrecipFlag_00.00`): integer codes (`-3` no coverage, `0` none, `1` warm strat, `3` snow, `6` conv, `10` cool strat, `91` tropical/hail); resample nearest-neighbor only.

```python
import numpy as np


def mask_mrms_field(arr: np.ndarray, family: str) -> dict[str, np.ndarray]:
    """Mask MRMS negative control codes by product family without dropping valid zeros or negative dBZ/ZDR."""
    vals = np.asarray(arr, dtype=np.float64)
    if family == "qpe":
        nocov = vals == -3.0
        missing = np.zeros_like(vals, dtype=bool)
        valid = np.isfinite(vals) & (~nocov) & (vals >= 0.0)
    elif family == "reflectivity":
        missing = vals == -99.0
        nocov = vals == -999.0
        valid = np.isfinite(vals) & (~missing) & (~nocov)
    elif family == "severe_hail":
        nocov = vals == -3.0
        below_thresh = vals == -1.0
        missing = below_thresh
        valid = np.isfinite(vals) & (~nocov) & (~below_thresh)
    elif family == "dualpol":
        nocov = (vals == -999.0) | (vals == -3.0)
        missing = vals == -99.0
        valid = np.isfinite(vals) & (~nocov) & (~missing)
    elif family == "flash":
        nocov = vals == -999.0
        missing = np.zeros_like(vals, dtype=bool)
        valid = np.isfinite(vals) & (~nocov)
    elif family == "precip_flag":
        codes = np.rint(vals).astype(np.int32)
        nocov = codes == -3
        return {"codes": codes, "valid_mask": ~nocov, "no_coverage_mask": nocov}
    else:
        raise ValueError(f"Unsupported MRMS family: {family!r}")

    return {
        "phys": np.where(valid, vals, np.nan),
        "valid_mask": valid,
        "no_coverage_mask": nocov,
        "missing_mask": missing,
    }


qpe = mask_mrms_field(np.array([-3.0, 0.0, 37.3]), "qpe")
ref = mask_mrms_field(np.array([-999.0, -99.0, -31.5, 52.5]), "reflectivity")
zdr = mask_mrms_field(np.array([-999.0, -99.0, -3.0, -5.5, 6.1]), "dualpol")
mesh = mask_mrms_field(np.array([-3.0, -1.0, 18.5]), "severe_hail")
print("QPE valid:", qpe["phys"][qpe["valid_mask"]].tolist(), "no_cov:", int(qpe["no_coverage_mask"].sum()))
print("REF valid (preserves -31.5 dBZ):", ref["phys"][ref["valid_mask"]].tolist())
print("ZDR valid (preserves -5.5 dB):", zdr["phys"][zdr["valid_mask"]].tolist())
print("MESH valid (excludes -3.0 & -1.0):", mesh["phys"][mesh["valid_mask"]].tolist())
```

## 4. `0..360°` domain coordinates (`CONUS`, `GUAM`, `CARIB`) and multi-hour QPE sum

MRMS grids index latitude north-to-south and longitude in **`0..360°`**. Convert requested `-180..180°` longitudes via `lon % 360.0` before indexing `CONUS` (`0.01°` `3500×7000`, `AzShear` `0.005°` `7000×14000`), `GUAM` (`0.005°` `1800×2000`, `17.9975°N..9.0025°N, 140.0025°E..149.9975°E`), or `CARIB` (`0.01°` `1500×3000`, `24.995°N..10.005°N, 270.005°..299.995°`).

```python
import numpy as np


MRMS_DOMAINS = {
    "CONUS": {"lat0": 54.995, "lon0": 230.005, "dlat": 0.01, "dlon": 0.01, "nj": 3500, "ni": 7000},
    "CONUS_AZSHEAR": {"lat0": 54.9975, "lon0": 230.0025, "dlat": 0.005, "dlon": 0.005, "nj": 7000, "ni": 14000},
    "GUAM": {"lat0": 17.9975, "lon0": 140.0025, "dlat": 0.005, "dlon": 0.005, "nj": 1800, "ni": 2000},
    "CARIB": {"lat0": 24.995, "lon0": 270.005, "dlat": 0.01, "dlon": 0.01, "nj": 1500, "ni": 3000},
}


def latlon_to_mrms_ij(lat: float, lon_deg: float, domain: str) -> tuple[int, int] | None:
    """Convert WGS84 (lat, lon in -180..180 or 0..360) to MRMS (row, col) index."""
    spec = MRMS_DOMAINS[domain]
    lon360 = lon_deg % 360.0
    row = int(round((spec["lat0"] - lat) / spec["dlat"]))
    col = int(round((lon360 - spec["lon0"]) / spec["dlon"]))
    if 0 <= row < spec["nj"] and 0 <= col < spec["ni"]:
        return row, col
    return None


def sum_non_overlapping_qpe(hourly_arrays: list[np.ndarray]) -> dict[str, np.ndarray]:
    """Sum masked hourly QPE grids while tracking valid-hour coverage per cell."""
    stack = np.stack([mask_mrms_field(a, "qpe")["phys"] for a in hourly_arrays], axis=0)
    valid_hours = np.sum(np.isfinite(stack), axis=0)
    total_mm = np.where(valid_hours > 0, np.nansum(stack, axis=0), np.nan)
    return {"total_mm": total_mm, "valid_hours": valid_hours}


print("OKC CONUS idx (35.47N, -97.52E):", latlon_to_mrms_ij(35.47, -97.52, "CONUS"))
print("Guam idx (13.48N, 144.75E):", latlon_to_mrms_ij(13.48, 144.75, "GUAM"))
print("San Juan CARIB idx (18.47N, -66.11E):", latlon_to_mrms_ij(18.47, -66.11, "CARIB"))
qpe_sum = sum_non_overlapping_qpe([
    np.array([[-3.0, 0.0, 12.5]]),
    np.array([[-3.0, 4.0, 10.0]]),
])
print("2-h QPE sum:", qpe_sum["total_mm"].tolist(), "valid_hours:", qpe_sum["valid_hours"].tolist())
```

## Verification status

| Recipe / Check | Evidence tier | Verification notes |
| --- | --- | --- |
| S3 XML parser & `gzip` GRIB2 framing verifier | `Documented` (executed locally) | Python 3.14.0, Dec 10, 2026 (synthetic XML + compressed stub). |
| Product-family MRMS sentinel masker (`qpe`, `reflectivity`, `severe_hail`, `dualpol`, `flash`, `precip_flag`) | `Documented` (executed locally) | Python 3.14.0 / `numpy 2.4.2`, Dec 10, 2026. |
| `0..360°` domain lookup (`CONUS`, `GUAM`, `CARIB`) & QPE accumulation | `Documented` (executed locally) | Python 3.14.0 / `numpy 2.4.2`, Dec 10, 2026. |
| Live `eccodes` GRIB2 decode & S3/NCEP fetch | `Documented, Replay pending` | Syntax-verified; live CONUS/GUAM/CARIB/dual-pol/FLASH decodes verified Dec 8–9 (`mrms-access.md`). |
