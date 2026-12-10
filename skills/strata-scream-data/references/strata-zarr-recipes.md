# STRATA Zarr v3 and `ne1024pg2` cube-face seam Python recipes

Standalone (`stdlib`, `numpy`, `scipy`) helper recipes for mapping `ne1024pg2` native columns (`ncol`), calculating SCRIP `CDF-2` coordinate byte ranges and `landfrac` shard chunks, verifying the **`Decoded`** (December 9, 2026) `ne1024pg2` **`4.886 km`** cube-face seam jump with 3D unit-sphere `cKDTree` cross-face k-NN, and parsing Zarr v3 `sharding_indexed` CRC32C tail indices without confusing missing-chunk zero fills for zero precipitation. All self-contained blocks ran locally on Python 3.14 (`numpy 2.4.2`, `scipy 1.16.3`, December 10, 2026) alongside the preserved December 9, 2026 decodes in [STRATA sources](strata-sources.md) and [Philippine geolocation](philippines-geolocation.md).

## `ne1024pg2` column indexing, SCRIP byte offsets, and `landfrac` chunks

Each cube face on `ne1024pg2` contains `4 * 1024 * 1024 = 4,194,304` columns (`25,165,824` total across `6` faces), ordered by coarse element `(j, i)` then `2×2` subcell `(q, p)`. In `ne1024pg2_scrip_c20191125.nc` (`CDF-2`), `grid_center_lat` starts at byte `201327468` and `grid_center_lon` at byte `402654060` (big-endian `float64`, `8` bytes per `ncol`). In `sdecadal`, `landfrac` uses chunk length `196,608`:

```python
def ncol_from_face_grid(face, j, i, q, p, ne=1024):
    return face * (4 * ne * ne) + 4 * (j * ne + i) + 2 * q + p


def face_grid_from_ncol(ncol, ne=1024):
    face, rem = divmod(ncol, 4 * ne * ne)
    elem, sub = divmod(rem, 4)
    j, i = divmod(elem, ne)
    q, p = divmod(sub, 2)
    return {"face": face, "j": j, "i": i, "q": q, "p": p, "raster_rc": (2 * j + q, 2 * i + p)}


def scrip_coord_byte_ranges(ncol, lat_start=201327468, lon_start=402654060):
    lat_off = lat_start + 8 * ncol
    lon_off = lon_start + 8 * ncol
    return {"lat_range": f"bytes={lat_off}-{lat_off + 7}", "lon_range": f"bytes={lon_off}-{lon_off + 7}"}


def landfrac_chunk_index(ncol, chunk_len=196608):
    chunk, rem = divmod(ncol, chunk_len)
    return {"key": f"landfrac/c/{chunk}", "index": rem}


# Cross-check preserved Dec 9 seam columns and Philippine test sites
assert face_grid_from_ncol(2101245) == {"face": 0, "j": 512, "i": 1023, "q": 0, "p": 1, "raster_rc": (1024, 2047)}
assert face_grid_from_ncol(6291456) == {"face": 1, "j": 512, "i": 0, "q": 0, "p": 0, "raster_rc": (1024, 0)}
assert ncol_from_face_grid(0, 512, 1023, 0, 1) == 2101245

assert landfrac_chunk_index(6868491) == {"key": "landfrac/c/34", "index": 183819}  # Mactan radar
assert landfrac_chunk_index(7085444) == {"key": "landfrac/c/36", "index": 7556}    # Science Garden
assert landfrac_chunk_index(6893201) == {"key": "landfrac/c/35", "index": 11921}   # Philippine Sea
assert scrip_coord_byte_ranges(2101245)["lat_range"] == "bytes=218137428-218137435"
```

Verified outputs (local run, December 10, 2026): reproduces the exact preserved `landfrac/c/34`, `landfrac/c/36`, and `landfrac/c/35` chunk keys from [philippines-geolocation.md](philippines-geolocation.md) and confirms `ncol=2101245` sits at the eastern edge of Face 0 (`i=1023, p=1`, raster col `2047`) right beside Face 1 western edge `ncol=6291456` (`i=0, p=0`, raster col `0`).

## **`Decoded`** (Dec 9, 2026) `ne1024pg2` `4.886 km` cube-face seam check and 3D `cKDTree` k-NN

