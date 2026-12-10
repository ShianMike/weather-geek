# RGB recipe math and decode snippets

Standalone (`math` + `numpy`) recipe math for the ABI RGB composites described in the skill entry point, plus safe decode snippets for `MCMIPC`, `TPWC`, and `DMWC`. Every recipe is stated as channel combination -> bounds -> clip -> gamma so it can be reproduced without any rendering library. Recipe bounds are `Documented` (CIRA RAMMB VISIT / EUMETSAT recipes, per [RGB and derived imagery sources](rgb-derived-sources.md)); sample outputs below are `Documented (arithmetic cross-checked)` from a local Python 3.14 / numpy 2.4.2 run on December 10, 2026, and carry no new claims.

## Generic channel normalization and gamma

```python
import numpy as np

def norm_channel(values, lo, hi, gamma=1.0):
    x = np.clip((np.asarray(values, float) - lo) / (hi - lo), 0.0, 1.0)
    return np.power(x, 1.0 / gamma)
```

Contract: clip **before** the gamma stretch; `lo > hi` inverts the channel (used for brightness-temperature channels where cold = bright); `gamma = 1.0` leaves the normalized channel linear. Mask off-limb/missing pixels before normalizing and keep them transparent through the RGB assembly.

## Air Mass RGB (valid day and night)

| Channel | Combination | Bounds | Units |
| --- | --- | --- | --- |
| R | `C08 - C10` (6.2 - 7.3 um water vapor) | `[-26.2, +0.6]` | K |
| G | `C12 - C13` (9.6 um ozone - 10.3 um window) | `[-43.2, +6.7]` | K |
| B | `(243.9 - C08) / (243.9 - 208.5)` (inverted 6.2 um) | `[208.5, 243.9]` | K |

Gamma `1.0` on all three channels. Physical key: red highlights dry descending stratospheric air, green tracks ozone/thickness, blue shows warm moist towers.

Sample check (local run, December 10, 2026): `C08 = 219.65`, `C10 = 233.0`, `C12 = 236.0`, `C13 = 262.95` K -> RGB `(0.4795, 0.3257, 0.6850)`. Range checks: the verified day/night `C08 - C10` p5-p95 spans `[-22.99, -6.76]` and `[-23.22, -8.30]` K (December 8, 2026 evidence in [rgb-derived-sources.md](rgb-derived-sources.md)) fall inside the `[-26.2, +0.6]` K bounds without clipping the bulk of the distribution, as expected for a well-scaled recipe.

## Nighttime Microphysics RGB (night only)

| Channel | Combination | Bounds | Units |
| --- | --- | --- | --- |
| R | `C15 - C13` (12.3 - 10.3 um split window) | `[-6.7, +2.6]` | K |
| G | `C13 - C07` (10.3 um window - 3.9 um shortwave) | `[-3.1, +5.2]` | K |
| B | `C13` (10.3 um window) | `[243.6, 292.6]` | K |

Gamma `1.0` on all three channels.

