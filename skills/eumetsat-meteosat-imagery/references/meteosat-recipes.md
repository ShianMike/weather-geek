# EUMETSAT Meteosat decode and metadata recipes

Standalone Python (`stdlib`, `numpy`, `netCDF4`) helper recipes for the EUMETSAT Meteosat collections in [Meteosat access and collection notes](meteosat-access.md), plus a documented `satpy` reader snippet for replay. Self-contained blocks below were verified locally on Python 3.14 (`numpy 2.4.2`, `netCDF4 1.7.4`, December 10, 2026) and carry `Documented` / `Documented (arithmetic cross-checked)` labels alongside the preserved December 8–9, 2026 checks.

## Public Browse and OpenSearch (`0665` / `0662` / `0691`) metadata checks

EUMETSAT's collection browse and OpenSearch endpoints are public (`HTTP 200` on December 9, 2026 in [meteosat-access.md](meteosat-access.md)), whereas operational product downloads require Data Store / EUMDAC credentials (`Documented, Replay pending`). Always URL-encode colons in `EO:EUM:DAT:*` identifiers and parse actual sensing bounds from `properties.date` rather than assuming nominal slot edges.

```python
import json
import re
from urllib.parse import quote, urlencode


def build_eumetsat_urls(collection_id, dtstart=None, dtend=None, count=2):
    """Build URL-encoded EUMETSAT Browse JSON and OpenSearch product URLs."""
    encoded_id = quote(collection_id, safe="")
    browse_url = f"https://api.eumetsat.int/data/browse/1.0.0/collections/{encoded_id}?format=json"
    params = {"format": "json", "pi": collection_id, "count": count}
    if dtstart:
        params["dtstart"] = dtstart
    if dtend:
        params["dtend"] = dtend
    os_url = f"https://api.eumetsat.int/data/search-products/1.0.0/os?{urlencode(params)}"
    return browse_url, os_url


def parse_eumetsat_os_features(os_payload):
    """Extract product ID, sensing start/end UTC, repeat cycle, and FCI chunk suffix."""
    data = json.loads(os_payload) if isinstance(os_payload, str) else os_payload
    rows = []
    for feat in data.get("features", []):
        props = feat.get("properties", {})
        fid = feat.get("id") or props.get("identifier", "")
        date_span = props.get("date", "")
        start_s, end_s = (date_span.split("/", 1) + [""])[:2] if "/" in date_span else (date_span, "")
        m = re.search(r"_(\d{4})_(\d{4})$", fid)
        rows.append({
            "id": fid,
            "start": start_s,
            "end": end_s,
            "repeat_cycle": m.group(1) if m else None,
            "chunk": m.group(2) if m else None,
        })
    return rows


b_url, o_url = build_eumetsat_urls("EO:EUM:DAT:0665", "2026-12-09T14:00:00Z", "2026-12-09T14:20:00Z", 2)
assert "EO%3AEUM%3ADAT%3A0665" in b_url and "EO%3AEUM%3ADAT%3A0665" in o_url

fixture_os = {
    "features": [
        {
            "id": "W_XX-EUMETSAT-Darmstadt,IMG+SAT,MTI1+FCI-1C-RRAD-HRFI-FD--x-x---x_C_EUMT_20261209140225_IDPFI_OPE_20261209140003_20261209140923_N__O_0085_0000",
            "properties": {"date": "2026-12-09T14:00:03.000Z/2026-12-09T14:09:23.000Z"},
        },
        {
            "id": "W_XX-EUMETSAT-Darmstadt,IMG+SAT,MTI1+FCI-1C-RRAD-FDHSI-FD--x-x---x_C_EUMT_20261209140225_IDPFI_OPE_20261209140003_20261209140923_N__O_0085_0020",
            "properties": {"date": "2026-12-09T14:00:03.000Z/2026-12-09T14:09:23.000Z"},
        },
        {
            "id": "W_XX-EUMETSAT-Darmstadt,SAT,MTI1+LI-2-LFL--FD--CHK-BODY---x_C_EUMT_20261209141010_L2PF_OPE_20261209140003_20261209141003_N__O_0085_0001",
            "properties": {"date": "2026-12-09T14:00:03.000Z/2026-12-09T14:10:03.000Z"},
        },
    ]
}
parsed = parse_eumetsat_os_features(fixture_os)
assert len(parsed) == 3
assert parsed[0]["repeat_cycle"] == "0085" and parsed[0]["chunk"] == "0000"
assert parsed[1]["chunk"] == "0020" and parsed[2]["end"].endswith("14:10:03.000Z")
```

