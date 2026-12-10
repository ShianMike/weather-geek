# IVT integration and CW3E AR scale

Standalone, dependency-light recipes for two things the main skill relies on: turning pressure-level
`q`, `u`, `v` into `IVT` in SI units, and turning a peak `IVT` plus a duration into a CW3E AR category.
The container format is fixed here so a reader can reproduce a number without re-deriving the sign.

## 1. Unit and sign contract

`IVT` is a vertical integral of horizontal water-vapour flux:

```text
IVT = |(ivt_u, ivt_v)| ,   (ivt_u, ivt_v) = (1/g0) * INT_{p_top}^{p_sfc} q * (u, v) dp
```

- `g0 = 9.80665 m s^-2`, `q` in `kg kg^-1`, `u`/`v` in `m s^-1`, `p` in **Pa**, result in `kg m^-1 s^-1`.
- Because `p_sfc > p_top`, the integral runs from the lowest to the highest pressure **if** the levels are
  sorted ascending; then every `dp` is positive. Written the other way, surface to top,
  `-(1/g0) * INT_{p_sfc}^{p_top}` — the minus sign cancels the negative `dp`. Both forms are the same
  number; a sign slip turns a `627 kg m^-1 s^-1` AR core into `-627`.
- `hPa -> Pa` is `x 100`. Integrating against `hPa` (or passing `Pa` arrays as if they were `hPa`)
  under-scales the result by exactly `100x`. The controlled column in section 4 reads
  `1142.0822` with the correct unit and `11.4208` with the `100x` error, so the mistake is visible in the
  first digit of any AR-threshold comparison.
- `np.abs(np.diff(p))` is the layer thickness. Summing `0.5 * (f[i] + f[i+1]) * |dp[i]|` over levels is
  the trapezoid rule with an orientation-free `dp`, so ascending and descending files give identical
  answers. `np.trapezoid` (NumPy >= 2.0) and the deprecated `np.trapz` alias give the same value once the
  levels are sorted ascending.

## 2. Standalone NumPy integrator

Works on any array with one pressure axis, keeps leading dimensions, and rejects duplicate levels.

```python
import numpy as np

G0 = 9.80665
PRESSURE_TO_PA = {"Pa": 1.0, "hPa": 100.0, "mb": 100.0, "kPa": 1000.0}
_trapz = getattr(np, "trapezoid", None) or np.trapz          # NumPy 2.0 renamed np.trapz


def ivt(q, u, v, pressure, pressure_units="hPa", axis=0, g0=G0, method="abs-dp"):
    """Return (ivt, ivt_u, ivt_v) in kg m-1 s-1 for (1/g0) * INT q*(u, v) dp."""
    p = np.asarray(pressure, dtype="float64") * PRESSURE_TO_PA[pressure_units]
    q, u, v = (np.asarray(x, dtype="float64") for x in (q, u, v))
    if not (q.shape == u.shape == v.shape):
        raise ValueError("q, u and v must share one shape")
    if q.ndim < 1 or p.shape != (q.shape[axis],):
        raise ValueError("pressure must match the level dimension")
    order = np.argsort(p, kind="stable")
    p = p[order]
    if p.size < 2 or not (np.diff(p) > 0).all():
        raise ValueError("need at least two distinct pressure levels")
    q, u, v = (np.moveaxis(np.take(x, order, axis=axis), axis, 0) for x in (q, u, v))
    fu, fv = q * u, q * v
    if method == "abs-dp":                                   # orientation-free layer sum
        dp = np.abs(np.diff(p)).reshape((-1,) + (1,) * (fu.ndim - 1))
        ivt_u = (0.5 * (fu[:-1] + fu[1:]) * dp).sum(axis=0) / g0
        ivt_v = (0.5 * (fv[:-1] + fv[1:]) * dp).sum(axis=0) / g0
    elif method == "trapz":                                  # same value, trapezoid call
        ivt_u = _trapz(fu, x=p, axis=0) / g0
        ivt_v = _trapz(fv, x=p, axis=0) / g0
    else:
        raise ValueError("method must be 'abs-dp' or 'trapz'")
    return np.hypot(ivt_u, ivt_v), ivt_u, ivt_v
```

