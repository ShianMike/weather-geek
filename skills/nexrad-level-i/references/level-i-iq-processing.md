# Level I I/Q signal processing and the NCEI C01597 workflow

This reference covers requesting archived WSR-88D Level I receiver time series from NOAA NCEI (`C01597`, `DSI-6501`) and reconstructing radar moments from raw I/Q samples. It extends the [Archive I access notes](archive-i.md), which records the checked NCEI catalog route and the receiver-field verification plan.

## Requesting Level I from NCEI (C01597)

- The NCEI collection (`gov.noaa.ncdc:C01597`, `DSI-6501`) archives Archive I raw time series from WSR-88D `RVP8`/`RVP9` signal processors. The NCEI landing page was endpoint checked on Dec 9, 2026, and the catalog links the Archive I Receiver/Signal Processor interface control document used to pick a compatible reader.
- Availability is event-based: Level I captures exist for designated field campaigns, research storm events, and engineering/test captures at operational or test sites. Routine operations publish only Level II moments; the public AWS `noaa-nexrad-level2` bucket carries no raw I/Q. Burst volumes are typically `10-15 min` of raw pulses and are order-fulfilled through the NCEI request flow rather than browsable as a continuous archive (see the [Archive I access notes](archive-i.md)).
- Request by WSR-88D site ID, UTC date, and VCP. Before ordering a large raw file, prove the event has the required site, elevation(s), channels, and capture interval from the event summary, then verify one decoded pulse dwell against time-matched Level II `REF`/`VEL` fields.
- For measured moments along native sweeps, use [NEXRAD Level II](../../nexrad-level-ii/SKILL.md); for derived single-radar products, use [NEXRAD Level III](../../nexrad-level-iii/SKILL.md). For research radar I/Q comparisons, see [mobile research radars](../../mobile-research-radars-raxpol-dow/SKILL.md).

## Complex baseband layout per dwell

- Each radial (one azimuth/elevation dwell) stores, per range gate, `M` consecutive pulse samples as complex baseband `V(m) = I(m) + jQ(m)` in uncalibrated receiver ADU, with `M` typically `64-256` pulses per dwell (per the checked receiver-field plan).
- Per-pulse metadata includes antenna azimuth/elevation tags (`az_deg`, `el_deg`), PRF/PRT switching stamps (microseconds), saturation flags, and the clutter-filter bypass bit (`bypass_map`). Pulse repetition time `T_s = 1 / PRF`.
- WSR-88D is S-band: transmitter frequency about `2.7-3.0 GHz`, wavelength `lambda = c / f` about `10-11.1 cm` (`0.1071 m` at `2.8 GHz`). The radar constant calibration offset (`Z_cal`) converts receiver ADU power to reflectivity units (see the [Archive I access notes](archive-i.md)).

## Pulse-pair moment reconstruction

For one gate's `M` samples with receiver noise power `N` (estimated from clear-air gates):