**Daytime solar contamination in `C07` (3.9 um), explicit:** the 3.9 um band contains reflected solar radiation during the day, which drives `C13 - C07` sharply negative and destroys the low-stratus/fog contrast the green channel encodes. This is quantified by the verified scans in [rgb-derived-sources.md](rgb-derived-sources.md): `C13 - C07` p5-p95 shifted from **`[-24.92, -1.25]` K** in the `341/18Z` daytime scan (largely outside the recipe's `[-3.1, +5.2]` window -> green channel saturates) to **`[-7.02, +1.62]` K** in the `342/06Z` night scan. Never apply Nighttime Microphysics where the solar zenith angle is below about 88 deg (terminator breakdown).

Sample check (local run, December 10, 2026): `C15 = 269.65`, `C13 = 262.95`, `C07 = 271.0` K -> RGB `(1.0, 0.0, 0.3949)`. The `G = 0.0` is the solar-contaminated case in miniature: `C13 - C07 = -8.05 K` clips at the lower bound, exactly the daytime failure mode.

## Day Cloud Phase Distinction RGB (daylight only)

| Channel | Combination | Bounds | Units |
| --- | --- | --- | --- |
| R | `(280.65 - C13) / (280.65 - 219.65)` (inverted 10.3 um) | `[219.65, 280.65]` | K |
| G | `C02 / 0.78` (0.64 um reflectance) | `[0.0, 0.78]` | 1 |
| B | `(C05 - 0.01) / (0.59 - 0.01)` (1.61 um snow/ice absorption) | `[0.01, 0.59]` | 1 |

Gamma `1.0` on all three channels. Only valid in daylight (`solar_zenith_angle < 85 deg`). Phase key: liquid-water clouds read yellow (high green, moderate blue), ice clouds read red-orange (low blue from 1.61 um absorption), and cold overshooting tops stay red with muted green.

Sample check (local run, December 10, 2026): `C13 = 262.95` K, `C02 = 0.35`, `C05 = 0.30` -> RGB `(0.2902, 0.4487, 0.5000)`. The verified day scan's RGB channel means `[0.1208, 0.1651, 0.1935]` (December 8, 2026) sit inside `[0, 1]` for all three channels, consistent with a mid-latitude daylight scene on this recipe.

## True Color RGB with synthetic green

ABI has no 0.51-0.55 um solar green channel, so green is synthesized from red, near-IR, and blue:

```python
# C01 (0.47 um blue), C02 (0.64 um red), C03 (0.86 um near-IR), reflectance units "1"
g_syn = 0.45 * C02 + 0.10 * C03 + 0.45 * C01
true_color = np.stack([
    norm_channel(C02,  0.0, 1.0, gamma=2.2),
    norm_channel(g_syn, 0.0, 1.0, gamma=2.2),
    norm_channel(C01,  0.0, 1.0, gamma=2.2),
], axis=-1)
```

Bounds `[0, 1]` reflectance for all inputs, Rayleigh-free green synthesis weights `0.45 / 0.10 / 0.45`, gamma `2.2` (`out = x^(1/2.2)`) applied to every channel, and solar zenith angle normalization required at high zenith angles. Sample check (local run, December 10, 2026): `C01 = 0.28`, `C02 = 0.35`, `C03 = 0.86` -> `g_syn = 0.3695`, RGB `(0.6205, 0.6360, 0.5607)`. The verified day scan's `g_syn` p5-p95 span `[0.0535, 0.3759]` (December 8, 2026) sits inside `[0, 1]`, as expected.

## GOES MCMIPC / TPWC / DMWC decode snippets

Decode rules already verified (December 8, 2026) in [rgb-derived-sources.md](rgb-derived-sources.md); the snippets below are the standalone forms.

**Safe uint8 DQF handling (`MCMIPC` and `DMWC`).** `DQF_C01..DQF_C16` are `uint8` MaskedArrays with `_FillValue = 255`; filling with `-1` without casting raises `OverflowError: Cannot convert fill_value -1 to dtype uint8`.

```python
import numpy as np

def safe_dqf_int(dqf):
    """uint8 DQF MaskedArray -> int array with -1 for masked/fill."""
    return np.ma.filled(dqf.astype(int), -1)

good = safe_dqf_int(ds["DQF_C13"][:]) == 0  # DQF == 0: good quality
```

**TPWC multi-DQF schema.** `ABI-L2-TPWC` exposes `DQF_Overall`, `DQF_Retrieval`, and `DQF_SkinTemp` rather than a single `DQF`; inspect `list(ds.variables)` dynamically instead of hardcoding. Filter on the DQF array that matches the asserted quantity (documented pattern: `DQF_Overall == 0` for the overall pass count, as in the verified `(300, 500)` check where `DQF_Overall == 0` gave 91,447 of 91,574 valid pixels spanning `TPW = 0.77-55.60 mm`).

```python
names = list(ds.variables)  # discover DQF_Overall / DQF_Retrieval / DQF_SkinTemp
tpw = ds["TPW"][:]                      # mm
overall = safe_dqf_int(ds["DQF_Overall"][:]) == 0
retrieval = safe_dqf_int(ds["DQF_Retrieval"][:]) == 0
both = overall & retrieval              # strictest documented mask
```

**DMWC vector filtering.** Filter `DQF == 0`, then assert physical ranges before use: the verified C02 layer gave 21,624 vectors with `wind_speed = 3.0-32.35 m/s` and `pressure = 700.4-1000.0 hPa`; keep channel (visible `M6C02` low-level vs IR upper-level) with every vector.

```python
ws = ds["wind_speed"][:]
pres = ds["pressure"][:]
ok = safe_dqf_int(ds["DQF"][:]) == 0
assert ws[ok].min() >= 0 and pres[ok].min() > 100  # hPa sanity bound
```

## Verification status of this file

| Item | Label | Check |
| --- | --- | --- |
| Recipe bounds (Air Mass, Nighttime Microphysics, Day Cloud Phase, True Color) | Documented | CIRA RAMMB VISIT / EUMETSAT recipes |
| Sample channel normalizations and `g_syn` | Documented (arithmetic cross-checked) | local Python 3.14 / numpy 2.4.2, December 10, 2026 |
| Day/night `C13 - C07` contamination spans, `g_syn` p5-p95, TPWC/DMWC counts | Preserved evidence |, December 8, 2026 (rgb-derived-sources.md) |
| Decode snippets | Documented, Replay pending | patterns mirror verified behavior; not re-run |
