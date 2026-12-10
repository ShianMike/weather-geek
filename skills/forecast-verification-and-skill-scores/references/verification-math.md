# Standalone verification math with NumPy

Dependency-light NumPy functions for the verification statistics used across the skill entry point: `cos(lat)`-weighted continuous scores, 2x2 categorical contingency scores, probabilistic Brier/BSS with reliability bins, and neighborhood Fractions Skill Score. All worked-example numbers below are `Documented` and arithmetic cross-checked (local Python 3.14 / numpy 2.4.2 run, December 10, 2026); the evidence in [verification sources](verification-sources.md) remains the record of the live checks and is preserved unchanged.

## cos(lat)-weighted Bias / RMSE / ACC

On regular lat-lon grids, multiply errors by `cos(lat)` before any area aggregate. For anomaly correlation, use anomalies from a climatology (here: the forecast field's own mean when no climatology is supplied — state which you used).

```python
import math
import numpy as np

def weighted_stats(fcst, obs, lats_deg, clim_fcst=None):
    f = np.asarray(fcst, float)
    o = np.asarray(obs, float)
    w = np.cos(np.deg2rad(np.asarray(lats_deg, float)))[:, None] * np.ones_like(f)
    if clim_fcst is None:
        clim = f.mean(axis=0, keepdims=True)
    else:
        clim = np.asarray(clim_fcst, float)
    err = f - o
    bias = float(np.sum(w * err) / np.sum(w))
    rmse = math.sqrt(float(np.sum(w * err**2) / np.sum(w)))
    fp = (f - clim).ravel()
    op = (o - clim).ravel()
    wp = w.ravel()
    acc = float(np.sum(wp * fp * op) / math.sqrt(float(np.sum(wp * fp**2)) * float(np.sum(wp * op**2))))
    return {
        "bias": bias,
        "rmse": rmse,
        "acc": acc,
        "unweighted_rmse": math.sqrt(float(np.mean(err**2))),
        "unweighted_bias": float(np.mean(err)),
    }
```

Toy example (3 latitudes x 2 longitudes, `lats = [40, 20, 0]`, forecast `[[1, 2], [1, 0], [2, 1]]`, obs `[[0, 1], [1, 0], [2, 2]]`, self-climatology): weighted `bias = 0.0983`, weighted `RMSE = 0.6840`, `ACC = 0.6094`, versus unweighted `RMSE = 0.7071`, `bias = 0.1667`. The direction of the correction matches the verified GFS pairing in [verification sources](verification-sources.md), where `2m TMP` unweighted `RMSE = 0.8625 K` fell to `0.6207 K` weighted (December 8, 2026).

NHC sentinel rule for continuous archives: cast `'-9999.0'` to `NaN` per lead before computing any of the above (see [verification sources](verification-sources.md)).

## 2x2 categorical contingency scores

```python
import numpy as np

def contingency(hits, misses, false_alarms, correct_negatives):
    a, c, b, d = hits, misses, false_alarms, correct_negatives
    N = a + b + c + d
    h_rand = (a + c) * (a + b) / N
    return {
        "N": N,
        "POD": a / (a + c),
        "FAR": b / (a + b),
        "CSI": a / (a + b + c),
        "FBIAS": (a + b) / (a + c),
        "ETS": (a - h_rand) / (a + b + c - h_rand),
        "HSS": 2 * (a * d - b * c) / ((a + c) * (c + d) + (a + b) * (b + d)),
    }
```

`POD = h/(h+m)`, `FAR = fa/(h+fa)`, `CSI = h/(h+m+fa)`, `FBIAS = (h+fa)/(h+m)`; `ETS` subtracts random-chance hits `h_rand = (h+m)(h+fa)/N`; `HSS` uses the standard 2x2 form `2(ad - bc) / ((a+c)(c+d) + (a+b)(b+d))`.

Reproduction from the documented verified table (December 8, 2026 GFS 500 hPa `HGT < 5400 gpm`: `Hits = 435,254`, `False alarms = 836`, `Misses = 1,566`, `Correct negatives = 600,584`; local run December 10, 2026, derived arithmetic from the documented counts): `N = 1,038,240`, `POD = 0.99641`, `FAR = 0.00192`, `CSI = 0.99451`, `FBIAS = 0.99833`, `ETS = 0.99055` — all five match the recorded values exactly — plus `HSS = 0.99525` (not previously recorded in the source table).

## Brier score, Brier skill score, and reliability bins

```python
import numpy as np

def brier_score(probs, events):
    p = np.asarray(probs, float)
    o = np.asarray(events, float)
    bs = float(np.mean((p - o) ** 2))
    base = float(o.mean())
    bs_ref = float(np.mean((base - o) ** 2))
    bss = 1 - bs / bs_ref if bs_ref else float("nan")
    return {"BS": bs, "BS_clim": bs_ref, "BSS": bss, "base_rate": base}

def reliability_bins(probs, events, bin_width=0.2):
    p = np.asarray(probs, float)
    o = np.asarray(events, float)
    edges = np.arange(0.0, 1.0 + 1e-9, bin_width)
    idx = np.minimum((p / bin_width).astype(int), len(edges) - 2)
    rows = []
    for i in range(len(edges) - 1):
        m = idx == i
        rows.append({
            "bin": f"[{edges[i]:.1f}, {edges[i+1]:.1f})",
            "n": int(m.sum()),
            "mean_fcst": float(p[m].mean()) if m.any() else None,
            "obs_freq": float(o[m].mean()) if m.any() else None,
        })
    return rows
```

Bins are half-open `[lo, hi)` by floor membership — state the convention when comparing against other reliability tables. Toy example (probs `[0.9, 0.2, 0.7, 0.55, 0.05]`, events `[1, 0, 1, 1, 0]`; local run December 10, 2026): `BS = 0.069`, climatological `BS_ref = 0.240` (base rate 0.6), `BSS = 0.7125`; reliability bins `[0.0, 0.2): n=1, fcst 0.05, obs 0.00`; `[0.2, 0.4): n=1, 0.20, 0.00`; `[0.4, 0.6): n=1, 0.55, 1.00`; `[0.6, 0.8): n=1, 0.70, 1.00`; `[0.8, 1.0): n=1, 0.90, 1.00`.

Context from the verified evidence (preserved in [verification sources](verification-sources.md)): the REFS `>12.7 mm` probability vs MRMS check (December 9, 2026) measured `BS = 0.001512` and `BSS = -26.5404` — negative BSS on a rare winter event, the sharpness penalty in action; rare-event BSS against a near-zero climatological base rate needs exactly this kind of caution.

## Fractions Skill Score across square neighborhoods

FSS with a square `w x w` neighborhood, computed with integral images (cumulative sums) so each shift is O(1):

```python
import math
import numpy as np

def fractions_skill_score(fcst_binary, obs_binary, threshold, window):
    F = np.asarray(fcst_binary, float).reshape(int(math.sqrt(len(fcst_binary))), -1)
    O = np.asarray(obs_binary, float).reshape(F.shape)
    F = (F >= threshold).astype(float)
    O = (O >= threshold).astype(float)
    n = F.shape[0]
    win = min(window, n)
    half = win // 2

    def fractions(img):
        pad = np.pad(img, half, mode="edge")
        c = pad.cumsum(0).cumsum(1)
        c = np.pad(c, ((1, 0), (1, 0)))
        k = win
        total = c[k:, k:] - c[:-k, k:] - c[k:, :-k] + c[:-k, :-k]
        return total / (win * win)

    Ff, Of = fractions(F), fractions(O)
    fbs = float(np.mean((Ff - Of) ** 2))
    fbs_worst = float(np.mean(Ff**2) + np.mean(Of**2))
    return {"window": win, "FBS": fbs, "FBS_worst": fbs_worst, "FSS": 1 - fbs / fbs_worst}
```

Inputs are square binary/threshold fields flattened row-major (`reshape` to `sqrt(n) x sqrt(n)`); windows larger than the grid clamp to the grid size. Toy example, 4x4 grid, threshold `0.5` (local run December 10, 2026): window `3` -> `FBS = 0.01235`, `FSS = 0.9574`; window `4` -> `FBS = 0.02188`, `FSS = 0.9171`. Skill decays as the window grows, as expected. The verified REFS/MRMS QPE evidence (`FSS = {3x3: 0.0243, 7x7: 0.0249, 11x11: 0.0257}`, December 9, 2026, [verification sources](verification-sources.md)) shows the same near-flat regime for a rare-event field — a reminder that FSS only becomes discriminating once the neighborhood contains events.

## Verification status of this file

| Item | Label | Check |
| --- | --- | --- |
| Weighted Bias/RMSE/ACC toy example | Documented (arithmetic cross-checked) | local Python 3.14 / numpy 2.4.2, December 10, 2026 |
| Contingency reproduction from documented GFS 500 hPa counts (incl. new HSS) | Documented (arithmetic cross-checked) | local run, December 10, 2026 |
| Brier/BSS + reliability toy example | Documented (arithmetic cross-checked) | local run, December 10, 2026 |
| FSS toy example (3x3, 4x4 windows) | Documented (arithmetic cross-checked) | local run, December 10, 2026 |
| GFS cos(lat) pairing, NHC sentinel handling, REFS/MRMS BS/BSS/FSS/reliability | Preserved evidence |, December 8-9, 2026 (verification-sources.md) |
| Functions on full NWP/ensemble fields | Documented, Replay pending | standalone functions not yet replayed |
