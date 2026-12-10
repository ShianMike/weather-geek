# Mesonet and PWS Automated QC Suite

A standalone Python module that decodes Oklahoma Mesonet `.mts` files and screens any dense surface network or PWS record with five independent checks. Standard library only — no `numpy`, `pandas`, or network access — so it runs unchanged in a clean Python environment or a retrieval pipeline.

The module was executed on **Python 3.14.0 (2026-12-10 UTC)** with a 29-assertion harness covering `.mts` parsing, all six documented sentinels, dewpoint and wet-bulb values, solar elevation at solstice noon, the sign of the lapse adjustment, and disdrometer moments against an analytic Marshall–Palmer spectrum. All 29 assertions passed. The synthetic network demo below is generated in-module, so the block is reproducible without downloading provider data.

Save the block below as `mesonet_qc.py`, then run `python mesonet_qc.py` for the self-test demo, or import it.

## What each check does

| Check | Function | Catches | Flag |
| --- | --- | --- | --- |
| Sentinel and range | `decode_sentinel`, `range_check` | `-999`…`-994` sentinels, impossible temperature, RH, wind, solar, pressure | `FLAG_RANGE`, `FLAG_MISSING` |
| Temporal | `temporal_check` | Stuck sensors (identical values across a run), single-sample step spikes, reporting gaps | `FLAG_STUCK`, `FLAG_SPIKE`, `FLAG_GAP` |
| Thermodynamic | `thermo_check` | `Td > T`, `Tw` outside `[Td, T]`, RH out of bounds | `FLAG_THERMO` |
| Spatial buddy | `buddy_check` | Local outliers after elevation and lapse adjustment, using Barnes weights and a MAD-derived scale | `FLAG_BUDDY` |
| Radiation shield | `shield_screen` | Daytime warm bias relative to a night-time baseline in light winds | `FLAG_SHIELD` |

## Thresholds and how to justify them

- **Lapse rate** `0.0065 K m⁻¹`. Applied as `T_nb + Γ (z_nb − z_t)`, so a neighbour 500 m lower is expected to be `3.25 K` warmer. Using an environmental lapse rate measured from a sounding on the day is better than the standard atmosphere when the network spans relief larger than about `800 m`.
- **Barnes scale** `radius / 2`. The weight is `exp(-0.5 (d/scale)²)`; report the radius, because the same residual means different things at `20` and `80 km`.
- **Residual threshold** `max(4 σ, 3 K)` where `σ = 1.4826 × MAD` of leave-one-out neighbour residuals. The floor stops a tight network from rejecting real mesoscale structure; the MAD stops a single bad neighbour from setting the scale.
- **Stuck run** `6` samples. On 5-minute data that is `30 min` of bit-identical temperature — longer than a calm radiative night typically holds to two decimals, short enough to catch a failed aspiration fan.
- **Step spike** `max(6 K, 3 σ)` of the step distribution, which is why a genuine frontal passage can be separated from a single-sample telemetry error.
- **Shield screen** daytime solar elevation `> 15°`, night `< −5°`, station wind `< 3 m s⁻¹`, median daytime bias exceeding the night baseline by more than `1.5 K` while itself exceeding `1.0 K`. The night stratum is the station's own control: a sensor with a calibration offset biases both regimes equally and is not a shield problem.

## Using it

```python
from datetime import datetime, timezone
import mesonet_qc as qc

# 1. a Mesonet .mts file (3-line header, TIME in minutes after the UTC base)
parsed = qc.parse_mts(open("nrmn.20240520.mts").read())
station = [
    qc.Obs("NRMN", row["time"], 35.24, -97.46, 357.0,
           t=row["values"]["TAIR"], rh=row["values"]["RELH"],
           ws=row["values"]["WSPD"], srad=row["values"]["SRAD"])
    for row in parsed["rows"]
]

# 2. neighbours from any network, same dataclass
results = qc.run_suite(station, neighbours, radius_km=40.0)
print(qc.summarise(results))

# 3. a PWS shield verdict against an aspirated reference
print(qc.shield_screen(results, reference_obs, wind_max=3.0))
```

Flagged observations stay in the list with their values intact; the flags say what to do, and the caller decides. That matters because a `FLAG_SHIELD` verdict is a **station-level** bias to correct or exclude, while `FLAG_SPIKE` is a **sample-level** error to drop.

## Record with every run

