---
name: aircraft-amdar-acars-observations
description: Retrieve, quality-control, and derive meteorological profiles from commercial aircraft observations across WMO AMDAR (WIS2/BUFR), NOAA MADIS ACARS and GSL/WMO airport profiles, and European Mode-S EHS (EMADDC) surveillance. Use when extracting airport ascent/descent soundings, deriving Mode-S EHS wind triangles and ambient temperature from TAS/Mach/heading/ground-track, diagnosing thermal lag and radiation or de-icing biases, or screening WVSS-II humidity, icing flags, and Eddy Dissipation Rate (EDR) turbulence.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Aircraft AMDAR, ACARS, and Mode-S Observations

Retrieve and quality-control commercial aircraft observations (`AMDAR`, `MADIS ACARS`, `WVSS-II`, and `Mode-S EHS`) for high-frequency boundary-layer airport soundings, en-route winds/temperatures, icing, and `EDR` turbulence.

## When to Use

Use this skill when radiosonde launches are too coarse in space or time (00/12 UTC) and you need commercial aircraft ascent/descent profiles near airports or upper-level en-route wind, moisture, icing, and turbulence reports.

- For WMO BUFR decoding Mechanics (`3-11-001`/`3-11-008`, `eccodes`, WIS2 deduplication) and `FM 35` TEMP radiosondes, see [WMO SYNOP, TEMP, and BUFR codes](../wmo-synop-temp-and-bufr-codes/SKILL.md).
- For Skew-T plotting, parcel indices, and hodographs after extracting an airport profile, see [upper-air sounding analysis](../upper-air-sounding-analysis/SKILL.md).
- For pilot reports (`PIREPs`), SIGMETs, and airport TAFs, see [aviation weather hazards](../aviation-weather-hazards/SKILL.md); for airframe icing outlooks, see [winter weather and icing](../winter-weather-and-icing/SKILL.md).
- For Hurricane Hunter `HDOB`/`VDM`/`TEMP DROP` missions (different instruments and data contract), use [tropical cyclone aircraft recon](../tropical-cyclone-aircraft-recon/SKILL.md); for tower/lidar PBL wind profiles, see [boundary layer and wind energy](../boundary-layer-and-wind-energy/SKILL.md).

## Required Inputs

- **Target domain and time window**: Airport ICAO/coordinates + search cylinder radius (typically `40–100 km`) and UTC window (`±30–60 min` around target time), or flight-level route box.
- **Data stream & authorization tier**:
  - **WMO `AMDAR`** via WIS2 / GTS BUFR (`3-11-001` / `3-11-008`, global anonymized tail IDs).
  - **NOAA NCEP/GSL `MADIS ACARS` & `acarsProfiles`** (`madisPublic1` public WVSS-II + `>48 h` archive vs restricted real-time airline feeds requiring MADIS approval).
  - **EUMETNET `EMADDC` `Mode-S EHS`** (European ATC secondary surveillance radar downlinked parameters: `TAS`, `Mach`, `Magnetic Heading`, `Ground Speed`, `True Track`, `Roll Angle`).
- **Variable & QC contract**: Whether the analysis needs winds/temperatures only, `WVSS-II` water vapor (`WVMR`/`RH`/`TD`), icing flags, or `EDR` turbulence (`MEDEDR`/`MAXEDR`). See [AMDAR, ACARS, and Mode-S sources and QC](references/amdar-acars-sources-and-qc.md).

## Procedure

1. **Select the feed and respect access/anonymization boundaries.**
   - Use **WIS2 / BUFR** for global WMO `AMDAR`, **MADIS `acarsProfiles`** for North American airport soundings (`P`, `HT`, `GPSHT`, `T`, `TD`, `WVMR`, `MEDEDR`, `MAXEDR`), and **EUMETNET `EMADDC`** for dense European Mode-S EHS boundary-layer wind and temperature coverage.
   - Preserve anonymized aircraft tail/flight hashes (`AC_ID` / encrypted tail IDs) and never mix raw uncalibrated Mode-S transponder broadcasts with EMADDC-calibrated datasets.
2. **Filter geometry and aircraft maneuvers before interpreting meteorology.**
   - Extract airport profiles within a bounded horizontal radius (`<= 50–100 km`) and tight time window (`±30 min`), keeping **ascent** and **descent** legs separate — climb/approach trajectories span tens of kilometers slantwise across fronts and sea breezes.
   - Reject maneuvering reports (`|roll_deg| > 5°` or large track-angle rates), which corrupt Pitot-static pressure, total air temperature (`TAT`) recovery, and wind vectors.
3. **Derive Mode-S EHS wind vectors and static temperature carefully.**
   - Convert magnetic heading to true heading using geomagnetic declination plus per-aircraft heading-offset calibration (`hdg_true = (hdg_mag + decl + delta_ac) mod 360`).
   - Compute the wind triangle $\vec{V}_{\text{wind}} = \vec{V}_{\text{ground}} - \vec{V}_{\text{air}}$ in East/North (`u`, `v`) components and convert to meteorological "from" direction (`atan2(-u, -v) mod 360`).
   - Compute static ambient temperature from Mach and True Airspeed ($T = (\text{TAS}/M)^2 / (\gamma R_d)$) only when Mach quantization error is small (`Mach >= 0.30`; at lower climb/approach speeds, `Mode-S EHS` temperatures become noisy due to coarse `BDS` bit resolution).