Synthetic fixture verification (local Python run, December 10, 2026): extracts repeat cycle `0085`, chunk `0000` (`HRFI`) / `0020` (`FDHSI`) / `0001` (`LI-2-LFL`), and exact sensing bounds without needing Data Store tokens.

## FCI NetCDF4 scaling guard and Planck BT inversion

`netCDF4` applies `scale_factor`, `add_offset`, and `_FillValue` masking **automatically by default**. Applying `scale_factor` a second time after default reads silently shrinks radiances (turning `29.6800 mW m⁻² sr⁻¹ (cm⁻¹)⁻¹` into `0.29680` in the example below). Choose one path: either leave auto-scaling on and read floats directly, or call `ds.set_auto_maskandscale(False)`, mask `_FillValue` first, and scale once.

When inverting FCI thermal IR radiance $R$ to brightness temperature $T_b$ (K) via the EUMETSAT Planck law ($c_1 = 1.191042972 \times 10^{-5}$, $c_2 = 1.438776877$), guard `R <= 0` to `NaN` so off-disc or cold-space noise never raises log-domain errors.

```python
import netCDF4
import numpy as np

C1 = 1.191042972e-5  # mW m^-2 sr^-1 (cm^-1)^-4
C2 = 1.438776877    # K cm


def fci_bt_to_radiance(bt_k, vc_cm1, a=1.0, b=0.0):
    t_eff = a * np.asarray(bt_k, dtype=float) + b
    return (C1 * (vc_cm1 ** 3)) / (np.exp((C2 * vc_cm1) / t_eff) - 1.0)


def fci_radiance_to_bt(radiance, vc_cm1, a=1.0, b=0.0):
    """Invert FCI effective radiance (mW m^-2 sr^-1 (cm^-1)^-1) to BT (K)."""
    rad = np.asarray(radiance, dtype=float)
    out = np.full(rad.shape, np.nan, dtype=float)
    valid = np.isfinite(rad) & (rad > 0.0)
    out[valid] = ((C2 * vc_cm1) / np.log(1.0 + (C1 * (vc_cm1 ** 3)) / rad[valid]) - b) / a
    return out


# Cross-check Planck inversion at the Dec 8 TD-505 ir_105 decoded BT (234.18170166 K)
vc_ir105 = 952.38  # representative 10.5 um wavenumber (cm^-1); use per-file channel metadata
rad_test = fci_bt_to_radiance(234.18170166, vc_ir105)
bt_back = fci_radiance_to_bt(np.array([rad_test, 0.0, -0.5]), vc_ir105)
assert abs(bt_back[0] - 234.18170166) < 1e-10
assert np.isnan(bt_back[1]) and np.isnan(bt_back[2])

# In-memory NetCDF4 double-scaling guard (no file written to disk)
ds = netCDF4.Dataset("fci_mem.nc", "w", diskless=True, persist=False)
ds.createDimension("y", 2)
ds.createDimension("x", 2)
v = ds.createVariable("effective_radiance", "u2", ("y", "x"), fill_value=65535)
v.scale_factor = 0.01
v.add_offset = 0.0
ds.set_auto_maskandscale(False)
v[:, :] = np.array([[int(round(rad_test / 0.01)), 65535], [3000, 4000]], dtype=np.uint16)
raw_u16 = ds.variables["effective_radiance"][:]
scale_f, add_off = float(v.scale_factor), float(v.add_offset)
ds.set_auto_maskandscale(True)
auto_scaled = ds.variables["effective_radiance"][:]
ds.close()

manual_scaled = np.where(raw_u16 == 65535, np.nan, raw_u16 * scale_f + add_off)
assert abs(float(auto_scaled[0, 0]) - float(manual_scaled[0, 0])) < 1e-12
assert np.ma.is_masked(auto_scaled[0, 1]) and np.isnan(manual_scaled[0, 1])
double_scaled_bug = float(auto_scaled[0, 0]) * scale_f
assert abs(double_scaled_bug - 0.29680) < 1e-5
```

Verified outputs (local Python 3.14 / numpy 2.4.2 / netCDF4 1.7.4 run, December 10, 2026; `Documented (arithmetic cross-checked)`): `rad_test = 29.6778` scales via `uint16` packing to `29.6800` once (`double_scaled_bug = 0.29680` if scaled twice), Planck inversion recovers `234.18170166 K` (`abs err < 1e-10 K`), and `R <= 0` returns `NaN`.

