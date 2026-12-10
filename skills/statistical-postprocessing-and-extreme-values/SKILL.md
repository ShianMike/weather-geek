---
name: statistical-postprocessing-and-extreme-values
description: Perform meteorological Extreme Value Analysis (GEV block maxima, GPD Peak-Over-Threshold with runs declustering, 10/50/100-yr return levels, delta-method and bootstrap confidence intervals, non-stationary location trends), bias correction via Empirical/Parametric Quantile Mapping and Quantile Delta Mapping (additive temperature vs multiplicative precipitation with wet-day adaptation), and EMOS/NGR ensemble CRPS calibration while avoiding data leakage, dry-day inflation, and calendar mismatches.
metadata:
  source: self
  source_type: self
  risk: safe
  category: statistics-and-postprocessing
---

# Statistical Postprocessing and Extreme Values

Fit defensible extreme-value return levels, climate-delta-preserving bias corrections, and calibrated probabilistic ensemble distributions—catching the `scipy.stats.genextreme` (`c = -ξ`) vs `genpareto` (`c = +ξ`) shape-sign trap, storm-clustering bias, drizzle-day blowup, and autocorrelated cross-validation leakage before numbers reach design or verification reports.

## When to Use

- You need **10-, 50-, or 100-year return levels** and 95% confidence intervals from station/grid annual maxima (**GEV** block maxima) or daily storm peaks (**GPD** Peak-Over-Threshold with runs declustering), or need to test whether a **non-stationary trend** in location $\mu(t)$ shifts return periods over time.
- You need to **bias-correct climate projections** (CMIP6 / NEX-GDDP / regional downscaling) using **Quantile Mapping (`QM`)** or **Quantile Delta Mapping (`QDM`)**—preserving additive temperature warming signals and multiplicative precipitation intensification without inflating drizzle days.
- You need to **calibrate under-dispersed, biased NWP ensembles** via **Ensemble Model Output Statistics (`EMOS` / Non-homogeneous Gaussian Regression `NGR`)** minimizing closed-form **CRPS**, verified out-of-sample via **CRPSS**, **Spread-Skill Ratio (`SSR`)**, and **Probability Integral Transform (`PIT`)** uniformity.
- Pair upstream datasets and scoring with [climate projections and CMIP6](../climate-projections-and-cmip6/SKILL.md), [climate normals and drought indices](../climate-normals-and-drought-indices/SKILL.md), [ensemble forecasts and probabilities](../ensemble-forecasts-and-probabilities/SKILL.md), [forecast verification and skill scores](../forecast-verification-and-skill-scores/SKILL.md), [reanalysis and gridded climate datasets](../reanalysis-and-gridded-climate-datasets/SKILL.md), [ERA5 and ERA5-Land reanalysis data](../era5-reanalysis-data/SKILL.md), [flash flood and QPF/QPE analysis](../flash-flood-and-qpf-qpe-analysis/SKILL.md), and [river gauges and flood forecasts](../river-gauges-and-flood-forecasts/SKILL.md).

## Required Inputs

1. **Data record & independence structure**: Annual/seasonal block maxima (`>= 25–30 yr`), daily series with threshold `u` and minimum inter-event separation `r` (for POT), paired historical obs / historical model / future model series (for QM/QDM), or matched ensemble member forecasts and verifying observations (for EMOS).
2. **Variable physical domain**: Unbounded continuous (`temperature`, `wind` anomaly) vs strictly non-negative intermittent (`precipitation`, `discharge`), plus wet-day threshold (`0.1 mm` or `1.0 mm` matching gauge precision).
3. **Calendar & temporal metadata**: Time zone (`UTC` vs station local reporting day), NetCDF `time.calendar` (`proleptic_gregorian`/`standard` vs `noleap` vs `360_day`), missing-data flags, and chronological train/test split boundaries.

## Procedure