The **`Decoded`** December 9, 2026 `ne1024pg2_scrip_c20191125.nc` byte-range decode ([strata-sources.md](strata-sources.md#sample-verification)) established that Face 0 East edge (`ncol=2101245` at `0.01554°N, 44.97803°E`) and Face 1 West edge (`ncol=6291456` at `0.01554°N, 45.02197°E`) sit only **`4.886 km`** apart on the sphere despite a **`4,190,211`** (`> 4.19M`) jump in 1D `ncol` index. Never take finite differences or local stencils in 1D `ncol` order—map `(lat, lon)` to 3D unit-sphere `(x, y, z)` coordinates and query `scipy.spatial.cKDTree` so cross-face stencils at `45°E` (and `135°E`, `-135°E`, `-45°E`, poles) pull neighbors cleanly from adjacent cube faces:

```python
import math
import numpy as np
from scipy.spatial import cKDTree


def haversine_km(lat1, lon1, lat2, lon2, radius_km=6371.0088):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = (
        math.sin((p2 - p1) / 2.0) ** 2
        + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2.0) ** 2
    )
    return 2.0 * radius_km * math.asin(math.sqrt(a))


def lonlat_to_unit_xyz(lat_deg, lon_deg):
    la = np.deg2rad(np.asarray(lat_deg, dtype=float))
    lo = np.deg2rad(np.asarray(lon_deg, dtype=float))
    return np.column_stack([np.cos(la) * np.cos(lo), np.cos(la) * np.sin(lo), np.sin(la)])


def cross_face_knn(target_lat, target_lon, grid_lat, grid_lon, grid_ncol, k=4, radius_km=6371.0088):
    """Find k nearest cubed-sphere columns across cube-face seams via 3D chord cKDTree."""
    tree = cKDTree(lonlat_to_unit_xyz(grid_lat, grid_lon))
    chord_dists, idxs = tree.query(lonlat_to_unit_xyz([target_lat], [target_lon]), k=k)
    arc_km = 2.0 * radius_km * np.arcsin(np.clip(chord_dists[0] / 2.0, 0.0, 1.0))
    cols = np.asarray(grid_ncol)[idxs[0]].tolist()
    faces = [c // 4_194_304 for c in cols]
    return list(zip(cols, faces, np.round(arc_km, 4).tolist()))


# 1) Cross-check the Dec 9 Decoded ne1024pg2 Face 0 / Face 1 seam separation (4.886 km)
seam_km = haversine_km(0.01554, 44.97803, 0.01554, 45.02197)
assert abs(seam_km - 4.886) < 0.001
assert abs(6291456 - 2101245) == 4_190_211

# 2) Verify cross-face k-NN across 45 E recovers neighbors from BOTH Face 0 and Face 1
seam_lats = np.array([0.01554, 0.01554, 0.05950, 0.05950, -0.02840, -0.02840])
seam_lons = np.array([44.97803, 45.02197, 44.97803, 45.02197, 44.97803, 45.02197])
seam_ncols = np.array([2101245, 6291456, 2101247, 6291458, 2097149, 6287360])
nbrs = cross_face_knn(0.01554, 45.00000, seam_lats, seam_lons, seam_ncols, k=4)
assert set(face for _, face, _ in nbrs) == {0, 1}
assert abs(nbrs[0][2] - seam_km / 2.0) < 0.01
```

Verified outputs (local run, December 10, 2026; `Documented (arithmetic cross-checked)` against Dec 9 **`Decoded`** seam): `haversine_km = 4.8859 km` (`4.886 km` rounded) across `|Δncol| = 4,190,211`, and `cross_face_knn` at `(0.01554°N, 45.0°E)` returns both Face `0` (`2101245`) and Face `1` (`6291456`) at `2.443 km` half-spacing.

## Zarr v3 `sharding_indexed` CRC32C tail parser and missing-chunk guard

Both `sdecadal` and `sdy1`/`sdy2` store SCREAM columns inside Zarr v3 **`sharding_indexed`** shards with a trailing `crc32c` index (`n_chunks * 16 + 4` bytes at `"end"`, e.g. `100 B` for `6` face-sized inner chunks of `4,194,304` columns). Missing inner chunks store `(2^64 - 1, 2^64 - 1)` in the shard index—Zarr readers return fill value `0.0` for missing chunks, so confirm `chunk_present == True` and `payload` CRC/SHA before interpreting `0.0` as zero precipitation (`precip_liq_surf_mass_flux * 1000 * 86400 -> mm/day`):

```python
import struct
from datetime import datetime, timedelta, timezone

UINT64_MAX = (1 << 64) - 1


def crc32c_bytes(data: bytes) -> int:
    """Pure-Python Castagnoli CRC32C matching numcodecs.CRC32C / Zarr v3 sharding_indexed."""
    crc = 0xFFFFFFFF
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = (crc >> 1) ^ (0x82F63B78 if (crc & 1) else 0)
    return crc ^ 0xFFFFFFFF


def parse_zarr_v3_shard_index(tail_bytes: bytes, n_chunks: int = 6):
    """Validate trailing CRC32C and decode (offset, nbytes) per inner chunk; flag missing UINT64_MAX."""
    expected_len = n_chunks * 16 + 4
    if len(tail_bytes) != expected_len:
        raise ValueError(f"Expected {expected_len} index bytes for {n_chunks} chunks, got {len(tail_bytes)}")
    body, crc_raw = tail_bytes[:-4], tail_bytes[-4:]
    stored_crc = struct.unpack("<I", crc_raw)[0]
    computed_crc = crc32c_bytes(body)
    if stored_crc != computed_crc:
        raise ValueError(f"Shard index CRC32C mismatch: stored={stored_crc:#x} computed={computed_crc:#x}")
    entries = []
    for c in range(n_chunks):
        off, nbytes = struct.unpack_from("<QQ", body, c * 16)
        present = not (off == UINT64_MAX and nbytes == UINT64_MAX)
        entries.append({
            "chunk": c,
            "offset": off if present else None,
            "nbytes": nbytes if present else None,
            "range_header": f"bytes={off}-{off + nbytes - 1}" if present else None,
            "present": present,
        })
    return entries


def scream_precip_to_mm_day(raw_flux_ms, chunk_present):
    """Convert water-equiv flux (m/s) -> mm/day ONLY when the inner Zarr chunk actually exists."""
    if not chunk_present:
        return float("nan")
    return float(raw_flux_ms) * 1000.0 * 86400.0


def sdecadal_step_to_utc(step_idx):
    return (datetime(2020, 10, 1, tzinfo=timezone.utc) + timedelta(minutes=10 * step_idx)).isoformat()


assert crc32c_bytes(b"123456789") == 0xE3069283  # standard RFC 3720 CRC32C test vector
sample_pairs = [
    (0, 12420379),
    (12420379, 12182243),
    (24602622, 12000000),
    (36602622, 12000000),
    (48602622, 12000000),
    (UINT64_MAX, UINT64_MAX),  # missing inner chunk 5
]
body = b"".join(struct.pack("<QQ", o, n) for o, n in sample_pairs)
tail = body + struct.pack("<I", crc32c_bytes(body))
entries = parse_zarr_v3_shard_index(tail, n_chunks=6)

assert len(tail) == 100 and entries[0]["range_header"] == "bytes=0-12420378"
assert entries[1]["range_header"] == "bytes=12420379-24602621"
assert entries[5]["present"] is False and entries[5]["range_header"] is None
assert abs(scream_precip_to_mm_day(5.770775896962732e-05, True) - 4985.9504) < 1e-3
assert str(scream_precip_to_mm_day(0.0, False)) == "nan"
assert sdecadal_step_to_utc(1728) == "2020-10-13T00:00:00+00:00"
```

Verified outputs (local run, December 10, 2026): passes the `0xE3069283` CRC32C check vector, validates the 100-byte Zarr v3 `sharding_indexed` tail (`Face 0` `0-12420378`, `Face 1` `12420379-24602621`), flags missing chunk 5 (`UINT64_MAX`) to `NaN` rather than zero rain, converts `5.770776e-05 m/s -> 4985.9504 mm/day`, and maps step `1728` to `2020-10-13T00:00:00Z`.

Documented `numcodecs` Zstd shard payload decoder (`Documented` — syntax-verified; matches Dec 9 `sdecadal` decode):

```python
# Documented: requires numcodecs (verified Dec 9, 2026)
import numcodecs
import numpy as np

index_raw = numcodecs.CRC32C().decode(tail_100_bytes)
payload_f32 = np.frombuffer(numcodecs.Zstd().decode(compressed_payload), dtype="<f4")
```

## Verification status of this file

| Item | Label | Check |
| --- | --- | --- |
| `ne1024pg2` `4.886 km` cube-face seam (`ncol=2101245` vs `6291456`) | **Decoded** | Dec 9, 2026 SCRIP decode ([strata-sources.md](strata-sources.md)); arithmetic cross-checked locally Dec 10, 2026 |
| `ncol` bijection, SCRIP byte ranges, & `landfrac` chunk indices | Documented (arithmetic cross-checked) | local Python 3.14 matches [philippines-geolocation.md](philippines-geolocation.md), December 10, 2026 |
| `cross_face_knn` (`scipy.spatial.cKDTree` unit-sphere) | Documented (synthetic fixture verified locally) | local Python 3.14 / numpy 2.4.2 / scipy 1.16.3, December 10, 2026 |
| `crc32c_bytes`, `parse_zarr_v3_shard_index`, & missing-chunk guard | Documented (synthetic fixture verified locally) | local Python 3.14 (`0xE3069283` CRC check vector), December 10, 2026 |
| `numcodecs.CRC32C` / `numcodecs.Zstd` shard decode block | Documented | syntax-verified; matches Dec 9 replay ([strata-sources.md](strata-sources.md)) |