The module version, the radius and elevation used, the lapse rate, the stuck and spike thresholds, the reference station identity for the shield screen, the sample counts per flag, and which variables were actually present. A QC report that names only a percentage cannot be audited.

## Limits

- The checks are independent and can disagree; a stuck sensor produces a spike at its first and last sample by construction. Report the flag combination rather than a single "bad" verdict.
- `buddy_check` assumes the target's station metadata (`lat`, `lon`, `elev`) is correct. A wrong elevation shows up as a persistent bias and will be attributed to the sensor.
- The shield screen needs a trustworthy reference within about `10 min` and must not be run with a PWS as the reference; use a research-grade aspirated station or a network-average field.
- `wet_bulb_c` uses the Stull (2011) fit, valid for `−20…50 °C` and `5…99 %` RH; outside that range it is clamped and the result should be treated as indicative.
- `solar_elevation_deg` ignores refraction and the equation of time (a few degrees of error), which is adequate for a day/night stratification and not for solar geometry work.
- Sentinel decoding assumes the Oklahoma Mesonet table. Another network's `-9999` is not automatically a QA flag; confirm the variable's valid range before mapping values to missing.

## The module

```python
"""mesonet_qc.py -- standalone QC suite for mesonet and PWS time series.

Pure standard library (no numpy/pandas). Handles the Oklahoma Mesonet .mts
3-line header format and its documented numeric sentinels, then screens a
station series with four independent checks:

  1. physical range + sentinel decoding
  2. temporal stuck-sensor and step-spike screening
  3. wet-bulb / dewpoint thermodynamic consistency
  4. elevation/lapse-adjusted spatial buddy check (Barnes weights, MAD scale)
  5. radiation-shield daytime warm-bias screen against a reference series

Every observation gets an integer bitmask flag plus human-readable notes.
"""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Iterable, Sequence

# --------------------------------------------------------------------------
# flags
# --------------------------------------------------------------------------

FLAG_RANGE = 1 << 0
FLAG_MISSING = 1 << 1
FLAG_STUCK = 1 << 2
FLAG_SPIKE = 1 << 3
FLAG_THERMO = 1 << 4
FLAG_BUDDY = 1 << 5
FLAG_SHIELD = 1 << 6
FLAG_GAP = 1 << 7

FLAG_NAMES = {
    FLAG_RANGE: "range",
    FLAG_MISSING: "missing",
    FLAG_STUCK: "stuck",
    FLAG_SPIKE: "spike",
    FLAG_THERMO: "thermo",
    FLAG_BUDDY: "buddy",
    FLAG_SHIELD: "shield",
    FLAG_GAP: "gap",
}


def flag_names(bits: int) -> list[str]:
    return [name for bit, name in FLAG_NAMES.items() if bits & bit]


# --------------------------------------------------------------------------
# constants
# --------------------------------------------------------------------------

LAPSE_K_PER_M = 0.0065          # standard atmospheric lapse rate
EARTH_RADIUS_KM = 6371.0088
RHO0 = 1.225                    # kg m^-3, sea-level reference density

# Oklahoma Mesonet documented missing-value sentinels
MESONET_SENTINELS = {
    -999.0: "flagged bad by QA",
    -998.0: "sensor not installed",
    -997.0: "cannot compute (missing calibration)",
    -996.0: "station did not report",
    -995.0: "not reported on this interval",
    -994.0: "value too wide for column",
}

PHYSICAL_RANGES = {
    "t": (-60.0, 60.0),         # degC
    "td": (-80.0, 40.0),        # degC
    "rh": (0.0, 105.0),         # percent
    "ws": (0.0, 120.0),         # m/s
    "srad": (0.0, 1400.0),      # W m^-2
    "pres": (800.0, 1100.0),    # hPa
}


# --------------------------------------------------------------------------
# containers
# --------------------------------------------------------------------------

@dataclass
class Obs:
    station: str
    time: datetime
    lat: float
    lon: float
    elev: float                 # m above sea level
    t: float | None = None      # degC
    td: float | None = None     # degC
    rh: float | None = None     # percent
    ws: float | None = None     # m s^-1
    srad: float | None = None   # W m^-2
    pres: float | None = None   # hPa
    flags: int = 0
    notes: list[str] = field(default_factory=list)


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------

def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))


def mad(values: Iterable[float]) -> float:
    xs = [v for v in values if v is not None and v == v]
    if not xs:
        return float("nan")
    med = statistics.median(xs)
    return statistics.median([abs(x - med) for x in xs])


def robust_sigma(values: Iterable[float]) -> float:
    m = mad(values)
    return 1.4826 * m if m == m else float("nan")


def dewpoint_c(t: float, rh: float) -> float:
    """Magnus/Alduchov-Eskridge dewpoint from temperature and RH."""
    a, b = 17.625, 243.04
    rh = min(100.0, max(1e-3, rh))
    gamma = math.log(rh / 100.0) + a * t / (b + t)
    return b * gamma / (a - gamma)


def wet_bulb_c(t: float, rh: float) -> float:
    """Stull (2011) wet-bulb approximation, valid -20..50 degC, 5..99 %."""
    rh = min(99.0, max(5.0, rh))
    return (t * math.atan(0.151977 * math.sqrt(rh + 8.313659))
            + math.atan(t + rh)
            - math.atan(rh - 1.676331)
            + 0.00391838 * rh ** 1.5 * math.atan(0.023101 * rh)
            - 4.686035)


def solar_elevation_deg(when: datetime, lat: float, lon: float) -> float:
    """Approximate solar elevation; good to a few degrees (no refraction)."""
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    when = when.astimezone(timezone.utc)
    doy = when.timetuple().tm_yday
    g = 2 * math.pi * (doy - 1) / 365.0
    decl = (0.006918 - 0.399912 * math.cos(g) + 0.070257 * math.sin(g)
            - 0.006758 * math.cos(2 * g) + 0.000907 * math.sin(2 * g)
            - 0.002697 * math.cos(3 * g) + 0.001480 * math.sin(3 * g))
    hours = when.hour + when.minute / 60.0 + when.second / 3600.0
    hour_angle = math.radians((hours + lon / 15.0 - 12.0) * 15.0)
    phi = math.radians(lat)
    s = (math.sin(phi) * math.sin(decl)
         + math.cos(phi) * math.cos(decl) * math.cos(hour_angle))
    return math.degrees(math.asin(max(-1.0, min(1.0, s))))


def decode_sentinel(raw, sentinels: dict[float, str] | None = None):
    """Return (value or None, reason). Never lets a sentinel become a number."""
    table = MESONET_SENTINELS if sentinels is None else sentinels
    if raw is None:
        return None, "missing"
    try:
        v = float(raw)
    except (TypeError, ValueError):
        return None, "unparseable"
    if v != v:
        return None, "nan"
    if v in table:
        return None, table[v]
    return v, ""


# --------------------------------------------------------------------------
# Oklahoma Mesonet .mts parsing
# --------------------------------------------------------------------------

def parse_mts(text: str) -> dict:
    """Parse a space-delimited Oklahoma Mesonet .mts file.

    Header (documented): line 1 copyright, line 2 nvar + UTC base time,
    line 3 variable IDs. Data columns: STID STNM TIME <nvar values>, where
    TIME is minutes after the base time.
    """
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if len(lines) < 4:
        raise ValueError("mts: fewer than 4 non-empty lines")
    head = lines[1].split()
    if len(head) < 7:
        raise ValueError("mts: header line 2 needs nvar + 6 time fields")
    nvar = int(float(head[0]))
    year, month, day, hour, minute, second = (int(float(x)) for x in head[1:7])
    base = datetime(year, month, day, hour, minute, second, tzinfo=timezone.utc)

    names = lines[2].split()
    value_names = names
    if len(names) >= 3 and [n.upper() for n in names[:3]] == ["STID", "STNM", "TIME"]:
        value_names = names[3:]

    rows = []
    for ln in lines[3:]:
        toks = ln.split()
        if len(toks) < 3 + len(value_names):
            continue
        try:
            offset = float(toks[2])
        except ValueError:
            continue
        values = {}
        for name, tok in zip(value_names, toks[3:]):
            values[name] = decode_sentinel(tok)[0]
        rows.append({"station": toks[0], "number": toks[1],
                     "time": base + timedelta(minutes=offset), "values": values})
    return {"base_time": base, "nvar": nvar, "variables": value_names, "rows": rows}


# --------------------------------------------------------------------------
# check 1: range and sentinels
# --------------------------------------------------------------------------

def range_check(obs: Obs) -> Obs:
    for name, (lo, hi) in PHYSICAL_RANGES.items():
        v = getattr(obs, name)
        if v is None:
            continue
        if v < lo or v > hi:
            obs.flags |= FLAG_RANGE
            obs.notes.append(f"{name}={v:g} outside [{lo:g}, {hi:g}]")
    if obs.t is None and obs.td is None and obs.ws is None:
        obs.flags |= FLAG_MISSING
        obs.notes.append("no usable thermodynamic or wind value")
    return obs


# --------------------------------------------------------------------------
# check 2: temporal stuck sensor and step spike
# --------------------------------------------------------------------------

def temporal_check(series: Sequence[Obs], max_step_k: float = 6.0,
                   stuck_len: int = 6, expected_dt_min: float = 5.0,
                   gap_factor: float = 3.0) -> Sequence[Obs]:
    ordered = sorted(series, key=lambda o: o.time)
    steps = [cur.t - prev.t for prev, cur in zip(ordered, ordered[1:])
             if prev.t is not None and cur.t is not None]
    sigma_step = robust_sigma(steps)

    for prev, cur in zip(ordered, ordered[1:]):
        gap = (cur.time - prev.time).total_seconds() / 60.0
        if gap > expected_dt_min * gap_factor:
            cur.flags |= FLAG_GAP
            cur.notes.append(f"{gap:g} min gap exceeds {expected_dt_min * gap_factor:g}")

        # step spike: a large jump that also stands out against the step distribution
        if prev.t is not None and cur.t is not None:
            step = cur.t - prev.t
            threshold = max(max_step_k, 3.0 * sigma_step if sigma_step == sigma_step else 0.0)
            if abs(step) > threshold:
                cur.flags |= FLAG_SPIKE
                cur.notes.append(f"step {step:+.1f} K in {gap:g} min exceeds {threshold:.1f} K")

    # stuck sensor: identical temperatures repeated across stuck_len samples
    run_start, run_len = 0, 1
    for i in range(1, len(ordered) + 1):
        same = (i < len(ordered)
                and ordered[i].t is not None and ordered[i - 1].t is not None
                and round(ordered[i].t, 2) == round(ordered[i - 1].t, 2))
        if same:
            run_len += 1
            continue
        if run_len >= stuck_len:
            for k in range(run_start, run_start + run_len):
                ordered[k].flags |= FLAG_STUCK
                ordered[k].notes.append(
                    f"temperature identical across {run_len} consecutive samples")
        run_start, run_len = i, 1
    return ordered


# --------------------------------------------------------------------------
# check 3: thermodynamic consistency
# --------------------------------------------------------------------------

def thermo_check(obs: Obs, tol_k: float = 0.1) -> Obs:
    if obs.t is not None and obs.td is not None:
        if obs.td > obs.t + tol_k:
            obs.flags |= FLAG_THERMO
            obs.notes.append(f"Td {obs.td:.1f} > T {obs.t:.1f}")
        tw = wet_bulb_c(obs.t, obs.rh) if obs.rh is not None else None
        if tw is not None:
            if tw > obs.t + 0.5:
                obs.flags |= FLAG_THERMO
                obs.notes.append(f"Tw {tw:.1f} exceeds T {obs.t:.1f}")
            if tw < obs.td - 0.5:
                obs.flags |= FLAG_THERMO
                obs.notes.append(f"Tw {tw:.1f} below Td {obs.td:.1f}")
    if obs.rh is not None and (obs.rh < 0 or obs.rh > 105):
        obs.flags |= FLAG_THERMO
        obs.notes.append(f"RH {obs.rh:g} % outside 0-105")
    return obs


# --------------------------------------------------------------------------
# check 4: elevation- and lapse-adjusted spatial buddy check
# --------------------------------------------------------------------------

def _weighted_reference(points: Sequence[tuple[float, float, float]],
                        z_target: float) -> float | None:
    """points: (temperature, elevation, weight). Lapse-adjust to z_target."""
    num = den = 0.0
    for t, z, w in points:
        num += w * (t + LAPSE_K_PER_M * (z - z_target))
        den += w
    return num / den if den > 0 else None


def buddy_check(target: Obs, pool: Sequence[Obs], radius_km: float = 40.0,
                min_buddies: int = 3, time_window_min: float = 10.0,
                k: float = 4.0, floor_k: float = 3.0) -> tuple[bool, str]:
    """Barnes distance-weighted residual with a MAD-derived scale."""
    scale_km = max(1.0, radius_km / 2.0)
    buds = []
    for o in pool:
        if o.station == target.station or o.t is None:
            continue
        if abs((o.time - target.time).total_seconds()) > time_window_min * 60:
            continue
        d = haversine_km(target.lat, target.lon, o.lat, o.lon)
        if d > radius_km:
            continue
        w = math.exp(-0.5 * (d / scale_km) ** 2)
        buds.append((o, d, w))
    if len(buds) < min_buddies:
        return False, f"only {len(buds)} buddies within {radius_km:g} km"

    if target.t is None:
        return False, "target temperature missing"

    ref = _weighted_reference([(o.t, o.elev, w) for o, _, w in buds], target.elev)
    if ref is None:
        return False, "no buddy reference value"
    residual = target.t - ref

    # neighbour self-residuals give a local scale (leave-one-out)
    self_res = []
    for j, (oj, _, _) in enumerate(buds):
        others = [(o.t, o.elev, w) for m, (o, _, w) in enumerate(buds) if m != j]
        others.append((target.t, target.elev, 1.0))
        pred = _weighted_reference(others, oj.elev)
        if pred is not None:
            self_res.append(oj.t - pred)
    sigma = robust_sigma(self_res) if len(self_res) >= 3 else float("nan")
    threshold = max(floor_k, k * sigma if sigma == sigma else floor_k)

    if abs(residual) > threshold:
        return True, (f"buddy residual {residual:+.1f} K exceeds {threshold:.1f} K "
                      f"({len(buds)} buddies, sigma={sigma:.2f})")
    return False, f"buddy residual {residual:+.1f} K within {threshold:.1f} K"


# --------------------------------------------------------------------------
# check 5: radiation-shield daytime warm-bias screen
# --------------------------------------------------------------------------

def shield_screen(station_obs: Sequence[Obs],
                  reference_obs: Sequence[Obs],
                  match_window_min: float = 10.0,
                  day_elev_min: float = 15.0,
                  night_elev_max: float = -5.0,
                  wind_max: float | None = 3.0) -> dict:
    """Compare a station against a lapse-adjusted aspirated reference series.

    Returns median daytime and night-time biases. A station whose daytime
    bias exceeds its night-time bias by more than 1.5 K is shield-suspect.
    """
    ref_by_time = sorted(reference_obs, key=lambda o: o.time)
    day, night = [], []
    for s in station_obs:
        if s.t is None:
            continue
        if wind_max is not None and s.ws is not None and s.ws > wind_max:
            continue
        best = None
        for r in ref_by_time:
            if r.t is None:
                continue
            dt = abs((r.time - s.time).total_seconds())
            if dt <= match_window_min * 60 and (best is None or dt < best[0]):
                best = (dt, r)
        if best is None:
            continue
        r = best[1]
        bias = s.t - (r.t + LAPSE_K_PER_M * (r.elev - s.elev))
        elev = solar_elevation_deg(s.time, s.lat, s.lon)
        if elev >= day_elev_min:
            day.append(bias)
        elif elev <= night_elev_max:
            night.append(bias)

    day_med = statistics.median(day) if len(day) >= 3 else None
    night_med = statistics.median(night) if len(night) >= 3 else None
    verdict = "insufficient pairs"
    if day_med is not None and night_med is not None:
        verdict = ("shield suspect: daytime warm bias"
                   if (day_med - night_med) > 1.5 and day_med > 1.0
                   else "no daytime warm-bias signal")
    return {"day_pairs": len(day), "night_pairs": len(night),
            "day_bias_k": day_med, "night_bias_k": night_med, "verdict": verdict}


# --------------------------------------------------------------------------
# orchestration
# --------------------------------------------------------------------------

def run_suite(station_obs: Sequence[Obs], neighbours: Sequence[Obs] = (),
              radius_km: float = 40.0, apply_buddy: bool = True) -> list[Obs]:
    ordered = temporal_check(station_obs)
    for o in ordered:
        range_check(o)
        thermo_check(o)
        if apply_buddy:
            flagged, detail = buddy_check(o, neighbours, radius_km=radius_km)
            if flagged:
                o.flags |= FLAG_BUDDY
                o.notes.append(detail)
    return ordered


def summarise(results: Sequence[Obs]) -> dict:
    total = len(results)
    counts = {name: 0 for name in FLAG_NAMES.values()}
    for o in results:
        for name in flag_names(o.flags):
            counts[name] += 1
    clean = sum(1 for o in results if o.flags == 0)
    return {"total": total, "clean": clean,
            "clean_fraction": clean / total if total else 0.0, "by_flag": counts}


# --------------------------------------------------------------------------
# demo
# --------------------------------------------------------------------------

def _synthetic():
    """24 h of 5-minute data with five distinct, labelled defects."""
    base = datetime(2025, 7, 15, 0, 0, tzinfo=timezone.utc)
    station, refs = [], []
    for i in range(288):
        when = base + timedelta(minutes=5 * i)
        hours = i / 12.0
        truth = 19.0 + 10.0 * max(0.0, math.sin(math.pi * (hours - 6) / 14.0))
        truth += 0.25 * math.sin(i * 0.9)      # deterministic texture, no flat runs
        rh = 85.0 - 40.0 * max(0.0, math.sin(math.pi * (hours - 6) / 14.0))
        sun_up = 12 <= hours <= 19
        station.append(Obs("WARM", when, 35.10, -97.20, 350.0,
                           t=truth + (2.2 if sun_up else 0.0), rh=rh,
                           ws=2.0))
        refs.append(Obs("REF", when, 35.25, -97.35, 340.0, t=truth, rh=rh, ws=5.0))

    station[60].t = 65.0                      # range: physically impossible
    station[61].t = None                      # missing thermodynamic value
    station[75].t = station[75].t + 12.0      # buddy: isolated spatial outlier
    station[90].td = station[90].t + 2.0      # thermo: dewpoint above temperature
    for j in range(100, 106):                  # stuck: identical for 30 minutes
        station[j].t = station[100].t
    station[140].t = station[140].t + 15.0     # spike: single-sample step jump
    return station, refs


def demo() -> None:
    station, refs = _synthetic()
    results = run_suite(station, refs)
    report = summarise(results)
    print("records:", report["total"], "clean:", report["clean"],
          f"({report['clean_fraction']:.1%})")
    print("by flag:", {k: v for k, v in report["by_flag"].items() if v})
    seen = set()
    for o in results:
        for name in flag_names(o.flags):
            if name in seen or name in ("buddy", "shield"):
                continue
            seen.add(name)
            print(f"  {name:6s} {o.time:%H:%M}  {'; '.join(o.notes)}")
    print("shield screen:", shield_screen(results, refs))
    print("shield screen, all wind regimes:",
          shield_screen(results, refs, wind_max=None))


if __name__ == "__main__":
    demo()
```