1. **Choose Block Maxima (`GEV`) vs Peak-Over-Threshold (`GPD`) and verify SciPy shape signs.**
   - Use **GEV** (`scipy.stats.genextreme`) on independent block maxima (e.g., annual max 24-h rainfall or wind gust). Always record the **SciPy sign trap**: `scipy.stats.genextreme` parameterizes shape as **`c = -ξ`** relative to Coles (2001), so `ξ > 0` (heavy Fréchet tail, unbounded upper tail) corresponds to `c < 0`. Compute return level $z_T$ via `genextreme.ppf(1 - 1/T, c=-ξ, loc=μ, scale=σ)` and check agreement against the analytical formula.
   - Use **GPD** (`scipy.stats.genpareto`) on daily exceedances $Y = X - u$ above a stable high threshold $u$, **declustered first** via **runs declustering** (group exceedances separated by $\le r$ days, e.g. $r = 3$, retaining only each cluster's maximum). Report raw exceedance count $n_u$, cluster count $n_c$, **extremal index** $\hat\theta = n_c / n_u$, and annual cluster rate $\lambda = n_c / N_{\text{years}}$. **Critical sign alert:** `scipy.stats.genpareto` uses **`c = +ξ`** (OPPOSITE to `genextreme`!). Never feed un-declustered multi-day storm counts into GPD return levels.
   - Quantify 95% confidence intervals with both **delta method** (inverse numerical Hessian covariance of NLL) and **bootstrap** (`B >= 500`); prefer bootstrap or profile likelihood at long return periods (`50/100-yr`) where upper-tail uncertainty is strongly right-skewed.
   - When non-stationarity is suspected, fit $\mu(t) = \mu_0 + \mu_1 x(t)$, test significance via the **Likelihood Ratio Test** $D = 2(\ell_1 - \ell_0) \sim \chi^2_1$, and report both the shifted return level $z_T(t_{\text{end}})$ and the compressed effective return period of $z_T(t_0)$ at $t_{\text{end}}$.

2. **Apply Quantile Mapping (`QM`) vs Quantile Delta Mapping (`QDM`) respecting physical scaling.**
   - **Temperature (additive)**: Use **additive QDM** ($\hat x_{m,p}(t) = x_{m,p}(t) + [F_{o,h}^{-1}(\tau) - F_{m,h}^{-1}(\tau)]$ where $\tau = F_{m,p}(x_{m,p}(t))$) rather than plain empirical QM. Plain QM clips or flattens future extremes exceeding the historical model maximum and distorts the raw GCM warming delta, whereas additive QDM removes historical bias/variance distortion while preserving the exact future climate shift.
   - **Precipitation (multiplicative + wet-day adaptation)**: First cure GCM **drizzle inflation** by calibrating the simulated wet-day threshold to match observed wet-day frequency (`obs > wet_thr`), setting excess simulated trace days strictly to `0.0 mm`. Apply **multiplicative QDM** ($\hat x_{m,p} = F_{o,h}^{-1}(\tau)\cdot [x_{m,p} / \max(F_{m,h}^{-1}(\tau), \varepsilon)]$) only on wet days, flooring tiny denominators with $\varepsilon$ (e.g., `0.05 mm`) and capping extreme ratios (`max_ratio <= 5.0`) so near-zero trace ratios never explode into physically impossible floods.

3. **Calibrate ensemble forecasts with EMOS / Non-homogeneous Gaussian Regression (`NGR`).**
   - Parameterize predictive Gaussian distribution $\mathcal{N}(\mu = a + b\bar{X},\; \sigma^2 = c + d S^2)$ with $c \ge 10^{-4},\, d \ge 0$, where $\bar{X}$ and $S^2$ are raw ensemble mean and sample variance (`ddof=1`). Optimize $(a, b, c, d)$ on a strictly **past training window** by minimizing closed-form Gaussian **CRPS** via `scipy.optimize.minimize(..., method="L-BFGS-B")`.
   - Evaluate strictly out-of-sample on a future holdout window: report **raw vs EMOS CRPS**, **CRPSS** (`1 - CRPS_emos / CRPS_raw`), **Bias**, **Spread-Skill Ratio** ($\sqrt{\overline{\sigma^2}} / \mathrm{RMSE}$ targeting `~1.0`), and **PIT** mean (`~0.5`) and variance (`~1/12 = 0.0833`). For non-negative quantities like precipitation or wind speed, replace Gaussian NGR with censored/shifted Gamma or truncated Normal EMOS.

4. **Enforce downscaling and cross-validation hygiene.**
   - **No autocorrelated leakage**: Never use random `k`-fold shuffling on daily/sub-daily weather series—temporal persistence leaks nearby days across folds and dramatically understates true forecast error. Use strictly chronological splits or multi-week/annual contiguous block CV.
   - **Align calendars before seasonal/DOY windows**: Read `time.calendar` (`360_day`, `noleap`, `proleptic_gregorian`) and normalize seasonal windows by fractional year `(doy - 0.5) / days_in_year` rather than raw day-of-year integer index.
   - **Preserve multivariate dependence**: Univariate QM/EMOS applied independently per variable/gridpoint breaks physical correlation (e.g., `T`/`RH` or spatial precipitation covariance); apply Schaake shuffle, ECC, or `MBCn` when joint extremes matter.

Complete executable Python implementations (`numpy`, `scipy`) and verification tables live in [EVA, QDM bias correction, and EMOS reference](references/eva-bias-correction-and-emos.md).

## Output and Verification

Report:
- Exact software versions (`python`, `numpy`, `scipy`), dataset/fixture scope, and chronological train/test or block split boundaries.
- **EVA**: model (`GEV` vs `GPD`), Coles shape $\hat\xi$ alongside SciPy `c` sign confirmation, threshold $u$, declustering gap $r$, extremal index $\hat\theta$, annual rate $\lambda$, `10/50/100-yr` return levels with both delta-method and bootstrap 95% CIs, and LRT $D$ / $p$-value when testing trends.
- **QM/QDM**: additive vs multiplicative formulation, wet-day threshold adaptation (`obs_dry` vs `raw_mod_dry` -> `corr_hist_dry`), trace floor $\varepsilon$ / ratio cap, and preserved future delta check.
- **EMOS**: fitted $(a, b, c, d)$, out-of-sample raw vs EMOS `CRPS`, `CRPSS`, `Bias`, `SSR`, and `PIT` mean/variance.

## Realistic Example

Execute all five statistical modules locally on synthetic seeded fixtures (`Python 3.14.0`, `numpy 2.4.2`, `scipy 1.16.3`, `rng = default_rng(42)`, December 10, 2026):
- **GEV (`60 yr` annual maxima)**: `μ = 67.083 mm`, `σ = 17.855 mm`, `ξ = +0.0522` (`scipy c = -0.0522`, formula vs `ppf` diff `2.84e-14`):
  - `10-yr`: **`109.72 mm`** (`delta 95%: 96.85–122.58`, `boot 95%: 97.68–123.53`).
  - `50-yr`: **`144.35 mm`** (`delta 95%: 112.85–175.86`, `boot 95%: 117.14–185.54`).
  - `100-yr`: **`159.91 mm`** (`delta 95%: 115.99–203.83`, `boot 95%: 123.41–224.92`—bootstrap captures `+65.0 mm` right-skewed tail uncertainty missed by symmetric delta bounds).
- **Non-stationary GEV (`60 yr` trend)**: `μ(t) = 55.31 + 0.4015 t`, `LRT D = 10.266` (`p = 1.36e-03`), raising `100-yr` return level from **`127.38 mm`** (`t=0`) to **`151.07 mm`** (`t=59`) and shortening the effective return period of the `t=0` `100-yr` event to **`21.56 yr`** at `t=59`.
- **GPD POT (`40 yr` clustered rain, `u = 35.0 mm`, `r = 3 d`)**: `874` exceedances decluster into `377` storm peaks (`θ = 0.431`, `λ = 9.425/yr`, `σ = 14.11 mm`, `ξ = +0.2076`). `100-yr` declustered return level is **`248.77 mm`** (`boot 95%: 176.83–350.12`), whereas naive un-declustered POT overstates it at **`272.70 mm`** (`+23.93 mm` bias).
- **QM vs QDM**: Additive temperature `QDM` preserves the exact **`+2.685 °C`** future mean delta (`p99 = 31.30 °C`) while empirical `QM` attenuates warming to **`+2.018 °C`** (`p99 = 29.57 °C`). Wet-day-adapted multiplicative precipitation `QDM` corrects raw GCM dry-day fraction from `0.346` to **`0.681`** (matching `obs = 0.681`, threshold `5.495 mm`) and preserves the **`1.1522×`** future `p95` intensification (`+15%` planted).
- **EMOS / NGR (`400 train / 200 test`, `20` members)**: Fit `(a=-1.807, b=0.995, c=0.379, d=1.330)` cuts test `CRPS` from `1.5226` to **`0.4657`** (**`CRPSS = 0.6942`**), removes `+1.762 °C` warm bias (`-0.155 °C`), lifts Spread-Skill Ratio from `0.241` to **`0.999`**, and yields `PIT mean = 0.557`, `PIT var = 0.0832` (target `0.0833`).
- **Validation leakage check**: On an AR(1) series (`ρ = 0.92`), random 5-fold CV reports artificially low **`RMSE = 1.055`** vs true chronological blocked **`RMSE = 3.515`**.

## Material Limitations

- **Synthetic fixture scope**: Every numerical example above was verified locally on seeded synthetic series (`December 10, 2026`); applying these functions to real station/NOAA Atlas 14/CMIP6/GEFS archives is `Documented, Replay pending`.
- **Sample-size sensitivity at extreme return periods**: Estimating `100-yr` return levels from `30–60 yr` records carries wide tail uncertainty (`ξ` variance); small `n_c` or `ξ < -0.5` violates regular MLE asymptotics. Always verify MRL/parameter stability plots when selecting threshold `u`.
- **Gaussian NGR limits**: Standard Gaussian EMOS assumes symmetric unbounded errors; applying it directly to precipitation or wind speed produces negative support unless replaced by censored/zero-inflated distributions (`CSGD`, truncated Normal).
- **Univariate bias-correction blindness**: Independent univariate QM/QDM does not restore broken inter-variable (`T`–`RH`–wind) or inter-station spatial rank correlations.