## Geostationary off-disc mask and FCI chunk estimator

FCI Level 1c splits full-disc scenes into ~40 south-to-north body chunks. Check whether coordinates fall inside the visible 0° geostationary horizon (`cos_psi > R_e / r_s`) and narrow the chunk range before downloading from Data Store:

```python
import numpy as np


def geos_off_disc_and_chunk(lat_deg, lon_deg, sat_lon_deg=0.0, n_chunks=40):
    """Flag off-disc coordinates and estimate S->N FCI chunk index (1..n_chunks)."""
    re_km, rs_km = 6378.137, 42164.169
    phi = np.deg2rad(lat_deg)
    dlon = np.deg2rad(((np.asarray(lon_deg) - sat_lon_deg + 180.0) % 360.0) - 180.0)
    cos_psi = np.cos(phi) * np.cos(dlon)
    on_disc = cos_psi > (re_km / rs_km)
    y_norm = np.where(on_disc, np.sin(phi) / 0.985, 0.0)
    chunk_raw = np.clip(np.floor((y_norm + 1.0) * 0.5 * n_chunks).astype(int) + 1, 1, n_chunks)
    chunk = np.where(on_disc, chunk_raw, -1)
    return on_disc, chunk


on_d, ch = geos_off_disc_and_chunk(np.array([50.1, 6.5, 0.0]), np.array([8.7, 3.4, 150.0]))
assert list(on_d) == [True, True, False]
assert ch.tolist() == [36, 23, -1]
```

Verified outputs (local run, December 10, 2026): Central Europe (`50.1°N, 8.7°E`) maps near upper chunk `36`, West Africa (`6.5°N, 3.4°E`) near equatorial chunk `23`, and off-disc `(0°, 150°E)` masks to `-1` (`on_disc = False`). Confirm the exact chunk numbers against the chunk bounding metadata or Satpy `area` before dropping neighbor chunks near a band edge.

## Documented `satpy` reader for FCI and SEVIRI

`Documented` (syntax-verified via `ast.parse`; requires `satpy` — verified Dec 8, 2026 on TD-505 `FDHSI_example.zip` member `_0072_0020.nc`, where `ir_105[70, 161]` decoded to `234.18170166 K` and off-disc `[0, 0]` remained masked):

```python
# Documented: requires satpy (verified Dec 8, 2026 on TD-505 FDHSI sample)
from satpy import Scene

# MTG FCI Level 1c NetCDF4 chunks (body chunks + trailer)
scn_fci = Scene(reader="fci_l1c_nc", filenames=["W_XX-EUMETSAT-..._0020.nc"])
scn_fci.load(["ir_105"], calibration="brightness_temperature")
bt = scn_fci["ir_105"].to_masked_array()  # kelvin; off-disc corner [0, 0] stays masked

# MSG SEVIRI Level 1.5 Native (0 deg historical or IODC 45.5 deg E)
scn_msg = Scene(reader="seviri_l1b_native", filenames=["MSG4-SEVI-MSG15-...nat"])
scn_msg.load(["IR_108"], calibration="brightness_temperature")
```

## Verification status of this file

| Item | Label | Check |
| --- | --- | --- |
| `build_eumetsat_urls` & OpenSearch JSON parser (`0665`/`0662`/`0691`) | Documented (synthetic fixture verified locally) | local Python 3.14, December 10, 2026 |
| FCI NetCDF4 double-scaling guard & Planck BT inversion (`234.18170166 K`) | Documented (arithmetic cross-checked) | local Python 3.14 / numpy 2.4.2 / netCDF4 1.7.4, December 10, 2026 |
| GEOS off-disc mask & FCI S->N chunk estimator | Documented (arithmetic cross-checked) | local Python 3.14 / numpy 2.4.2, December 10, 2026 |
| `satpy` `fci_l1c_nc` / `seviri_l1b_native` reader snippet | Documented | syntax-verified; matches Dec 8 TD-505 decode (`ir_105[70, 161] = 234.18170166 K`) |
| Operational `0662` / `0665` / `0691` / `HRSEVIRI-IODC` downloads | Documented, Replay pending | blocked pending registered EUMETSAT credentials (see [meteosat-access.md](meteosat-access.md)) |
