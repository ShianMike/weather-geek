# Ensemble index parsing and probability Python recipes

Standalone (`stdlib` + `numpy`) recipes for parsing `wgrib2` `.idx` and ECMWF JSON-lines `.index` byte-range files, sanitizing `cfgrib` probability unit traps (`REFS` PDT 9 `kg m**-2 -> %`, DMI `HARMONIE_DINI_EPS` `K` `0–1 -> %`, NBM `unknown -> %`), protecting `gespr` temperature spread from `- 273.15` corruption, and computing multi-member ensemble mean, spread, quantiles, and exceedance probabilities. All self-contained blocks ran locally on Python 3.14 (`numpy 2.4.2`, December 10, 2026) and cross-check the preserved Dec 8–9, 2026 decodes in [ensemble sources](ensemble-sources.md).

## `wgrib2` `.idx` and ECMWF JSON-lines `.index` byte-range parsers

Use `.idx` (REFS, GEFS, NBM, DMI) or JSON-lines `.index` (ECMWF IFS ENS, AIFS-ENS) to `Range`-fetch single GRIB2 messages instead of downloading full cycles. Notice `ifs/0p25/enfo/*-enfo-ef.index` holds only the `50` perturbed (`pf`) members (`0` `cf` lines), whereas `aifs-ens/0p25/enfo/` splits `-cf.index` and `-pf.index` into separate objects:

```python
import json


def parse_wgrib2_idx(idx_text):
    """Parse wgrib2-style .idx/.grib.index lines into inclusive HTTP Range headers."""
    rows = []
    for ln in idx_text.splitlines():
        ln = ln.strip()
        if not ln:
            continue
        parts = ln.split(":")
        rows.append({
            "msg": int(parts[0]),
            "start": int(parts[1]),
            "date": parts[2] if len(parts) > 2 else "",
            "var": parts[3] if len(parts) > 3 else "",
            "level": parts[4] if len(parts) > 4 else "",
            "fcst": parts[5] if len(parts) > 5 else "",
            "prob_desc": ":".join(parts[6:]) if len(parts) > 6 else "",
        })
    for i, row in enumerate(rows):
        if i + 1 < len(rows):
            row["end"] = rows[i + 1]["start"] - 1
            row["range_header"] = f"bytes={row['start']}-{row['end']}"
            row["nbytes"] = row["end"] - row["start"] + 1
        else:
            row["end"] = None
            row["range_header"] = f"bytes={row['start']}-"
            row["nbytes"] = None
    return rows


def parse_ecmwf_index(jsonl_text, param=None, levtype=None, stream_type=None, number=None):
    """Filter ECMWF JSON-lines .index and compute inclusive byte ranges."""
    hits = []
    seen_types = set()
    for ln in jsonl_text.splitlines():
        if not ln.strip():
            continue
        rec = json.loads(ln)
        seen_types.add(rec.get("type"))
        if param and rec.get("param") != param:
            continue
        if levtype and rec.get("levtype") != levtype:
            continue
        if stream_type and rec.get("type") != stream_type:
            continue
        if number is not None and str(rec.get("number")) != str(number):
            continue
        start = int(rec["_offset"])
        nbytes = int(rec["_length"])
        end = start + nbytes - 1
        hits.append({**rec, "start": start, "end": end, "range_header": f"bytes={start}-{end}"})
    warning = None
    if not hits and stream_type == "cf" and "cf" not in seen_types:
        warning = "No 'cf' records in this .index (IFS enfo-ef omits control; use oper or aifs-ens -cf.index)"
    return hits, warning


refs_idx = "\n".join([
    "35:6500000:d=2026120906:APCP:surface:5-6 hour acc fcst:prob >6.35:prob fcst 0/14:Neighborhood Probability",
    "36:6734562:d=2026120906:APCP:surface:5-6 hour acc fcst:prob >12.7:prob fcst 0/14:Neighborhood Probability",
    "37:6763602:d=2026120906:APCP:surface:5-6 hour acc fcst:prob >25.4:prob fcst 0/14:Neighborhood Probability",
])
parsed_idx = parse_wgrib2_idx(refs_idx)
assert parsed_idx[1]["range_header"] == "bytes=6734562-6763601"
assert parsed_idx[1]["nbytes"] == 29040

ifs_jsonl = "\n".join([
    '{"param":"2t","levtype":"sfc","type":"pf","number":"1","_offset":440267178,"_length":319949}',
    '{"param":"2t","levtype":"sfc","type":"pf","number":"2","_offset":440587127,"_length":318100}',
])
cf_hits, cf_warn = parse_ecmwf_index(ifs_jsonl, param="2t", levtype="sfc", stream_type="cf")
pf1_hits, pf1_warn = parse_ecmwf_index(ifs_jsonl, param="2t", levtype="sfc", stream_type="pf", number=1)
assert cf_hits == [] and cf_warn is not None
assert pf1_hits[0]["range_header"] == "bytes=440267178-440587126" and pf1_warn is None
```

