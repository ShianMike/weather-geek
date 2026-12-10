# Convective diagnostics and mesoscale recipes

Standalone Python recipes (`numpy` + stdlib) for parsing HRRR/GFS `.idx` byte-range inventories, avoiding `f000` `MXUPHL` placeholder arrays and `VUCSH`/`VVCSH` (`s**-1`) metadata traps, cleaning GFS `CIN` packing noise, isolating elevated instability, and computing `EHI`, `SCP`, and fixed-layer `STP`. See [convective and mesoscale sources](convective-mesoscale-sources.md) for verified GRIB2 byte digests and source routes.

## 1. HRRR/GFS `.idx` selector and `f000` `MXUPHL` placeholder guard

Both HRRR (`90-0 mb` mixed layer) and GFS (`180-0 mb` mixed layer) share `shortName="cape"` across surface, mixed-layer, and most-unstable (`255-0 mb`) parcels, so filter `.idx` lines by both variable and exact level string before issuing `HTTP 206` byte-range requests. Always reject HRRR `f000` `MXUPHL` lines carrying `0-0 day max fcst` or undersized payloads (`~424 B`).

```python
import re

PARCEL_LEVELS = {
    "hrrr": {
        "sb": "surface",
        "ml": "90-0 mb above ground",
        "mu": "255-0 mb above ground",
    },
    "gfs": {
        "sb": "surface",
        "ml": "180-0 mb above ground",
        "mu": "255-0 mb above ground",
    },
}


def parse_idx_records(idx_text, total_bytes=None):
    """Parse a wgrib2 .idx text inventory into byte-range dicts."""
    raw_lines = [ln.strip() for ln in idx_text.splitlines() if ln.strip()]
    parsed = []
    for ln in raw_lines:
        parts = ln.split(":")
        if len(parts) < 6:
            continue
        parsed.append({
            "seq": int(parts[0]),
            "start": int(parts[1]),
            "init": parts[2].removeprefix("d="),
            "var": parts[3],
            "level": parts[4],
            "fcst": parts[5],
            "line": ln,
        })
    for idx, rec in enumerate(parsed):
        if idx + 1 < len(parsed):
            rec["end"] = parsed[idx + 1]["start"] - 1
            rec["byte_count"] = rec["end"] - rec["start"] + 1
        elif total_bytes is not None:
            rec["end"] = total_bytes - 1
            rec["byte_count"] = rec["end"] - rec["start"] + 1
        else:
            rec["end"] = None
            rec["byte_count"] = None
    return parsed


def select_parcel_ranges(records, model="hrrr"):
    """Select SBCAPE/MLCAPE/MUCAPE and SBCIN/MLCIN/MUCIN byte ranges."""
    key = model.lower()
    if key not in PARCEL_LEVELS:
        raise ValueError(f"Unsupported model {model!r}; expected 'hrrr' or 'gfs'")
    levels = PARCEL_LEVELS[key]
    out = {}
    for parcel, level in levels.items():
        for var in ("CAPE", "CIN"):
            matches = [r for r in records if r["var"] == var and r["level"] == level]
            if matches:
                out[f"{parcel}_{var.lower()}"] = matches[0]
    return out


def guard_mxuphl_record(record, min_bytes=1024):
    """Reject HRRR f000 empty MXUPHL placeholders before decoding."""
    if record.get("var") != "MXUPHL":
        raise ValueError(f"Expected MXUPHL record, got {record.get('var')!r}")
    fcst = record.get("fcst", "")
    byte_count = record.get("byte_count")
    if re.search(r"\b0-0\s+day\s+max\s+fcst\b", fcst):
        raise ValueError(
            f"f000 MXUPHL placeholder detected ({fcst!r}, {byte_count} B); use f001+ (0-1 hour max fcst)"
        )
    if byte_count is not None and byte_count < min_bytes:
        raise ValueError(
            f"MXUPHL slice too small ({byte_count} B < {min_bytes} B); likely initialization placeholder"
        )
    return record
```

## 2. GRIB2 HTTP `Range` fetch wrapper

With `requests` and `eccodes`/`cfgrib` installed, fetch only the selected byte range and override GRIB2 metadata units explicitly. (This snippet is syntax-verified only locally because `eccodes`/`cfgrib` are not installed on local Windows; the live HRRR/GFS decode behavior was verified on December 8, 2026 in [convective and mesoscale sources](convective-mesoscale-sources.md).)

```python
def fetch_grib2_slice_cfgrib(grib_url, record, out_path="slice.grib2"):
    """Download one .idx byte range and decode via cfgrib (requires requests + cfgrib)."""
    import requests
    import xarray as xr

    byte_range = f"bytes={record['start']}-{record['end']}" if record["end"] is not None else f"bytes={record['start']}-"
    resp = requests.get(grib_url, headers={"Range": byte_range}, timeout=30)
    resp.raise_for_status()
    with open(out_path, "wb") as fh:
        fh.write(resp.content)
    ds = xr.open_dataset(out_path, engine="cfgrib")
    return ds
```