- **Lag-0 power and reflectivity.** `R(0) = (1/M) * sum(|V(m)|^2)`; noise-subtracted SNR `= 10*log10((R(0) - N) / N)`; reflectivity `Z [dBZ] = 10*log10(R(0) - N) + C_cal + 20*log10(r) + path corrections`, with `C_cal` the calibrated radar constant and `r` the gate range.
- **Lag-1 autocorrelation and velocity.** `R(1) = (1/(M-1)) * sum(V*(m) * V(m+1))`; mean Doppler radial velocity `v = -(lambda / (4 * pi * T_s)) * arg(R(1))`, positive away from the radar. The sign follows the receiver's I/Q demodulation convention: pin it once against a time-matched Level II `VEL` field before publishing values.
- **Nyquist and folding.** `v_a = lambda * PRF / 4` (`32.1 m/s` at `PRF 1200 Hz`, `lambda 0.1071 m`); velocities beyond `+/- v_a` alias by multiples of `2 * v_a`, and WSR-88D split cuts alternate PRFs, so record the PRT stamp with each dwell.
- **Spectrum width.** Single-lag Gaussian form `sigma_v = (lambda / (4 * pi * T_s)) * sqrt(2 * ln(R(0) / |R(1)|))` after noise subtraction (clip `|R(1)|/R(0) <= 1`); production RVP estimators use multiple lags, so state which estimator you reproduced.
- **Dual-polarization.** With simultaneous H and V channels: `Z_DR = 10*log10(R_HH(0) / R_VV(0))`, `rho_HV = |R_HV(0)| / sqrt(R_HH(0) * R_VV(0))`, and `Phi_DP = arg(R_HV(0))` with `R_HV(0) = (1/M) * sum(V_H*(m) * V_V(m))`. Noise-subtract only the power terms (`R_HH`, `R_VV`), not the cross-covariance. The conjugation convention sets `Phi_DP`'s sign and offset: pin it against a Level II `PHDP` field.
- **Ground-clutter suppression.** The RVP8/RVP9 processors filter clutter in the spectral domain per dwell with GMAP (Gaussian Model Adaptive Processing): a notch centered on the predicted clutter velocity (near zero for stationary ground clutter) whose width adapts to the clutter-to-signal ratio, followed by Gaussian spectrum reconstruction; gates in the bypass map are left unfiltered. When reproducing moments from raw I/Q, apply and document an equivalent GMAP-style notch before moment estimation, keep unfiltered and filtered fields separate, and report gates where the bypass map prevents filtering.

## Deterministic synthetic I/Q verification

```python
import numpy as np

def pulse_pair_moments(iq, prt_s, lam_m, noise=0.0):
    """Pulse-pair moments from one range gate's complex baseband samples."""
    v = np.asarray(iq, dtype=complex)
    m = len(v)
    r0 = np.mean(np.abs(v) ** 2)                    # lag-0 power R(0)
    r1 = np.sum(np.conj(v[:-1]) * v[1:]) / (m - 1)  # lag-1 autocovariance R(1)
    sig = max(r0 - noise, 1e-12)
    snr_db = 10.0 * np.log10(sig / noise) if noise > 0 else np.inf
    v_a = lam_m / (4.0 * prt_s)                     # Nyquist velocity
    vel = -lam_m / (4.0 * np.pi * prt_s) * np.angle(r1)   # radial velocity, + = away
    rho1 = min(abs(r1) / sig, 1.0)                  # noise-subtracted |R(1)|/R(0)
    width = (lam_m / (4.0 * np.pi * prt_s)) * np.sqrt(max(2.0 * np.log(1.0 / rho1), 0.0)) \
        if rho1 > 0 else np.nan
    return {"r0": r0, "r1": r1, "snr_db": snr_db, "vel_ms": vel,
            "nyquist_ms": v_a, "width_ms": width, "rho1": rho1}

def dualpol_moments(iq_h, iq_v, noise_h=0.0, noise_v=0.0):
    rh0 = np.mean(np.abs(np.asarray(iq_h, complex)) ** 2)
    rv0 = np.mean(np.abs(np.asarray(iq_v, complex)) ** 2)
    rhv = np.mean(np.conj(np.asarray(iq_h, complex)) * np.asarray(iq_v, complex))
    ph, pv = max(rh0 - noise_h, 1e-12), max(rv0 - noise_v, 1e-12)
    return {"zdr_db": 10.0 * np.log10(ph / pv),
            "rho_hv": abs(rhv) / np.sqrt(ph * pv),
            "phi_dp_deg": np.degrees(np.angle(rhv))}

# --- deterministic synthetic pulse-pair verification (seeded, no external data)
rng = np.random.default_rng(42)
M, prf_hz, lam_m = 128, 1200.0, 0.1071          # WSR-88D S-band ~2.8 GHz
prt_s = 1.0 / prf_hz
v_true, w_true = 12.0, 3.0                       # m/s away; spectrum width (m/s)
p_h = 1.0e6
p_v = p_h * 10 ** (-0.8 / 10)                    # ZDR_true = 0.8 dB
noise_h = noise_v = 1.0e4                        # SNR = 20 dB (H)
rho_true, phi_true = 0.97, 47.0

def cgauss(n, scale):
    return (rng.standard_normal(n) + 1j * rng.standard_normal(n)) * scale

# AR(1) complex process with exact lag-1 autocorrelation:
#   R(1)/R(0) = rho1_mag * exp(-1j * 4 * pi * v * prt / lam)
#   rho1_mag  = exp(-8 * pi^2 * w^2 * prt^2 / lam^2)
rho1_mag = np.exp(-8.0 * np.pi**2 * w_true**2 * prt_s**2 / lam_m**2)
rho1 = rho1_mag * np.exp(-1j * 4.0 * np.pi * v_true * prt_s / lam_m)
sig_h = np.empty(M, dtype=complex)
sig_h[0] = np.sqrt(p_h) * np.exp(1j * rng.uniform(0, 2 * np.pi))
for k in range(1, M):
    sig_h[k] = rho1 * sig_h[k - 1] + np.sqrt(p_h * (1 - abs(rho1) ** 2)) * cgauss(1, 1 / np.sqrt(2))[0]
iq_h = sig_h + cgauss(M, np.sqrt(noise_h / 2))

# V channel: correlated copy of H with ZDR power ratio, rhoHV decorrelation, PhiDP offset
decorr = cgauss(M, 1 / np.sqrt(2))
sig_v = np.sqrt(p_v) * (rho_true * sig_h / np.sqrt(p_h) * np.exp(1j * np.deg2rad(phi_true))
                        + np.sqrt(1 - rho_true**2) * decorr)
iq_v = sig_v + cgauss(M, np.sqrt(noise_v / 2))

mom = pulse_pair_moments(iq_h, prt_s, lam_m, noise=noise_h)
dp = dualpol_moments(iq_h, iq_v, noise_h=noise_h, noise_v=noise_v)
print(mom["vel_ms"], mom["nyquist_ms"], mom["width_ms"],
      dp["zdr_db"], dp["rho_hv"], dp["phi_dp_deg"])
```