Verified outputs (local run, December 10, 2026): reproduces the exact preserved REFS line 36 byte range (`6734562-6763601`, `29,040 B`) and IFS `pf1` byte range (`440267178-440587126`, `319,949 B`), while warning cleanly when `type="cf"` is absent from an `enfo-ef` index.

## Probability unit traps (`REFS` PDT-9 `kg m**-2 -> %`, `DMI`, `NBM`)

Generic GRIB2 decoders frequently assign misleading variable names and physical units to Product Definition Template (PDT) 9 probability messages:

| Source & message | `cfgrib` label / unit trap | Actual native values | Canonical normalization |
| --- | --- | --- | --- |
| **NOAA REFS** `APCP prob >12.7` (PDT 9) | `tp`, `units="kg m**-2"` | `0.0–79.5%` | Keep as `%`, override `kg m**-2` label |
| **DMI HARMONIE-DINI EPS** `TMP:2 m prob <273` | `t2m`, `units="K"` | `0.0–1.0` fraction | Multiply by `100.0` for `%` |
| **NOAA NBM** `CWASP prob >50` | `unknown` | `0.0–67.0%` | Keep as `%`, read `eccodes` Section 4 |

```python
import numpy as np


def sanitize_ensemble_probability(values, idx_desc, source_system, cfgrib_units=None):
    """Normalize REFS / NBM / DMI probability arrays to canonical (pct, frac, note)."""
    arr = np.asarray(values, dtype=float)
    desc_low = idx_desc.lower()
    if "prob" not in desc_low and "probability" not in desc_low:
        raise ValueError(f"Index descriptor does not indicate a probability message: {idx_desc}")
    sys_low = source_system.lower()
    if "dmi" in sys_low:
        pct = arr * 100.0
        frac = arr
        note = f"Overrode cfgrib units={cfgrib_units!r}: DMI EPS probabilities use 0..1 fraction"
    elif "refs" in sys_low or "nbm" in sys_low:
        pct = arr
        frac = arr / 100.0
        note = f"Overrode cfgrib units={cfgrib_units!r}: REFS PDT-9/NBM probabilities use 0..100%"
    else:
        scale = 100.0 if np.nanmax(arr) <= 1.0 else 1.0
        pct = arr * scale
        frac = pct / 100.0
        note = f"Inferred probability scale factor {scale} from value span"
    if np.nanmin(pct) < 0.0 or np.nanmax(pct) > 100.0:
        raise ValueError(f"Normalized probabilities fall outside [0, 100]%: [{np.nanmin(pct)}, {np.nanmax(pct)}]")
    return pct, frac, note


pct_refs, frac_refs, _ = sanitize_ensemble_probability([0.0, 42.0, 79.5], "prob >12.7:Neighborhood Probability", "REFS", "kg m**-2")
pct_dmi, frac_dmi, _ = sanitize_ensemble_probability([0.0, 0.35, 1.0], "prob <273:prob fcst 1/1", "DMI HARMONIE", "K")
pct_nbm, frac_nbm, _ = sanitize_ensemble_probability([0.0, 33.0, 67.0], "prob >50", "NBM", "unknown")

assert np.allclose(pct_refs, [0.0, 42.0, 79.5]) and np.allclose(frac_refs, [0.0, 0.42, 0.795])
assert np.allclose(pct_dmi, [0.0, 35.0, 100.0]) and np.allclose(frac_dmi, [0.0, 0.35, 1.0])
assert np.allclose(pct_nbm, [0.0, 33.0, 67.0])
```

Documented `eccodes` / `cfgrib` Section 4 verification (`Documented` — syntax-verified; matches Dec 8–9 decodes):