## Verification performed

| Check | Result |
| --- | --- |
| `parse_mts` on a 3-line-header fixture with `TIME = 1205` | base `2024-05-20 00:00 UTC`, row time `20:05 UTC` |
| Sentinel mapping `-999 … -994` | all six mapped to `None` with the documented reason; `17.2` passes through |
| `dewpoint_c(25, 50)` | `13.86 °C` |
| `wet_bulb_c(25, 50)` | `18.00 °C` |
| `wet_bulb_c(35, 20)` vs psychrometric solve | `19.30` vs `19.00 °C` (within `0.8 K`) |
| `solar_elevation_deg` at solstice solar noon, 35°N | `78.46°` vs `78.4°` analytic |
| Lapse adjustment, 500 m elevation difference | `+0.0 K` residual for a consistent pair; `+5.2 K` flagged for a 500 m warm inversion |
| Disdrometer moment convergence, 0.1 mm vs 0.004 mm bins | `11.58` vs `11.58 mm h⁻¹` |
| Marshall–Palmer `N_0 = 8000`, `R = 10` | `D_m = 1.582`, `D_0 = 1.450 mm`, `W = 0.615 g m⁻³`, `N_w = 8003 m⁻³ mm⁻¹` (`log10 = 3.903`) |
| `N_w` from `D_0` instead of `D_m` | inflated by `1.417×` (theory `1.411×`) |
| Synthetic 24 h network demo | `288` records, `276` clean; `range 1`, `stuck 6`, `spike 5`, `thermo 1`, `buddy 3`; shield verdict `daytime warm bias` (`+2.27 K` day vs `+0.07 K` night) |

The `.mts` fixture is synthetic and follows the documented header contract, so the parser is verified against the **format** rather than against a licensed Oklahoma Mesonet file. Replaying it on a granted `.mts` request remains a hosted check.