Local deterministic check (`2026-12-10`, NumPy): with `M = 128`, `PRF 1200 Hz`, `lambda 0.1071 m`, SNR `20 dB`, the snippet recovers `vel = +11.785 m/s` (true `+12.0`), `Nyquist 32.13 m/s`, `width = 3.125 m/s` (true `3.0`), `ZDR = 0.868 dB` (true `0.8`), `rho_HV = 0.9590` (true `0.97`), and `Phi_DP = +47.46 deg` (true `+47.0`). The residual spread is the finite-sample pulse-pair variance at that SNR, which is the behavior to expect when comparing against Level II moments. Fold a second run with `v_true = 40 m/s` (beyond `v_a`) to watch the estimator alias to `40 - 2 * 32.13 = -24.3 m/s`.

## Evidence

| Item | Level |
| --- | --- |
| NCEI `C01597` landing page & ISO metadata (`gov.noaa.ncdc:C01597`), `10-15 min` burst scope, receiver plan | Preserved from [Archive I access notes](archive-i.md): endpoint checked Dec 9, 2026 + ISO metadata `HTTP 200` (`33,386 B`, Dec 10, 2026T04:15Z); `radarhub.arrc.ou.edu/` `HTTP 200` (`2,481 B`, `2026-12-10T05:34Z`) |
| Level I event-based availability vs operational Level II; `RVP8`/`RVP9` provenance | Documented (NCEI catalog; ROC Level I documentation) |
| Pulse-pair and dual-pol moment formulas, Nyquist, GMAP clutter filtering | Documented (signal-processing references; ROC documentation) |
| Synthetic I/Q moment reconstruction | Local deterministic check `2026-12-10` (results above) |
| Real `C01597` I/Q decode: channel layout per the ICD, velocity and `Phi_DP` sign conventions against Level II, GMAP reproduction on a real clutter dwell | **Replay pending** |

For dual-pol moment interpretation, see [radar dual-pol and hydrometeor analysis](../../radar-dual-pol-and-hydrometeor-analysis/SKILL.md); for polar volume formats, see [ODIM radar volumes](../../odim-radar-volumes/SKILL.md).