```python
# Documented: requires eccodes (verified Dec 8-9, 2026)
import eccodes

with open("refs_msg36.grib2", "rb") as f:
    gid = eccodes.codes_grib_new_from_file(f)
    pdt = eccodes.codes_get(gid, "productDefinitionTemplateNumber")  # 9 for REFS neighborhood prob
    prob_type = eccodes.codes_get(gid, "probabilityType")
    upper_lim = eccodes.codes_get(gid, "scaledValueOfUpperLimit")
    n_members = eccodes.codes_get(gid, "totalNumberOfForecastProbabilities")
    values = eccodes.codes_get_values(gid)
    eccodes.codes_release(gid)
```

## GEFS spread (`gespr`) temperature guard and member exceedance stats

GEFS `gespr` stores ensemble standard deviation in **kelvin differences** (`0.51 K` at `(40°N, 100°W)` on Dec 8), NOT absolute temperature (`geavg = 276.77 K`). Never subtract `273.15` from `gespr` when converting to `°C` (or `0.51 K` becomes `-272.64 °C`). When aggregating raw members yourself, choose sample standard deviation (`ddof=1`) for unbiased spread estimation and state `ddof` alongside exceedance thresholds:

```python
import numpy as np


def kelvin_to_celsius_safe(values, member_tag):
    """Convert K -> degC for member/mean fields while keeping spread fields unchanged."""
    arr = np.asarray(values, dtype=float)
    tag = member_tag.lower()
    if "spr" in tag or "spread" in tag:
        return arr  # 1 K difference == 1 degC difference; do NOT subtract 273.15
    return arr - 273.15


def compute_ensemble_stats(members, threshold=None, op=">", ddof=1):
    """Compute ensemble mean, spread, p10/p50/p90 quantiles, and exceedance probability (%)."""
    arr = np.asarray(members, dtype=float)
    stats = {
        "n_members": int(arr.shape[0]),
        "mean": np.mean(arr, axis=0),
        "spread": np.std(arr, axis=0, ddof=ddof),
        "p10": np.percentile(arr, 10, axis=0),
        "p50": np.percentile(arr, 50, axis=0),
        "p90": np.percentile(arr, 90, axis=0),
    }
    if threshold is not None:
        hit = (arr > threshold) if op == ">" else (arr < threshold)
        stats["prob_pct"] = np.mean(hit, axis=0) * 100.0
    return stats


assert abs(float(kelvin_to_celsius_safe(0.51, "gespr")) - 0.51) < 1e-12
assert abs(float(kelvin_to_celsius_safe(276.77, "geavg")) - 3.62) < 1e-12

rng = np.random.default_rng(7)
members = rng.normal(276.77, 0.51, size=(30, 2))
st = compute_ensemble_stats(members, threshold=277.0, op=">", ddof=1)
assert st["n_members"] == 30
assert np.allclose(st["mean"], [276.618, 276.708], atol=0.001)
assert np.allclose(st["spread"], [0.491, 0.416], atol=0.001)
assert np.allclose(st["prob_pct"], [20.0, 23.333], atol=0.1)
```

Verified outputs (local run, December 10, 2026): `kelvin_to_celsius_safe(0.51, "gespr") == 0.51` while `geavg = 276.77 K -> 3.62 °C`, and 30 synthetic GEFS-like members yield mean `[276.618, 276.708] K`, spread `[0.491, 0.416] K`, and `P(>277 K) = [20.0%, 23.3%]`.

## Verification status of this file

| Item | Label | Check |
| --- | --- | --- |
| `parse_wgrib2_idx` & `parse_ecmwf_index` byte-range parsers | Documented (synthetic fixture verified locally) | local Python 3.14 matches Dec 8–9 byte ranges, December 10, 2026 |
| `sanitize_ensemble_probability` (`REFS` PDT-9 / `DMI` / `NBM`) | Documented (arithmetic cross-checked) | local Python 3.14 / numpy 2.4.2, December 10, 2026 |
| `eccodes` PDT 9 Section 4 inspection snippet | Documented | syntax-verified; matches Dec 8–9 decodes ([ensemble-sources.md](ensemble-sources.md)) |
| `kelvin_to_celsius_safe` & `compute_ensemble_stats` | Documented (arithmetic cross-checked) | local Python 3.14 / numpy 2.4.2, December 10, 2026 |