4. **Diagnose thermal lag, radiation, and sensor biases.**
   - Check ascent-minus-descent temperature differences in matching pressure bins (`~50 hPa` layers): positive biases (`+0.2` to `+0.8 K` in ascent vs descent) reveal sensor thermal inertia ($\tau \sim 2\text{–}8\text{ s}$), pitot/TAT housing de-icing heater contamination, or solar/radiation exposure on the fuselage.
   - Verify whether pressure altitude (`HT`, ISA referenced to `1013.25 hPa`) or `GPSHT` / static pressure (`P`) is reported; align aircraft levels to static pressure (`P`) before comparing against radiosondes or NWP models.
5. **Screen `WVSS-II` humidity, icing, and `EDR` turbulence.**
   - For `WVSS-II` (`1.37 µm` tunable diode laser hygrometer), require `REPWVQC == 0`, discard warm supersaturation artifacts (`RH > 105%` at `T > 0 °C`), and inspect `WVMR` / `TD` flags near cloud base (liquid droplet ingestion) or cold upper troposphere (`< 50 ppmv` dry floor).
   - Gate aircraft icing flags against air temperature (valid supercooled window typically `-20 °C <= T <= 0 °C`; flag `T > +2 °C` reports as warm-air sensor false positives).
   - Classify `EDR` ($\varepsilon^{1/3}$ in $\text{m}^{2/3}\,\text{s}^{-1}$) explicitly stating whether ICAO Annex 3 baseline (`0.10 / 0.20 / 0.45`) or operational medium-aircraft GTG/WTMD thresholds (`<0.15` Null, `0.15–<0.22` Light, `0.22–<0.34` Moderate, `0.34–<0.45` Severe, `>=0.45` Extreme) are applied.

## Output and Verification

- Report airport/domain bounds, radius (`km`), UTC window, feed source (`AMDAR` BUFR, `MADIS ACARS`, or `EMADDC Mode-S EHS`), phase (`ascent` vs `descent`), counts of kept vs rejected reports (by roll, radius, `REPWVQC`, warm icing), vertical pressure-bin means, and ascent-minus-descent temperature differences.
- Verify at least one Mode-S EHS wind-triangle & static temperature calculation against known inputs, and verify `WVSS-II` QC and `EDR` classification outputs on bounded test records.
- See [AMDAR, ACARS, and Mode-S sources and QC](references/amdar-acars-sources-and-qc.md) for full provider tables, NetCDF/BUFR schemas, equations, and the executed Python QC/binning/Mode-S verification script.

## Realistic Example

**Request:** Extract a boundary-layer profile around Denver International Airport (`KDEN`, `39.856°N, 104.674°W`) within `60 km`, diagnose ascent-vs-descent thermal lag, screen `WVSS-II` humidity and `EDR` turbulence, and verify a `Mode-S EHS` wind-triangle derivation.

1. Run `qc_and_bin_airport_profile` on 6 synthetic ACARS/WVSS-II reports around `KDEN`: `2` reports are rejected (`1` outside `60 km` radius, `1` with `|roll| = 9.5°`), `1` supersaturated warm `WVSS-II` (`RH = 112%` at `4.2 °C`) + warm icing flag (`T > 2 °C`) are masked while preserving the valid pressure/temperature observation, leaving `4` QC-checked records (`Null`, `Moderate` `EDR=0.25`, `Light` `EDR=0.16`, `Null`).
2. Compare matching `50 hPa` ascent vs descent bins: `850 hPa` shows `+0.60 °C` and `700 hPa` shows `+0.50 °C` ascent-minus-descent offset, flagging climb thermal lag / de-icing contamination before plotting on a Skew-T.
3. Run `derive_modes_ehs` for `Mach = 0.72`, `T_true = -20.0 °C`, `hdg_mag = 355.0°`, `decl = +4.5°`, `offset = +0.5°`, `roll = 1.2°` -> recovers `heading_true = 0.0°`, `u = 20.0 m s⁻¹`, `v = 0.0 m s⁻¹`, `wind = 270.0° @ 20.0 m s⁻¹`, `T = -20.0 °C` (and rejects `roll = 12.0°`).

*Verification level:* Pure-Python + NumPy QC, haversine cylinder filter, ascent/descent binning, `WVSS-II`/`EDR` screening, and `Mode-S EHS` wind-triangle/temperature recipes executed locally on `2026-12-10` under `Python 3.14.0` / `numpy 2.4.2`; live `MADIS`, `WIS2 AMDAR`, and `EMADDC` pulls are `Documented, Replay pending`.

## Material Limitations

- **Restricted real-time airline feeds**: Commercial `MADIS ACARS` real-time data (`< 48 h`) and full `EMADDC Mode-S EHS` feeds require formal research/operational registration; public keyless `MADIS` streams expose `WVSS-II` aircraft and `> 48 h` historical archives only.
- **Slant path vs vertical column**: An airport climb or descent traverses `50–150 km` horizontally between the surface and `300 hPa`; treating an entire approach as a single vertical point profile introduces spatial error near fronts, terrain waves, and coastal boundaries.
- **Mode-S EHS low-Mach noise & heading bias**: Below `Mach ~ 0.30` (near airports), `BDS` transponder bit quantization in `TAS` and `Mach` induces multi-Kelvin noise in derived temperatures, and uncalibrated magnetic headings produce systematic cross-wind errors unless aircraft-specific heading offsets are corrected.
- **Aircraft-dependent icing & `EDR`**: `EDR` is aircraft-independent as a physical turbulence metric ($\varepsilon^{1/3}$), but *perceived* severity (`Light`/`Moderate`/`Severe`) scales with aircraft weight class (`light`, `medium`, `heavy`) — verify aircraft weight category before issuing hazard advisories.