NaN policy: one missing level makes its neighbouring `0.5 * (f[i] + f[i+1])` terms NaN and the column
NaN. That is deliberate — a silent `nansum` biases an AR core low. Mask or gap-fill the level before
integrating, then record what was filled.

## 3. xarray variant

`Dataset.integrate(coord)` uses the coordinate direction, so sort the level coordinate ascending first.
`squeeze` is not called: a single time or point keeps its dimensions.

```python
import numpy as np
import xarray as xr

G0 = 9.80665
PRESSURE_TO_PA = {"Pa": 1.0, "hPa": 100.0, "mb": 100.0}


def ivt_xarray(ds, q="q", u="u", v="v", level="level", pressure_units="hPa"):
    """Return (ivt, ivt_u, ivt_v) DataArrays in kg m-1 s-1 from a ds with q, u, v, level."""
    p_pa = (ds[level] * PRESSURE_TO_PA[pressure_units]).assign_attrs(units="Pa")
    ds = ds.assign_coords({level: p_pa}).sortby(level)        # ascending Pa: positive dp
    ivt_u = (ds[q] * ds[u]).integrate(level) / G0
    ivt_v = (ds[q] * ds[v]).integrate(level) / G0
    return np.hypot(ivt_u, ivt_v), ivt_u, ivt_v
```

`ds.integrate` needs a 1-D dimension coordinate, so build it from the pressure values rather than
reusing a 2-D auxiliary coordinate.

## 4. Controlled checks (executed 2026-12-10, Python 3.14.0, numpy 2.4.2, xarray 2026.2.0)

Uniform column: `q = 0.008 kg kg^-1`, `u = 20 m s^-1`, `v = 0`, eight levels `1000..300 hPa`.
The analytic value is `0.008 * 20 * 70000 / 9.80665 = 1142.0822`.

| Check | Result |
| --- | --- |
| `method="abs-dp"` | `1142.0822 kg m^-1 s^-1` (matches analytic to machine precision) |
| `method="trapz"` | identical array |
| levels reversed to descending order | identical array |
| same column passed in `Pa` and in `kPa` | identical array |
| column integrated with `hPa` numbers labelled `Pa` | `11.4208` — the `100x` error |
| `ivt_xarray` vs `ivt` | equal; also equal with `level` reversed and with input in `Pa` |
| graded column `q = 0.004..0.012` | `ivt = 1195.2502`, `ivt_u = 1159.5630` for `u = 20`, `v = 5` |

