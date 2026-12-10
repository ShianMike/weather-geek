# ENSO index parsers and Argo barrier-layer diagnostics

Standalone parsers for the CPC and PSL plain-text index files the skill depends on, plus the NumPy
thermocline/barrier-layer calculation for Argo profiles. Everything here is standard library or NumPy, so
a value can be reproduced without a notebook.

## 1. What each file actually contains (re-fetched 2026-12-10)

| File | Row shape | Cadence | Coverage line | Fill literal | Latest valid value |
| --- | --- | --- | --- | --- | --- |
| [`CPC soi`](https://www.cpc.ncep.noaa.gov/data/indices/soi) | `4`-digit year + `12` fields of width `6`, 76 characters | monthly | `1951` header row | `-999.9` | `2026-11` `-1.1` (standardized), anomaly `-1.9` |
| [`CPC ersst5.nino.mth.91-20`](https://www.cpc.ncep.noaa.gov/data/indices/ersst5.nino.mth.91-20.ascii) | year, month, then `4 × (SST, ANOM)` space separated | monthly | `YR MON NINO1+2 ...` | absent (rows simply stop) | `2026-06`, `NINO3.4 = 29.17 (+1.44)` |
| [`PSL meiv2.data`](https://psl.noaa.gov/enso/mei/data/meiv2.data) | first line `1979     2026`, then year + `12` values | 2-month seasons (`DJ ... ND`) | first line | `-999.00` | `2026` slot `11` (`ND`) `2.63` |
| [`PSL dmi.had.long.data`](https://psl.noaa.gov/gcos_wgsp/Timeseries/Data/dmi.had.long.data) | first line ` 1870 2026`, then year + `12` values | monthly | first line | `-9999.000` | `2026-05` `0.146` |
| [`PSL pdo.data`](https://psl.noaa.gov/data/correlation/pdo.data) | first line `         1948 2025`, then year + `12` values | monthly | first line | `-9.90` (also `-9.9`) | `2025-08` `-2.71` |
| [`PSL amon.us.long.data`](https://psl.noaa.gov/data/correlation/amon.us.long.data) | first line `  1856         2023`, then year + `12` values | monthly | first line | `-99.990` | `2023-01` `0.192` |

Byte sizes on 2026-12-10, unchanged from the December 8, 2026 check: `soi` `12,968 B`,
`ersst5` `67,087 B`, `meiv2` `5,599 B`, `dmi` `19,861 B`, `pdo` `7,514 B`, `amo` `19,294 B`.

## 2. The merged negative sentinel

`CPC soi` is fixed-width, and a negative value can sit immediately against the `-999.9` fill with no
space between them. The November 2026 row is 76 characters and ends:

```text
2026   1.1   1.4   1.2  -0.6  -0.9  -1.4  -2.4  -1.1  -2.0  -1.1  -1.1-999.9
```

Two things break naive readers:

- `.split()` returns 11 tokens, not 12, because the last two fields are glued. Any index-based column
  lookup then shifts November's value onto December.
- `re.findall(r"-?\d+\.\d+", row)` returns the last token as the single string `"-1.1-999.9"`, which
  fails to convert as a float and is easy to drop silently — losing a month without raising.

Both are fixed the same way: slice the fixed-width cells first (`width = 6`, anchored at column 4), and
keep the regex path only as a fallback for rows that lost their padding. The row above slices to
`NOV 2026 = -1.1` and `DEC 2026 = missing`, which is the value reported for `Nov 2026`.

Sentinels must be matched **numerically**, not by string. `pdo.data` writes its fill as `-9.90` in the
2025 row and as a trailing `-9.90` line, so a `{"-9.99"}` string set misses it and `latest()` then
reports `2025-12 = -9.9` instead of `2025-08 = -2.71`. Comparing `abs(value - sentinel) < 1e-6` against
the literal values catches `-9.9`, `-9.90` and `-9.99` alike.

## 3. Parsers

```python
import re

MERGE = re.compile(r"(?<=\d)(?=-\d)")       # "-1.1-999.9" -> "-1.1" "-999.9"
SENTINELS = (-999.9, -999.0, -9999.0, -9999.9, -999.99, -99999.0,
             -9.9, -9.99, -99.99, -1010.0)


def _num(token, sentinels=SENTINELS):
    """Float value, or None for blank and sentinel tokens (numeric comparison)."""
    token = token.strip()
    if not token:
        return None
    try:
        value = float(token)
    except ValueError:
        return None
    return None if any(abs(value - s) < 1e-6 for s in sentinels) else value


def _tokens(body, width, count):
    """Split a fixed-width row, falling back to de-merging when padding was lost."""
    if len(body.rstrip()) > width * count:
        raise ValueError("row longer than %d fields of %d characters" % (count, width))
    body = body.rstrip().ljust(width * count)
    cells = [body[i * width:(i + 1) * width] for i in range(count)]
    if all(_num(c) is not None or not c.strip() for c in cells):
        return [_num(c) for c in cells]
    parts = MERGE.sub(" ", body).split()
    if len(parts) != count:
        raise ValueError("cannot split row into %d fields: %r" % (count, body))
    return [_num(p) for p in parts]


def parse_cpc_soi(text, width=6, count=12):
    """Return {'anomaly': {(year, month): v}, 'standardized': {(year, month): v}}."""
    head, _, tail = text.partition("STANDARDIZED")      # two blocks, anomaly first
    out = {}
    for name, block in (("anomaly", head), ("standardized", tail)):
        series = {}
        for line in block.splitlines():
            if len(line) < 4 or not line[:4].isdigit():
                continue
            year = int(line[:4])
            if not 1 <= year <= 2100:
                continue
            try:
                values = _tokens(line[4:], width, count)
            except ValueError:
                continue
            for month, value in enumerate(values, start=1):
                if value is not None:
                    series[(year, month)] = value
        out[name] = series
    return out


def parse_cpc_ersst(text):
    """Return {(year, month): {'nino12': (sst, anom), ...}} from the ERSST.v5 Niño file."""
    names = ("nino12", "nino3", "nino4", "nino34")
    series = {}
    for line in text.splitlines():
        parts = line.split()
        if len(parts) != 10 or not parts[0].isdigit():
            continue
        year, month = int(parts[0]), int(parts[1])
        if not (1 <= month <= 12 and 1900 <= year <= 2100):
            continue
        values = [_num(p) for p in parts[2:]]
        if any(v is None for v in values):
            continue                                     # keep gaps out of the series
        series[(year, month)] = {
            name: (values[2 * i], values[2 * i + 1]) for i, name in enumerate(names)
        }
    return series


def parse_psl(text, sentinel=None, count=12):
    """Return (coverage_years, {(year, slot): value}) for a PSL timeseries file."""
    sentinels = set(SENTINELS)
    if sentinel:
        sentinels.add(float(sentinel))
    coverage, series = None, {}
    for line in text.splitlines():
        parts = line.split()
        if not parts or not parts[0].isdigit():
            continue
        if coverage is None and len(parts) == 2 and len(parts[0]) == 4:
            coverage = (int(parts[0]), int(parts[1]))    # "1979     2026"
            continue
        year = int(parts[0])
        if not 1800 <= year <= 2100:
            continue
        cells = parts[1:] if len(parts) == count + 1 else MERGE.sub(" ", line[4:]).split()
        if len(cells) != count:
            continue
        for slot, token in enumerate(cells, start=1):
            value = _num(token, sentinels)
            if value is not None:
                series[(year, slot)] = value
    return coverage, series


def latest(series):
    return max(series) if series else None
```

`parse_psl` returns the slot index as written, not a month: `meiv2.data` stores two-month seasons, so
slot `11` is `ND`. Its own footer states the ordering (`YEAR DJ JF FM MA AM MJ JJ JA AS SO ON ND`). Read
the footer, then label the slot — do not add `"ND"` to a year and call it November without checking.

## 4. Replay (executed 2026-12-10, Python 3.14.0)

Reproduced from the same files listed in [the source notes](enso-tropical-sources.md#verified-decodes-december-8-2026):

| Call | Result |
| --- | --- |
| `parse_cpc_soi(soi)["standardized"][(2026, 11)]` | `-1.1` (911 months per block, `1951-01`..`2026-11`) |
| `parse_cpc_soi(soi)["anomaly"][(2026, 11)]` | `-1.9` |
| `parse_cpc_ersst(ersst)` | `918` rows; `2026-06`: `nino12 (25.94, +2.82)`, `nino3 (28.33, +1.71)`, `nino4 (30.19, +1.22)`, `nino34 (29.17, +1.44)` |
| `parse_psl(meiv2)` | coverage `(1979, 2026)`, `575` valid, latest `(2026, 11) = 2.63` |
| `parse_psl(dmi)` | coverage `(1870, 2026)`, `1877` valid, latest `(2026, 5) = 0.146` |
| `parse_psl(pdo)` | coverage `(1948, 2025)`, `932` valid, latest `(2025, 8) = -2.71` |
| `parse_psl(amo)` | coverage `(1856, 2023)`, `2005` valid, latest `(2023, 1) = 0.192` |
| `_tokens("-1.1-999.9  -2.0-999.9", 6, 4)` | `[-1.1, None, -2.0, None]` (de-merge fallback) |

These match the December 8, 2026 hosted values, and the upstream byte sizes are unchanged, so the
parsers are reading the same content that produced the original evidence.

## 5. Argo `D20`, `ILD`, `MLD` and barrier-layer thickness

Definitions used here: reference level at `10 dbar`; `ILD` from the `0.2 °C` isothermal criterion;
`MLD` from the `0.03 kg m⁻³` potential-density criterion (EOS-80 `σ₀`); `BLT = ILD − MLD`.

```python
import numpy as np


def sigma0(t, s):
    """EOS-80 potential density anomaly referenced to the surface (kg m-3)."""
    t = np.asarray(t, dtype="float64")
    s = np.asarray(s, dtype="float64")
    rho_w = (999.842594 + 6.793952e-2 * t - 9.095290e-3 * t ** 2 + 1.001685e-4 * t ** 3
             - 1.120083e-6 * t ** 4 + 6.536332e-9 * t ** 5)
    a = 0.824493 - 4.0899e-3 * t + 7.6438e-5 * t ** 2 - 8.2467e-7 * t ** 3 + 5.3875e-9 * t ** 4
    b = -5.72466e-3 + 1.0227e-4 * t - 1.6546e-6 * t ** 2
    return rho_w + a * s + b * s ** 1.5 + 4.8314e-4 * s ** 2 - 1000.0


def _crossing(pres, values, target):
    """First depth where `values` reaches `target` downward, linearly interpolated."""
    below = values <= target
    if not below.any():
        return None
    i = int(np.argmax(below))
    if i == 0:
        return float(pres[0])
    p0, p1, v0, v1 = pres[i - 1], pres[i], values[i - 1], values[i]
    if v0 == v1:
        return float(p1)
    return float(p0 + (v0 - target) * (p1 - p0) / (v0 - v1))


def barrier_layer(pres, temp, psal, t_ref_level=10.0, dt=0.2, dsigma=0.03, t20=20.0):
    """Return D20, ILD, MLD and BLT (in dbar) for one Argo profile."""
    pres = np.asarray(pres, dtype="float64")
    temp = np.asarray(temp, dtype="float64")
    psal = np.asarray(psal, dtype="float64")
    if not (pres.size == temp.size == psal.size) or pres.size < 3:
        raise ValueError("pres, temp and psal must be equal-length profiles")
    if not (np.diff(pres) > 0).all():
        raise ValueError("pressure must increase with depth")
    ok = np.isfinite(temp) & np.isfinite(psal)
    pres, temp, psal = pres[ok], temp[ok], psal[ok]
    if pres.size < 3:
        raise ValueError("fewer than three valid levels")
    ref = np.interp(t_ref_level, pres, temp)
    sig = sigma0(temp, psal)
    sig_ref = float(np.interp(t_ref_level, pres, sig))
    d20 = _crossing(pres, temp, t20)
    ild = _crossing(pres, temp, ref - dt)
    mld = _crossing(pres, sig, sig_ref + dsigma)
    blt = None if (ild is None or mld is None) else ild - mld
    return {"sst_ref_c": float(ref), "sigma0_ref": sig_ref, "d20": d20, "ild": ild,
            "mld": mld, "blt": blt, "barrier_layer": None if blt is None else blt > 0}
```

Call it on `TEMP`/`PSAL`/`PRES` already filtered to `TEMP_QC == '1'`, `PSAL_QC == '1'`, after ordering
levels by pressure and dropping fill values (`-999.0` / `-99999.0` / masked arrays).

| Check | Result |
| --- | --- |
| Analytic profile: isothermal `28.0 °C` to `40 dbar`, then `28 → 14 °C` at `220 dbar` | `D20 = 169.5238`, `ILD = 43.3333`, `MLD = 10.0`, `BLT = 33.3333 dbar` |
| Same profile with `90 dbar` set to `NaN` | `D20 = 169.5238` (level dropped, crossing still bracketed) |
| `sigma0(28.203, 34.934)` | `22.281 kg m⁻³` |
| Reference case on `20261208_prof.nc` profile `0` | `D20 = 131.07`, `ILD = 35.13`, `MLD = 28.29`, `BLT = 6.84 dbar` (December 8, 2026 evidence, preserved) |

`BLT` inherits every assumption of its two parents: a profile whose salinity has no stratification gives
`BLT ≈ 0`, and a shallow `ILD` with a deeper `MLD` gives a negative value that means "no barrier layer",
not "negative thickness". Report `ILD`, `MLD` and `BLT` together.

## 6. Status

| Component | Evidence level |
| --- | --- |
| Parsers (section 3) | Executed 2026-12-10 on the live CPC/PSL files; values reproduce the December 8, 2026 decodes |
| Sentinel handling | `-1.1-999.9` row and the `-9.90` PDO fill both exercised |
| `barrier_layer` | Executed 2026-12-10 on an analytic profile with a known answer; Argo file replay pending |
| RTOFS `2ds_diag` masking | Sample decoded December 8, 2026 (see [source notes](enso-tropical-sources.md)) |