## 3. Unit traps (`VUCSH`/`VVCSH`, `LFTX`/`4LFTX`) and `CIN` packing noise

`eccodes` reports `units="s**-1"` on HRRR `VUCSH`/`VVCSH`, `units="K"` on `LFTX`/`4LFTX`, and GFS GRIB2 decimal packing leaves `+0.03967 J kg⁻¹` residuals on zero-CIN grid cells.

```python
import numpy as np

MS_TO_KT = 1.943844


def decode_bulk_shear(vucsh, vvcsh, reported_units="s**-1"):
    """Compute vector bulk wind difference in m/s and kt, ignoring 's**-1' trap."""
    u = np.asarray(vucsh, dtype=float)
    v = np.asarray(vvcsh, dtype=float)
    bwd_ms = np.hypot(u, v)
    return {
        "bwd_ms": bwd_ms,
        "bwd_kt": bwd_ms * MS_TO_KT,
        "overrode_units": reported_units,
        "physical_units": "m s-1",
    }


def sanitize_cin(cin_jkg):
    """Clamp tiny positive GRIB2 packing residuals (+0.03967 J/kg) to 0.0."""
    arr = np.asarray(cin_jkg, dtype=float)
    return np.minimum(arr, 0.0)


def normalize_lifted_index(lftx_values):
    """Preserve LFTX / 4LFTX as temperature difference dK == dC (never subtract 273.15)."""
    arr = np.asarray(lftx_values, dtype=float)
    return {"values_dC": arr, "units": "delta_K (equals delta_degC)"}
```

## 4. Elevated instability, `EHI`, `SCP`, and fixed-layer `STP`

```python
def elevated_instability_mask(sbcape, mucape, mu_thresh=100.0):
    """Isolate elevated convection cells where SBCAPE == 0 but MUCAPE >= threshold."""
    sb = np.asarray(sbcape, dtype=float)
    mu = np.asarray(mucape, dtype=float)
    return (mu >= mu_thresh) & (sb == 0.0)


def compute_ehi(cape, srh):
    """Energy-Helicity Index: (CAPE * SRH) / 160,000. Keep SB vs ML labels explicit."""
    c = np.maximum(np.asarray(cape, dtype=float), 0.0)
    h = np.asarray(srh, dtype=float)
    return (c * h) / 160000.0


def compute_scp(mucape, srh3, bwd6_ms, mucin=None):
    """Supercell Composite Parameter with clamped 0-6 km shear term.

    When mucin is None, computes the non-buoyancy/CIN-free core term:
    (MUCAPE / 1000) * (max(SRH3, 0) / 50) * bwd6_eff.
    When mucin is supplied, applies standard CIN weighting (1.0 for >= -40,
    -40 / abs(mucin) below -40 J/kg).
    """
    mu = np.maximum(np.asarray(mucape, dtype=float), 0.0)
    s3 = np.maximum(np.asarray(srh3, dtype=float), 0.0)
    bwd = np.asarray(bwd6_ms, dtype=float)

    bwd_eff = np.where(bwd < 10.0, 0.0, np.minimum(bwd / 20.0, 1.5))
    scp = (mu / 1000.0) * (s3 / 50.0) * bwd_eff
    if mucin is not None:
        cin = sanitize_cin(mucin)
        cin_term = np.where(cin >= -40.0, 1.0, 40.0 / np.abs(cin))
        scp = scp * cin_term
    return scp


def compute_stp_fixed(sbcape, srh1, bwd6_ms, sblcl_m, sbcin=None):
    """Fixed-layer Significant Tornado Parameter (Thompson et al. 2003 / SPC)."""
    sb = np.maximum(np.asarray(sbcape, dtype=float), 0.0)
    s1 = np.maximum(np.asarray(srh1, dtype=float), 0.0)
    bwd = np.asarray(bwd6_ms, dtype=float)
    lcl = np.asarray(sblcl_m, dtype=float)

    cape_term = sb / 1500.0
    srh_term = s1 / 150.0
    bwd_term = np.where(bwd < 12.5, 0.0, np.minimum(bwd / 20.0, 1.5))
    lcl_term = np.clip((2000.0 - lcl) / 1000.0, 0.0, 1.0)

    stp = cape_term * srh_term * bwd_term * lcl_term
    if sbcin is not None:
        cin = sanitize_cin(sbcin)
        cin_term = np.where(cin >= -50.0, 1.0, np.where(cin <= -200.0, 0.0, (200.0 + cin) / 150.0))
        stp = stp * cin_term
    return stp
```

## 5. Executed synthetic verification demo