These checks pin the unit, the sign, the ordering and the xarray path. They do not replace the
December 8, 2026 GFS sample in [the source notes](ar-ivt-sources.md#verified-integration-december-8-2026),
which is the only end-to-end value backed by a real retrieval.

## 5. CW3E AR scale classifier

The scale has two axes. Peak `IVT` sets an intensity tier, and the contiguous hours spent at or above
`250 kg m^-1 s^-1` set a duration class. Ralph et al. (2019, *BAMS* **100**, 269–289,
doi:10.1175/BAMS-D-18-0023.1) combines the two into categories 1–5 (weak, moderate, strong, extreme,
exceptional); CW3E's public AR-scale page returned `404` on December 8, 2026 and blocked automated
retrieval on December 10, 2026, so the axis definitions are fixed here instead of scraped.

| Tier | Name | Peak `IVT` (`kg m^-1 s^-1`) |
| --- | --- | --- |
| `AR1` | Weak | `>= 250` and `< 500` |
| `AR2` | Moderate | `>= 500` and `< 750` |
| `AR3` | Strong | `>= 750` and `< 1000` |
| `AR4` | Extreme | `>= 1000` and `< 1250` |
| `AR5` | Exceptional | `>= 1250` |

| Duration class | Contiguous hours at `IVT >= 250` |
| --- | --- |
| `1` | `< 24 h` |
| `2` | `24–48 h` |
| `3` | `> 48 h` |

Reporting the two axes separately (rather than collapsing them into one number) is what keeps the
sub-24 h case visible: an `IVT = 900` excursion lasting 9 h is a duration-class 1 exceedance, not a
category label that can be compared with a 40 h event.

```python
IVT_THRESHOLDS = (250.0, 500.0, 750.0, 1000.0, 1250.0)
AR_NAMES = ("Weak", "Moderate", "Strong", "Extreme", "Exceptional")
DURATION_NAMES = {1: "<24h", 2: "24-48h", 3: ">48h"}


def duration_class(hours):
    return 1 if hours < 24.0 else (2 if hours <= 48.0 else 3)


def ar_scale(peak_ivt, contiguous_hours, threshold=IVT_THRESHOLDS[0]):
    """Return the intensity tier, the duration class and a combined label."""
    tier = sum(peak_ivt >= t for t in IVT_THRESHOLDS)
    dc = duration_class(contiguous_hours)
    if tier == 0:
        return {"ar_cat": None, "status": "not-an-ar", "peak_ivt": peak_ivt,
                "contiguous_hours": contiguous_hours, "duration_class": dc,
                "duration": DURATION_NAMES[dc], "label": "not-an-AR"}
    return {"ar_cat": "AR%d" % tier, "status": "ar" if dc >= 2 else "sub-24h-exceedance",
            "name": AR_NAMES[tier - 1], "peak_ivt": peak_ivt,
            "contiguous_hours": contiguous_hours, "duration_class": dc,
            "duration": DURATION_NAMES[dc],
            "label": "AR%d %s / %s" % (tier, AR_NAMES[tier - 1], DURATION_NAMES[dc])}


def longest_run(times_hours, ivt_series, threshold=IVT_THRESHOLDS[0]):
    """Longest contiguous run at or above `threshold`; `times_hours` must be uniformly spaced."""
    step = times_hours[1] - times_hours[0] if len(times_hours) > 1 else 0.0
    best = cur = 0.0
    for value in ivt_series:
        cur = cur + step if value >= threshold else 0.0
        best = max(best, cur)
    return best


def classify_series(times_hours, ivt_series, threshold=IVT_THRESHOLDS[0]):
    return ar_scale(max(ivt_series), longest_run(times_hours, ivt_series, threshold))
```

| Input | Result |
| --- | --- |
| `peak 627.3`, `30 h` | `AR2 Moderate / 24-48h`, status `ar` |
| `peak 627.3`, `12 h` | `AR2 Moderate / <24h`, status `sub-24h-exceedance` |
| `peak 1300`, `55 h` | `AR5 Exceptional / >48h`, status `ar` |
| `peak 240`, `60 h` | `not-an-AR` |
| 24-step series peaking at `900` with a `69 h` run `>= 250` | `AR3 Strong / >48h` |

`classify_series` assumes a uniform time step. For `3 h` GFS steps, `6 h` reanalysis steps, or mixed
cadences, resample to one interval first and record it — a step length that doubles without being
declared doubles the reported duration.

## 6. GFS replay (`s3://noaa-gfs-bdp-pds`)

The December 8, 2026 sample pulled `24` pressure-level messages plus `PWAT` by `.idx` byte range
(`19,316,393 B` + `1,184,371 B`). The packaged form of that route:

```python
import io
import tempfile

import requests
import xarray as xr

GFS = "https://noaa-gfs-bdp-pds.s3.amazonaws.com/gfs.20261208/00/atmos/gfs.t00z.pgrb2.0p25.f000"
LEVELS = (1000, 925, 850, 700, 600, 500, 400, 300)
WANTED = {f"{level} mb" for level in LEVELS}


def ranges(idx_text, variable):
    lines = idx_text.splitlines()
    hits = []
    for i, line in enumerate(lines):
        _, level, _, name, offset = line.split(":")[:5]
        if name != variable or level not in WANTED:
            continue
        end = int(lines[i + 1].split(":")[4]) - 1 if i + 1 < len(lines) else None
        hits.append((level, int(offset), end))
    return hits


def gridded_field(variable):
    idx = requests.get(GFS + ".idx", timeout=30)
    idx.raise_for_status()
    datasets = []
    for level, start, end in ranges(idx.text, variable):
        reply = requests.get(GFS, headers={"Range": f"bytes={start}-{end}"}, timeout=60)
        reply.raise_for_status()
        if reply.status_code != 206 or len(reply.content) != end - start + 1:
            raise ValueError(f"{variable} {level}: short or unexpected byte range")
        handle = tempfile.NamedTemporaryFile(suffix=".grib2", delete=False)
        handle.write(reply.content)
        handle.close()
        datasets.append(xr.open_dataset(handle.name, engine="cfgrib").load())
    return xr.concat(datasets, dim="level")


q = gridded_field("SPFH")["q"]
u = gridded_field("UGRD")["u"]
v = gridded_field("VGRD")["v"]
mag, ivt_u, ivt_v = ivt(q.values, u.values, v.values, q["level"].values, pressure_units="hPa")
```

`.idx` levels are published as `<NNN> mb`, so match on that string rather than on `hPa`. Read the
`level` coordinate from the decoded field (not from `LEVELS`) so a substituted message cannot silently
shift a level.

## 7. ERA5 replay (`CC-BY-4.0`)

ERA5 pressure levels arrive in **Pa**, not `hPa`. Re-using `pressure_units="hPa"` on an ERA5 array
multiplies every layer by `100` and invents an `IVT` of roughly `10^5 kg m^-1 s^-1`.

```python
import xarray as xr

G0 = 9.80665
STORE = "gs://gcp-public-data-arco-era5/ar/full_37-1h-0p25deg-chunk-1.zarr-v3"

ds = xr.open_zarr(STORE, chunks=None, storage_options={"token": "anon"})
column = ds[["q", "u", "v"]].sel(
    time="2026-12-08T00:00:00",
    level=[1000, 925, 850, 700, 600, 500, 400, 300],
    latitude=slice(45.0, 35.0),          # ERA5 latitudes descend
    longitude=slice(200.0, 225.0),
)
mag, ivt_u, ivt_v = ivt(column["q"], column["u"], column["v"],
                        column["level"], pressure_units="Pa")
```

`level` here is already `Pa` (`100000 .. 30000`), which is why `pressure_units="Pa"` is required. On the
NSF NCAR mirror (`s3://nsf-ncar-era5`, `e5.oper.an.pl/`) the same fields are `Q`, `U`, `V` with a `level`
coordinate in `hPa`; check `ds.level.attrs["units"]` before choosing the multiplier. For the mirror
plumbing, accumulation resets and `cos(lat)` weighting, see
[era5-reanalysis-data](../../era5-reanalysis-data/SKILL.md).

## 8. Provenance checklist for a reported IVT

- Pressure levels integrated, their units as read, and the sum of layer thicknesses (`hPa` of the
  column, e.g. `700 hPa` for `1000–300 hPa`).
- Model or reanalysis, cycle, valid time, lead, member, grid resolution, and the object or byte range
  read.
- Peak `IVT`, the direction `(ivt_u, ivt_v)`, and the co-located `PWAT`/`tcwv` in `mm`.
- Peak time and the length of the contiguous `IVT >= 250` run, with the sampling step.
- Any filled or masked level, and the flag that came with it.

## 9. Status

| Item | Evidence level |
| --- | --- |
| Integration and xarray functions (sections 2–3) | Executed 2026-12-10 on the controlled column; checked for sign, order, unit and array shape |
| AR-scale classifier and run counter | Executed 2026-12-10 on the fixed inputs in section 5 |
| GFS `.idx` route and the December 8, 2026 values | Sample checked and decoded (see [source notes](ar-ivt-sources.md)) |
| GFS and ERA5 replay snippets (sections 6–7) | Documented; replay pending |
| CW3E page text | `404` on December 8, 2026; automated retrieval blocked December 10, 2026 |