```python
def run_convective_self_checks():
    # 1. .idx parsing + HRRR f000 MXUPHL placeholder guard
    sample_idx_f00 = (
        "1:0:d=2026120812:MXUPHL:5000-2000 m above ground:0-0 day max fcst:\n"
        "2:424:d=2026120812:CAPE:surface:anl:\n"
        "3:215271:d=2026120812:CAPE:90-0 mb above ground:anl:\n"
        "4:386069:d=2026120812:CAPE:255-0 mb above ground:anl:\n"
    )
    recs_f00 = parse_idx_records(sample_idx_f00, total_bytes=601050)
    try:
        guard_mxuphl_record(recs_f00[0])
        raise AssertionError("f000 MXUPHL placeholder should have raised ValueError")
    except ValueError as exc:
        assert "f000 MXUPHL placeholder detected" in str(exc)

    parcels = select_parcel_ranges(recs_f00, model="hrrr")
    assert parcels["sb_cape"]["byte_count"] == 214847
    assert parcels["ml_cape"]["level"] == "90-0 mb above ground"
    assert parcels["mu_cape"]["level"] == "255-0 mb above ground"

    sample_idx_f01 = (
        "1:0:d=2026120812:MXUPHL:5000-2000 m above ground:0-1 hour max fcst:\n"
        "2:62486:d=2026120812:CAPE:180-0 mb above ground:1 hour fcst:\n"
    )
    recs_f01 = parse_idx_records(sample_idx_f01, total_bytes=532330)
    assert guard_mxuphl_record(recs_f01[0])["byte_count"] == 62486
    gfs_parcels = select_parcel_ranges(recs_f01, model="gfs")
    assert gfs_parcels["ml_cape"]["level"] == "180-0 mb above ground"

    # 2. Shear metadata override + CIN jitter + LFTX
    shear = decode_bulk_shear([36.0, 5.0], [47.56126, 5.0], reported_units="s**-1")
    assert round(float(shear["bwd_ms"][0]), 2) == 59.65
    assert round(float(shear["bwd_kt"][0]), 2) == 115.95
    assert np.allclose(sanitize_cin([0.03967, -45.0, -250.0]), [0.0, -45.0, -250.0])
    assert normalize_lifted_index([-6.5, -8.74])["values_dC"][0] == -6.5

    # 3. Elevated mask + EHI + SCP + STP analytical checkpoints
    elev = elevated_instability_mask([0.0, 500.0, 0.0], [180.0, 1200.0, 40.0])
    assert elev.tolist() == [True, False, False]

    assert round(float(compute_ehi(2000.0, 200.0)), 4) == 2.5
    assert round(float(compute_scp(2000.0, 150.0, 20.0)), 4) == 6.0  # 2 * 3 * 1.0
    assert round(float(compute_scp(2000.0, 150.0, 8.0)), 4) == 0.0   # < 10 m/s cutoff
    assert round(float(compute_scp(2000.0, 150.0, 40.0)), 4) == 9.0  # capped at 1.5

    assert round(float(compute_stp_fixed(1500.0, 150.0, 20.0, 1000.0, -25.0)), 4) == 1.0
    assert round(float(compute_stp_fixed(1500.0, 150.0, 12.0, 1000.0)), 4) == 0.0  # < 12.5 m/s
    assert round(float(compute_stp_fixed(1500.0, 150.0, 35.0, 900.0)), 4) == 1.5   # shear cap
    assert round(float(compute_stp_fixed(1500.0, 150.0, 20.0, 2000.0)), 4) == 0.0  # LCL >= 2000 m
    return {
        "bwd_max_ms": round(float(shear["bwd_ms"][0]), 2),
        "bwd_max_kt": round(float(shear["bwd_kt"][0]), 2),
        "scp_20ms": round(float(compute_scp(2000.0, 150.0, 20.0)), 4),
        "stp_baseline": round(float(compute_stp_fixed(1500.0, 150.0, 20.0, 1000.0, -25.0)), 4),
    }


if __name__ == "__main__":
    print(run_convective_self_checks())
```

Verified local execution output (`Python 3.14.0` / `numpy 2.4.2`, synthetic fixtures): `{'bwd_max_ms': 59.65, 'bwd_max_kt': 115.95, 'scp_20ms': 6.0, 'stp_baseline': 1.0}`, with `f000` `MXUPHL` (`0-0 day max fcst`) rejected, HRRR `90-0 mb` vs GFS `180-0 mb` parcel selection confirmed, `+0.03967` CIN clamped to `0.0`, and `SCP`/`STP` cutoff/cap bounds confirmed.

## Verification status of this file

| Item | Label | Check |
| --- | --- | --- |
| `.idx` parser, `f000` `MXUPHL` guard, & parcel selector | Documented (synthetic fixture verified) | Local Python 3.14 / `numpy 2.4.2`, December 10, 2026 |
| `VUCSH`/`VVCSH` unit override, `CIN` clamp, `LFTX`, `EHI`, `SCP`, `STP` | Documented (arithmetic cross-checked) | Local Python 3.14 / `numpy 2.4.2`, December 10, 2026 |
| `fetch_grib2_slice_cfgrib` live `HTTP 206` GRIB2 loader | Documented, Replay pending | `ast.parse` syntax-checked locally (`cfgrib`/`eccodes` not installed locally; live Dec 8 decode in [convective-mesoscale-sources](convective-mesoscale-sources.md)) |
